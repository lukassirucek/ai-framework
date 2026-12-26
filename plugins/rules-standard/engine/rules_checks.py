"""End-of-turn checks from checks.json. A turn 'changed' a file when its mtime is newer than state/turn-start."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import rules_lib as lib


def _expand(g: str) -> str:
    """pathlib's trailing '**' yields only directories; make it mean every file below."""
    return g + "/*" if g.endswith("**") and g not in ("**",) and g.endswith("/**") else ("**/*" if g == "**" else g)


def _changed(root: Path, globs: list[str], since: float) -> bool:
    for g in globs:
        for p in root.glob(_expand(g)):
            try:
                if p.is_file() and p.stat().st_mtime > since:
                    return True
            except OSError:
                continue
    return False


def run_checks(root: Path, event) -> list[str]:
    root = Path(root)
    checks = lib.read_json(root / lib.SYSTEM / "checks.json", {"checks": []})["checks"]
    state = lib.session_state(root, event.session_id if event else "")
    if not (state / "turn-start").exists():
        state = root / lib.SYSTEM / "state"
    ts = state / "turn-start"
    since = ts.stat().st_mtime if ts.exists() else None
    tp = state / "tools-this-turn"
    tools = tp.read_text(encoding="utf-8").splitlines() if tp.exists() else []
    failures = []
    for c in checks:
        applicable = True
        if "if_changed" in c:
            applicable = applicable and since is not None and _changed(root, c["if_changed"], since)
        if "if_used_tool" in c:
            applicable = applicable and any(re.search(c["if_used_tool"], t) for t in tools)
        if not applicable:
            continue
        if "unless_changed" in c and since is not None and _changed(root, c["unless_changed"], since):
            continue
        msg = c.get("message", f"{c.get('rule', '?')}: check {c.get('id', '?')} failed")
        if "run" in c:
            try:
                rc = subprocess.run(c["run"], shell=True, cwd=root, capture_output=True, timeout=120).returncode
            except (OSError, subprocess.SubprocessError):
                rc = 1
            if rc != 0:
                failures.append(msg)
        elif "unless_changed" in c:
            failures.append(msg)
    return failures
