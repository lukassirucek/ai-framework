import contextlib
import io
import json
import tempfile
import unittest

import fixtures
import rules_lib as lib
import rules_lint as lint
import rules_test as rt


class TestRunner(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.tests = self.root / "rules/_system/tests"

    def write_cases(self, name, cases):
        (self.tests / name).write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")

    def test_passing_and_failing_case_reported(self):
        self.write_cases("guards.jsonl", [
            {"name": "ok", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"},
            {"name": "bad", "event": "pre-tool", "tool": "send", "input": {}, "expect": "deny", "rule": "R2"}])
        res = {r["name"]: r for r in rt.run_tests(self.root)}
        self.assertTrue(res["ok"]["ok"])
        self.assertFalse(res["bad"]["ok"])
        self.assertIn("ask", res["bad"]["detail"])

    def test_untested_guard_flagged(self):
        self.write_cases("guards.jsonl", [
            {"name": "only ask", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"}])
        self.assertEqual(rt.untested(self.root), ["outbound"])
        self.write_cases("guards.jsonl", [
            {"name": "ask", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"},
            {"name": "allow", "event": "pre-tool", "tool": "Read", "input": {}, "expect": "allow", "rule": "R2"}])
        self.assertEqual(rt.untested(self.root), [])

    def test_lint_L21_for_untested_guard(self):
        self.assertNotIn("L21", [f.code for f in lint.lint(self.root)])
        (self.tests / "guards.jsonl").write_text("", encoding="utf-8")
        self.assertIn("L21", [f.code for f in lint.lint(self.root)])

    def test_only_filters_by_guard_id(self):
        self.write_cases("guards.jsonl", [
            {"name": "mine", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"},
            {"name": "other", "event": "pre-tool", "tool": "Read", "input": {}, "expect": "allow", "rule": "R1"}])
        self.assertEqual([r["name"] for r in rt.run_tests(self.root, only="outbound")], ["mine"])
        self.assertEqual(len(rt.run_tests(self.root)), 2)

    def test_check_cases_run_in_scratch_dir(self):
        lib.write_json(self.root / "rules/_system/checks.json", {"version": 1, "checks": [
            {"id": "tracker", "rule": "R1", "if_changed": ["jobs/*.md"], "unless_changed": ["docs/TRACKER.md"],
             "message": "R1: update the tracker."}]})
        self.write_cases("guards.jsonl", [
            {"name": "ask", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"},
            {"name": "allow", "event": "pre-tool", "tool": "Read", "input": {}, "expect": "allow", "rule": "R2"}])
        self.write_cases("checks.jsonl", [
            {"name": "missing tracker", "check": "tracker", "files_changed": ["jobs/a.md"], "expect_fail": True},
            {"name": "tracker updated", "check": "tracker", "files_changed": ["jobs/a.md", "docs/TRACKER.md"],
             "expect_fail": False}])
        res = rt.run_tests(self.root)
        self.assertTrue(all(r["ok"] for r in res), res)
        self.assertEqual(rt.untested(self.root), [])
        self.assertFalse((self.root / "jobs").exists())

    def test_untested_check_flagged(self):
        lib.write_json(self.root / "rules/_system/checks.json", {"version": 1, "checks": [
            {"id": "tracker", "rule": "R1", "if_changed": ["jobs/*.md"], "message": "R1: x."}]})
        self.assertIn("tracker", rt.untested(self.root))

    def test_main_exit_code(self):
        self.write_cases("guards.jsonl", [
            {"name": "bad", "event": "pre-tool", "tool": "send", "input": {}, "expect": "deny", "rule": "R2"}])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rt.main(["--root", str(self.root)]), 1)
            self.write_cases("guards.jsonl", [
                {"name": "ok", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"}])
            self.assertEqual(rt.main(["--root", str(self.root)]), 0)


if __name__ == "__main__":
    unittest.main()
