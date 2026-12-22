import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_lib as lib
import rules_lint as lint


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)

    def edit(self, rel, fn):
        p = self.root / rel
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")

    def meta(self, fn):
        p = self.root / "rules/_system/meta.json"
        m = lib.read_json(p)
        fn(m)
        lib.write_json(p, m)

    def codes(self, severity=None):
        return [f.code for f in lint.lint(self.root) if severity in (None, f.severity)]


class TestLint(Base):
    def test_clean_project_has_no_findings(self):
        self.assertEqual(lint.lint(self.root), [])

    def test_L02_unparsable_rule_line(self):
        self.edit("RULES.md", lambda s: s + "- **R9** [Q] bad level\n")
        self.assertIn("L02", self.codes("error"))

    def test_L03_duplicate_id(self):
        self.edit("RULES.md", lambda s: s + "- **R1** [C] Another rule here.\n")
        self.assertIn("L03", self.codes("error"))

    def test_L03_retired_id_reused(self):
        self.meta(lambda m: m["rules"]["F1"].update(status="retired"))
        self.assertIn("L03", self.codes("error"))

    def test_L04_line_without_meta(self):
        self.meta(lambda m: m["rules"].pop("F1"))
        self.assertIn("L04", self.codes("error"))

    def test_L04_meta_without_line(self):
        self.edit("rules/jobs.md", lambda s: s.replace("- **F1**", "- not a rule **F1**"))
        self.assertIn("L04", self.codes("error"))

    def test_L05_guard_missing(self):
        lib.write_json(self.root / "rules/_system/guards.json", {"version": 1, "guards": []})
        self.assertIn("L05", self.codes("error"))

    def test_L06_core_over_500_words(self):
        self.edit("RULES.md", lambda s: s + "word " * 501 + "\n")
        self.assertIn("L06", self.codes("error"))

    def test_L06_core_over_40_lines(self):
        self.edit("RULES.md", lambda s: s + "\n" * 40)
        self.assertIn("L06", self.codes("error"))

    def test_L07_module_over_budget(self):
        self.meta(lambda m: m["modules"]["jobs"].update(budget=3))
        self.assertIn("L07", self.codes("error"))

    def test_L08_text_over_25_words(self):
        self.edit("rules/jobs.md", lambda s: s.rstrip("\n") + " extra" * 25 + "\n")
        self.assertIn("L08", self.codes("warn"))

    def test_L09_rule_number_in_text_is_error(self):
        self.edit("rules/jobs.md", lambda s: s.rstrip("\n") + " Same as R2.\n")
        self.assertIn("L09", self.codes("error"))

    def test_L09_date_and_smell_words_warn(self):
        self.edit("rules/jobs.md", lambda s: s.rstrip("\n") + " Decided 2026-11-09 because it should.\n")
        self.assertIn("L09", self.codes("warn"))

    def test_L10_dead_path(self):
        self.edit("rules/jobs.md", lambda s: s.rstrip("\n") + " See `docs/missing.md`.\n")
        self.assertIn("L10", self.codes("error"))

    def test_L11_related_points_to_missing_id(self):
        self.meta(lambda m: m["rules"]["R1"].update(related=["Z9"]))
        self.assertIn("L11", self.codes("error"))

    def test_L12_near_duplicate_rules(self):
        self.edit("RULES.md", lambda s: s.replace("## Hard stops",
                  "- **R3** [C] Lead with the result; ask with the choice dialog when ambiguous.\n\n## Hard stops"))
        self.assertIn("L12", self.codes("warn"))

    def test_L14_routing_table_misses_module(self):
        self.edit("RULES.md", lambda s: s.replace("rules/jobs.md", "rules/other.md"))
        self.assertIn("L14", self.codes("error"))

    def test_L16_stale_review(self):
        self.meta(lambda m: m["rules"]["R1"].update(last_reviewed="2020-01-01"))
        self.assertIn("L16", self.codes("warn"))

    def test_L18_core_imported_twice(self):
        (self.root / "CLAUDE.md").write_text("@RULES.md\n@RULES.md\n", encoding="utf-8")
        self.assertIn("L18", self.codes("error"))

    def test_L20_never_in_module_rule(self):
        self.edit("rules/jobs.md", lambda s: s.rstrip("\n") + " NEVER skip.\n")
        self.assertIn("L20", self.codes("warn"))

    def test_stats_counts_words_and_tokens(self):
        st = lint.stats(self.root)
        core = (self.root / "RULES.md").read_text(encoding="utf-8")
        self.assertEqual(st["always_loaded_words"], len(core.split()))
        self.assertEqual(st["always_loaded_tokens"], -(-len(core) // 4))
        self.assertEqual(st["rules_per_level"], {"C": 1, "H": 1, "M": 1})
        self.assertEqual(st["unreviewed_90d"], 0)

    def test_main_json_and_exit_code(self):
        self.edit("RULES.md", lambda s: s + "- **R1** [C] dup\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lint.main(["--root", str(self.root), "--json"]), 1)
            self.assertEqual(lint.main(["--root", str(self.root), "--stats"]), 1)


if __name__ == "__main__":
    unittest.main()
