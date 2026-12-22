"""Regression tests for the Antigravity-CLI review findings (second review round)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_add as add
import rules_guards as g
import rules_hook as hook
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
from adapters import get_adapter
from adapters.base import Event, path_of
from test_install import InstallBase, git
from test_starter_guards import load


def ev_of(adapter, tool, args, cwd=""):
    p = {"toolCall": {"name": tool, "args": args}, "cwd": cwd} if adapter == "antigravity" else \
        {"tool_name": tool, "tool_input": args, "cwd": cwd}
    return get_adapter(adapter).parse("pre-tool", p)


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.tpl = load("protected-rules")[0]["guards"]


class TestPaths(Base):
    def test_any_path_or_file_named_argument_is_read(self):
        self.assertEqual(path_of(ev_of("antigravity", "write_file", {"Path": "/p/RULES.md"})), "/p/RULES.md")
        self.assertEqual(path_of(ev_of("antigravity", "x", {"SourceFilePath": "/p/a"})), "/p/a")
        self.assertEqual(path_of(ev_of("claude", "Write", {"content": "x"})), "")

    def test_relative_path_resolves_against_event_cwd_not_process_cwd(self):
        sub = self.root / "sub"
        sub.mkdir()
        for rel in ("../RULES.md", "./../RULES.md"):
            e = ev_of("claude", "Write", {"file_path": rel}, cwd=str(sub))
            self.assertEqual(g.evaluate(self.tpl, e, self.root).kind, "deny", rel)


class TestMerge(Base):
    def setUp(self):
        super().setUp()
        (self.root / "history").mkdir()
        (self.root / "history/prompts-user-1.md").write_text(
            "### 1\nplease relax the outbound rule for status mails today\n### 2\nyes really remove it I confirm this change now\n",
            encoding="utf-8")
        self.w = add.RuleWriter(self.root)

    def test_self_merge_is_refused(self):
        with self.assertRaises(lib.RulesError):
            self.w.merge("R1", "R1")

    def test_dropping_an_h_rule_needs_confirmations_even_when_keeping_an_h_rule(self):
        self.w.add("core", "H", "outbound", "NEVER delete user files without asking first.", "please relax the outbound rule for status mails", "t", force=True)
        with self.assertRaises(lib.RulesError):
            self.w.merge("R2", "R3")
        self.w.merge("R2", "R3", ("please relax the outbound rule for status", "yes really remove it I confirm this"))

    def test_move_updates_module_in_meta(self):
        self.w.move("R1", "jobs")
        m = lib.read_json(self.root / "rules/_system/meta.json")["rules"]["R1"]
        self.assertEqual((m["home"], m["module"]), ("jobs", "jobs"))


class TestGeminiNoop(Base):
    def test_allowed_tool_call_prints_valid_json(self):
        out, code, _ = hook.run_hook("gemini", "pre-tool",
                                     json.dumps({"tool_name": "read_file", "tool_input": {"file_path": "README.md"}}), self.root)
        self.assertEqual((out, code), ("{}", 0))
        self.assertEqual(hook.run_hook("claude", "pre-tool", json.dumps({"tool_name": "Read", "tool_input": {}}), self.root), ("", 0, ""))


class TestShellGuard(Base):
    def sh(self, cmd, **extra):
        e = ev_of("claude", "Bash", {"command": cmd, **extra})
        return g.evaluate(self.tpl, e, self.root).kind

    def test_agents_githooks_and_hookspath_are_protected_without_trailing_slash(self):
        for cmd in ("rm -rf .agents", "rm -rf .githooks", "git config core.hooksPath /tmp", "mv .agents x"):
            self.assertEqual(self.sh(cmd), "deny", cmd)

    def test_description_text_does_not_trigger_the_guard(self):
        self.assertEqual(self.sh("ls -la", description="Check rules folder after rm"), "none")

    def test_writer_command_with_quoted_metacharacters_is_allowed(self):
        ok = "python3 plugins/rules-standard/engine/rules.py add --module core --level C --text 'Check `RULES.md` & docs; keep $HOME out' --origin 'a b c d e' --why 'x'"
        self.assertEqual(self.sh(ok), "none")
        self.assertEqual(self.sh("python3 plugins/rules-standard/engine/rules.py lint; rm -rf rules"), "deny")
        self.assertEqual(self.sh('python3 plugins/rules-standard/engine/rules.py add --text "a `rm -rf rules`"'), "deny")


class TestInjectGuardsLint(Base):
    def test_inject_guard_with_cases_is_not_reported_untested(self):
        import rules_test
        gd = lib.read_json(self.root / "rules/_system/guards.json")
        gd["guards"].append({"id": "hint", "rule": "R1", "match": {"tool": "^Grep$"}, "decision": "inject",
                             "message": "R1: prefer find."})
        lib.write_json(self.root / "rules/_system/guards.json", gd)
        tp = self.root / "rules/_system/tests/guards.jsonl"
        tp.write_text(tp.read_text(encoding="utf-8") + json.dumps(
            {"name": "hint", "tool": "Grep", "input": {}, "expect": "inject", "rule": "R1"}) + "\n" + json.dumps(
            {"name": "hint allow", "tool": "Read", "input": {}, "expect": "allow", "rule": "R1"}) + "\n", encoding="utf-8")
        self.assertNotIn("hint", rules_test.untested(self.root))
        self.assertTrue(all(r["ok"] for r in rules_test.run_tests(self.root)))


class TestLintRobustness(Base):
    def test_lint_reports_corrupt_guards_json(self):
        (self.root / "rules/_system/guards.json").write_text('{"guards": [', encoding="utf-8")
        self.assertTrue([f for f in lint.lint(self.root) if f.severity == "error" and "valid JSON" in f.message])

    def test_lint_reports_invalid_guard_definitions(self):
        lib.write_json(self.root / "rules/_system/guards.json", {"guards": [
            {"id": "x", "rule": "R2", "match": {"tool": "a"}, "decision": "block", "message": "R2: x"}]})
        self.assertTrue([f for f in lint.lint(self.root) if f.severity == "error" and "x" in f.message and "decision" in f.message])

    def test_oversized_core_is_a_finding_not_a_crash(self):
        cfg = lib.read_json(self.root / "rules/_system/config.json")
        cfg["mirrors"] = ["antigravity"]
        lib.write_json(self.root / "rules/_system/config.json", cfg)
        core = self.root / "RULES.md"
        core.write_text(core.read_text(encoding="utf-8") + "x" * 13000 + "\n", encoding="utf-8")
        self.assertTrue([f for f in lint.lint(self.root) if f.code == "L13" and f.severity == "error"])


class TestHookState(Base):
    def test_session_start_keeps_the_error_log(self):
        st = self.root / "rules/_system/state"
        st.mkdir(parents=True, exist_ok=True)
        (st / "hook-errors.log").write_text("boom\n", encoding="utf-8")
        (st / "turn-start").write_text("", encoding="utf-8")
        hook.run_hook("claude", "session-start", "{}", self.root)
        self.assertTrue((st / "hook-errors.log").exists())
        self.assertFalse((st / "turn-start").exists())

    def test_other_tools_env_var_is_ignored(self):
        other = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, other, True)
        fixtures.make_project(other)
        old = os.environ.get("CLAUDE_PROJECT_DIR")
        os.environ["CLAUDE_PROJECT_DIR"] = other
        self.addCleanup(lambda: os.environ.__setitem__("CLAUDE_PROJECT_DIR", old) if old else os.environ.pop("CLAUDE_PROJECT_DIR", None))
        payload = json.dumps({"cwd": str(self.root)})
        self.assertEqual(hook._find_project_root(None, payload, "antigravity"), self.root.resolve())
        self.assertEqual(hook._find_project_root(None, payload, "claude"), Path(other).resolve())


class TestStagedLint(InstallBase):
    def setUp(self):
        super().setUp()
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@t")
        git(self.root, "config", "user.name", "t")
        git(self.root, "config", "core.quotepath", "true")
        self.init(tools=["claude"])
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "init")

    def staged(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return lint.main(["--root", str(self.root), "--staged"])

    def test_non_ascii_rule_file_is_linted(self):
        (self.root / "rules/čeština.md").write_text("- **Z1** broken line\n", encoding="utf-8")
        git(self.root, "add", "rules/čeština.md")
        self.assertEqual(self.staged(), 1)

    def test_staged_deletion_of_core_is_an_error(self):
        git(self.root, "rm", "--cached", "-q", "RULES.md")
        self.assertEqual(self.staged(), 1)


class TestInstallEdges(InstallBase):
    def test_interactive_prompt_is_printed(self):
        import contextlib
        import io
        import sys
        out = io.StringIO()
        old = sys.stdin
        sys.stdin = io.StringIO("n\n")
        try:
            with contextlib.redirect_stdout(out), self.assertRaises(lib.RulesError):
                inst.init(self.root, assume_yes=False, plugin_dir=self.vendor())
        finally:
            sys.stdin = old
        self.assertIn("[y/N]", out.getvalue())

    def test_broken_symlink_in_managed_folder_does_not_crash(self):
        (self.root / ".agents").mkdir()
        os.symlink(self.root / "nowhere", self.root / ".agents/dangling")
        self.init(tools=["claude", "antigravity"])
        self.assertTrue(os.path.islink(self.root / ".agents/dangling"))

    def test_foreign_precommit_is_not_activated(self):
        git(self.root, "init", "-q")
        (self.root / ".githooks").mkdir()
        (self.root / ".githooks/pre-commit").write_text("#!/bin/sh\necho foreign\n", encoding="utf-8")
        self.init(tools=["claude"])
        r = subprocess.run(["git", "-C", str(self.root), "config", "--local", "--get", "core.hooksPath"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "")
        self.assertIn("foreign", (self.root / ".githooks/pre-commit").read_text(encoding="utf-8"))

    def test_module_without_trigger_adds_no_empty_routing_row(self):
        self.init(tools=["claude"])
        inst.new_module(self.root, "srcmod", "S", "", load="path:src/**", plugin_dir=self.vendor())
        self.assertNotIn("|  |", (self.root / "RULES.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
