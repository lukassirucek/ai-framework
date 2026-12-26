"""Run guard and check test cases. Usage: rules.py test [--only <guard|check|rule id>] [--root P]
Cases live in rules/_system/tests/guards.jsonl and checks.jsonl; `expect` allow also passes when no guard matches."""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

import rules_lib as lib

TESTS = "tests"


def _cases(root: Path, name: str) -> list[dict]:
    p = Path(root) / lib.SYSTEM / TESTS / name
    if not p.exists():
        return []
    import json
    out = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                out.append({"name": f"{name}:{n}", "_error": f"invalid JSON: {e}"})
    return out


def _payload(adapter: str, tool: str, inp: dict) -> dict:
    if adapter == "antigravity":
        return {"toolCall": {"name": tool, "args": inp}}
    return {"tool_name": tool, "tool_input": inp}


def _guard_case(root: Path, c: dict) -> dict:
    import rules_hook
    from adapters import get_adapter
    name = c.get("name", "?")
    try:
        adapter = c.get("adapter", "claude")
        ev = get_adapter(adapter).parse(c.get("event", "pre-tool"), _payload(adapter, c.get("tool", ""), c.get("input", {})))
        ev.flags = tuple(c.get("session_flags", ()))
        d = rules_hook._pre_tool(root, ev, True)
    except Exception as e:                      # includes a critical guard that cannot be evaluated
        return {"name": name, "ok": False, "detail": f"error: {type(e).__name__}: {e}"}
    got = "allow" if d.kind in ("none", "allow") else d.kind
    if got != c.get("expect"):
        return {"name": name, "ok": False, "detail": f"expected {c.get('expect')}, got {got}"}
    if got in ("deny", "ask") and c.get("rule") and d.rule and d.rule != c["rule"]:
        return {"name": name, "ok": False, "detail": f"expected rule {c['rule']}, got {d.rule}"}
    return {"name": name, "ok": True, "detail": got}


def _check_case(root: Path, c: dict) -> dict:
    import rules_checks
    name = c.get("name", "?")
    checks = lib.read_json(Path(root) / lib.SYSTEM / "checks.json", {"checks": []})["checks"]
    mine = [x for x in checks if x.get("id") == c.get("check")]
    if not mine:
        return {"name": name, "ok": False, "detail": f"unknown check {c.get('check')}"}
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        state = tmp / lib.SYSTEM / "state"
        state.mkdir(parents=True)
        lib.write_json(tmp / lib.SYSTEM / "checks.json", {"version": 1, "checks": mine})
        old = time.time() - 100
        (state / "turn-start").write_text("", encoding="utf-8")
        os.utime(state / "turn-start", (old, old))
        (state / "tools-this-turn").write_text("\n".join(c.get("tools_used", [])) + "\n", encoding="utf-8")
        for rel in c.get("files_changed", []):
            f = tmp / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x", encoding="utf-8")
        failed = bool(rules_checks.run_checks(tmp, None))
    want = bool(c.get("expect_fail"))
    ok = failed == want
    return {"name": name, "ok": ok, "detail": "ok" if ok else f"expected {'fail' if want else 'pass'}, got {'fail' if failed else 'pass'}"}


def _rules_of(root: Path, only: str) -> set[str]:
    out = {only}
    for kind, key in (("guards", "guards"), ("checks", "checks")):
        for x in lib.read_json(Path(root) / lib.SYSTEM / f"{kind}.json", {key: []})[key]:
            if x.get("id") == only and x.get("rule"):
                out.add(x["rule"])
    return out


def run_tests(root: Path, only: str | None = None) -> list[dict]:
    root = Path(root)
    rules = _rules_of(root, only) if only else None
    results = []
    for c in _cases(root, "guards.jsonl"):
        if rules is not None and c.get("rule") not in rules:
            continue
        results.append({"name": c.get("name", "?"), "ok": False, "detail": c["_error"]} if "_error" in c
                       else _guard_case(root, c))
    for c in _cases(root, "checks.jsonl"):
        if rules is not None and c.get("check") != only and c.get("rule") not in rules:
            continue
        results.append({"name": c.get("name", "?"), "ok": False, "detail": c["_error"]} if "_error" in c
                       else _check_case(root, c))
    return results


def untested(root: Path) -> list[str]:
    """Ids of guards and checks that lack a deny/ask case or an allow case."""
    root = Path(root)
    from adapters import get_adapter
    gcases = _cases(root, "guards.jsonl")
    out = []
    for g in lib.read_json(root / lib.SYSTEM / "guards.json", {"guards": []})["guards"]:
        if g.get("type") == "permission":
            continue
        import rules_guards
        has_block = has_allow = False
        for c in gcases:
            if "_error" in c or c.get("rule") != g.get("rule"):
                continue
            if c.get("expect") == "allow":
                has_allow = True
            elif c.get("expect") in ("deny", "ask", "inject"):
                try:
                    adapter = c.get("adapter", "claude")
                    ev = get_adapter(adapter).parse(c.get("event", "pre-tool"),
                                                    _payload(adapter, c.get("tool", ""), c.get("input", {})))
                    ev.flags = tuple(c.get("session_flags", ()))
                    if rules_guards.evaluate([g], ev, root).kind in ("deny", "ask", "inject"):
                        has_block = True
                except Exception:
                    pass
        if not (has_block and has_allow):
            out.append(g.get("id", "?"))
    ccases = _cases(root, "checks.jsonl")
    for ck in lib.read_json(root / lib.SYSTEM / "checks.json", {"checks": []})["checks"]:
        mine = [c for c in ccases if c.get("check") == ck.get("id")]
        if not (any(c.get("expect_fail") for c in mine) and any(not c.get("expect_fail") for c in mine)):
            out.append(ck.get("id", "?"))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py test")
    ap.add_argument("--only")
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    try:
        root = lib.find_root(Path(a.root or Path.cwd()))
    except lib.RulesError as e:
        print(f"rules test: {e}", file=sys.stderr)
        return 2
    res = run_tests(root, a.only)
    for r in res:
        print(("ok   " if r["ok"] else "FAIL ") + r["name"] + ("" if r["ok"] else f": {r['detail']}"))
    bad = sum(not r["ok"] for r in res)
    print(f"{len(res) - bad}/{len(res)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
