import contextlib
import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_lib as lib
import rules_review as rv

TODAY = datetime.date.today()


def ago(days):
    return (TODAY - datetime.timedelta(days=days)).isoformat()


class ReviewBase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.sysdir = self.root / "rules/_system"

    def meta(self):
        return lib.read_json(self.sysdir / "meta.json")

    def set_meta(self, rid, **kw):
        m = self.meta()
        m["rules"][rid].update(kw)
        lib.write_json(self.sysdir / "meta.json", m)

    def add_rule(self, rid, level, module, text, **kw):
        f = self.root / ("RULES.md" if module == "core" else f"rules/{module}.md")
        f.write_text(f.read_text(encoding="utf-8").rstrip("\n") + f"\n- **{rid}** [{level}] {text}\n" if module != "core"
                     else f.read_text(encoding="utf-8").replace("## Routing", f"- **{rid}** [{level}] {text}\n\n## Routing"),
                     encoding="utf-8")
        m = self.meta()
        m["rules"][rid] = fixtures._meta_rule(module, module, level, None, "q")
        m["rules"][rid].update(kw)
        lib.write_json(self.sysdir / "meta.json", m)

    def violate(self, rid, days_ago, n=1):
        ts = (datetime.datetime.now() - datetime.timedelta(days=days_ago)).isoformat(timespec="seconds")
        with (self.sysdir / "violations.jsonl").open("a", encoding="utf-8") as f:
            for _ in range(n):
                f.write(json.dumps({"note": "x", "rule": rid, "source": "user", "ts": ts}) + "\n")

    def use(self, module, days_ago):
        ts = (datetime.datetime.now() - datetime.timedelta(days=days_ago)).isoformat(timespec="seconds")
        with (self.sysdir / "usage.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"how": "read", "module": module, "ts": ts}) + "\n")

    def types(self, **match):
        return {(p.type, p.rule) for p in rv.proposals(self.root)}


class TestProposals(ReviewBase):
    def test_proposal_ESCALATE(self):
        self.violate("F1", 3, n=2)
        self.violate("R2", 3, n=3)
        self.assertIn(("ESCALATE", "F1"), self.types())
        self.assertNotIn(("ESCALATE", "R2"), self.types())

    def test_escalate_needs_two_inside_30_days(self):
        self.violate("F1", 3)
        self.violate("F1", 45)
        self.assertNotIn(("ESCALATE", "F1"), self.types())

    def test_proposal_CAN_HOOK(self):
        self.add_rule("F2", "M", "jobs", "NEVER send the application without approval.")
        self.add_rule("F3", "M", "jobs", "Run WebSearch before naming a salary range.")
        t = self.types()
        self.assertIn(("CAN-HOOK", "F2"), t)
        self.assertIn(("CAN-HOOK", "F3"), t)
        self.assertNotIn(("CAN-HOOK", "F1"), t)

    def test_CAN_HOOK_needs_a_tool_or_a_forbidden_action_not_a_common_word(self):
        flagged = ("NEVER commit in any repo unless asked.", "Agents do not use `SKIP_GATE` or `--no-verify`.",
                   "Use the Write tool only in `.tmp/`.", "Read mail with mcp__mail only.")
        plain = ("Scripts that write outside the project default to dry run.", "Write docs in English first.",
                 "Do not edit tests to turn red green.", "Edit the board after each task.",
                 "After the WebFetch hook saves a page, add a title.", "Deletes only in its folder; the Bash hook enforces it.",
                 "When asked, run `handover.py write --from x`.")
        for n, text in enumerate(flagged + plain, start=10):
            self.add_rule(f"F{n}", "M", "jobs", text)
        got = {rule for kind, rule in self.types() if kind == "CAN-HOOK"}
        self.assertEqual(got, {f"F{n}" for n in range(10, 10 + len(flagged))})

    def test_CAN_HOOK_skips_a_rule_that_has_a_guard(self):
        self.add_rule("F2", "C", "jobs", "NEVER commit without approval.")
        guards = lib.read_json(self.sysdir / "guards.json")
        guards["guards"].append({"id": "x", "rule": "F2", "type": "permission", "ask": ["Bash(git commit*)"]})
        lib.write_json(self.sysdir / "guards.json", guards)
        self.assertNotIn(("CAN-HOOK", "F2"), self.types())

    def test_proposal_DEMOTE(self):
        self.assertNotIn(("DEMOTE", "R1"), self.types())
        self.set_meta("R1", added=ago(120))
        self.assertIn(("DEMOTE", "R1"), self.types())
        self.violate("R1", 10)
        self.assertNotIn(("DEMOTE", "R1"), self.types())

    def test_proposal_DELETE(self):
        self.set_meta("F1", added=ago(120))
        self.assertIn(("DELETE?", "F1"), self.types())
        self.use("jobs", 5)
        self.assertNotIn(("DELETE?", "F1"), self.types())

    def test_proposal_MERGE(self):
        self.add_rule("F2", "M", "jobs", "Name each application company date role in snake case.")
        t = self.types()
        self.assertTrue(("MERGE", "F1") in t or ("MERGE", "F2") in t)

    def test_proposal_SPLIT(self):
        m = self.meta()
        m["modules"]["jobs"]["budget"] = 3
        lib.write_json(self.sysdir / "meta.json", m)
        self.assertIn(("SPLIT", "jobs"), self.types())

    def test_proposal_SHORTEN(self):
        self.add_rule("F2", "M", "jobs", " ".join(["word"] * 30))
        self.assertIn(("SHORTEN", "F2"), self.types())

    def test_proposal_STALE(self):
        self.set_meta("F1", last_reviewed=ago(100))
        self.assertIn(("STALE", "F1"), self.types())
        self.assertNotIn(("STALE", "R1"), self.types())

    def test_retired_rules_are_ignored(self):
        self.set_meta("F1", last_reviewed=ago(100), status="retired")
        self.assertNotIn(("STALE", "F1"), self.types())


class TestCycle(ReviewBase):
    def write_report(self, days_ago):
        d = self.sysdir / "reviews"
        d.mkdir(exist_ok=True)
        day = TODAY - datetime.timedelta(days=days_ago)
        (d / f"{day:%Y%m}.md").write_text(f"# Rules review {day.isoformat()}\n", encoding="utf-8")

    def test_due_after_30_days(self):
        self.write_report(31)
        self.assertTrue(rv.due(self.root))
        for f in (self.sysdir / "reviews").glob("*.md"):
            f.unlink()
        self.write_report(5)
        self.assertFalse(rv.due(self.root))

    def test_due_after_20_changelog_lines_since_last_report(self):
        self.write_report(5)
        (self.sysdir / "CHANGELOG.md").write_text(
            "".join(f"{TODAY.isoformat()} | add | F{i} | jobs | M | q\n" for i in range(20)), encoding="utf-8")
        self.assertTrue(rv.due(self.root))
        (self.sysdir / "CHANGELOG.md").write_text(
            "".join(f"{TODAY.isoformat()} | add | F{i} | jobs | M | q\n" for i in range(19)), encoding="utf-8")
        self.assertFalse(rv.due(self.root))

    def test_changelog_lines_before_the_report_do_not_count(self):
        self.write_report(5)
        (self.sysdir / "CHANGELOG.md").write_text(
            "".join(f"{ago(40)} | add | F{i} | jobs | M | q\n" for i in range(25)), encoding="utf-8")
        self.assertFalse(rv.due(self.root))

    def test_never_reviewed_new_project_is_not_due(self):
        self.assertFalse(rv.due(self.root))

    def test_never_reviewed_old_project_is_due(self):
        for rid in ("R1", "R2", "F1"):
            self.set_meta(rid, added=ago(45), last_reviewed=ago(45))
        self.assertTrue(rv.due(self.root))

    def test_report_contains_all_sections(self):
        self.violate("F1", 2)
        self.use("jobs", 2)
        p = rv.report(self.root)
        self.assertEqual(p, self.sysdir / "reviews" / f"{TODAY:%Y%m}.md")
        text = p.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(f"# Rules review {TODAY.isoformat()}"))
        for sec in ("## Budget", "## Levels", "## Violations", "## Usage", "## Proposals", "## Decisions"):
            self.assertIn(sec, text)
        self.assertIn("F1", text.split("## Violations")[1].split("## Usage")[0])
        self.assertIn("jobs", text.split("## Usage")[1].split("## Proposals")[0])
        self.assertFalse(rv.due(self.root))

    def test_mark_reviewed_updates_meta(self):
        self.set_meta("F1", last_reviewed=ago(100))
        rv.mark_reviewed(self.root, ["F1"])
        self.assertEqual(self.meta()["rules"]["F1"]["last_reviewed"], TODAY.isoformat())
        self.assertNotIn(("STALE", "F1"), self.types())

    def test_mark_reviewed_unknown_id_changes_nothing(self):
        self.set_meta("F1", last_reviewed=ago(100))
        with self.assertRaises(lib.RulesError):
            rv.mark_reviewed(self.root, ["F1", "Z9"])
        self.assertEqual(self.meta()["rules"]["F1"]["last_reviewed"], ago(100))

    def test_main_commands(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rv.main(["due", "--root", str(self.root)]), 0)
            self.assertEqual(rv.main(["report", "--root", str(self.root)]), 0)
            self.assertEqual(rv.main(["proposals", "--root", str(self.root), "--json"]), 0)
            self.assertEqual(rv.main(["mark-reviewed", "F1", "--root", str(self.root)]), 0)
        self.assertIn("not due", out.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rv.main(["mark-reviewed", "Z9", "--root", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
