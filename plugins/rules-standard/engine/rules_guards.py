"""Evaluate guards.json against an Event. First deny wins, then ask, then inject, then allow."""
from __future__ import annotations

import dataclasses
import fnmatch
import json
import re
import subprocess
from pathlib import Path

import rules_lib as lib
from adapters.base import Decision, Event, command_of, paths_of

DECISIONS = ("deny", "ask", "inject")
PRIORITY = {"deny": 0, "ask": 1, "inject": 2, "allow": 3}


def validate_guards(guards: list[dict]) -> list[str]:
    errs = []
    for g in guards:
        if g.get("type") == "permission":
            continue
        gid = g.get("id", "?")
        if g.get("decision") not in DECISIONS:
            errs.append(f"{gid}: decision must be one of {DECISIONS}")
        if not g.get("match"):
            errs.append(f"{gid}: match is required")
        if not str(g.get("message", "")).startswith(str(g.get("rule", "\0"))):
            errs.append(f"{gid}: message must start with the rule ID {g.get('rule')}")
    return errs


def _as_list(v) -> list:
    return v if isinstance(v, list) else [v]


def _path_hit(p: str, e: Event, root: Path, pats: list) -> bool:
    try:
        pp = Path(p)
        if not pp.is_absolute():                      # relative paths mean relative to where the tool runs
            pp = (Path(e.cwd) if e.cwd and Path(e.cwd).is_absolute() else root) / pp
        rel = str(pp.resolve().relative_to(root.resolve()))
    except (ValueError, OSError):
        rel = p
    return any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(p, pat) for pat in pats)


def _matches(g: dict, e: Event, root: Path) -> bool:
    m = g.get("match", {})
    if "tool" in m and not re.search(m["tool"], e.tool or ""):
        return False
    if "canon" in m and e.canon not in _as_list(m["canon"]):
        return False
    if "input" in m and not re.search(m["input"], json.dumps(e.input, ensure_ascii=False)):
        return False
    if "command" in m and not re.search(m["command"], command_of(e)):
        return False
    if "path" in m:
        if not any(_path_hit(p, e, root, _as_list(m["path"])) for p in paths_of(e)):
            return False
    return True


def _allowed(g: dict, e: Event, root: Path) -> bool:
    a = g.get("allow_if")
    if not a:
        return False
    if "harmless" in a or "command_regex" in a:       # either one is enough
        if "command_regex" in a and re.fullmatch(a["command_regex"], command_of(e)):
            return True
        if "harmless" not in a:
            return False
        import rules_shell
        cwd = Path(e.cwd) if e.cwd and Path(e.cwd).is_absolute() else root
        try:
            return rules_shell.harmless(command_of(e), a["harmless"], cwd, root)
        except (OSError, ValueError, RuntimeError):   # a path that cannot be resolved: no exemption
            return False
    if "flag" in a:
        return (root / lib.SYSTEM / "state" / a["flag"]).exists()
    if "no_session_flag" in a:                        # the guard applies only in a session that set this flag
        if a["no_session_flag"] in e.flags:
            return False
        return not (e.session_id and (root / lib.SYSTEM / "state" / f"{a['no_session_flag']}-{e.session_id}").exists())
    if "script" in a:
        try:
            r = subprocess.run(a["script"], shell=True, input=json.dumps(dataclasses.asdict(e)),
                               capture_output=True, text=True, cwd=root, timeout=10)
            return r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False
    return False


def evaluate(guards: list[dict], event: Event, root: Path) -> Decision:
    root = Path(root)
    best = None
    for g in guards:
        if g.get("type") == "permission" or not _matches(g, event, root):
            continue
        if _allowed(g, event, root):
            continue              # the exemption means "this guard has no opinion", never "approve": the tool's own prompt still applies
        d = Decision(g["decision"], g.get("message", ""), g.get("id", ""), g.get("rule", ""), bool(g.get("critical")))
        if best is None or PRIORITY[d.kind] < PRIORITY[best.kind]:
            best = d
    return best or Decision("none")
