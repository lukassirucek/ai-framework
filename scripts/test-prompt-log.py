#!/usr/bin/env python3
"""Tests for the agent logging in scripts/prompt-log.py (`rules/prompt-history.md`). Uses invented transcripts in a temporary folder.

usage: python3 scripts/test-prompt-log.py     exit 0 = all passed
"""
import glob, importlib.util, json, os, sys, tempfile, unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("prompt_log", os.path.join(HERE, "prompt-log.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

LAUNCHED = {"isAsync": True, "status": "async_launched", "agentId": "a1b2", "resolvedModel": "model-x", "prompt": "Test 1.0"}


def user(text, **kw):
    return dict({"type": "user", "message": {"content": [{"type": "text", "text": text}]}}, **kw)


def relayed(text):
    return user("The coordinator sent a message while you were working:\n" + text + "\n\nAddress this before completing your current task.", isMeta=True, origin={"kind": "coordinator"})


def said(text, **kw):
    return dict({"type": "assistant", "message": {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}}, **kw)


def handback(text):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "SubagentHandback", "input": {"message": text}}]}}


class TestAgentLog(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.session = os.path.join(t.name, "s1")
        os.makedirs(os.path.join(self.session, "subagents"))
        old = p.HIST
        self.addCleanup(lambda: setattr(p, "HIST", old))
        p.HIST = os.path.join(t.name, "history")
        with open(os.path.join(self.session, "subagents", "agent-a1b2.meta.json"), "w") as f:
            json.dump({"agentType": "qa-tester"}, f)

    def transcript(self, *rows):
        with open(os.path.join(self.session, "subagents", "agent-a1b2.jsonl"), "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))

    def hook(self, **kw):
        p.hook_agent(dict({"transcript_path": self.session + ".jsonl"}, **kw))

    def stop(self, last="", **kw):
        self.hook(**dict({"hook_event_name": "SubagentStop", "agent_type": "qa-tester", "agent_id": "a1b2",
                          "last_assistant_message": last}, **kw))

    def tool(self, name, inp, resp=None):
        self.hook(hook_event_name="PostToolUse", tool_name=name, tool_input=inp, tool_response=resp)

    def read(self, who):
        files = glob.glob(os.path.join(p.HIST, "prompts-%s-*.md" % who))
        return open(files[0], encoding="utf-8").read() if files else ""

    def test_internal_helpers_are_not_logged(self):
        self.stop("<summary>all of it</summary>", agent_type="")
        self.assertEqual(glob.glob(os.path.join(p.HIST, "*")), [])

    def test_prompt_comes_from_the_transcript(self):
        self.transcript(user("Test 1.0"), user("<system-reminder>x</system-reminder>", isMeta=True))
        self.stop("PASS for 1.0")
        text = self.read("qa-tester")
        self.assertIn("Test 1.0", text)
        self.assertIn("PASS for 1.0", text)
        self.assertNotIn("system-reminder", text)

    def test_background_agent_with_a_follow_up_stays_in_one_file(self):
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"}, LAUNCHED)
        self.transcript(user("Test 1.0"), handback("PASS for 1.0"))
        self.stop()
        self.tool("SendMessage", {"to": "a1b2", "message": "Now test 1.1"})
        self.transcript(user("Test 1.0"), handback("PASS for 1.0"), relayed("Now test 1.1"),
                        user("This session is being continued", isCompactSummary=True), handback("FAIL for 1.1"))
        self.stop()
        text = self.read("qa-tester")
        self.assertEqual(text.count("\nTest 1.0\n"), 1)
        self.assertEqual(text.count("\nNow test 1.1\n"), 1)
        self.assertEqual(text.count("(answer to the prompt logged in this file at "), 2)
        self.assertIn("FAIL for 1.1", text)
        self.assertNotIn("async_launched", text)
        self.assertIn("**Model:** model-x", text)
        self.assertEqual(self.read("a1b2"), "")
        self.assertNotIn("_pending_", text)
        self.assertIn("Now test 1.1", self.read("claude"))

    def test_foreground_report_is_logged_once_and_in_full(self):
        note = "This agent's report was delivered to you as a message from \"a1b2\" (its SubagentHandback call). Read it there."
        self.transcript(user("Test 1.0"), handback("PASS for 1.0, in full"))
        for stop_first in (True, False):
            with self.subTest(stop_first=stop_first):
                for f in glob.glob(os.path.join(p.HIST, "*")):
                    os.remove(f)
                call = lambda: self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"}, [{"type": "text", "text": note}])
                for step in ((self.stop, call) if stop_first else (call, self.stop)):
                    step()
                text = self.read("qa-tester")
                self.assertEqual(text.count("### "), 1)
                self.assertIn("PASS for 1.0, in full", text)
                self.assertNotIn("delivered to you", text)
                self.assertEqual(self.read("claude").count("Test 1.0"), 1)

    def test_answer_quoted_in_the_prompt_is_still_logged(self):
        ask, more = 'Reply with exactly: "First answer arrived."', 'Reply with exactly: "Second answer arrived."'
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": ask}, LAUNCHED)
        self.transcript(user(ask), handback("First answer arrived."))
        self.stop()
        self.tool("SendMessage", {"to": "a1b2", "message": more})
        self.transcript(user(ask), handback("First answer arrived."), relayed(more), handback("Second answer arrived."))
        self.stop()
        text = self.read("qa-tester")
        self.assertIn("\nFirst answer arrived.\n", text)
        self.assertIn("\nSecond answer arrived.\n", text)

    def test_same_short_answer_to_a_new_prompt_is_logged_again(self):
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"}, LAUNCHED)
        rows = [user("Test 1.0"), handback("PASS")]
        self.transcript(*rows)
        self.stop()
        for n, msg in enumerate(("Test 1.1", "Again", "Again"), 2):        # the last one repeats prompt and answer
            self.tool("SendMessage", {"to": "a1b2", "message": msg})
            rows += [relayed(msg), handback("PASS")]
            self.transcript(*rows)
            self.stop()
            self.stop()                                                    # the same answer reported twice
            self.assertEqual(self.read("qa-tester").count("\nPASS\n"), n)

    def test_quick_follow_up_does_not_hide_the_first_answer(self):
        """The follow-up reaches the agent in the same run, so the agent stops once for two answers."""
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"}, LAUNCHED)
        self.tool("SendMessage", {"to": "a1b2", "message": "Test 1.1"})
        self.transcript(user("Test 1.0"), handback("PASS"), relayed("Test 1.1"), said("PASS"), handback("PASS"))
        self.stop("PASS")
        self.stop("PASS")
        text = self.read("qa-tester")
        self.assertEqual(text.count("\nPASS\n"), 2)
        self.assertRegex(text, r'\(answer to the prompt logged in this file at [\d-]+ [\d:]+, "Test 1\.0"\)')
        self.assertRegex(text, r'\(answer to the prompt logged in this file at [\d-]+ [\d:]+, "Test 1\.1"\)')

    def test_late_hook_keeps_the_answer_with_its_prompt(self):
        """The hook for the first answer runs when the follow-up is already in the transcript; no SubagentHandback here."""
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"}, LAUNCHED)
        self.tool("SendMessage", {"to": "a1b2", "message": "Test 1.1"})
        rows = [user("Test 1.0"), said("PASS"), relayed("Test 1.1")]
        self.transcript(*rows)
        self.stop("PASS")
        text = self.read("qa-tester")
        self.assertEqual(text.count("\nPASS\n"), 1)
        self.assertIn(', "Test 1.0")', text)
        self.stop("PASS")                                                  # second answer, not in the transcript yet
        self.transcript(*rows, said("PASS"))
        self.stop("PASS")
        text = self.read("qa-tester")
        self.assertEqual(text.count("\nPASS\n"), 2)
        self.assertIn(', "Test 1.1")', text)

    def test_answers_of_an_earlier_week_are_not_logged_again(self):
        self.transcript(user("Test 1.0"), said("Old answer", timestamp="2020-01-06T10:00:00.000Z"), relayed("Test 1.1"), said("New answer"))
        self.stop("New answer")
        text = self.read("qa-tester")
        self.assertNotIn("Old answer", text)
        self.assertEqual(text.count("\nNew answer\n"), 1)

    def test_entries_of_the_older_logger_count_as_logged(self):
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"}, LAUNCHED)
        p.add("qa-tester", "(answer to the prompt logged in this file at 2026-12-27 12:54)", response="PASS", agent="a1b2")
        self.transcript(user("Test 1.0"), handback("PASS"))
        self.stop("PASS")
        self.assertEqual(self.read("qa-tester").count("\nPASS\n"), 1)

    def test_same_prompt_and_answer_of_two_runs_are_two_entries(self):
        for agent in ("a1b2", "c3d4"):
            with open(os.path.join(self.session, "subagents", "agent-%s.jsonl" % agent), "w") as f:
                f.write(json.dumps(user("Test 1.0")) + "\n")
            self.stop("PASS", agent_id=agent)
            self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"},
                      {"status": "completed", "agentId": agent, "content": [{"type": "text", "text": "PASS"}]})
        self.assertEqual(self.read("qa-tester").count("\nPASS\n"), 2)

    def test_follow_up_names_the_model_of_the_agent(self):
        self.transcript(user("Test 1.0"), {"type": "assistant", "message": {"model": "model-agent", "content": []}})
        self.tool("SendMessage", {"to": "a1b2", "message": "Now test 1.1"})
        self.assertIn("**Model:** model-agent", self.read("qa-tester"))

    def test_tool_text_after_the_answer_is_no_second_entry(self):
        self.transcript(user("Test 1.0"))
        self.stop("PASS")
        self.tool("Agent", {"subagent_type": "qa-tester", "prompt": "Test 1.0"},
                  [{"type": "text", "text": "PASS"}, {"type": "text", "text": "agentId: a1b2 (use SendMessage to continue)"}])
        self.assertEqual(self.read("qa-tester").count("### "), 1)

    def test_missing_transcript_still_logs_the_answer(self):
        self.stop("PASS for 1.0")
        self.assertIn("(prompt not found in the agent's transcript)", self.read("qa-tester"))

    def test_message_to_another_session_keeps_its_own_file(self):
        self.tool("SendMessage", {"to": "bridge:cse_1", "message": "done"})
        self.assertIn("done", self.read("bridge-cse-1"))


if __name__ == "__main__":
    unittest.main(warnings="ignore")
