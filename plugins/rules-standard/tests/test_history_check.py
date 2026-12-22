import json
import os
import time
import unittest

import fixtures  # noqa: F401  (puts engine/ on sys.path)

import rules_hook as hook
import rules_lib as lib
import rules_lint as lint
import rules_test as rt
from test_install import InstallBase


class TestPromptHistoryCheck(InstallBase):
    def setUp(self):
        super().setUp()
        self.init(tools=["codex"], guards=["protected-rules", "prompt-history"])

    def stop(self, tool="codex", active=False):
        return hook.run_hook(tool, "stop", json.dumps({"stop_hook_active": active, "cwd": str(self.root)}), self.root)

    def test_install_adds_an_s_rule_with_a_check_and_passing_cases(self):
        core = (self.root / "RULES.md").read_text(encoding="utf-8")
        self.assertRegex(core, r"\[S:prompt-history\]")
        checks = lib.read_json(self.root / "rules/_system/checks.json")["checks"]
        self.assertEqual([c["id"] for c in checks], ["prompt-history"])
        self.assertTrue(all(r["ok"] for r in rt.run_tests(self.root)))
        self.assertFalse([f for f in lint.lint(self.root) if f.severity == "error"])

    def test_install_twice_adds_nothing(self):
        self.assertEqual(self.init(tools=["codex"], guards=["protected-rules", "prompt-history"]), [])

    def test_turn_without_a_history_entry_is_blocked_on_codex_and_claude(self):
        for tool in ("codex", "claude"):
            hook.run_hook(tool, "prompt", json.dumps({"prompt": "hi", "cwd": str(self.root)}), self.root)
            old = time.time() - 100
            ts = self.root / "rules/_system/state/turn-start"
            os.utime(ts, (old, old))
            out, code, _ = self.stop(tool)
            self.assertEqual(json.loads(out)["decision"], "block", tool)
            self.assertIn("history", json.loads(out)["reason"])

    def test_turn_with_a_history_entry_passes(self):
        hook.run_hook("codex", "prompt", json.dumps({"prompt": "hi", "cwd": str(self.root)}), self.root)
        old = time.time() - 100
        os.utime(self.root / "rules/_system/state/turn-start", (old, old))
        h = self.root / "history"
        h.mkdir()
        (h / "prompts-user-2026-12.md").write_text("### hi\n", encoding="utf-8")
        self.assertEqual(self.stop(), ("", 0, ""))
