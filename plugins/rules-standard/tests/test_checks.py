import os
import tempfile
import time
import unittest

import fixtures
import rules_checks as checks
import rules_lib as lib
from adapters.base import Event

EV = Event("stop", None, None, {}, None, "s", False, "")


class TestChecks(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.state = self.root / "rules/_system/state"
        self.state.mkdir()
        old = time.time() - 100
        (self.state / "turn-start").write_text("", encoding="utf-8")
        os.utime(self.state / "turn-start", (old, old))

    def set_checks(self, *cs):
        lib.write_json(self.root / "rules/_system/checks.json", {"version": 1, "checks": list(cs)})

    def touch(self, rel):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")

    def test_if_changed_unless_changed_blocks(self):
        self.set_checks({"id": "tracker", "rule": "F8", "if_changed": ["jobs/*.md"],
                         "unless_changed": ["docs/TRACKER.md"], "message": "F8: update the tracker."})
        self.assertEqual(checks.run_checks(self.root, EV), [])
        self.touch("jobs/a.md")
        self.assertEqual(checks.run_checks(self.root, EV), ["F8: update the tracker."])
        self.touch("docs/TRACKER.md")
        self.assertEqual(checks.run_checks(self.root, EV), [])

    def test_if_used_tool_without_saved_file_blocks(self):
        self.set_checks({"id": "saved", "rule": "B3", "if_used_tool": "^(WebSearch|WebFetch)$",
                         "unless_changed": ["knowledge/**"], "message": "B3: save the research."})
        self.assertEqual(checks.run_checks(self.root, EV), [])
        (self.state / "tools-this-turn").write_text("Read\nWebSearch\n", encoding="utf-8")
        self.assertEqual(checks.run_checks(self.root, EV), ["B3: save the research."])
        self.touch("knowledge/x.md")
        self.assertEqual(checks.run_checks(self.root, EV), [])

    def test_run_command_nonzero_fails(self):
        self.set_checks({"id": "c", "rule": "D2", "run": "false", "message": "D2: fix it."})
        self.assertEqual(checks.run_checks(self.root, EV), ["D2: fix it."])
        self.set_checks({"id": "c", "rule": "D2", "run": "true", "message": "D2: fix it."})
        self.assertEqual(checks.run_checks(self.root, EV), [])

    def test_no_turn_start_skips_changed_checks(self):
        (self.state / "turn-start").unlink()
        self.set_checks({"id": "t", "rule": "F8", "if_changed": ["jobs/*.md"], "message": "F8: x."})
        self.touch("jobs/a.md")
        self.assertEqual(checks.run_checks(self.root, EV), [])


if __name__ == "__main__":
    unittest.main()
