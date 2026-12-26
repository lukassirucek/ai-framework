import json
import os
import tempfile
import time
import unittest

import fixtures
import rules_hook as hook
import rules_lib as lib


def j(**kw):
    return json.dumps(kw)


class TestHook(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)

    def run_hook(self, kind, payload="", adapter="claude", **kw):
        return hook.run_hook(adapter, kind, payload, self.root, **kw)

    def set_guards(self, *gs):
        lib.write_json(self.root / "rules/_system/guards.json", {"version": 1, "guards": list(gs)})

    def ctx(self, out):
        return json.loads(out)["hookSpecificOutput"]["additionalContext"]

    def test_empty_stdin_exits_0_silently(self):
        self.assertEqual(self.run_hook("pre-tool", ""), ("", 0, ""))

    def test_garbage_stdin_exits_0(self):
        self.assertEqual(self.run_hook("pre-tool", "{{{{ not json"), ("", 0, ""))
        self.assertEqual(self.run_hook("stop", "[1,2"), ("", 0, ""))

    def test_pre_tool_deny_renders_and_logs_violation(self):
        self.set_guards({"id": "nuke", "rule": "R2", "match": {"canon": "shell", "input": "rm -rf"},
                         "decision": "deny", "message": "R2: no rm -rf."})
        out, code, _ = self.run_hook("pre-tool", j(tool_name="Bash", tool_input={"command": "rm -rf /"}))
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")
        row = json.loads((self.root / "rules/_system/violations.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((row["rule"], row["source"]), ("R2", "hook"))

    def test_dry_run_has_no_side_effects(self):
        self.set_guards({"id": "nuke", "rule": "R2", "match": {"canon": "shell"}, "decision": "deny",
                         "message": "R2: no."})
        self.run_hook("pre-tool", j(tool_name="Bash", tool_input={"command": "ls"}), dry_run=True)
        self.assertFalse((self.root / "rules/_system/violations.jsonl").exists())

    def test_critical_guard_error_exits_2(self):
        self.set_guards({"id": "bad", "rule": "R2", "critical": True, "match": {"tool": "("},
                         "decision": "deny", "message": "R2: x"})
        out, code, err = self.run_hook("pre-tool", j(tool_name="Bash", tool_input={}))
        self.assertEqual(code, 2)

    def test_critical_guard_error_antigravity_prints_deny_and_exits_0(self):
        self.set_guards({"id": "bad", "rule": "R2", "critical": True, "match": {"tool": "("},
                         "decision": "deny", "message": "R2: x"})
        out, code, _ = self.run_hook("pre-tool", json.dumps({"toolCall": {"name": "run_command", "args": {}}}),
                                     adapter="antigravity")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["decision"], "deny")

    def test_noncritical_error_logged_exit_0(self):
        self.set_guards({"id": "bad", "rule": "R2", "match": {"tool": "("}, "decision": "deny", "message": "R2: x"})
        self.assertEqual(self.run_hook("pre-tool", j(tool_name="Bash", tool_input={}))[1], 0)
        self.assertTrue((self.root / "rules/_system/state/hook-errors.log").exists())

    def test_prompt_injects_module_once_per_session(self):
        out, code, _ = self.run_hook("prompt", j(prompt="please review this job posting"))
        self.assertIn("rules/jobs.md", self.ctx(out))
        self.run_hook("post-tool", j(tool_name="Read", tool_input={"file_path": str(self.root / "rules/jobs.md")}))
        out2, _, _ = self.run_hook("prompt", j(prompt="and another job posting"))
        self.assertEqual(out2, "")

    def test_prompt_names_every_matching_module(self):
        mp = self.root / "rules/_system/meta.json"
        meta = lib.read_json(mp)
        for n in ("alpha", "beta", "gamma"):
            meta["modules"][n] = {"letter": "X", "file": f"rules/{n}.md", "load": "on-demand", "trigger": n, "budget": 80}
        lib.write_json(mp, meta)
        out, _, _ = self.run_hook("prompt", j(prompt="job posting: alpha, beta and gamma. From now on, always do it"))
        ctx = self.ctx(out)
        for n in ("jobs", "alpha", "beta", "gamma"):
            self.assertIn(f"Read rules/{n}.md before this task.", ctx)
        self.assertIn("Possible new rule", ctx)

    def test_sessions_in_one_folder_do_not_share_what_was_read(self):
        def ask(sid):
            return self.run_hook("prompt", j(prompt="review this job posting", session_id=sid))[0]
        read = {"tool_name": "Read", "tool_input": {"file_path": str(self.root / "rules/jobs.md")}}
        self.run_hook("post-tool", j(session_id="a", **read))
        self.assertEqual(ask("a"), "")
        self.assertIn("rules/jobs.md", ask("b"))
        self.run_hook("session-start", j(session_id="b"))          # starting b leaves a alone
        self.assertEqual(ask("a"), "")
        self.run_hook("session-start", j(session_id="a"))
        self.assertIn("rules/jobs.md", ask("a"))

    def test_another_sessions_prompt_does_not_restart_the_turn(self):
        lib.write_json(self.root / "rules/_system/checks.json", {"version": 1, "checks": [
            {"id": "c", "rule": "D2", "unless_changed": ["log.md"], "message": "D2: log it."}]})
        self.run_hook("prompt", j(prompt="hi", session_id="a"))
        time.sleep(0.02)
        (self.root / "log.md").write_text("x", encoding="utf-8")
        time.sleep(0.02)
        self.run_hook("prompt", j(prompt="hi", session_id="b"))
        self.assertEqual(self.run_hook("stop", j(session_id="a"))[0], "")
        self.assertIn("D2", self.run_hook("stop", j(session_id="b"))[0])

    def test_old_session_records_are_removed(self):
        self.run_hook("prompt", j(prompt="hi", session_id="old"))
        d = lib.session_state(self.root, "old")
        long_ago = time.time() - 30 * 86400
        for f in (*d.iterdir(), d):
            os.utime(f, (long_ago, long_ago))
        self.run_hook("prompt", j(prompt="hi", session_id="recent"))
        self.run_hook("session-start", j(session_id="new"))
        self.assertFalse(d.exists())
        self.assertTrue(lib.session_state(self.root, "recent").exists())

    def test_prompt_standing_instruction_detected_czech(self):
        out, _, _ = self.run_hook("prompt", j(prompt="Od teď vždy piš česky"))
        self.assertIn("Possible new rule", self.ctx(out))

    def test_prompt_without_triggers_prints_nothing_and_writes_turn_start(self):
        out, _, _ = self.run_hook("prompt", j(prompt="what time is it"))
        self.assertEqual(out, "")
        self.assertTrue((self.root / "rules/_system/state/turn-start").exists())

    def test_session_start_prints_max_5_lines_and_clears_state(self):
        cfg = lib.read_json(self.root / "rules/_system/config.json")
        cfg["session_start_commands"] = [f"echo line{i}" for i in range(8)]
        lib.write_json(self.root / "rules/_system/config.json", cfg)
        st = self.root / "rules/_system/state"
        st.mkdir()
        (st / "modules-read.json").write_text('["jobs"]', encoding="utf-8")
        out, _, _ = self.run_hook("session-start", "")
        self.assertLessEqual(len(self.ctx(out).splitlines()), 5)
        self.assertFalse((st / "modules-read.json").exists())

    def test_post_tool_read_logs_usage_and_tools(self):
        self.run_hook("post-tool", j(tool_name="Read", tool_input={"file_path": str(self.root / "rules/jobs.md")}))
        row = json.loads((self.root / "rules/_system/usage.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((row["module"], row["how"]), ("jobs", "read"))
        self.assertIn("Read", (self.root / "rules/_system/state/tools-this-turn").read_text(encoding="utf-8"))

    def test_stop_blocks_once_then_logs_violation(self):
        lib.write_json(self.root / "rules/_system/checks.json", {"version": 1, "checks": [
            {"id": "c", "rule": "D2", "run": "false", "message": "D2: fix the findings."}]})
        out, code, _ = self.run_hook("stop", j(stop_hook_active=False))
        self.assertEqual(json.loads(out), {"decision": "block", "reason": "D2: fix the findings."})
        out2, _, _ = self.run_hook("stop", j(stop_hook_active=True))
        self.assertEqual(out2, "")
        row = json.loads((self.root / "rules/_system/violations.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((row["rule"], row["source"]), ("D2", "check"))

    def test_antigravity_prompt_not_repeated_for_same_input(self):
        p = {"lastUserInput": "please review this job posting", "conversationId": "c"}
        out1, _, _ = self.run_hook("prompt", json.dumps(p), adapter="antigravity")
        out2, _, _ = self.run_hook("prompt", json.dumps(p), adapter="antigravity")
        self.assertIn("rules/jobs.md", out1)
        self.assertEqual(out2, "")


if __name__ == "__main__":
    unittest.main()
