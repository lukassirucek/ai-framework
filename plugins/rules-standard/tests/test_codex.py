import json
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_hook as hook
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
import rules_sync as sync
from adapters import get_adapter
from adapters.base import Decision, Event, paths_of
from test_install import InstallBase

PATCH = ("*** Begin Patch\n*** Update File: docs/a.md\n@@\n-x\n+y\n*** Add File: RULES.md\n+z\n"
         "*** Delete File: old.md\n*** Update File: b.md\n*** Move to: c/b.md\n*** End Patch\n")


def ev(kind="pre-tool"):
    return Event(kind, "x", "other", {}, None, "s", False, "/p")


class TestCodexAdapter(unittest.TestCase):
    def test_parse_bash(self):
        e = get_adapter("codex").parse("pre-tool", {"tool_name": "Bash", "tool_input": {"command": "ls"},
                                                    "session_id": "s", "cwd": "/p"})
        self.assertEqual((e.tool, e.canon, e.input["command"], e.cwd), ("Bash", "shell", "ls", "/p"))

    def test_parse_apply_patch_lists_every_touched_path(self):
        e = get_adapter("codex").parse("pre-tool", {"tool_name": "apply_patch", "tool_input": {"command": PATCH}})
        self.assertEqual(e.canon, "edit")
        self.assertEqual(paths_of(e), ["docs/a.md", "RULES.md", "old.md", "b.md", "c/b.md"])

    def test_native_events_cover_all_kinds(self):
        self.assertEqual(sorted(get_adapter("codex").NATIVE_EVENTS),
                         ["post-tool", "pre-tool", "prompt", "session-start", "stop"])

    def test_render_deny_ask_inject_stop(self):
        a = get_adapter("codex")
        for kind in ("deny", "ask"):                                   # ask is not documented for Codex: it denies
            out, code, _ = a.render(Decision(kind, "R2: no"), ev())
            h = json.loads(out)["hookSpecificOutput"]
            self.assertEqual((h["hookEventName"], h["permissionDecision"], h["permissionDecisionReason"], code),
                             ("PreToolUse", "deny", "R2: no", 0))
        out, _, _ = a.render(Decision("inject", "read x"), ev("prompt"))
        h = json.loads(out)["hookSpecificOutput"]
        self.assertEqual((h["hookEventName"], h["additionalContext"]), ("UserPromptSubmit", "read x"))
        out, _, _ = a.render(Decision("block", "fix it"), ev("stop"))
        self.assertEqual(json.loads(out), {"decision": "block", "reason": "fix it"})
        self.assertEqual(a.render(Decision("none"), ev()), ("", 0, ""))


class TestCodexGuards(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        lib.write_json(self.root / "rules/_system/guards.json", {"version": 1, "guards": [{
            "id": "core", "rule": "R2", "match": {"canon": ["write", "edit"], "path": "RULES.md"},
            "decision": "deny", "message": "R2: RULES.md is protected."}]})

    def run_patch(self, patch):
        p = {"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": str(self.root)}
        return hook.run_hook("codex", "pre-tool", json.dumps(p), self.root)

    def test_patch_touching_protected_file_is_denied_even_when_not_first(self):
        out, _, _ = self.run_patch(PATCH)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_patch_touching_other_files_is_allowed(self):
        self.assertEqual(self.run_patch("*** Begin Patch\n*** Update File: x.md\n*** End Patch\n"), ("", 0, ""))

    def test_unparsable_patch_is_not_a_crash(self):
        self.assertEqual(self.run_patch("garbage")[1], 0)


class TestCodexInstall(InstallBase):
    def test_hooks_json_wired_with_git_root_commands(self):
        self.init(tools=["codex"])
        data = json.loads((self.root / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(sorted(data), ["PostToolUse", "PreToolUse", "SessionStart", "Stop", "UserPromptSubmit"])
        entry = data["PreToolUse"][0]
        self.assertEqual(entry["matcher"], "*")
        cmd = entry["hooks"][0]["command"]
        self.assertIn("hook codex pre-tool", cmd)
        self.assertIn("git rev-parse --show-toplevel", cmd)           # Codex runs hooks from the session cwd

    def test_second_init_is_a_noop_and_upgrade_finds_codex(self):
        self.init(tools=["codex"])
        self.assertEqual(self.init(tools=["codex"]), [])
        self.assertEqual(inst.upgrade(self.root, plugin_dir=self.vendor(), assume_yes=True), [])

    def test_detect_tools_sees_codex_dir(self):
        (self.root / ".codex").mkdir()
        self.assertIn("codex", inst.detect_tools(self.root))

    def test_init_writes_agents_md_block(self):
        self.init(tools=["codex"])
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(sync.BEGIN, text)
        self.assertIn((self.root / "RULES.md").read_text(encoding="utf-8"), text)


class TestCodexSync(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        cfg = lib.read_json(self.root / "rules/_system/config.json")
        cfg["mirrors"] = ["codex"]
        lib.write_json(self.root / "rules/_system/config.json", cfg)

    def test_codex_is_opt_in(self):
        cfg = lib.read_json(self.root / "rules/_system/config.json")
        del cfg["mirrors"]
        lib.write_json(self.root / "rules/_system/config.json", cfg)
        self.assertNotIn("AGENTS.md", sync.sync(self.root))

    def test_block_added_user_text_kept_and_second_sync_is_a_noop(self):
        (self.root / "AGENTS.md").write_text("# Mine\nkeep this\n", encoding="utf-8")
        self.assertIn("AGENTS.md", sync.sync(self.root))
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("keep this", text)
        self.assertIn("NEVER send or post", text)
        self.assertEqual(sync.sync(self.root), [])

    def test_core_change_refreshes_block_and_check_reports_drift(self):
        sync.sync(self.root)
        core = self.root / "RULES.md"
        core.write_text(core.read_text(encoding="utf-8") + "- **R9** [C] Be brief.\n", encoding="utf-8")
        self.assertIn("AGENTS.md", sync.check(self.root))
        sync.sync(self.root)
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("Be brief."), 1)
        self.assertNotIn("AGENTS.md", sync.check(self.root))

    def test_agents_md_over_32_kib_is_an_error_not_silent_truncation(self):
        (self.root / "AGENTS.md").write_text("x" * 33000, encoding="utf-8")
        with self.assertRaises(lib.RulesError) as c:
            sync.sync(self.root)
        self.assertIn("32", str(c.exception))
        self.assertTrue(any(f.code == "L13" and "32" in f.message for f in lint.lint(self.root)))


if __name__ == "__main__":
    unittest.main()
