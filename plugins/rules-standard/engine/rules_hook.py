"""One dispatcher for all hook events and tools. Usage: rules.py hook <claude|gemini|antigravity> <session-start|prompt|pre-tool|post-tool|stop> [--root P] [--dry-run]
Never raises. On internal error: log to state/hook-errors.log and exit 0, except pre-tool with a critical guard (exit 2)."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

import rules_lib as lib
from adapters import get_adapter
from adapters.base import Decision, Event, path_of
from rules_find import fold


class _Critical(Exception):
    pass


def _state(root: Path) -> Path:
    d = root / lib.SYSTEM / "state"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _forget_old_sessions(root: Path) -> None:
    limit = time.time() - 14 * 86400
    for d in _state(root).glob("session-*"):
        try:
            if d.is_dir() and max(f.stat().st_mtime for f in (d, *d.iterdir())) < limit:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            continue


def _log_error(root: Path) -> None:
    try:
        with (_state(root) / "hook-errors.log").open("a", encoding="utf-8") as f:
            f.write(datetime.datetime.now().isoformat(timespec="seconds") + "\n" + traceback.format_exc() + "\n")
    except OSError:
        pass


def _append_jsonl(p: Path, row: dict) -> None:
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def _has_critical(root: Path) -> bool:
    gs = lib.read_json(root / lib.SYSTEM / "guards.json", {"guards": []}).get("guards", [])
    return any(g.get("critical") for g in gs)


def _module_of_path(root: Path, p: str) -> str | None:
    if not p:
        return None
    try:
        rel = Path(p).resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    if str(rel) == "RULES.md":
        return "core"
    if len(rel.parts) == 2 and rel.parts[0] == "rules" and rel.suffix == ".md":
        return rel.stem
    return None


def _pre_tool(root: Path, ev, dry_run: bool) -> Decision:
    import rules_guards
    import rules_violation
    gp = root / lib.SYSTEM / "guards.json"
    data = lib.read_json(gp, None)             # None: missing or not valid JSON
    if data is None and not gp.exists():
        data = {"guards": []}
    if not isinstance(data, dict) or not isinstance(data.get("guards", []), list):
        _log_error(root)
        raise _Critical("rules/_system/guards.json is unreadable (fix it by hand; all tool calls are blocked until then)")
    guards = data.get("guards", [])
    best = Decision("none")
    for g in guards:
        try:
            d = rules_guards.evaluate([g], ev, root)
        except Exception:
            _log_error(root)
            if g.get("critical"):
                raise _Critical(g.get("id", "?"))
            continue
        if rules_guards.PRIORITY.get(d.kind, 9) < rules_guards.PRIORITY.get(best.kind, 9):
            best = d
    if best.kind == "deny" and not dry_run:
        rules_violation.log_violation(root, best.rule or "-", "hook", f"{ev.tool}: {best.message[:80]}")
    return best


def _skill_path(root: Path) -> str:
    skill = Path(__file__).resolve().parent.parent / "skills" / "rules-standard" / "SKILL.md"
    try:
        return skill.relative_to(root.resolve()).as_posix()
    except ValueError:
        return skill.as_posix()


def _prompt(root: Path, adapter: str, ev, dry_run: bool) -> Decision:
    prompt = ev.prompt or ""
    state = lib.session_state(root, ev.session_id, create=True) if not dry_run else None
    if state is not None:
        if adapter == "antigravity":
            h = hashlib.sha1(prompt.encode("utf-8")).hexdigest()
            last = state / "last-prompt"
            if last.exists() and last.read_text(encoding="utf-8") == h:
                return Decision("none")
            last.write_text(h, encoding="utf-8")
        (state / "turn-start").write_text("", encoding="utf-8")
        (state / "tools-this-turn").write_text("", encoding="utf-8")
    text = fold(prompt)
    lines = []
    meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"modules": {}})
    read = []
    rp = lib.session_state(root, ev.session_id) / "modules-read.json"
    if rp.exists():
        read = lib.read_json(rp, [])
    for name, m in meta.get("modules", {}).items():
        if m.get("load") != "on-demand" or name in read:
            continue
        for trig in (t.strip() for t in m.get("trigger", "").split(",")):
            if trig and re.search(r"(?<!\w)" + re.escape(fold(trig)) + r"(?!\w)", text):
                lines.append(f"Read {m['file']} before this task.")
                break
        if len(lines) == 2:
            break
    cfg = lib.read_json(root / lib.SYSTEM / "config.json", {})
    for pat in cfg.get("standing_patterns", []):
        if re.search(r"(?<!\w)" + re.escape(fold(pat)) + r"(?!\w)", text):
            lines.append(f"Possible new rule: read {_skill_path(root)}, find existing rules, then add through rules.py.")
            break
    return Decision("inject", "\n".join(lines)) if lines else Decision("none")


def _session_start(root: Path, ev, dry_run: bool) -> Decision:
    import rules_lint
    import rules_sync
    if not dry_run:
        _forget_old_sessions(root)
        st = lib.session_state(root, ev.session_id, create=True)      # other sessions in this folder keep theirs
        for f in st.iterdir():
            if f.is_file() and f.name != "hook-errors.log":     # the error log is evidence, not session state
                f.unlink()
    lines = []
    try:
        import rules_review
        if rules_review.due(root):
            lines.append("REVIEW DUE: run rules.py review report")
    except ImportError:
        pass
    if rules_sync.check(root):
        lines.append("rules: mirrors out of date; run rules.py sync")
    n = sum(1 for f in rules_lint.lint(root) if f.severity == "error")
    if n:
        lines.append(f"rules: {n} lint errors; run rules.py lint")
    for cmd in lib.read_json(root / lib.SYSTEM / "config.json", {}).get("session_start_commands", []):
        try:
            out = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if out.strip():
            lines.append(out.strip().splitlines()[0])
    lines = lines[:5]
    return Decision("inject", "\n".join(lines)) if lines else Decision("none")


def _post_tool(root: Path, ev, dry_run: bool) -> Decision:
    if dry_run:
        return Decision("none")
    st = lib.session_state(root, ev.session_id, create=True)
    with (st / "tools-this-turn").open("a", encoding="utf-8") as f:
        f.write((ev.tool or "") + "\n")
    if ev.canon == "read":
        mod = _module_of_path(root, path_of(ev))
        if mod:
            _append_jsonl(root / lib.SYSTEM / "usage.jsonl",
                          {"how": "read", "module": mod, "ts": datetime.datetime.now().isoformat(timespec="seconds")})
            rp = st / "modules-read.json"
            read = lib.read_json(rp, []) if rp.exists() else []
            if mod not in read:
                lib.write_json(rp, read + [mod])
    return Decision("none")


def _stop(root: Path, ev, dry_run: bool) -> Decision:
    import rules_checks
    import rules_violation
    fails = rules_checks.run_checks(root, ev)
    if not fails:
        return Decision("none")
    if ev.stop_hook_active:
        if not dry_run:
            for m in fails:
                rules_violation.log_violation(root, (re.match(r"[A-Z]\d+", m) or [m[:10]])[0] if re.match(r"[A-Z]\d+", m) else m[:10], "check", m)
        return Decision("none")
    return Decision("block", "\n".join(fails))


def _fail_closed(adapter: str, kind: str, message: str) -> tuple[str, int, str]:
    """Block when a critical guard cannot be evaluated. Antigravity ignores failing hooks (fail-open), so it
    needs an explicit deny decision with exit 0; Claude Code and Gemini CLI block on exit 2."""
    if adapter == "antigravity":
        ev = Event(kind, None, None, {}, None, "", False, "")
        return get_adapter(adapter).render(Decision("deny", message, critical=True), ev)
    return "", 2, message


def run_hook(adapter: str, kind: str, stdin_text: str, root: Path, dry_run: bool = False) -> tuple[str, int, str]:
    root = Path(root)
    try:
        ad = get_adapter(adapter)
        try:
            payload = json.loads(stdin_text) if stdin_text.strip() else {}
        except json.JSONDecodeError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        ev = ad.parse(kind, payload)
        if kind == "pre-tool":
            d = _pre_tool(root, ev, dry_run)
        elif kind == "prompt":
            d = _prompt(root, adapter, ev, dry_run)
        elif kind == "session-start":
            d = _session_start(root, ev, dry_run)
        elif kind == "post-tool":
            d = _post_tool(root, ev, dry_run)
        elif kind == "stop":
            d = _stop(root, ev, dry_run)
        else:
            d = Decision("none")
        return ad.render(d, ev)
    except _Critical as c:
        return _fail_closed(adapter, kind, f"rules hook: critical guard {c} could not be evaluated; blocked")
    except Exception:
        _log_error(root)
        if kind == "pre-tool" and _has_critical(root):
            return _fail_closed(adapter, kind, "rules hook error with a critical guard present; blocked")
        return "", 0, ""


ENV_FOR = {"claude": "CLAUDE_PROJECT_DIR", "gemini": "GEMINI_PROJECT_DIR"}


def _find_project_root(explicit: str | None, stdin_text: str, adapter: str = "") -> Path:
    """First candidate that is inside a rules project: --root, tool env var, payload cwd/workspace, process cwd."""
    try:
        payload = json.loads(stdin_text) if stdin_text.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    payload = payload if isinstance(payload, dict) else {}
    ws = payload.get("workspacePaths")
    candidates = [explicit, os.environ.get(ENV_FOR.get(adapter, "")),     # only the calling tool's own variable
                  payload.get("cwd"), ws[0] if isinstance(ws, list) and ws else None, str(Path.cwd())]
    for c in candidates:
        if isinstance(c, str) and c:
            try:
                return lib.find_root(Path(c))
            except lib.RulesError:
                continue
    raise lib.RulesError("not inside a rules project")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py hook")
    ap.add_argument("adapter")
    ap.add_argument("kind")
    ap.add_argument("--root")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        stdin_text = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
        root = _find_project_root(a.root, stdin_text, a.adapter)
    except lib.RulesError:
        return 0                      # not a rules project: never get in the tool's way
    out, code, err = run_hook(a.adapter, a.kind, stdin_text, root, a.dry_run)
    if out:
        sys.stdout.write(out + "\n")
    if err:
        sys.stderr.write(err + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
