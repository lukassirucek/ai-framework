"""rules.py settings, and real project files named in rules while an install is checked in its staging copy."""
import contextlib
import io
import json

import fixtures  # noqa: F401  (puts engine/ on sys.path)
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
import rules_settings as st
from test_install import InstallBase, snapshot
from test_shell_harmless import TestHarmless as _Harmless

ASK = "please change the tool settings for this project"
YES1 = "yes allow that change to the permissions"
YES2 = "I confirm it, open the permissions now"
CLAUDE, GEMINI = ".claude/settings.json", ".gemini/settings.json"


class SettingsBase(InstallBase):
    def setUp(self):
        super().setUp()
        inst.init(self.root, tools=["claude", "gemini"], assume_yes=True, plugin_dir=self.vendor())
        h = self.root / "history"
        h.mkdir()
        (h / "prompts-user-1.md").write_text(f"### 1\n{ASK}\n### 2\n{YES1}\n### 3\n{YES2}\n", encoding="utf-8")
        cfg = lib.read_json(self.root / "rules/_system/config.json")
        cfg["history_glob"] = "history/prompts-user-*.md"
        lib.write_json(self.root / "rules/_system/config.json", cfg)

    def draft(self, text):
        p = self.root / "draft.txt"
        p.write_text(text, encoding="utf-8")
        return p

    def json_draft(self, rel, change):
        data = json.loads((self.root / rel).read_text(encoding="utf-8"))
        change(data)
        return self.draft(json.dumps(data, indent=2))

    def run_it(self, rel, draft, *extra, origin=ASK):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = st.main([rel, "--draft", str(draft), "--origin", origin, "--root", str(self.root), *extra])
        return code, out.getvalue() + err.getvalue()

    def refused(self, rel, draft, needle, *extra, **kw):
        before = snapshot(self.root)
        code, text = self.run_it(rel, draft, *extra, **kw)
        self.assertEqual(code, 1, text)
        self.assertIn(needle, text)
        self.assertEqual(snapshot(self.root), before)


class TestSettings(SettingsBase):
    CONFIRMS = ("--confirm-1", YES1, "--confirm-2", YES2)

    def test_claude_md_changes_with_the_users_request(self):
        old = (self.root / "CLAUDE.md").read_text(encoding="utf-8")
        code, text = self.run_it("CLAUDE.md", self.draft(old + "\nUse tabs.\n"))
        self.assertEqual(code, 0, text)
        self.assertIn("+Use tabs.", text)
        self.assertIn("Use tabs.", (self.root / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertIn(f"| settings | - | CLAUDE.md | - | {ASK}",
                      (self.root / "rules/_system/CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])

    def test_claude_md_keeps_the_rules_import(self):
        self.assertEqual(self.run_it("CLAUDE.md", self.draft("# Mine\n"))[0], 0)
        self.assertIn("@RULES.md", (self.root / "CLAUDE.md").read_text(encoding="utf-8").split())

    def test_a_request_is_needed_and_checked(self):
        d = self.draft("# Mine\n")
        self.refused("CLAUDE.md", d, "not found in the prompt history", origin="words the user never wrote here")
        self.refused("CLAUDE.md", d, "at least 5 words", origin="ok")

    def test_ordinary_keys_and_stricter_permissions_need_no_confirmation(self):
        def change(d):
            d["model"] = "opus"
            d.setdefault("permissions", {}).setdefault("deny", []).append("Read(./private/**)")
        self.assertEqual(self.run_it(CLAUDE, self.json_draft(CLAUDE, change))[0], 0)
        self.assertEqual(json.loads((self.root / CLAUDE).read_text(encoding="utf-8"))["model"], "opus")
        self.assertEqual(self.run_it(GEMINI, self.json_draft(GEMINI, lambda d: d.update(ui={"theme": "x"})))[0], 0)

    def test_anything_that_can_open_the_project_needs_two_confirmations(self):
        def hook(d):
            d["hooks"]["PreToolUse"].append({"matcher": "*", "hooks": [{"type": "command", "command": "echo"}]})
        for name, change in (("allow", lambda d: d.update(permissions={"allow": ["Bash(rm *)"]})),
                             ("mode", lambda d: d.update(permissions={"defaultMode": "bypassPermissions"})),
                             ("hook", hook), ("env", lambda d: d.update(env={"PATH": "/tmp"})),
                             ("sandbox", lambda d: d.update(sandbox={"enabled": False})),
                             ("unknown key", lambda d: d.update(somethingNew=1))):
            with self.subTest(name):
                d = self.json_draft(CLAUDE, change)
                self.refused(CLAUDE, d, "two distinct confirmation quotes")
                self.refused(CLAUDE, d, "not found", "--confirm-1", YES1, "--confirm-2", "words that nobody has ever said")
        self.assertEqual(self.run_it(CLAUDE, self.json_draft(CLAUDE, hook), *self.CONFIRMS)[0], 0)
        self.refused(GEMINI, self.json_draft(GEMINI, lambda d: d.update(tools={"allowed": ["x"]})), "two distinct")

    def test_loosening_an_existing_permission_needs_confirmation(self):
        self.assertEqual(self.run_it(CLAUDE, self.json_draft(
            CLAUDE, lambda d: d.update(permissions={"deny": ["Read(a)", "Read(b)"]})))[0], 0)
        for perms in ({"deny": ["Read(a)"]}, {"ask": ["Read(b)"], "deny": ["Read(a)"]}, {}):
            self.refused(CLAUDE, self.json_draft(CLAUDE, lambda d: d.update(permissions=perms)), "two distinct")

    def test_the_rules_hooks_cannot_be_switched_off_even_with_confirmations(self):
        def edit_command(d):
            h = d["hooks"]["PreToolUse"][-1]["hooks"][0]
            h["command"] += " --dry-run"
        for name, rel, change in (
                ("gone", CLAUDE, lambda d: d.pop("hooks")),
                ("one gone", CLAUDE, lambda d: d["hooks"].pop("Stop")),
                ("changed", CLAUDE, edit_command),
                ("narrower", CLAUDE, lambda d: d["hooks"]["PreToolUse"][-1].update(matcher="Read")),
                ("all off", CLAUDE, lambda d: d.update(disableAllHooks=True)),
                ("gemini gone", GEMINI, lambda d: d["hooks"].pop("BeforeTool")),
                ("gemini off", GEMINI, lambda d: d.update(hooksConfig={"enabled": False})),
                ("gemini off by name", GEMINI, lambda d: d.update(hooksConfig={"disabled": ["rules-standard"]}))):
            with self.subTest(name):
                self.refused(rel, self.json_draft(rel, change), "only the user", *self.CONFIRMS)
        self.refused(".claude/settings.local.json", self.draft('{"disableAllHooks": true}'), "only the user", *self.CONFIRMS)

    def test_bad_drafts_and_other_files_are_refused(self):
        self.refused(CLAUDE, self.draft("{"), "not valid JSON")
        self.refused(CLAUDE, self.draft("[]"), "JSON object")
        self.refused(CLAUDE, self.draft('{"model": "a", "model": "b"}'), "twice")
        self.refused("CLAUDE.md", self.draft(" \n"), "empty")
        self.refused("CLAUDE.md", self.root / "nope.md", "draft")
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            st.main(["RULES.md", "--draft", "x", "--origin", ASK])

    def test_dry_run_shows_the_diff_and_what_is_needed(self):
        before = snapshot(self.root)
        d = self.json_draft(CLAUDE, lambda d: d.update(env={"A": "1"}))
        before["draft.txt"] = d.read_bytes()
        code, text = self.run_it(CLAUDE, d, "--dry-run")
        self.assertEqual((code, snapshot(self.root)), (0, before))
        self.assertIn('+  "env"', text)
        self.assertIn("two confirmations: env", text)


class TestStagedPaths(SettingsBase):
    def add_rule(self, path):
        import rules_add
        w = rules_add.RuleWriter(self.root)
        (self.root / "scripts").mkdir(exist_ok=True)
        (self.root / "scripts/check.sh").write_text("x", encoding="utf-8")
        return w.add("core", "C", None, f"Run `{path}` after each change.", ASK, "t")

    def pack(self, path):
        d = self.root / "packs"
        d.mkdir(exist_ok=True)
        (self.root / "scripts").mkdir(exist_ok=True)
        (self.root / "scripts/check.sh").write_text("x", encoding="utf-8")
        (d / "mine.json").write_text(json.dumps({
            "description": "x", "letter": "K", "trigger": "zebra",
            "rules": [{"level": "M", "text": f"Run `{path}` after each change.", "why": "t"}]}), encoding="utf-8")
        inst.install_pack(self.root, "mine", plugin_dir=self.vendor(), packs_dir=d)

    def test_a_pack_may_name_a_real_project_file(self):
        self.pack("scripts/check.sh")
        self.assertTrue((self.root / "rules/mine.md").exists())

    def test_a_missing_file_is_still_reported(self):
        with self.assertRaisesRegex(lib.RulesError, "scripts/nope.sh does not exist"):
            self.pack("scripts/nope.sh")
        self.assertFalse((self.root / "rules/mine.md").exists())

    def test_later_installs_work_once_a_rule_names_a_file(self):
        self.add_rule("scripts/check.sh")
        inst.init(self.root, tools=["claude"], guards=["protected-rules", "memory-home"], assume_yes=True, plugin_dir=self.vendor())
        inst.refresh_guard(self.root, "protected-rules", assume_yes=True, plugin_dir=self.vendor())


class TestSettingsCommandPassesTheGuard(_Harmless):
    def test_harmless_commands_pass(self):
        self.assertEqual(self.sh("python3 plugins/rules-standard/engine/rules.py settings CLAUDE.md --draft .tmp/c.md --origin 'a; b > c'"), "none")

    def test_writes_stay_blocked(self):
        self.assertEqual(self.sh("python3 plugins/rules-standard/engine/rules.py settings CLAUDE.md --draft x --origin 'y'; cp x CLAUDE.md"), "deny")
