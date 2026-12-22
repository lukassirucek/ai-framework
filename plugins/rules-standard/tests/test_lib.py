import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_lib as lib
import rules


class TestLib(unittest.TestCase):
    def test_parse_valid_hook_rule(self):
        r = lib.parse_rule_line("- **F2** [H:outbound] NEVER send.")
        self.assertEqual((r.id, r.level, r.enforcer, r.text), ("F2", "H", "outbound", "NEVER send."))

    def test_parse_module_rule_has_no_enforcer(self):
        r = lib.parse_rule_line("- **F3** [M] Do the thing.")
        self.assertEqual((r.level, r.enforcer), ("M", None))

    def test_parse_rejects_lowercase_id(self):
        self.assertIsNone(lib.parse_rule_line("- **f2** [M] x"))

    def test_unicode_text_roundtrip(self):
        text = 'Pojmenuj "žádost" | nikdy neposílej bez souhlasu.'
        r = lib.parse_rule_line(f"- **F9** [C] {text}")
        self.assertEqual(r.text, text)
        self.assertEqual(lib.count_words(text), 7)

    def test_write_json_sorted_and_newline(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.json"
            lib.write_json(p, {"b": 1, "a": "č"})
            raw = p.read_text(encoding="utf-8")
            self.assertTrue(raw.endswith("\n"))
            self.assertLess(raw.index('"a"'), raw.index('"b"'))
            self.assertIn("č", raw)

    def test_find_root_raises_outside_project(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(lib.RulesError):
                lib.find_root(Path(t))

    def test_load_rules_reads_core_and_modules(self):
        with tempfile.TemporaryDirectory() as t:
            root = fixtures.make_project(t)
            self.assertEqual(sorted(r.id for r in lib.load_rules(root)), ["F1", "R1", "R2"])
            self.assertEqual(lib.find_root(root / "rules"), root.resolve())

    def test_est_tokens_is_ceil_chars_over_4(self):
        self.assertEqual(lib.est_tokens("abcde"), 2)

    def test_main_unknown_command_returns_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rules.main(["nope"]), 2)


if __name__ == "__main__":
    unittest.main()
