import contextlib
import datetime
import io
import json
import tempfile
import unittest

import fixtures
import rules_find as find
import rules_lib as lib
import rules_violation as viol


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)


class TestFind(Base):
    def test_find_ranks_by_hits(self):
        (self.root / "RULES.md").write_text(
            (self.root / "RULES.md").read_text(encoding="utf-8")
            + "- **R3** [C] Send status once; send nothing else.\n", encoding="utf-8")
        ids = [r.id for r in find.find_rules(self.root, ["send"])]
        self.assertEqual(ids[:2], ["R3", "R2"])

    def test_find_filters_by_level_and_module(self):
        self.assertEqual([r.id for r in find.find_rules(self.root, ["application"], level="M")], ["F1"])
        self.assertEqual(find.find_rules(self.root, ["application"], level="H"), [])
        self.assertEqual([r.id for r in find.find_rules(self.root, ["result"], module="core")], ["R1"])

    def test_find_accent_insensitive(self):
        (self.root / "rules/jobs.md").write_text(
            (self.root / "rules/jobs.md").read_text(encoding="utf-8")
            + "- **F2** [M] Pošli žádost včas.\n", encoding="utf-8")
        self.assertEqual([r.id for r in find.find_rules(self.root, ["zadost"])], ["F2"])

    def test_find_main_prints_matches(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(find.main(["--root", str(self.root), "outbound", "send"]), 0)
        self.assertIn("R2", buf.getvalue())


class TestViolation(Base):
    def log_path(self):
        return self.root / "rules/_system/violations.jsonl"

    def test_log_violation_appends_valid_json(self):
        viol.log_violation(self.root, "R2", "hook", "send attempted")
        row = json.loads(self.log_path().read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((row["rule"], row["source"], row["note"]), ("R2", "hook", "send attempted"))
        datetime.datetime.fromisoformat(row["ts"])

    def test_log_rejects_unknown_source(self):
        with self.assertRaises(lib.RulesError):
            viol.log_violation(self.root, "R2", "robot", "x")

    def test_summary_marks_escalate_at_two_in_window(self):
        viol.log_violation(self.root, "F1", "user", "a")
        viol.log_violation(self.root, "F1", "hook", "b")
        viol.log_violation(self.root, "R1", "user", "c")
        s = {x["rule"]: x for x in viol.summary(self.root, days=30)}
        self.assertEqual((s["F1"]["count"], s["F1"]["escalate"]), (2, True))
        self.assertFalse(s["R1"]["escalate"])

    def test_summary_never_escalates_a_rule_that_is_already_blocked(self):
        for _ in range(3):
            viol.log_violation(self.root, "R2", "hook", "blocked")
        s = {x["rule"]: x for x in viol.summary(self.root, days=30)}
        self.assertEqual((s["R2"]["count"], s["R2"]["escalate"]), (3, False))

    def test_summary_ignores_old_entries(self):
        old = {"note": "n", "rule": "R2", "source": "user", "ts": "2020-01-01T00:00:00"}
        self.log_path().write_text(json.dumps(old) + "\n" + json.dumps(old) + "\n", encoding="utf-8")
        self.assertEqual(viol.summary(self.root, days=30), [])

    def test_main_log_and_summary(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(viol.main(["--root", str(self.root), "log", "R2", "--source", "user", "--note", "n"]), 0)
            self.assertEqual(viol.main(["--root", str(self.root), "summary", "--days", "30"]), 0)
        self.assertIn("R2", out.getvalue())


if __name__ == "__main__":
    unittest.main()
