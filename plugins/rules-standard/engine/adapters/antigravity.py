"""Antigravity adapter (hooks.json; camelCase payloads; stdout JSON protocol; no documented exit-code protocol).
The prompt arrives as lastUserInput; the prompt kind is wired to PreInvocation. Tool names are partly unverified: known Antigravity names are mapped and unknown ones are guessed from the name."""
from __future__ import annotations

import json
import re

from adapters.base import Decision, Event

NATIVE_EVENTS = {"session-start": "SessionStart", "prompt": "PreInvocation", "pre-tool": "PreToolUse",
                 "post-tool": "PostToolUse", "stop": "Stop"}
TOOLS = {"run_command": "shell", "write_file": "write", "edit_file": "edit", "read_file": "read",
         "search_web": "web", "write_to_file": "write", "replace_file_content": "edit",
         "multi_replace_file_content": "edit", "view_file": "read", "list_dir": "read", "grep_search": "read",
         "find_by_name": "read", "read_url_content": "web"}


def _canon(tool: str | None) -> str:
    """Known names first; otherwise guess from the name, so a tool we have not seen still reaches the guards
    (a write-like tool is guarded rather than ignored; a wrong guess only adds a path check)."""
    if tool in TOOLS:
        return TOOLS[tool]
    n = (tool or "").lower()
    if re.search(r"command|shell|terminal|exec", n):
        return "shell"
    if re.search(r"replace|edit|patch|apply", n):
        return "edit"
    if re.search(r"write|create|save|delete|remove|move|rename", n):
        return "write"
    if re.search(r"view|read|list|grep|find|search", n):
        return "read"
    return "other"


def parse(kind: str, payload: dict) -> Event:
    call = payload.get("toolCall") or {}
    tool = call.get("name")
    return Event(kind, tool, _canon(tool), call.get("args") or {}, payload.get("lastUserInput"),
                 payload.get("conversationId", ""), bool(payload.get("continuationActive")), payload.get("cwd", ""))


def render(d: Decision, e: Event) -> tuple[str, int, str]:
    if e.kind == "post-tool":
        return "{}", 0, ""
    if d.kind == "none":
        return "", 0, ""
    if e.kind == "stop":
        return (json.dumps({"decision": "continue", "reason": d.message}), 0, "") if d.kind == "block" else ("", 0, "")
    if e.kind == "pre-tool" and d.kind in ("allow", "deny", "ask"):
        return json.dumps({"decision": d.kind, "reason": d.message}), 0, ""
    if d.kind == "inject" and e.kind in ("session-start", "prompt"):
        return json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": d.message}}]}), 0, ""
    return "", 0, ""
