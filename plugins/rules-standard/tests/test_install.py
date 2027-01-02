import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
import rules_test as rt

PLUGIN = fixtures.PLUGIN


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


class InstallBase(unittest.TestCase):
    name = "proj"

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = Path(self._t.name) / self.name
        self.root.mkdir()

    def vendor(self):
        """Copy the plugin into the project, as a real project would."""
        dest = self.root / "plugins" / "rules-standard"
        if dest.exists():
            return dest
        shutil.copytree(PLUGIN, dest, ignore=lambda d, names: [
            n for n in names if n == "__pycache__" or (Path(d) == PLUGIN and n == "tests")])
        return dest

    def init(self, **kw):
        kw.setdefault("assume_yes", True)
        kw.setdefault("plugin_dir", self.vendor())
        return inst.init(self.root, **kw)

    def hooks(self, rel):
        return json.loads((self.root / rel).read_text(encoding="utf-8"))["hooks"]


class TestInit(InstallBase):
    def test_init_creates_clean_project(self):
        self.init()
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])
        self.assertTrue(all(r["ok"] for r in rt.run_tests(self.root)))
        core = (self.root / "RULES.md").read_text(encoding="utf-8")
        self.assertTrue(core.startswith("# RULES (core) - rules-standard 1.0"))
        self.assertIn("## Routing", core)
        self.assertIn("[H:protected-rules]", core)
        guards = lib.read_json(self.root / "rules/_system/guards.json")["guards"]
        self.assertEqual([g["id"] for g in guards], ["protected-rules", "protected-rules-shell",
                                                     "protected-rules-bootstrap"])
        self.assertTrue((self.root / "CLAUDE.md").exists())
        self.assertEqual(rt.untested(self.root), [])

    def test_init_wires_claude_hooks_for_all_five_events(self):
        self.init()
        h = self.hooks(".claude/settings.json")
        self.assertEqual(set(h), {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"})
        cmd = h["PreToolUse"][0]["hooks"][0]["command"]
        self.assertEqual(cmd, 'python3 "$CLAUDE_PROJECT_DIR/plugins/rules-standard/engine/rules.py" hook claude pre-tool')

    def test_dry_run_writes_nothing(self):
        plugin = self.vendor()
        before = snapshot(self.root)
        diffs = inst.init(self.root, dry_run=True, plugin_dir=plugin)
        self.assertTrue(diffs)
        self.assertEqual(snapshot(self.root), before)

    def test_second_init_is_idempotent(self):
        self.init()
        before = snapshot(self.root)
        diffs = self.init()
        self.assertEqual(diffs, [])
        self.assertEqual(snapshot(self.root), before)

    def test_existing_hooks_preserved(self):
        (self.root / ".claude").mkdir()
        original = {"model": "opus", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "echo mine"}]}], "Notification": [{"hooks": [
                {"type": "command", "command": "say hi"}]}]}, "permissions": {"allow": ["Read"]}}
        (self.root / ".claude/settings.json").write_text(json.dumps(original, indent=4), encoding="utf-8")
        self.init()
        data = json.loads((self.root / ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertEqual(list(data)[:3], ["model", "hooks", "permissions"])
        self.assertEqual(data["permissions"], {"allow": ["Read"]})
        self.assertEqual(data["hooks"]["Notification"], original["hooks"]["Notification"])
        self.assertEqual(data["hooks"]["PreToolUse"][0], original["hooks"]["PreToolUse"][0])
        self.assertEqual(len(data["hooks"]["PreToolUse"]), 2)

    def test_missing_settings_created(self):
        self.init(tools=["claude", "gemini", "antigravity"])
        for rel in (".claude/settings.json", ".gemini/settings.json", ".agents/hooks.json"):
            self.assertTrue((self.root / rel).exists(), rel)
        self.assertTrue((self.root / ".agents/rules/00-RULES.md").exists())

    def test_malformed_settings_json_aborts_without_writing(self):
        (self.root / ".claude").mkdir()
        (self.root / ".claude/settings.json").write_text("{ not json", encoding="utf-8")
        plugin = self.vendor()
        before = snapshot(self.root)
        with self.assertRaises(lib.RulesError):
            inst.init(self.root, assume_yes=True, plugin_dir=plugin)
        self.assertEqual(snapshot(self.root), before)

    def test_gemini_uses_gemini_project_dir_var(self):
        self.init(tools=["gemini"])
        h = self.hooks(".gemini/settings.json")
        self.assertEqual(set(h), {"SessionStart", "BeforeAgent", "BeforeTool", "AfterTool", "AfterAgent"})
        cmd = h["BeforeTool"][0]["hooks"][0]["command"]
        self.assertIn("$GEMINI_PROJECT_DIR/plugins/rules-standard/engine/rules.py", cmd)
        self.assertIn("hook gemini pre-tool", cmd)
        self.assertFalse((self.root / ".claude").exists())

    def test_gemini_entries_have_matcher_and_name(self):
        self.init(tools=["gemini"])
        for entries in self.hooks(".gemini/settings.json").values():
            self.assertEqual(entries[0]["matcher"], "*")
            self.assertEqual(entries[0]["hooks"][0]["name"], "rules-standard")

    def test_antigravity_hooks_json_follows_documented_shape(self):
        self.init(tools=["antigravity"])
        data = json.loads((self.root / ".agents/hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(list(data), ["rules-standard"])
        block = data["rules-standard"]
        self.assertTrue(block["enabled"])
        self.assertEqual(set(block) - {"enabled"}, {"SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"})
        # tool events: matcher + hooks array; other events: handlers directly
        self.assertEqual(block["PreToolUse"][0]["matcher"], "*")
        self.assertIn("hook antigravity pre-tool", block["PreToolUse"][0]["hooks"][0]["command"])
        self.assertEqual(block["Stop"][0]["type"], "command")
        self.assertIn("hook antigravity stop", block["Stop"][0]["command"])
        self.assertIn("hook antigravity prompt", block["PreInvocation"][0]["command"])

    def test_antigravity_hooks_run_from_agents_folder_and_from_root(self):
        self.root = self.root.parent / "Můj projekt"
        self.root.mkdir()
        self.init(tools=["antigravity"])
        block = json.loads((self.root / ".agents/hooks.json").read_text(encoding="utf-8"))["rules-standard"]
        cmds = [h["command"] for v in block.values() if isinstance(v, list) for e in v for h in e.get("hooks", [e])]
        self.assertEqual(len(cmds), 5)
        edit = json.dumps({"toolCall": {"name": "write_to_file", "args": {"TargetFile": str(self.root / "RULES.md")}}})
        for cwd in (self.root / ".agents", self.root):
            for cmd in cmds:
                r = subprocess.run(cmd, shell=True, cwd=cwd, input="{}", capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stderr), (0, ""), f"{cwd}: {cmd}")
            pre = next(c for c in cmds if "pre-tool" in c)
            r = subprocess.run(pre, shell=True, cwd=cwd, input=edit, capture_output=True, text=True)
            self.assertEqual(json.loads(r.stdout)["decision"], "deny")

    def test_antigravity_other_hook_names_preserved_and_idempotent(self):
        (self.root / ".agents").mkdir()
        other = {"my-lint": {"enabled": True, "PostToolUse": [{"matcher": "*", "hooks": [{"command": "echo hi"}]}]}}
        (self.root / ".agents/hooks.json").write_text(json.dumps(other), encoding="utf-8")
        self.init()
        data = json.loads((self.root / ".agents/hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(data["my-lint"], other["my-lint"])
        self.assertIn("rules-standard", data)
        self.assertEqual(self.init(), [])

    def test_antigravity_upgrade_rewrites_commands_in_place(self):
        self.init(tools=["antigravity"])
        moved = self.root / "tools" / "rs"
        shutil.copytree(self.root / "plugins/rules-standard", moved)
        inst.upgrade(self.root, assume_yes=True, plugin_dir=moved)
        block = json.loads((self.root / ".agents/hooks.json").read_text(encoding="utf-8"))["rules-standard"]
        self.assertIn("tools/rs/engine/rules.py", block["Stop"][0]["command"])
        self.assertEqual(len(block["Stop"]), 1)
        self.assertEqual(len(block["PreToolUse"]), 1)

    def test_tools_detected_from_existing_folders(self):
        (self.root / ".gemini").mkdir()
        self.init()
        self.assertTrue((self.root / ".gemini/settings.json").exists())
        self.assertFalse((self.root / ".claude/settings.json").exists())

    def test_gemini_settings_keep_key_order_and_get_file_name(self):
        (self.root / ".gemini").mkdir()
        (self.root / ".gemini/settings.json").write_text(json.dumps({"zeta": 1, "alpha": 2}), encoding="utf-8")
        self.init()
        data = json.loads((self.root / ".gemini/settings.json").read_text(encoding="utf-8"))
        self.assertEqual(list(data)[:2], ["zeta", "alpha"])
        self.assertIn("RULES.md", data["context"]["fileName"])

    def test_project_path_with_space_and_unicode(self):
        self.root = self.root.parent / "Můj projekt čeština"
        self.root.mkdir()
        self.init()
        cmd = self.hooks(".claude/settings.json")["UserPromptSubmit"][0]["hooks"][0]["command"]
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root))
        r = subprocess.run(cmd, shell=True, input=json.dumps({"prompt": "hello"}), capture_output=True,
                           text=True, env=env, cwd=str(self.root))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        r = subprocess.run(self.hooks(".claude/settings.json")["PreToolUse"][0]["hooks"][0]["command"], shell=True,
                           input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": "RULES.md"}}),
                           capture_output=True, text=True, env=env, cwd=str(self.root))
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_plugin_outside_project_uses_absolute_path(self):
        self.init(plugin_dir=PLUGIN)
        cmd = self.hooks(".claude/settings.json")["Stop"][0]["hooks"][0]["command"]
        self.assertIn(str(PLUGIN), cmd)
        self.assertNotIn("$CLAUDE_PROJECT_DIR", cmd)

    def test_chosen_guards_get_rules(self):
        self.init(guards=["protected-rules", "outbound", "git-commit"])
        core = (self.root / "RULES.md").read_text(encoding="utf-8")
        self.assertIn("[H:outbound]", core)
        self.assertIn("[H:git-commit]", core)
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])
        self.assertTrue(all(r["ok"] for r in rt.run_tests(self.root)))
        self.assertEqual(rt.untested(self.root), [])

    def test_declined_confirmation_writes_nothing(self):
        plugin = self.vendor()
        before = snapshot(self.root)
        old = sys.stdin
        sys.stdin = io.StringIO("n\n")
        try:
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(lib.RulesError):
                inst.init(self.root, plugin_dir=plugin)
        finally:
            sys.stdin = old
        self.assertEqual(snapshot(self.root), before)


class TestPrecommit(InstallBase):
    def setUp(self):
        super().setUp()
        if shutil.which("git") is None:
            self.skipTest("git not available")
        git(self.root, "init", "-q")

    def test_precommit_installed_and_hookspath_set_when_unset(self):
        self.init()
        p = self.root / ".githooks/pre-commit"
        self.assertTrue(p.exists() and os.access(p, os.X_OK))
        self.assertIn("rules.py", p.read_text(encoding="utf-8"))
        self.assertEqual(git(self.root, "config", "--local", "core.hooksPath").stdout.strip(), ".githooks")

    def test_hookspath_set_in_fresh_clone_without_file_changes(self):
        self.init()
        git(self.root, "config", "--local", "--unset", "core.hooksPath")
        before = snapshot(self.root / "rules")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.init(dry_run=True), [])
        self.assertIn("would be set", out.getvalue())
        self.assertEqual(git(self.root, "config", "--local", "core.hooksPath").stdout.strip(), "")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.init(), [])
        self.assertEqual(git(self.root, "config", "--local", "core.hooksPath").stdout.strip(), ".githooks")
        self.assertEqual(snapshot(self.root / "rules"), before)

    def test_precommit_not_set_when_hookspath_exists(self):
        git(self.root, "config", "--local", "core.hooksPath", "custom-hooks")
        self.init()
        self.assertEqual(git(self.root, "config", "--local", "core.hooksPath").stdout.strip(), "custom-hooks")


class TestUpgrade(InstallBase):
    def test_upgrade_keeps_user_rules(self):
        self.init()
        core = self.root / "RULES.md"
        core.write_text(core.read_text(encoding="utf-8") + "\n<!-- mine -->\n", encoding="utf-8")
        meta_before = (self.root / "rules/_system/meta.json").read_bytes()
        guards_before = (self.root / "rules/_system/guards.json").read_bytes()
        core_before = core.read_bytes()
        moved = self.root / "tools" / "rs"
        shutil.copytree(self.root / "plugins/rules-standard", moved)
        inst.upgrade(self.root, assume_yes=True, plugin_dir=moved)
        self.assertEqual(core.read_bytes(), core_before)
        self.assertEqual((self.root / "rules/_system/meta.json").read_bytes(), meta_before)
        self.assertEqual((self.root / "rules/_system/guards.json").read_bytes(), guards_before)
        cmd = self.hooks(".claude/settings.json")["Stop"][0]["hooks"][0]["command"]
        self.assertIn("tools/rs/engine/rules.py", cmd)
        self.assertEqual(len(self.hooks(".claude/settings.json")["Stop"]), 1)
        self.assertIn("$root/tools/rs/engine/rules.py", (self.root / ".githooks/pre-commit").read_text(encoding="utf-8"))

    def test_foreign_precommit_left_alone(self):
        (self.root / ".githooks").mkdir()
        (self.root / ".githooks/pre-commit").write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            self.init()
        self.assertEqual((self.root / ".githooks/pre-commit").read_text(encoding="utf-8"), "#!/bin/sh\necho mine\n")

    def test_upgrade_on_current_install_is_a_no_op(self):
        self.init()
        before = snapshot(self.root)
        self.assertEqual(inst.upgrade(self.root, assume_yes=True, plugin_dir=self.root / "plugins/rules-standard"), [])
        self.assertEqual(snapshot(self.root), before)


class TestModule(InstallBase):
    def test_new_module_adds_routing_row_and_lints_clean(self):
        self.init()
        inst.new_module(self.root, "jobs", "F", "job posting, application, CV")
        self.assertTrue((self.root / "rules/jobs.md").exists())
        meta = lib.read_json(self.root / "rules/_system/meta.json")
        self.assertEqual(meta["modules"]["jobs"]["letter"], "F")
        self.assertIn("rules/jobs.md", (self.root / "RULES.md").read_text(encoding="utf-8"))
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])

    def test_new_module_rejects_taken_letter_and_name(self):
        self.init()
        inst.new_module(self.root, "jobs", "F", "job posting")
        with self.assertRaises(lib.RulesError):
            inst.new_module(self.root, "other", "F", "x")
        with self.assertRaises(lib.RulesError):
            inst.new_module(self.root, "jobs", "G", "x")
        with self.assertRaises(lib.RulesError):
            inst.new_module(self.root, "bad name", "H", "x")
        with self.assertRaises(lib.RulesError):
            inst.new_module(self.root, "core", "Z", "x")


class TestMain(InstallBase):
    def test_main_init_yes_and_unknown_tool(self):
        self.vendor()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(inst.main(["init", "--root", str(self.root), "--yes", "--tools", "claude"]), 0)
            self.assertTrue((self.root / "rules/_system/meta.json").exists())
            self.assertEqual(inst.main(["init", "--root", str(self.root), "--yes", "--tools", "vim"]), 2)
            self.assertEqual(inst.main(["bogus"]), 2)


if __name__ == "__main__":
    unittest.main()
