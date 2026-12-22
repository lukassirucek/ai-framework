import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_guards as g
from adapters.base import Event


def ev(tool="send", canon="other", inp=None, kind="pre-tool"):
    return Event(kind, tool, canon, inp or {}, None, "s", False, "/p")


class TestEvaluate(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)

    def guard(self, **kw):
        base = {"id": "g", "rule": "R2", "match": {"tool": "^send$"}, "decision": "ask", "message": "R2: ask first"}
        base.update(kw)
        return base

    def test_no_match_is_none(self):
        self.assertEqual(g.evaluate([self.guard()], ev(tool="read"), self.root).kind, "none")

    def test_first_deny_beats_ask(self):
        gs = [self.guard(), self.guard(id="d", decision="deny", message="R2: denied")]
        d = g.evaluate(gs, ev(), self.root)
        self.assertEqual((d.kind, d.message, d.guard), ("deny", "R2: denied", "d"))

    def test_allow_if_script_exit_0_allows(self):
        d = g.evaluate([self.guard(allow_if={"script": "true"})], ev(), self.root)
        self.assertEqual(d.kind, "none")
        d = g.evaluate([self.guard(allow_if={"script": "false"})], ev(), self.root)
        self.assertEqual(d.kind, "ask")

    def test_allow_if_script_receives_event_json(self):
        script = "python3 -c \"import sys,json; sys.exit(0 if json.load(sys.stdin)['tool']=='send' else 1)\""
        self.assertEqual(g.evaluate([self.guard(allow_if={"script": script})], ev(), self.root).kind, "none")

    def test_allow_if_flag_file(self):
        gd = self.guard(decision="deny", allow_if={"flag": "checked"})
        self.assertEqual(g.evaluate([gd], ev(), self.root).kind, "deny")
        st = self.root / "rules/_system/state"
        st.mkdir()
        (st / "checked").write_text("", encoding="utf-8")
        self.assertEqual(g.evaluate([gd], ev(), self.root).kind, "none")

    def test_match_input_regex_and_canon(self):
        gd = self.guard(match={"canon": "shell", "input": "git push"}, decision="deny")
        self.assertEqual(g.evaluate([gd], ev("Bash", "shell", {"command": "git push origin"}), self.root).kind, "deny")
        self.assertEqual(g.evaluate([gd], ev("Bash", "shell", {"command": "git status"}), self.root).kind, "none")

    def test_match_canon_and_path_accept_lists(self):
        gd = self.guard(match={"canon": ["write", "edit"], "path": ["RULES.md", "rules/*"]}, decision="deny")
        for canon in ("write", "edit"):
            self.assertEqual(g.evaluate([gd], ev("T", canon, {"file_path": "RULES.md"}), self.root).kind, "deny")
            self.assertEqual(g.evaluate([gd], ev("T", canon, {"file_path": "rules/x.md"}), self.root).kind, "deny")
        self.assertEqual(g.evaluate([gd], ev("T", "read", {"file_path": "RULES.md"}), self.root).kind, "none")
        self.assertEqual(g.evaluate([gd], ev("T", "write", {"file_path": "docs/a.md"}), self.root).kind, "none")

    def test_allow_if_never_yields_an_allow_decision(self):
        gd = self.guard(decision="deny", allow_if={"script": "true"})
        self.assertEqual(g.evaluate([gd], ev(), self.root).kind, "none")

    def test_allow_if_command_regex_must_match_whole_command(self):
        gd = self.guard(match={"canon": "shell"}, decision="deny", allow_if={"command_regex": "python3 rules\\.py add"})
        self.assertEqual(g.evaluate([gd], ev("Bash", "shell", {"command": "python3 rules.py add"}), self.root).kind, "none")
        self.assertEqual(g.evaluate([gd], ev("Bash", "shell", {"command": "python3 rules.py add; rm x"}), self.root).kind, "deny")

    def test_match_path_glob(self):
        gd = self.guard(match={"canon": "write", "path": "rules/**"}, decision="deny")
        e = ev("Write", "write", {"file_path": str(self.root / "rules/jobs.md")})
        self.assertEqual(g.evaluate([gd], e, self.root).kind, "deny")
        e2 = ev("Write", "write", {"file_path": str(self.root / "docs/a.md")})
        self.assertEqual(g.evaluate([gd], e2, self.root).kind, "none")

    def test_permission_type_not_evaluated(self):
        gd = {"id": "p", "rule": "D3", "type": "permission", "pattern": "Bash(git commit:*)", "decision": "ask",
              "message": "D3: x"}
        self.assertEqual(g.evaluate([gd], ev("Bash", "shell", {"command": "git commit"}), self.root).kind, "none")

    def test_inject_returns_context(self):
        gd = self.guard(decision="inject", message="R2: remember")
        self.assertEqual(g.evaluate([gd], ev(), self.root).kind, "inject")

    def test_critical_flag_propagates(self):
        self.assertTrue(g.evaluate([self.guard(critical=True)], ev(), self.root).critical)

    def test_validate_rejects_message_without_rule_id(self):
        errs = g.validate_guards([self.guard(message="no id here")])
        self.assertTrue(any("R2" in e for e in errs))
        self.assertEqual(g.validate_guards([self.guard()]), [])
        self.assertTrue(g.validate_guards([self.guard(decision="maybe")]))


if __name__ == "__main__":
    unittest.main()
