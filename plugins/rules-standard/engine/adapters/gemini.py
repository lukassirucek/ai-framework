"""Gemini CLI adapter (BeforeTool/AfterTool/BeforeAgent/AfterAgent/SessionStart; exit 2 blocks, stderr is the reason).
Tool names for web tools are unverified; see ADAPTERS.md."""
from __future__ import annotations

import json

from adapters.base import Decision, Event, canon_of

NATIVE_EVENTS = {"session-start": "SessionStart", "prompt": "BeforeAgent", "pre-tool": "BeforeTool",
                 "post-tool": "AfterTool", "stop": "AfterAgent"}
TOOLS = {"run_shell_command": "shell", "write_file": "write", "replace": "edit", "read_file": "read",
         "google_web_search": "web", "web_fetch": "web"}


def parse(kind: str, payload: dict) -> Event:
    tool = payload.get("tool_name")
    return Event(kind, tool, canon_of(tool, TOOLS), payload.get("tool_input") or {}, payload.get("prompt"),
                 payload.get("session_id", ""), bool(payload.get("stop_hook_active")), payload.get("cwd", ""))


def render(d: Decision, e: Event) -> tuple[str, int, str]:
    if d.kind == "none":
        return "{}", 0, ""                          # Gemini parses stdout as JSON on exit 0
    if d.kind in ("deny", "ask", "block"):          # ask is not supported: degrades to deny
        return "{}", 2, d.message
    if d.kind == "inject":
        if e.kind in ("session-start", "prompt"):
            return json.dumps({"hookSpecificOutput": {"hookEventName": NATIVE_EVENTS[e.kind],
                                                      "additionalContext": d.message}}), 0, ""
        return json.dumps({"systemMessage": d.message}), 0, ""
    return "", 0, ""
