"""End to end: vendor the plugin into a scratch project and drive it only through its command line."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import fixtures

PLUGIN = fixtures.PLUGIN


class TestEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.root = Path(cls._t.name) / "new project"
        cls.root.mkdir()
        shutil.copytree(PLUGIN, cls.root / "plugins" / "rules-standard", ignore=lambda d, names: [
            n for n in names if n == "__pycache__" or (Path(d) == PLUGIN and n == "tests")])
        cls.rules = str(cls.root / "plugins" / "rules-standard" / "engine" / "rules.py")

    @classmethod
    def tearDownClass(cls):
        cls._t.cleanup()

    def run_rules(self, *args, stdin=None):
        return subprocess.run([sys.executable, self.rules, *args], cwd=self.root, input=stdin,
                              capture_output=True, text=True)

    def test_full_flow(self):
        r = self.run_rules("install", "init", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)

        r = self.run_rules("lint", "--json", "--stats")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        stats = json.loads(r.stdout)["stats"]
        self.assertLessEqual(stats["always_loaded_words"], 500)
        print(f"\n[fresh init] always-loaded words={stats['always_loaded_words']} "
              f"tokens~{stats['always_loaded_tokens']}", file=sys.stderr)

        r = self.run_rules("add", "--module", "core", "--level", "C", "--origin",
                           "always lead with the result please", "--why", "e2e",
                           "--text", "Lead with the result, then the evidence.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("R2 added"), r.stdout)        # R1 is the protection rule

        r = self.run_rules("edit", "R2", "--text", "Lead with the result, then give the evidence.")
        self.assertEqual(r.returncode, 0, r.stderr)

        r = self.run_rules("hook", "claude", "pre-tool",
                           stdin=json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "RULES.md"}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

        r = self.run_rules("hook", "claude", "pre-tool",
                           stdin=json.dumps({"tool_name": "Bash", "tool_input": {
                               "command": "python3 plugins/rules-standard/engine/rules.py add x; echo y > RULES.md"}}))
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

        r = self.run_rules("hook", "claude", "pre-tool", stdin="")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

        r = self.run_rules("find", "evidence")
        self.assertIn("R2", r.stdout)

        r = self.run_rules("test")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_rules("review", "report")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_rules("sync", "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_unknown_command_exits_2(self):
        self.assertEqual(self.run_rules("bogus").returncode, 2)


if __name__ == "__main__":
    unittest.main()
