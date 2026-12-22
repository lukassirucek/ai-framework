import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_export as ex
import rules_lib as lib


class TestChatGPTExport(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)

    def test_custom_instructions_hold_core_rules_plain_and_hard_stops_first(self):
        r = ex.build_chatgpt(self.root, 5000)
        t = r.custom
        self.assertLess(t.index("NEVER send or post"), t.index("Lead with the result"))
        for junk in ("R1", "R2", "[H:", "[C]", "Precedence", "rules/jobs.md"):
            self.assertNotIn(junk, t)
        self.assertNotIn("Name each application", t)           # module rules are not in the always-on block
        self.assertEqual(r.dropped, [])

    def test_when_over_the_limit_lowest_levels_go_first_and_are_reported(self):
        full = ex.build_chatgpt(self.root, 5000).custom
        r = ex.build_chatgpt(self.root, len(full) - 1)
        self.assertEqual(r.dropped, ["R1"])
        self.assertIn("NEVER send or post", r.custom)
        self.assertLessEqual(len(r.custom), len(full) - 1)

    def test_hard_stops_that_cannot_fit_are_an_error_not_a_truncation(self):
        with self.assertRaises(lib.RulesError) as c:
            ex.build_chatgpt(self.root, 30)
        self.assertIn("hard stop", str(c.exception))

    def test_project_file_has_core_and_module_rules_without_ids_or_routing(self):
        p = ex.build_chatgpt(self.root, 5000).project
        self.assertIn("NEVER send or post", p)
        self.assertIn("Name each application", p)
        for junk in ("F1", "R2", "[M]", "module: jobs", "## Routing", "| Task |"):
            self.assertNotIn(junk, p)

    def test_cli_plan_free_uses_1500_and_write_creates_both_files(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ex.main(["--root", str(self.root), "--plan", "free", "--write"])
        self.assertEqual(code, 0)
        d = self.root / "rules/_system/export"
        self.assertTrue((d / "chatgpt-custom-instructions.txt").is_file())
        self.assertTrue((d / "chatgpt-project-rules.md").is_file())
        self.assertLessEqual(len((d / "chatgpt-custom-instructions.txt").read_text(encoding="utf-8")), 1500)

    def test_cli_error_exits_2(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(ex.main(["--root", str(self.root), "--limit", "30"]), 2)
        self.assertIn("hard stop", err.getvalue())


if __name__ == "__main__":
    unittest.main()
