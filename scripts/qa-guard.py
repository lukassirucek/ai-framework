#!/usr/bin/env python3
"""QA delete guard (RULES.md section F10): the qa-tester agent deletes files only inside .tmp/qa/.

Claude Code PreToolUse check for Bash, called by `release-gate.py hook` for every Bash command. It acts only when the hook data names
the agent qa-tester (as a subagent or as `claude --agent qa-tester`); everyone else is untouched.
Blocked unless every target is a plain path inside <project>/.tmp/qa/: rm, rmdir, unlink, shred, srm, trash. Targets must be absolute, or relative
in a command without cd/pushd; no variables, command substitution, `..` or leading wildcard; symlinks are resolved.
Always blocked: find -delete, rm through xargs/find, git clean, git rm, git reset --hard, rsync --delete, and file deletion in inline
python/node/perl/ruby code. Anything that cannot be read is blocked if it mentions one of these.
Not covered: what a script file does when it is run (npm scripts, build.py). Tools without hooks (Gemini CLI, Antigravity): the written rule only.

usage: python3 scripts/qa-guard.py check "<command>" [--cwd DIR]     exit 0 = allowed, 2 = blocked (reason printed)
Side effects: none. Tests: scripts/test-qa-guard.py.
"""
import argparse, importlib.util, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AGENT = "qa-tester"
SAFE = os.path.join(ROOT, ".tmp", "qa")
DELETE = {"rm", "rmdir", "unlink", "shred", "srm", "trash"}
TEXT = {"echo", "printf", "grep", "egrep", "rg", "ugrep", "man", "which", "type", "cat", "head", "tail", "ls", "wc"}   # words here are data, not commands
INTERPRETER = re.compile(r"^(python[\d.]*|node|perl|ruby|deno|bun|osascript)$")
INLINE = re.compile(r"rmtree|\.unlink\(|os\.(remove|rmdir|removedirs)\(|rmSync|rmdirSync|unlinkSync|fs\.(promises\.)?(rm|unlink|rmdir)\(|\bunlink\b|FileUtils\.rm|File\.delete|(system|popen|exec\w*|spawn\w*|run|call)\(.*\brm\b", re.S)
LAST = re.compile(r"(^|[^\w./-])(rm|rmdir|unlink|shred|srm|trash|rmtree|rmSync)\b|-delete\b|git\s+(clean|rm)\b|reset\s+--hard")


def gate():
    spec = importlib.util.spec_from_file_location("gate", os.path.join(HERE, "release-gate.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def inside(path, cwd, moved):
    """None if path is strictly inside .tmp/qa, else the reason."""
    if re.search(r"[$`~{}<>\\]", path) or path.startswith(("*", "?", "[")):
        return "target %r is not a plain path" % path
    if ".." in path.split("/"):
        return "target %r contains .." % path
    if not os.path.isabs(path):
        if moved:
            return "relative target %r after cd: use the absolute path" % path
        path = os.path.join(cwd, path)
    head, name = os.path.split(path.rstrip("/"))
    if re.search(r"[*?\[]", head):
        return "wildcard in a folder name: %r" % path
    real = os.path.join(os.path.realpath(head), name)   # the folder is resolved, the entry itself is not (rm removes a link, not its target)
    if not real.startswith(os.path.realpath(SAFE) + os.sep):
        return "%s is outside .tmp/qa/" % path
    return None


def check(cmd, cwd=ROOT, depth=0, moved=False):
    """Reason to block, or None."""
    g = gate()
    if depth > 4:
        return "too deeply nested"
    try:
        segs = g.segments(cmd)
    except ValueError:
        return "command cannot be parsed and mentions deletion" if LAST.search(cmd) else None
    moved = moved or any(t in ("cd", "pushd", "popd", "chdir") for s in segs for t in s)
    if re.search(r"\$\(|`|<\(", cmd):   # a substitution is split into its own command below only when unquoted
        for m in re.finditer(r"\$\(([^()]*)\)|`([^`]*)`", cmd):
            r = check(m.group(1) or m.group(2) or "", cwd, depth + 1, True)
            if r:
                return r
    for tok in segs:
        prog, args, _ = g.strip_prefix(tok)
        if prog in ("eval",) or (prog in g.SHELLS and any(re.match(r"^-[a-z]*c$", x) for x in args)):
            words = [x for x in args if not x.startswith("-")]
            if prog != "eval" and not words:
                return "shell without a visible command"
            r = check(" ".join(words) if prog == "eval" else (words[0] if words else ""), cwd, depth + 1, moved)
            if r:
                return r
            continue
        if prog in g.SHELLS and ("<<<" in args or "-s" in args or not args) and LAST.search(cmd):
            return "deletion passed to a shell as text"
        if prog in TEXT:
            continue
        if prog == "git":
            if any(x in ("clean", "rm") for x in args[:6]) or ("reset" in args and "--hard" in args):
                return "git clean, git rm and git reset --hard are not for QA"
            continue
        if INTERPRETER.match(prog):
            if INLINE.search(" ".join(args)) or (("-" in args or not args) and INLINE.search(cmd)):
                return "file deletion in inline %s code" % prog
            continue
        if prog == "find" and "-delete" in args:
            return "find -delete"
        if prog == "rsync" and any(x.startswith("--delete") or x == "--remove-source-files" for x in args):
            return "rsync with deletion"
        at = next((i for i, t in enumerate(tok) if os.path.basename(t) in DELETE and "://" not in t), None)
        if at is None:
            continue
        if any(os.path.basename(t) in ("find", "fd", "xargs", "parallel") for t in tok[:at]):
            return "%s through find or xargs" % os.path.basename(tok[at])
        targets, flags = [], True
        for x in tok[at + 1:]:
            if x == "--" and flags:
                flags = False
            elif not (flags and x.startswith("-")):
                targets.append(x)
        targets = [t for i, t in enumerate(targets) if not re.match(r"^\d*>", t) and not (i and re.match(r"^\d*>>?$", targets[i - 1]))]
        if not targets:
            return "%s without a visible target" % os.path.basename(tok[at])
        for t in targets:
            r = inside(t, cwd, moved)
            if r:
                return r
    return None


def hook(data):
    """Reason to block this PreToolUse event, or None. Called by release-gate.py."""
    if data.get("tool_name") != "Bash" or data.get("agent_type") != AGENT:
        return None
    r = check((data.get("tool_input") or {}).get("command") or "", data.get("cwd") or ROOT)
    return r and "QA delete guard (`rules/qa-gate.md`): blocked, %s. QA deletes only inside %s/ and by absolute path; leave anything else and name it in the report." % (r, SAFE)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("check"); x.add_argument("command"); x.add_argument("--cwd", default=ROOT)
    a = p.parse_args()
    reason = check(a.command, a.cwd)
    print(reason or "allowed")
    sys.exit(2 if reason else 0)
