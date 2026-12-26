"""Shared event model for all adapters."""
from __future__ import annotations

import re
from dataclasses import dataclass

KINDS = ("session-start", "prompt", "pre-tool", "post-tool", "stop")
COMMAND_KEYS = ("command", "CommandLine", "commandLine", "cmd")
PATH_KEYS = ("file_path", "path", "absolute_path", "AbsolutePath", "TargetFile", "target_file")


@dataclass
class Event:
    kind: str                   # one of KINDS
    tool: str | None            # raw tool name
    canon: str | None           # shell | write | edit | read | web | other
    input: dict
    prompt: str | None
    session_id: str
    stop_hook_active: bool
    cwd: str
    flags: tuple = ()           # session flags a test case assumes; hooks never set it


@dataclass
class Decision:
    kind: str                   # none | allow | deny | ask | inject | block
    message: str = ""
    guard: str = ""
    rule: str = ""
    critical: bool = False


def canon_of(tool: str | None, mapping: dict) -> str:
    return mapping.get(tool or "", "other")


def command_of(event: Event) -> str:
    for k in COMMAND_KEYS:
        if isinstance(event.input.get(k), str):
            return event.input[k]
    return ""


def path_of(event: Event) -> str:
    for k in PATH_KEYS:
        if isinstance(event.input.get(k), str):
            return event.input[k]
    for k, v in event.input.items():                 # a tool we have not seen: any argument named like a path or file
        if isinstance(v, str) and re.search(r"path|file", k, re.I):
            return v
    return ""


def paths_of(event: Event) -> list[str]:
    """Every path the call touches: a tool may carry a list (Codex apply_patch edits several files at once)."""
    many = event.input.get("paths")
    if isinstance(many, list) and many and all(isinstance(x, str) for x in many):
        return many
    return [path_of(event)]
