import contextlib
import io
import json
import tempfile
import unittest

import fixtures
import rules_lib as lib
import rules_sync as sync

AG = ".agents/rules/00-RULES.md"


class TestSync(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)

    def test_sync_creates_mirrors(self):
        changed = sync.sync(self.root)
        for p in (AG, "CLAUDE.md", ".gemini/settings.json", "rules/_system/REGISTRY.md"):
            self.assertIn(p, changed)
            self.assertTrue((self.root / p).exists())
        mirror = (self.root / AG).read_text(encoding="utf-8")
        self.assertTrue(mirror.startswith("<!-- GENERATED from RULES.md sha256:"))
        self.assertTrue(mirror.endswith((self.root / "RULES.md").read_text(encoding="utf-8")))

    def test_second_sync_changes_nothing(self):
        sync.sync(self.root)
        self.assertEqual(sync.sync(self.root), [])

    def test_hand_edited_mirror_is_drift(self):
        sync.sync(self.root)
        self.assertEqual(sync.check(self.root), [])
        (self.root / AG).write_text("tampered", encoding="utf-8")
        self.assertIn(AG, sync.check(self.root))

    def test_core_over_12000_chars_errors(self):
        (self.root / "RULES.md").write_text("x" * 12001, encoding="utf-8")
        with self.assertRaises(lib.RulesError):
            sync.sync(self.root)

    def test_claude_md_text_outside_block_preserved(self):
        (self.root / "CLAUDE.md").write_text("# My notes\nkeep me\n", encoding="utf-8")
        sync.sync(self.root)
        text = (self.root / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("keep me", text)
        self.assertEqual(text.split().count("@RULES.md"), 1)
        self.assertEqual(sync.sync(self.root), [])

    def test_existing_core_import_is_not_duplicated(self):
        (self.root / "CLAUDE.md").write_text("@RULES.md\n@AGENTS.md\n", encoding="utf-8")
        sync.sync(self.root)
        self.assertEqual((self.root / "CLAUDE.md").read_text(encoding="utf-8"), "@RULES.md\n@AGENTS.md\n")

    def test_gemini_settings_merge_keeps_other_keys(self):
        (self.root / ".gemini").mkdir()
        (self.root / ".gemini/settings.json").write_text(
            json.dumps({"context": {"fileName": ["AGENTS.md"]}, "tools": {"x": 1}}), encoding="utf-8")
        sync.sync(self.root)
        data = lib.read_json(self.root / ".gemini/settings.json")
        self.assertEqual(data["context"]["fileName"], ["AGENTS.md", "RULES.md"])
        self.assertEqual(data["tools"], {"x": 1})
        self.assertEqual(sync.sync(self.root), [])

    def test_path_module_gets_claude_rules_file_with_paths_frontmatter(self):
        meta = lib.read_json(self.root / "rules/_system/meta.json")
        meta["modules"]["web"] = {"letter": "W", "file": "rules/web.md", "load": "path:src/**",
                                  "trigger": "", "budget": 80}
        lib.write_json(self.root / "rules/_system/meta.json", meta)
        (self.root / "rules/web.md").write_text(
            "---\nmodule: web\nletter: W\nload: path:src/**\ntrigger: \nbudget: 80\n---\n- **W1** [M] Use semantic HTML.\n",
            encoding="utf-8")
        sync.sync(self.root)
        out = (self.root / ".claude/rules/web.md").read_text(encoding="utf-8")
        self.assertTrue(out.startswith('---\npaths:\n  - "src/**"\n---\n'))
        self.assertIn("- **W1** [M] Use semantic HTML.", out)

    def test_malformed_gemini_settings_is_refused_not_overwritten(self):
        (self.root / ".gemini").mkdir()
        (self.root / ".gemini/settings.json").write_text("{ not json", encoding="utf-8")
        with self.assertRaises(lib.RulesError):
            sync.sync(self.root)
        self.assertEqual((self.root / ".gemini/settings.json").read_text(encoding="utf-8"), "{ not json")

    def test_registry_lists_rules(self):
        sync.sync(self.root)
        reg = (self.root / "rules/_system/REGISTRY.md").read_text(encoding="utf-8")
        self.assertIn("| R2 | H | core | outbound |", reg)

    def test_main_check_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sync.main(["--root", str(self.root), "--check"]), 0)
            sync.sync(self.root)
            self.assertEqual(sync.main(["--root", str(self.root), "--check"]), 0)
            (self.root / AG).write_text("x", encoding="utf-8")
            self.assertEqual(sync.main(["--root", str(self.root), "--check"]), 1)


if __name__ == "__main__":
    unittest.main()
