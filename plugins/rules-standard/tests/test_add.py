import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_add as add
import rules_lib as lib

Q1, Q2 = "from now on always lead with the result", "never send anything without my approval"
HISTORY = ("### 2026-12-16 10:00\n**Prompt:**\n```\n" + Q1 + " please\n```\n"
           "### 2026-12-16 10:05\n**Prompt:**\n```\n" + Q2 + " ever\n```\n")


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.w = add.RuleWriter(self.root)

    def history(self):
        d = self.root / "history"
        d.mkdir()
        (d / "prompts-user-20261251.md").write_text(HISTORY, encoding="utf-8")

    def meta(self):
        return lib.read_json(self.root / "rules/_system/meta.json")

    def new_rule(self, text="Save every posting in the jobs folder.", **kw):
        args = dict(module="jobs", level="M", enforcer=None, text=text,
                    origin="always save every posting please", why="reuse")
        args.update(kw)
        return self.w.add(**args)


class TestAdd(Base):
    def test_add_returns_next_id_and_writes_meta_changelog(self):
        self.assertEqual(self.new_rule(), "F2")
        self.assertIn("- **F2** [M] Save every posting in the jobs folder.",
                      (self.root / "rules/jobs.md").read_text(encoding="utf-8"))
        m = self.meta()["rules"]["F2"]
        self.assertEqual((m["status"], m["home"], m["quote"]), ("active", "jobs", "always save every posting please"))
        log = (self.root / "rules/_system/CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("| add | F2 | jobs | M | always save every posting please", log)

    def test_add_refuses_near_duplicate(self):
        before = tree(self.root)
        with self.assertRaises(lib.RulesError):
            self.new_rule(text="Name each application company-date-role in snake case.")
        self.assertEqual(tree(self.root), before)

    def test_add_rule_with_rule_number_in_text_is_refused(self):
        with self.assertRaises(lib.RulesError):
            self.new_rule(text="Same as R2 but only for postings.")

    def test_failed_add_leaves_files_byte_identical(self):
        before = tree(self.root)
        with self.assertRaises(lib.RulesError):
            self.new_rule(text="Same as R2 but only for postings.")
        self.assertEqual(tree(self.root), before)

    def test_retired_id_never_reused(self):
        self.assertEqual(self.new_rule(), "F2")
        self.w.retire("F2", reason="obsolete")
        self.assertNotIn("**F2**", (self.root / "rules/jobs.md").read_text(encoding="utf-8"))
        self.assertEqual(self.meta()["rules"]["F2"]["status"], "retired")
        self.assertEqual(self.new_rule(text="Archive closed postings monthly."), "F3")

    def test_add_to_full_core_requires_demote(self):
        core = self.root / "RULES.md"
        core.write_text(core.read_text(encoding="utf-8") + ("filler " * 435).strip() + "\n", encoding="utf-8")
        kw = dict(module="core", level="C", enforcer=None, text="Check the logs every single morning.",
                  origin="check the logs every single morning", why="ops")
        with self.assertRaises(lib.RulesError):
            self.w.add(**kw)
        new_id = self.w.add(demote="R1", demote_to="jobs", **kw)
        self.assertEqual(new_id, "R3")
        self.assertIn("**R1**", (self.root / "rules/jobs.md").read_text(encoding="utf-8"))
        self.assertEqual(self.meta()["rules"]["R1"]["home"], "jobs")

    def test_origin_must_be_in_history(self):
        self.history()
        with self.assertRaises(lib.RulesError):
            self.new_rule(origin="something the user never said here")
        self.assertEqual(self.new_rule(origin=Q1), "F2")

    def test_origin_needs_five_words(self):
        with self.assertRaises(lib.RulesError):
            self.new_rule(origin="always save")


class TestWeaken(Base):
    def test_weaken_h_rule_without_history_is_refused(self):
        before = tree(self.root)
        with self.assertRaises(lib.RulesError):
            self.w.edit("R2", "NEVER send or post anything.", confirms=(Q1, Q2))
        self.assertEqual(tree(self.root), before)

    def test_weaken_h_rule_rejects_same_quote_twice_and_missing_confirms(self):
        self.history()
        with self.assertRaises(lib.RulesError):
            self.w.edit("R2", "NEVER send or post anything.", confirms=(Q1, Q1))
        with self.assertRaises(lib.RulesError):
            self.w.edit("R2", "NEVER send or post anything.", confirms=())

    def test_weaken_h_rule_accepts_two_quotes_from_two_prompts(self):
        self.history()
        self.w.edit("R2", "NEVER send or post anything.", confirms=(Q1, Q2))
        self.assertIn("NEVER send or post anything.", (self.root / "RULES.md").read_text(encoding="utf-8"))
        self.assertIn("| edit | R2 |", (self.root / "rules/_system/CHANGELOG.md").read_text(encoding="utf-8"))


class TestOps(Base):
    def test_edit_non_h_rule_needs_no_confirms(self):
        self.w.edit("F1", "Name each application company-date-role.")
        self.assertIn("company-date-role.", (self.root / "rules/jobs.md").read_text(encoding="utf-8"))

    def test_merge_keeps_lower_id_and_sets_replaced_by(self):
        self.new_rule(text="Archive closed postings monthly.")
        self.w.merge("F2", "F1")
        m = self.meta()["rules"]
        self.assertEqual((m["F2"]["status"], m["F2"]["replaced_by"]), ("retired", "F1"))
        self.assertNotIn("**F2**", (self.root / "rules/jobs.md").read_text(encoding="utf-8"))

    def test_move_between_modules(self):
        self.w.move("R1", "jobs")
        self.assertNotIn("**R1**", (self.root / "RULES.md").read_text(encoding="utf-8"))
        self.assertIn("**R1**", (self.root / "rules/jobs.md").read_text(encoding="utf-8"))
        self.assertEqual(self.meta()["rules"]["R1"]["home"], "jobs")

    def test_promote_requires_existing_guard(self):
        with self.assertRaises(lib.RulesError):
            self.w.promote("F1", "H", "nope")
        g = lib.read_json(self.root / "rules/_system/guards.json")
        g["guards"].append({"id": "g2", "rule": "F1", "decision": "deny", "match": {"tool": "^x$"},
                            "message": "F1: no."})
        lib.write_json(self.root / "rules/_system/guards.json", g)
        self.w.promote("F1", "H", "g2")
        self.assertIn("- **F1** [H:g2] ", (self.root / "rules/jobs.md").read_text(encoding="utf-8"))
        self.assertEqual(self.meta()["rules"]["F1"]["level"], "H")

    def test_demote_h_rule_needs_confirms(self):
        with self.assertRaises(lib.RulesError):
            self.w.demote_rule("R2", "C")

    def test_main_add_prints_reply_line(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = add.main(["--root", str(self.root), "add", "--module", "jobs", "--level", "M",
                           "--text", "Save every posting in the jobs folder.",
                           "--origin", "always save every posting please", "--why", "reuse"])
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), "F2 added · level M · module jobs")


if __name__ == "__main__":
    unittest.main()
