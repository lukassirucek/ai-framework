import json
import unittest
from pathlib import Path

import fixtures
from adapters import get_adapter
from adapters.base import Decision, Event

P = Path(__file__).parent / "payloads"


def payload(name):
    return json.loads((P / name).read_text(encoding="utf-8"))


def ev(kind="pre-tool"):
    return Event(kind, "x", "other", {}, None, "s", False, "/p")


class TestParse(unittest.TestCase):
    def test_claude_parse_pre_tool(self):
        e = get_adapter("claude").parse("pre-tool", payload("claude_pre_tool_bash.json"))
        self.assertEqual((e.kind, e.tool, e.canon, e.input["command"]), ("pre-tool", "Bash", "shell", "git commit -m x"))

    def test_gemini_parse_pre_tool(self):
        e = get_adapter("gemini").parse("pre-tool", payload("gemini_before_tool_shell.json"))
        self.assertEqual((e.tool, e.canon, e.session_id), ("run_shell_command", "shell", "s1"))
        other = get_adapter("gemini").parse("pre-tool", {"tool_name": "mcp_srv_send", "tool_input": {}})
        self.assertEqual(other.canon, "other")

    def test_gemini_parse_stop_flag(self):
        e = get_adapter("gemini").parse("stop", payload("gemini_after_agent.json"))
        self.assertTrue(e.stop_hook_active)

    def test_antigravity_parse_pre_tool(self):
        e = get_adapter("antigravity").parse("pre-tool", payload("antigravity_pre_tool.json"))
        self.assertEqual((e.tool, e.canon, e.session_id, e.prompt), ("run_command", "shell", "c1", "hi"))
        self.assertEqual(e.input, {"CommandLine": "ls"})

    def test_antigravity_parse_stop_flag(self):
        e = get_adapter("antigravity").parse("stop", payload("antigravity_stop.json"))
        self.assertTrue(e.stop_hook_active)

    def test_unknown_adapter_raises(self):
        with self.assertRaises(KeyError):
            get_adapter("nope")

    def test_native_events_cover_all_kinds(self):
        for name in ("claude", "gemini", "antigravity"):
            self.assertEqual(sorted(get_adapter(name).NATIVE_EVENTS),
                             ["post-tool", "pre-tool", "prompt", "session-start", "stop"])


class TestRender(unittest.TestCase):
    def test_claude_render_deny_json(self):
        out, code, err = get_adapter("claude").render(Decision("deny", "R2: no"), ev())
        h = json.loads(out)["hookSpecificOutput"]
        self.assertEqual((h["hookEventName"], h["permissionDecision"], h["permissionDecisionReason"]),
                         ("PreToolUse", "deny", "R2: no"))
        self.assertEqual((code, err), (0, ""))

    def test_claude_render_none_is_silent(self):
        self.assertEqual(get_adapter("claude").render(Decision("none", ""), ev()), ("", 0, ""))

    def test_claude_render_stop_block(self):
        out, code, _ = get_adapter("claude").render(Decision("block", "fix it"), ev("stop"))
        self.assertEqual(json.loads(out), {"decision": "block", "reason": "fix it"})

    def test_claude_render_prompt_inject(self):
        out, _, _ = get_adapter("claude").render(Decision("inject", "read rules/jobs.md"), ev("prompt"))
        h = json.loads(out)["hookSpecificOutput"]
        self.assertEqual((h["hookEventName"], h["additionalContext"]), ("UserPromptSubmit", "read rules/jobs.md"))

    def test_gemini_render_deny_exit_2(self):
        out, code, err = get_adapter("gemini").render(Decision("deny", "R2: no"), ev())
        self.assertEqual((out, code, err), ("{}", 2, "R2: no"))

    def test_gemini_ask_degrades_to_deny(self):
        _, code, err = get_adapter("gemini").render(Decision("ask", "R2: ask first"), ev())
        self.assertEqual(code, 2)
        self.assertIn("R2: ask first", err)

    def test_gemini_render_inject_session_start(self):
        out, code, _ = get_adapter("gemini").render(Decision("inject", "hello"), ev("session-start"))
        h = json.loads(out)["hookSpecificOutput"]
        self.assertEqual((h["hookEventName"], h["additionalContext"], code), ("SessionStart", "hello", 0))

    def test_gemini_render_stop_block_is_exit_2(self):
        out, code, err = get_adapter("gemini").render(Decision("block", "fix it"), ev("stop"))
        self.assertEqual((code, err), (2, "fix it"))

    def test_antigravity_render_ask_json(self):
        out, code, _ = get_adapter("antigravity").render(Decision("ask", "R2: ask"), ev())
        self.assertEqual(json.loads(out), {"decision": "ask", "reason": "R2: ask"})

    def test_antigravity_render_stop_continue(self):
        out, _, _ = get_adapter("antigravity").render(Decision("block", "fix it"), ev("stop"))
        self.assertEqual(json.loads(out), {"decision": "continue", "reason": "fix it"})

    def test_antigravity_render_inject_steps(self):
        out, _, _ = get_adapter("antigravity").render(Decision("inject", "hello"), ev("prompt"))
        self.assertEqual(json.loads(out), {"injectSteps": [{"systemMessage": {"systemMessage": "hello"}}]})


if __name__ == "__main__":
    unittest.main()
