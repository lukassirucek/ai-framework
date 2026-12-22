#!/usr/bin/env python3
"""Tests for scripts/qa-guard.py (`rules/qa-gate.md`). Command strings are only parsed; nothing is run or deleted.

usage: python3 scripts/test-qa-guard.py     exit 0 = all passed, 1 = failures printed
"""
import importlib.util, json, os, subprocess, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("qa_guard", os.path.join(HERE, "qa-guard.py"))
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)
S, R = q.SAFE, q.ROOT
ALLOW = [
    "rm -rf %s/run1" % S, "rm %s/run1/a.txt" % S, "rm -rf .tmp/qa/run1", "rm -f %s/run1/*.png" % S, "rm -rf -- %s/run1 2>/dev/null" % S,
    "mkdir -p %s/r && rm -rf %s/r" % (S, S), "cd /x && rm -rf %s/r" % S, "rmdir %s/r > /dev/null" % S, "rm -rf \"%s/a b\"" % S,
    "ls -la", "npm test", "echo rm -rf /", "grep -rn 'rm -rf' scripts", "git status", "git commit -m 'rm old files'", "node tools/check.mjs",
    "python3 scripts/release-gate.py run www", "python3 -c 'print(1)'", "find . -name '*.md'", "curl -s http://127.0.0.1/rm", "bash -c 'rm -rf %s/r'" % S, "sh scripts/check-rules.sh",
]
BLOCK = [
    "rm node_modules", "rm -rf node_modules", "rm -rf .", "rm -rf %s" % R, "rm -rf %s/.tmp" % R, "rm -rf %s" % S, "rm -rf %s/" % S, "rm -rf %s/../x" % S, "rm -rf %s/r/../../x" % S,
    "rm -rf code/www.example.com/dist", "rm -rf ~/x", "rm -rf $X/r", "rm -rf \"$DIR\"", "rm -rf %s/*/x" % S, "rm *", "/bin/rm x", "\\rm x", "command rm x", "sudo rm x", "sudo -u a rm x",
    "env A=1 rm x", "timeout 5 rm x", "cd %s && rm -rf r" % S, "(cd %s); rm node_modules" % S, "ls; rm x", "ls && rm x", "ls | xargs rm", "find . -name x -exec rm {} +", "find . -delete",
    "bash -c 'rm x'", "eval 'rm x'", "echo \"$(rm x)\"", "echo `rm x`", "sh <<< 'rm x'", "echo 'rm x' | sh", "bash <<EOF\nrm x\nEOF", "for f in a b; do rm \"$f\"; done", "if rm x; then :; fi",
    "unlink x", "rmdir x", "shred x", "trash x", "git clean -fdx", "git -C code/www.example.com clean -fd", "git rm a", "git reset --hard", "rsync -a --delete a/ b/",
    "python3 -c 'import shutil; shutil.rmtree(\"x\")'", "python3 -c 'import os; os.remove(\"x\")'", "node -e \"require('fs').rmSync('x')\"", "python3 - <<'E'\nimport shutil\nshutil.rmtree('x')\nE",
    "perl -e 'unlink \"x\"'", "rm -rf %s/r x" % S, "rm -rf %sx/r" % S, "rm 'unbalanced", "rm", "rm -rf", "npm ci && rm -rf ../x",
]
fails = []
for c in ALLOW:
    r = q.check(c, R)
    if r:
        fails.append("should be allowed: %r -> %s" % (c, r))
for c in BLOCK:
    if not q.check(c, R):
        fails.append("should be blocked: %r" % c)
# relative targets count from the current folder of the session
if not q.check("rm -rf .tmp/qa/r", os.path.join(R, "code", "www.example.com")):
    fails.append("relative path from another folder must be blocked")


def hook(cmd, agent):
    d = {"tool_name": "Bash", "cwd": R, "tool_input": {"command": cmd}}
    if agent:
        d["agent_type"] = agent
    return subprocess.run([sys.executable, os.path.join(HERE, "release-gate.py"), "hook"], input=json.dumps(d), text=True, capture_output=True).returncode


for cmd, agent, want in (("rm -rf node_modules", "qa-tester", 2), ("rm -rf %s/r" % S, "qa-tester", 0), ("ls", "qa-tester", 0), ("rm -rf node_modules", None, 0), ("rm -rf node_modules", "fullstack-dev", 0)):
    got = hook(cmd, agent)
    if got != want:
        fails.append("hook %s by %s: exit %s, want %s" % (cmd, agent, got, want))
print("\n".join(fails + ["test-qa-guard: %s" % ("%d failed" % len(fails) if fails else "OK (%d cases)" % (len(ALLOW) + len(BLOCK) + 6))]))
sys.exit(1 if fails else 0)
