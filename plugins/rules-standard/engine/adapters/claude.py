"""Claude Code adapter (hook docs: PreToolUse/PostToolUse/UserPromptSubmit/SessionStart/Stop)."""
from __future__ import annotations

import json

from adapters.base import Decision, Event, canon_of

NATIVE_EVENTS = {"session-start": "SessionStart", "prompt": "UserPromptSubmit", "pre-tool": "PreToolUse",
                 "post-tool": "PostToolUse", "stop": "Stop"}
TOOLS = {"Bash": "shell", "Write": "write", "Edit": "edit", "MultiEdit": "edit", "NotebookEdit": "edit",
         "Read": "read", "WebSearch": "web", "WebFetch": "web"}


def parse(kind: str, payload: dict) -> Event:
    tool = payload.get("tool_name")
    return Event(kind, tool, canon_of(tool, TOOLS), payload.get("tool_input") or {}, payload.get("prompt"),
                 payload.get("session_id", ""), bool(payload.get("stop_hook_active")), payload.get("cwd", ""))


def render(d: Decision, e: Event) -> tuple[str, int, str]:
    name = NATIVE_EVENTS[e.kind]
    if d.kind == "none":
        return "", 0, ""
    if e.kind == "stop":
        return (json.dumps({"decision": "block", "reason": d.message}), 0, "") if d.kind == "block" else ("", 0, "")
    if d.kind in ("allow", "deny", "ask") and e.kind == "pre-tool":
        return json.dumps({"hookSpecificOutput": {"hookEventName": name, "permissionDecision": d.kind,
                                                  "permissionDecisionReason": d.message}}), 0, ""
    if d.kind == "inject":
        return json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": d.message}}), 0, ""
    return "", 0, ""
