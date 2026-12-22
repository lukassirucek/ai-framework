#!/usr/bin/env python3
"""Release gate (RULES.md section F4, F9): no production deploy without a qa-tester PASS on that exact commit.

Components and how each is deployed: scripts/data/release-components.json (each component is its own git repo in code/).
A PASS is bound to the component's commit; the working tree must be clean. Records: releases/gate/<component>-<commit12>.<run|verdict>.json.
Ordinary branch pushes are not gated. Not blockable from here: hosting consoles and uploads from other apps (FTP clients).

Usage: python3 scripts/release-gate.py <status|run|record|verify|install|hook|git-hook> [options]
  status [COMPONENT]        commit, clean/dirty, run result, verdict (all components by default)
  run COMPONENT             automated checks on the clean commit (scripts/data/release-checks.json); exit 1 on failure
  record COMPONENT --verdict pass|fail --report releases/qa/<file>.md --by qa-tester
  verify COMPONENT          exit 0 only if the current clean commit has a PASS
  install [--quiet]         add a pre-push hook (production branch) to every component repo that exists
  hook                      Claude Code PreToolUse hook for Bash (JSON on stdin); exit 2 blocks the command. Also runs the QA delete guard (scripts/qa-guard.py, `rules/qa-gate.md`)
  git-hook COMPONENT        called by the installed pre-push hook (ref lines on stdin)
Override (Lukas's own terminal only, never agents): RELEASE_GATE_OVERRIDE="reason" git push ... (logged in releases/gate/OVERRIDES.log).
Example: python3 scripts/release-gate.py verify www
Side effects: writes releases/gate/; `install` writes code/<site>/.git/hooks/pre-push; `run` runs the component's own checks.
"""
import argparse, datetime, importlib.util, json, os, re, shlex, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMPONENTS_FILE = os.path.join(ROOT, "scripts", "data", "release-components.json")
COMP = json.load(open(COMPONENTS_FILE, encoding="utf-8")) if os.path.exists(COMPONENTS_FILE) else {}
COMP = {k: v for k, v in COMP.items() if not k.startswith("_")}
REPOS = {k: v["repo"] for k, v in COMP.items()}
GATE = os.path.join(ROOT, "releases", "gate")
CHECKS = os.path.join(ROOT, "scripts", "data", "release-checks.json")
AGENT = "qa-tester"
DEFAULT_PROD_BRANCH = "production"
UPLOADERS = {"lftp", "sftp", "scp", "ncftpput", "rsync", "rclone", "wput"}


def prod_branch(comp):
    return COMP[comp].get("prod_branch") or DEFAULT_PROD_BRANCH

SHELLS = {"sh", "bash", "zsh", "dash"}
PREFIXES = {"sudo", "env", "command", "exec", "time", "nohup", "npx", "bunx", "pnpx", "xcrun", "caffeinate"}
PREFIX_PAIRS = {("bundle", "exec"), ("npm", "exec"), ("pnpm", "exec"), ("pnpm", "dlx"), ("yarn", "dlx")}
KEYWORDS = {"if", "then", "do", "else", "while", "!", "{", "export"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
FASTLANE = re.compile(r"^(deliver|pilot|supply|upload_\w+|release|beta|deploy|submit\w*)$")
OVERRIDE = "RELEASE_GATE_OVERRIDE"


def now():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")


def git(path, *args):
    p = subprocess.run(["git", "-C", path] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def repo(comp):
    return os.path.join(ROOT, REPOS[comp])


def state(comp):
    """(commit or None, problem or None). A component without its own git repo has no commit (the root repo does not count)."""
    path = repo(comp)
    if not os.path.isdir(path):
        return None, "folder %s does not exist" % REPOS[comp]
    rc, top = git(path, "rev-parse", "--show-toplevel")
    if rc or os.path.realpath(top) != os.path.realpath(path):
        return None, "%s is not a git repo of its own" % REPOS[comp]
    rc, sha = git(path, "rev-parse", "HEAD")
    if rc:
        return None, "%s has no commits" % REPOS[comp]
    if git(path, "status", "--porcelain")[1]:
        return sha, "working tree of %s has uncommitted changes" % REPOS[comp]
    return sha, None


def rec_path(comp, sha, kind):
    return os.path.join(GATE, "%s-%s.%s.json" % (comp, sha[:12], kind))


def load(comp, sha, kind):
    p = rec_path(comp, sha, kind)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def save(comp, sha, kind, data):
    os.makedirs(GATE, exist_ok=True)
    with open(rec_path(comp, sha, kind), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def verdict(comp, sha):
    v = load(comp, sha, "verdict")
    if not v or v.get("commit") != sha:
        return False, "no QA verdict for %s commit %s: run qa-tester (releases/README.md)" % (comp, sha[:12])
    if v["verdict"] != "pass":
        return False, "QA verdict FAIL for %s commit %s (%s)" % (comp, sha[:12], v["report"])
    return True, "PASS %s commit %s, %s (%s)" % (comp, sha[:12], v["time"], v["report"])


def verify(comp):
    sha, problem = state(comp)
    if problem:
        return False, problem
    return verdict(comp, sha)


def cmd_status(a):
    for comp in ([a.component] if a.component else REPOS):
        sha, problem = state(comp)
        if not sha:
            print("%-7s %s" % (comp, problem)); continue
        run = load(comp, sha, "run")
        print("%-7s commit %s%s | run: %s | %s" % (comp, sha[:12], " (%s)" % problem if problem else "",
              ("ok" if run["ok"] else "FAILED") if run else "none", verdict(comp, sha)[1]))


def cmd_run(a):
    sha, problem = state(a.component)
    if problem:
        sys.exit("cannot run: " + problem)
    checks = json.load(open(CHECKS, encoding="utf-8")).get(a.component, [])
    if not checks:
        sys.exit("no checks defined for %s in scripts/data/release-checks.json" % a.component)
    results = []
    for c in checks:
        p = subprocess.run(c["run"], shell=True, cwd=repo(a.component), capture_output=True, text=True)
        results.append({"name": c["name"], "run": c["run"], "exit": p.returncode})
        print("%s  %s" % ("ok  " if p.returncode == 0 else "FAIL", c["name"]))
        if p.returncode:
            print("\n".join((p.stdout + p.stderr).strip().splitlines()[-15:]))
    if state(a.component) != (sha, None):
        sys.exit("checks changed the working tree or commit; result not recorded")
    ok = all(r["exit"] == 0 for r in results)
    save(a.component, sha, "run", {"component": a.component, "commit": sha, "time": now(), "ok": ok, "checks": results})
    sys.exit(0 if ok else 1)


def cmd_record(a):
    if a.by != AGENT:
        sys.exit("only %s records verdicts" % AGENT)
    sha, problem = state(a.component)
    if problem:
        sys.exit("cannot record: " + problem)
    rel = os.path.relpath(os.path.abspath(os.path.join(ROOT, a.report)), ROOT)
    path = os.path.join(ROOT, rel)
    if not rel.startswith("releases/qa/") or not os.path.isfile(path):
        sys.exit("report must be an existing file in releases/qa/")
    text = open(path, encoding="utf-8").read()
    first = text.splitlines()[0].strip() if text.strip() else ""
    if first != "Verdict: " + a.verdict.upper():
        sys.exit("first line of the report must be 'Verdict: %s'" % a.verdict.upper())
    if sha[:12] not in text:
        sys.exit("the report must name the tested commit (%s)" % sha[:12])
    if a.verdict == "pass":
        run = load(a.component, sha, "run")
        if not (run and run["ok"] and run.get("commit") == sha):
            sys.exit("no green automated run for this commit: run `release-gate.py run %s` first" % a.component)
        if "not tested" not in text.lower():
            sys.exit("the report must have a 'Not tested' section")
    save(a.component, sha, "verdict", {"component": a.component, "commit": sha, "verdict": a.verdict, "report": rel, "by": a.by, "time": now()})
    print("recorded %s for %s commit %s" % (a.verdict.upper(), a.component, sha[:12]))


def cmd_verify(a):
    ok, msg = verify(a.component)
    print(msg)
    sys.exit(0 if ok else 1)


def cmd_install(a):
    for comp in REPOS:
        path = repo(comp)
        if state(comp)[0] is None:
            if not a.quiet:
                print("%s: no git repo with commits yet, nothing to install" % comp)
            continue
        hook = os.path.join(path, ".git", "hooks", "pre-push")
        body = "#!/bin/sh\n# Release gate (RULES F); installed by scripts/release-gate.py install\nexec python3 \"%s\" git-hook %s\n" % (os.path.abspath(__file__), comp)
        if os.path.exists(hook) and open(hook, encoding="utf-8").read() != body:
            print("another pre-push hook exists in %s; add the gate by hand" % REPOS[comp], file=sys.stderr)
            continue
        with open(hook, "w", encoding="utf-8") as f:
            f.write(body)
        os.chmod(hook, 0o755)
        if not a.quiet:
            print("installed pre-push hook in", REPOS[comp])


def cmd_git_hook(a):
    for line in sys.stdin:
        f = line.split()
        if len(f) < 4 or f[2] != "refs/heads/" + prod_branch(a.component) or set(f[1]) == {"0"}:
            continue
        ok, msg = verdict(a.component, f[1])
        if ok:
            continue
        reason = os.environ.get("RELEASE_GATE_OVERRIDE", "").strip()
        if reason:
            os.makedirs(GATE, exist_ok=True)
            with open(os.path.join(GATE, "OVERRIDES.log"), "a", encoding="utf-8") as fh:
                fh.write("%s %s %s %s\n" % (now(), a.component, f[1][:12], reason))
            continue
        sys.exit("release gate: push to %s blocked. %s" % (prod_branch(a.component), msg))


def segments(cmd):
    """Simple commands in a shell line, as token lists; quoted text stays inside one token."""
    lex = shlex.shlex(cmd.replace("\\\n", " "), posix=True, punctuation_chars=";|&()`\n")
    lex.whitespace = " \t\r"          # newline separates commands (punctuation), it is not plain whitespace
    lex.whitespace_split = True
    lex.commenters = ""
    out, cur = [], []
    for tok in lex:
        if tok and set(tok) <= set(";|&()`\n"):
            out.append(cur)
            cur = []
        else:
            cur.append(tok)
    out.append(cur)
    return [s for s in out if s]


def strip_prefix(tok):
    """Drop env assignments, flags and wrappers (npx, sudo, bundle exec ...); returns (program, args, saw_override)."""
    i, seen = 0, False
    while i < len(tok):
        x = tok[i]
        if ASSIGN.match(x):
            seen |= x.startswith(OVERRIDE + "=")
        elif i + 1 < len(tok) and (x, tok[i + 1]) in PREFIX_PAIRS:
            i += 1
        elif not (x in PREFIXES or x in KEYWORDS or x.startswith("-") or x == "$"):
            break
        i += 1
    rest = tok[i:]
    return (os.path.basename(rest[0]) if rest else "", rest[1:], seen)


def inside(path, comp):
    r, p = os.path.realpath(repo(comp)), os.path.realpath(path)
    return p == r or p.startswith(r + os.sep)


def prod_push(comp, args, cwd):
    """True if `git <args>` pushes the production branch of the component's repo."""
    where, i = cwd, 0
    pb = prod_branch(comp)
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            where = os.path.join(where, os.path.expanduser(args[i + 1]))
            i += 1
        elif args[i] == "-c":
            i += 1
        i += 1
    if i >= len(args) or args[i] != "push":
        return False
    if not inside(where, comp):
        return False
    rest = args[i + 1:]
    if any(x in ("--all", "--mirror") for x in rest):
        return True
    refs = [x for x in rest if not x.startswith("-")][1:]
    if any(x.lstrip("+").split(":")[-1] in (pb, "refs/heads/" + pb) for x in refs):
        return True
    return (not refs or "HEAD" in refs) and git(repo(comp), "rev-parse", "--abbrev-ref", "HEAD")[1] == pb


def rule_hit(rule, prog, args):
    """A deploy rule from release-components.json: {"prog": "wrangler", "args_any": ["deploy"]}; no args_any = any call."""
    if prog != rule.get("prog"):
        return False
    want = rule.get("args_any")
    return not want or any(x in args for x in want)


def mentions(comp, args, cwd):
    """The command runs inside the component repo or names a path in it."""
    return inside(cwd, comp) or any(REPOS[comp] in x or inside(os.path.join(cwd, os.path.expanduser(x)), comp) for x in args if "/" in x or x.startswith("."))


def scan(cmd, cwd, depth=0):
    """(components released by the command, override used). Unparsable text fails closed on deploy words."""
    comps, over = set(), False
    try:
        segs = segments(cmd)
    except ValueError:
        for comp, c in COMP.items():
            for r in c.get("deploy", []):
                if re.search(r"\b%s\b" % re.escape(r["prog"]), cmd) and (not r.get("args_any") or any(w in cmd for w in r["args_any"])):
                    comps.add(comp)
            if REPOS[comp] in cmd and (re.search(r"\bgit\b.*\bpush\b", cmd, re.S) or any(re.search(r"\b%s\b" % u, cmd) for u in UPLOADERS)):
                comps.add(comp)
        return comps, (OVERRIDE + "=") in cmd
    for tok in segs:
        prog, args, seen = strip_prefix(tok)
        over |= seen
        words = [x for x in args if not x.startswith("-")]
        if prog == "cd" and words:
            cwd = os.path.join(cwd, os.path.expanduser(words[0]))
            continue
        if words and depth < 4 and (prog == "eval" or prog in SHELLS and any(re.match(r"^-[a-z]*c$", x) for x in args)):
            c, o = scan(" ".join(words) if prog == "eval" else words[0], cwd, depth + 1)
            comps |= c
            over |= o
            continue
        hits = {comp for comp, c in COMP.items() if any(rule_hit(r, prog, args) for r in c.get("deploy", []))}
        located = {comp for comp in hits if mentions(comp, args, cwd)}
        comps |= located or hits          # a deploy command outside every repo gates all components it could release
        for comp, c in COMP.items():
            if comp in hits:
                continue
            elif prog in UPLOADERS and mentions(comp, args, cwd):
                comps.add(comp)
            elif prog == "git" and prod_push(comp, args, cwd):
                comps.add(comp)
    return comps, over


def qa_guard(data):
    """Reason to block a deletion by qa-tester, or None. Closed on errors, for that role only."""
    try:
        spec = importlib.util.spec_from_file_location("qa_guard", os.path.join(ROOT, "scripts", "qa-guard.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m.hook(data)
    except Exception as e:
        return "QA delete guard failed: %s" % e if data.get("agent_type") == AGENT else None


def cmd_hook(_):
    try:
        data = json.load(sys.stdin)
        cmd = (data.get("tool_input") or {}).get("command") or ""
        cwd = data.get("cwd") or ROOT
    except Exception:
        return
    if data.get("tool_name") != "Bash":
        return
    reason = qa_guard(data)
    if reason:
        print(reason, file=sys.stderr); sys.exit(2)
    comps, over = scan(cmd, cwd)
    if over:
        print("release gate: the override is for Lukas's own terminal only (`rules/qa-gate.md`).", file=sys.stderr); sys.exit(2)
    blocked = [msg for ok, msg in (verify(c) for c in sorted(comps)) if not ok]
    if blocked:
        print("release gate (`rules/qa-gate.md`): blocked. " + " | ".join(blocked), file=sys.stderr); sys.exit(2)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("status"); x.add_argument("component", nargs="?", choices=list(REPOS))
    for n in ("run", "verify", "git-hook"):
        s.add_parser(n).add_argument("component", choices=list(REPOS))
    x = s.add_parser("record"); x.add_argument("component", choices=list(REPOS)); x.add_argument("--verdict", required=True, choices=["pass", "fail"])
    x.add_argument("--report", required=True); x.add_argument("--by", required=True)
    x = s.add_parser("install"); x.add_argument("--quiet", action="store_true")
    s.add_parser("hook")
    a = p.parse_args()
    {"status": cmd_status, "run": cmd_run, "record": cmd_record, "verify": cmd_verify, "install": cmd_install,
     "hook": cmd_hook, "git-hook": cmd_git_hook}[a.cmd](a)


if __name__ == "__main__":
    main()
