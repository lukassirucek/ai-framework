"""Codex CLI adapter (hooks.json: PreToolUse/PostToolUse/UserPromptSubmit/SessionStart/Stop; payload like Claude Code).
File edits arrive as the apply_patch tool: the patch text is in tool_input.command and may touch several files.
Codex documents no 'ask' decision for PreToolUse, so ask degrades to deny. Hooks must be reviewed with /hooks once."""
from __future__ import annotations

import json
import re

from adapters.base import Decision, Event, canon_of

NATIVE_EVENTS = {"session-start": "SessionStart", "prompt": "UserPromptSubmit", "pre-tool": "PreToolUse",
                 "post-tool": "PostToolUse", "stop": "Stop"}
TOOLS = {"Bash": "shell", "apply_patch": "edit", "Edit": "edit", "Write": "write", "Read": "read",
         "WebSearch": "web", "WebFetch": "web"}
PATCH_PATH = re.compile(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$", re.M)


def parse(kind: str, payload: dict) -> Event:
    tool = payload.get("tool_name")
    inp = dict(payload.get("tool_input") or {})
    if tool == "apply_patch" and isinstance(inp.get("command"), str):
        inp["paths"] = PATCH_PATH.findall(inp["command"])
    return Event(kind, tool, canon_of(tool, TOOLS), inp, payload.get("prompt"), payload.get("session_id", ""),
                 bool(payload.get("stop_hook_active")), payload.get("cwd", ""))


def render(d: Decision, e: Event) -> tuple[str, int, str]:
    name = NATIVE_EVENTS[e.kind]
    if d.kind == "none":
        return "", 0, ""
    if e.kind == "stop":
        return (json.dumps({"decision": "block", "reason": d.message}), 0, "") if d.kind == "block" else ("", 0, "")
    if d.kind in ("deny", "ask") and e.kind == "pre-tool":
        return json.dumps({"hookSpecificOutput": {"hookEventName": name, "permissionDecision": "deny",
                                                  "permissionDecisionReason": d.message}}), 0, ""
    if d.kind == "inject":
        return json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": d.message}}), 0, ""
    return "", 0, ""
