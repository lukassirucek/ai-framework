#!/usr/bin/env python3
"""Tests for scripts/release-gate.py: which commands the Claude hook treats as a release, and the PASS/FAIL record flow.

usage: python3 scripts/test-release-gate.py     exit 0 = all passed, 1 = failures printed
Runs nothing that releases anything: command strings are only parsed. The record flow uses a throwaway git repo in .tmp/ (removed afterwards).
"""
import argparse, importlib.util, json, os, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("gate", os.path.join(HERE, "release-gate.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print("FAIL %s: got %r, want %r" % (name, got, want))


W, X = "code/www.example.com", "code/app.example.com"
BOTH = {"www", "app"}
CASES = [
    ("npx wrangler deploy", BOTH), ("wrangler deploy", BOTH), ("cd %s && wrangler deploy" % W, {"www"}),
    ("cd %s; npx wrangler deploy --env production" % X, {"app"}), ("./deploy.sh --go", BOTH),
    ("cd %s && ./deploy.sh --go" % W, {"www"}), ("cd %s && ./deploy.sh" % W, set()),
    ("FOO=1 sudo wrangler deploy", BOTH), ("bash -c 'cd %s && wrangler deploy'" % X, {"app"}), ("eval \"wrangler deploy\"", BOTH),
    ("echo a\nwrangler deploy", BOTH), ("npm run build && (wrangler deploy)", BOTH),
    ("git -C %s push origin production" % W, {"www"}), ("git -C %s push origin HEAD:production" % X, {"app"}),
    ("cd %s && git push -f origin main:refs/heads/production" % W, {"www"}), ("git -C %s push --all" % W, {"www"}),
    ("lftp -c 'mirror -R %s/dist /www'" % W, {"www"}), ("cd %s && rsync -a dist/ host:/www" % X, {"app"}),
    ("scp -r %s/dist host:/www" % W, {"www"}),
    ("git -C %s push origin main" % W, set()), ("git -C %s push origin claude/x" % X, set()),
    ("git push", set()), ("ls -la", set()), ("wrangler dev", set()), ("rsync -a a/ b/", set()),
    ("grep -rn 'wrangler deploy' docs", set()), ("git commit -m 'note: wrangler deploy is gated'", set()),
    ("echo \"wrangler deploy\" > notes.md", set()),
    ("unbalanced ' wrangler deploy", BOTH),
]
for cmd, want in CASES:
    check(cmd, g.scan(cmd, g.ROOT)[0], want)
for cmd, want in (("RELEASE_GATE_OVERRIDE=x git push", True), ("export RELEASE_GATE_OVERRIDE=x", True),
                  ("env RELEASE_GATE_OVERRIDE=x git push", True), ("grep RELEASE_GATE_OVERRIDE= RULES.md", False), ("git push", False)):
    check("override: " + cmd, g.scan(cmd, g.ROOT)[1], want)

# hook end to end: exit 2 blocks, 0 lets through
for cmd, want in (("wrangler deploy", 2), ("git status", 0)):
    p = subprocess.run([sys.executable, os.path.join(HERE, "release-gate.py"), "hook"], text=True, capture_output=True,
                       input=json.dumps({"tool_name": "Bash", "cwd": g.ROOT, "tool_input": {"command": cmd}}))
    check("hook exit: " + cmd, p.returncode, want)

# record flow in a throwaway repo
os.makedirs(os.path.join(g.ROOT, ".tmp"), exist_ok=True)
T = tempfile.mkdtemp(prefix="gate-", dir=os.path.join(g.ROOT, ".tmp"))
try:
    r = os.path.join(T, "code", "www.example.com")
    os.makedirs(r)
    os.makedirs(os.path.join(T, "releases", "qa"))

    def G(*a):
        return subprocess.run(["git", "-C", r, "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(a), capture_output=True, text=True)

    def call(fn, **kw):
        try:
            fn(argparse.Namespace(component="www", **kw))
            return 0
        except SystemExit as e:
            return 0 if e.code in (0, None) else 1

    init = G("init", "-q", "--template=", "-b", "main")
    if init.returncode:
        print("SKIP record flow: git init not possible here (%s)" % (init.stderr.strip().splitlines() or ["?"])[-1])
    else:
        g.ROOT, g.GATE, g.CHECKS = T, os.path.join(T, "releases", "gate"), os.path.join(T, "checks.json")
        with open(g.CHECKS, "w") as f:
            json.dump({"www": [{"name": "ok", "run": "true"}]}, f)
        with open(os.path.join(r, "a"), "w") as f:
            f.write("1")
        G("add", "-A")
        G("commit", "-qm", "1")
        sha = g.state("www")[0]
        check("clean state", g.state("www")[1], None)
        check("no verdict yet", g.verify("www")[0], False)
        with open(os.path.join(T, "releases", "qa", "r.md"), "w") as f:
            f.write("Verdict: PASS\ncommit %s\n## Not tested\n- x\n" % sha[:12])
        rec = dict(verdict="pass", report="releases/qa/r.md", by="qa-tester")
        check("record without run refused", call(g.cmd_record, **rec), 1)
        check("run", call(g.cmd_run), 0)
        check("wrong role refused", call(g.cmd_record, **dict(rec, by="web-dev")), 1)
        check("record", call(g.cmd_record, **rec), 0)
        check("verify", g.verify("www")[0], True)
        with open(os.path.join(r, "a"), "w") as f:
            f.write("2")
        check("dirty tree voids", g.verify("www")[0], False)
        G("commit", "-qam", "2")
        check("new commit voids", g.verify("www")[0], False)
finally:
    shutil.rmtree(T, ignore_errors=True)
print("test-release-gate: %s" % ("OK" if not fails else "%d failed" % fails))
sys.exit(1 if fails else 0)
