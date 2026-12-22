#!/usr/bin/env python3
"""framework-public.py: keep the public AI Framework repo clean.

This folder is Lukas's PRIVATE working copy (prompt history, memory, status, private words).
The public repo gets a cleaned copy: one commit per publish on the local branch `framework-main`,
which is the only thing that may be pushed to the remote `framework` (its `main`).

Cleaning (scripts/data/public-manifest.json):
  exclude  paths left out of the public tree (history, memory topic files, status-email config, ...)
  keep     paths kept even though `exclude` matches them (READMEs, .gitkeep)
  starters files under scripts/data/public-starters/<path> replace <path> (empty indexes, template project.json)
Private words: project.json `leftover_patterns`, project.local.json `private_patterns` (git-ignored, optional)
and the manifest's `always_patterns`. A tree with any of them, or with an excluded path, is refused.

Usage:
  python3 scripts/framework-public.py build [--source REF] [-m MSG] [--go]   dry run unless --go
  python3 scripts/framework-public.py scan [REF]          scan a commit/branch (default framework-main)
  python3 scripts/framework-public.py status              public branch, last source, remote, hook
  python3 scripts/framework-public.py install [--go]      pre-push guard + remote `framework` push refspec
  python3 scripts/framework-public.py guard REMOTE URL    run by .git/hooks/pre-push (refs on stdin)
Side effects: build --go writes git objects, refs/heads/framework-main and refs/framework/last-source.
install --go writes .git/hooks/pre-push and git config. Never pushes. Owner: Lukas. Added: 2026-12-22.
"""
import argparse, fnmatch, json, os, re, subprocess, sys, tempfile

ROOT = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
MANIFEST = os.path.join(ROOT, "scripts/data/public-manifest.json")
STARTERS = "scripts/data/public-starters/"
ZERO = "0" * 40
HOOK_MARK = "# installed by scripts/framework-public.py"


def git(*args, inp=None, env=None, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, input=inp, capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def manifest():
    return json.load(open(MANIFEST, encoding="utf-8"))


def norm_url(u):
    u = u.strip().rstrip("/")
    u = re.sub(r"^git@github\.com:", "https://github.com/", u)
    return u[:-4] if u.endswith(".git") else u


def private_regex(m):
    pats = list(m.get("always_patterns", []))
    for f, key in (("project.json", "leftover_patterns"), ("project.local.json", "private_patterns")):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            pats += json.load(open(p, encoding="utf-8")).get(key, [])
    return re.compile("|".join(f"(?:{p})" for p in pats), re.I) if pats else None


def resolve(ref):
    return git("rev-parse", "--verify", "--quiet", ref, check=False)


def tree_entries(treeish):
    out = git("ls-tree", "-r", "-z", "--full-tree", treeish)
    for item in filter(None, out.split("\0")):
        meta, path = item.split("\t", 1)
        mode, typ, sha = meta.split()
        yield mode, typ, sha, path


def matches(path, globs):
    return any(fnmatch.fnmatch(path, g) for g in globs)


def public_entries(src, m):
    keep, starters = [], {}
    for mode, typ, sha, path in tree_entries(src):
        if path.startswith(STARTERS):
            starters[path[len(STARTERS):]] = (mode, sha)
        if matches(path, m["exclude"]) and not matches(path, m.get("keep", [])):
            continue
        keep.append((mode, typ, sha, path))
    out = {p: (mo, t, s) for mo, t, s, p in keep}
    for path, (mode, sha) in starters.items():
        out[path] = (mode, "blob", sha)
    return out


def scan(treeish, m):
    """Return findings (strings) for a tree: excluded paths present, private words."""
    rx, found = private_regex(m), []
    entries = list(tree_entries(treeish))
    for mode, typ, sha, path in entries:
        if matches(path, m["exclude"]) and not matches(path, m.get("keep", [])):
            found.append(f"{path}: private path")
    if rx:
        blobs = [(sha, path) for mode, typ, sha, path in entries if typ == "blob"]
        data = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, capture_output=True,
                              input="".join(f"{s}\n" for s, _ in blobs).encode()).stdout
        pos = 0
        for sha, path in blobs:
            nl = data.index(b"\n", pos)
            size = int(data[pos:nl].split()[2]); body = data[nl + 1:nl + 1 + size]; pos = nl + 2 + size
            if b"\0" in body[:8000]:
                continue
            for n, line in enumerate(body.decode("utf-8", "replace").splitlines(), 1):
                hit = rx.search(line)
                if hit:
                    found.append(f"{path}:{n}: '{hit.group(0)}'")
    return found


def cmd_build(a):
    m = manifest(); branch = m["branch"]
    src = resolve(a.source) or sys.exit(f"unknown source {a.source}")
    entries = public_entries(src, m)
    os.makedirs(os.path.join(ROOT, ".tmp"), exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=os.path.join(ROOT, ".tmp"), prefix="public-index.") as idx:
        env = {"GIT_INDEX_FILE": idx.name}
        git("read-tree", "--empty", env=env)
        git("update-index", "-z", "--index-info", env=env,
            inp="".join(f"{mo} {s}\t{p}\0" for p, (mo, t, s) in sorted(entries.items()) if t == "blob"))
        tree = git("write-tree", env=env)
    parent = resolve(branch)
    findings = scan(tree, m)
    print(f"source {a.source} ({src[:10]}) -> public tree {tree[:10]}: {len(entries)} files")
    if parent:
        stat = git("diff-tree", "-r", "--stat", f"{parent}^{{tree}}", tree)
        print(stat or "no changes since the last publish")
        if git("rev-parse", f"{parent}^{{tree}}") == tree:
            print("nothing to publish"); return 0
    if findings:
        print(f"REFUSED: {len(findings)} private finding(s):"); print("\n".join(findings[:60])); return 1
    print("scan: clean")
    if not a.go:
        print(f"dry run: add --go to commit it on {branch}"); return 0
    args = ["commit-tree", tree, "-m", a.message] + (["-p", parent] if parent else [])
    commit = git(*args)
    git("update-ref", f"refs/heads/{branch}", commit, *( [parent] if parent else [] ))
    git("update-ref", "refs/framework/last-source", src)
    print(f"{branch} -> {commit[:10]} (not pushed; push with: git push {m['remote']})")
    return 0


def cmd_scan(a):
    m = manifest(); ref = a.ref or m["branch"]
    resolve(ref) or sys.exit(f"unknown ref {ref}")
    f = scan(ref, m)
    print("\n".join(f) if f else f"{ref}: clean")
    return 1 if f else 0


def public_remote_matches(url, m):
    return norm_url(url) == norm_url(m["public_url"])


def cmd_guard(a):
    m = manifest()
    if not public_remote_matches(a.url, m):
        return 0
    branch_tip = resolve(m["branch"])
    bad = []
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[1] == ZERO:
            continue
        local_ref, sha, remote_ref, remote_sha = parts
        if not branch_tip or subprocess.run(["git", "merge-base", "--is-ancestor", sha, branch_tip],
                                            cwd=ROOT, capture_output=True).returncode:
            bad.append(f"{local_ref}: not part of {m['branch']} (private history must never go public)")
            continue
        rng = [sha] + ([f"^{remote_sha}"] if remote_sha != ZERO and resolve(remote_sha) else [])
        for c in git("rev-list", *rng).split():
            bad += [f"{c[:10]} {x}" for x in scan(c, m)]
    if bad:
        print("framework-public guard: push to the public repo REFUSED", file=sys.stderr)
        print("\n".join(bad[:60]), file=sys.stderr)
        return 1
    return 0


def hook_path():
    return os.path.join(git("rev-parse", "--absolute-git-dir"), "hooks", "pre-push")


def cmd_install(a):
    m = manifest(); hp = hook_path()
    body = f'#!/bin/sh\n{HOOK_MARK}: blocks private content going to the public framework repo\n' \
           f'exec python3 "$(git rev-parse --show-toplevel)/scripts/framework-public.py" guard "$@"\n'
    remotes = {r: git("remote", "get-url", r) for r in git("remote").split()}
    pub = [r for r, u in remotes.items() if public_remote_matches(u, m)]
    steps = []
    if os.path.exists(hp) and HOOK_MARK not in open(hp).read():
        print(f"{hp} exists and is not ours: add this line to it yourself:\n  python3 scripts/framework-public.py guard \"$@\" || exit 1")
    elif not (os.path.exists(hp) and open(hp).read() == body):
        steps.append(("hook", hp))
    if pub and m["remote"] not in pub:
        steps.append(("rename", pub[0]))
    elif not pub:
        steps.append(("add", m["public_url"]))
    steps.append(("config", f"remote.{m['remote']}.push refs/heads/{m['branch']}:refs/heads/main"))
    for s in steps:
        print(("would " if not a.go else "") + f"{s[0]}: {s[1]}")
    if not a.go:
        print("dry run: add --go"); return 0
    for kind, val in steps:
        if kind == "hook":
            open(hp, "w").write(body); os.chmod(hp, 0o755)
        elif kind == "rename":
            git("remote", "rename", val, m["remote"])
        elif kind == "add":
            git("remote", "add", m["remote"], val)
        elif kind == "config":
            git("config", "--replace-all", f"remote.{m['remote']}.push", f"refs/heads/{m['branch']}:refs/heads/main")
    return 0


def cmd_status(a):
    m = manifest(); tip = resolve(m["branch"]); last = resolve("refs/framework/last-source")
    print(f"public branch {m['branch']}: {git('log', '-1', '--format=%h %ad %s', '--date=short', tip) if tip else 'not built'}")
    if last:
        n = git("rev-list", "--count", f"{last}..HEAD")
        print(f"last source {last[:10]}; HEAD is {n} commit(s) ahead")
    remotes = {r: git("remote", "get-url", r) for r in git("remote").split()}
    print("remotes: " + ", ".join(f"{r}={'PUBLIC ' if public_remote_matches(u, m) else ''}{u}" for r, u in remotes.items()))
    print("push refspec:", git("config", "--get-all", f"remote.{m['remote']}.push", check=False) or "none")
    hp = hook_path()
    print("pre-push guard:", "installed" if os.path.exists(hp) and HOOK_MARK in open(hp).read() else "NOT installed")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    s = p.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("build"); b.add_argument("--source", default="HEAD")
    b.add_argument("-m", "--message", default="Update the AI Framework"); b.add_argument("--go", action="store_true")
    c = s.add_parser("scan"); c.add_argument("ref", nargs="?")
    s.add_parser("status")
    i = s.add_parser("install"); i.add_argument("--go", action="store_true")
    g = s.add_parser("guard"); g.add_argument("remote"); g.add_argument("url")
    a = p.parse_args()
    sys.exit({"build": cmd_build, "scan": cmd_scan, "status": cmd_status,
              "install": cmd_install, "guard": cmd_guard}[a.cmd](a))


if __name__ == "__main__":
    main()
