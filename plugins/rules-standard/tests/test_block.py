"""rules.py block: a guard with its tests, written from a draft after the user's yes."""
import contextlib
import io
import json

import fixtures  # noqa: F401  (puts engine/ on sys.path)
import rules_block as bl
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
import rules_test
from test_install import InstallBase, snapshot
from test_shell_harmless import TestHarmless as _Harmless

ASK = "do not use no-verify when you commit"
CLEAN = r"(^|[;&|]\s*)git\s[^;&|'\"]*--no-verify"


def draft(**kw):
    d = {"id": "no-verify", "decision": "deny", "match": {"canon": "shell", "command": CLEAN},
         "tests": [{"name": "skip hooks", "tool": "Bash", "input": {"command": "git commit --no-verify"}, "expect": "deny"},
                   {"name": "plain commit", "tool": "Bash", "input": {"command": "git commit -m x"}, "expect": "allow"}]}
    d.update(kw)
    return {k: v for k, v in d.items() if v is not None}


class TestBlock(InstallBase):
    def setUp(self):
        super().setUp()
        inst.init(self.root, tools=["claude", "gemini"], guards=["protected-rules"], assume_yes=True, plugin_dir=self.vendor())
        import rules_add
        (self.root / "history").mkdir()
        self.rid = rules_add.RuleWriter(self.root).add("core", "C", None, "Do not use `--no-verify`.", ASK, "t")
        self.rid = self.rid if isinstance(self.rid, str) else "R2"
        self.ok = f"yes, add the block for {self.rid}"
        (self.root / "history/prompts-user-1.md").write_text(f"### 1\n{ASK}\n### 2\n{self.ok}\n", encoding="utf-8")
        p = self.root / "rules/_system/config.json"
        lib.write_json(p, {**lib.read_json(p), "history_glob": "history/prompts-user-*.md"})

    def run_it(self, d, *extra, ok=None):
        f = self.root / "draft.json"
        f.write_text(d if isinstance(d, str) else json.dumps(d), encoding="utf-8")
        self.before = snapshot(self.root)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = bl.main([self.rid, "--draft", str(f), "--ok", self.ok if ok is None else ok, "--root", str(self.root), *extra])
        return code, out.getvalue()

    def refused(self, d, needle, **kw):
        code, text = self.run_it(d, **kw)
        self.assertEqual(code, 1, text)
        self.assertIn(needle, text)
        self.assertEqual(snapshot(self.root), self.before)

    def test_adds_guard_tests_and_level_together(self):
        code, text = self.run_it(draft())
        self.assertEqual(code, 0, text)
        self.assertNotIn("false alarm", text)
        guards = {g["id"]: g for g in lib.read_json(self.root / "rules/_system/guards.json")["guards"]}
        self.assertEqual(guards["no-verify"]["rule"], self.rid)
        self.assertTrue(guards["no-verify"]["message"].startswith(f"{self.rid}: "))
        rule = next(r for r in lib.load_rules(self.root) if r.id == self.rid)
        self.assertEqual((rule.level, rule.enforcer), ("H", "no-verify"))
        self.assertTrue(all(r["ok"] for r in rules_test.run_tests(self.root)))
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])
        self.assertIn(f"| block | {self.rid} |", (self.root / "rules/_system/CHANGELOG.md").read_text(encoding="utf-8"))

    def test_a_second_guard_for_the_same_rule(self):
        self.assertEqual(self.run_it(draft())[0], 0)
        self.refused(draft(), "already exists")
        self.refused(draft(id="other"), "already has a test")
        d = draft(id="other")
        for c in d["tests"]:
            c["name"] += " 2"
        self.assertEqual(self.run_it(d)[0], 0)

    def test_dry_run_shows_it_and_writes_nothing(self):
        code, text = self.run_it(draft(), "--dry-run", ok="")
        self.assertEqual((code, snapshot(self.root)), (0, self.before))
        self.assertIn("git commit --no-verify", text)
        self.assertIn("nothing written", text)

    def test_the_users_yes_must_name_the_rule_and_be_real(self):
        self.refused(draft(), "must name the rule", ok="")
        self.refused(draft(), "must name the rule", ok=ASK)
        self.refused(draft(), "at least 5 words", ok=f"yes {self.rid}")
        self.refused(draft(), "not found in the prompt history", ok=f"please do go ahead with {self.rid}")

    def test_the_tests_must_hold(self):
        t = draft()["tests"]
        self.refused(draft(tests=t[:1]), "at least one")
        self.refused(draft(tests=[{**t[0], "input": {"command": "ls"}}, t[1]]), "expected deny, got allow")
        self.refused(draft(tests=[t[0], {**t[1], "input": {"command": "git push --no-verify"}}]), "expected allow, got deny")

    def test_a_guard_that_locks_the_agent_out_is_refused(self):
        t = draft()["tests"]
        for match in ({"canon": "shell"}, {"command": "python3|no-verify"}, {"canon": ["read", "shell"], "command": "."}):
            self.refused(draft(match=match, tests=[t[0], {"name": "w", "tool": "Write", "input": {"file_path": "a"}, "expect": "allow"}]),
                         "everyday work")

    def test_a_guard_that_breaks_another_guards_case_is_refused(self):
        self.refused(draft(match={"command": "no-verify|cat RULES"}), "tests fail with this guard")

    def test_quoting_the_command_is_reported_as_a_false_alarm(self):
        code, text = self.run_it(draft(match={"command": "--no-verify"}), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("false alarm: a prompt log entry", text)

    def test_only_plain_guards_are_accepted(self):
        for d, needle in ((draft(allow_if={"script": "true"}), "allow_if may hold only"), (draft(allow_if={"flag": "x"}), "allow_if may hold only"),
                          (draft(critical=True), "unknown key"), (draft(type="permission"), "unknown key"), (draft(decision="inject"), "deny or ask"),
                          (draft(id="No Verify"), "lowercase"), (draft(match={}), "match is required"), (draft(match={"command": "("}), "regular expression"),
                          (draft(match={"canon": "bash"}), "match.canon"), (draft(tests="x"), "tests must be"), (draft(tests=None), "tests must be"),
                          ("{", "cannot read the draft"), ("[]", "JSON object")):
            with self.subTest(needle):
                self.refused(d, needle)

    def test_ask_guard_and_unknown_rule(self):
        t = draft()["tests"]
        self.assertEqual(self.run_it(draft(decision="ask", tests=[{**t[0], "expect": "ask"}, t[1]]))[0], 0)
        self.rid = "Z9"
        self.refused(draft(id="x"), "Z9 not found")


class TestBlockCommandPassesTheGuard(_Harmless):
    def test_harmless_commands_pass(self):
        self.assertEqual(self.sh("python3 plugins/rules-standard/engine/rules.py block F1 --draft .tmp/d.json --ok 'yes > rules; F1'"), "none")

    def test_writes_stay_blocked(self):
        self.assertEqual(self.sh("python3 plugins/rules-standard/engine/rules.py block F1 --draft x --ok 'y'; cp x RULES.md"), "deny")
