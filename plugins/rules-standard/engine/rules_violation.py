"""Log and summarise rule violations. Usage: rules.py violation log <ID> --source user|hook|check --note T | summary [--days N] | show"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections import Counter
from pathlib import Path

import rules_lib as lib

SOURCES = ("user", "hook", "check")


def _path(root: Path) -> Path:
    return Path(root) / lib.SYSTEM / "violations.jsonl"


def log_violation(root: Path, rule_id: str, source: str, note: str) -> None:
    if source not in SOURCES:
        raise lib.RulesError(f"source must be one of {SOURCES}")
    row = {"note": note, "rule": rule_id, "source": source,
           "ts": datetime.datetime.now().isoformat(timespec="seconds")}
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def entries(root: Path) -> list[dict]:
    p = _path(root)
    out = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def summary(root: Path, days: int = 30) -> list[dict]:
    cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
    counts: Counter = Counter()
    for e in entries(root):
        try:
            if datetime.datetime.fromisoformat(e["ts"]) >= cutoff:
                counts[e["rule"]] += 1
        except (KeyError, ValueError):
            continue
    blocked = {r.id for r in lib.load_rules(root) if r.level == "H"}      # already at the top: a log entry is the guard at work
    return [{"rule": r, "count": n, "escalate": n >= 2 and r not in blocked} for r, n in sorted(counts.items(), key=lambda x: (-x[1], x[0]))]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py violation")
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lg = sub.add_parser("log")
    lg.add_argument("rule")
    lg.add_argument("--source", required=True)
    lg.add_argument("--note", default="")
    sm = sub.add_parser("summary")
    sm.add_argument("--days", type=int, default=30)
    sm.add_argument("--json", action="store_true")
    sub.add_parser("show")
    a = ap.parse_args(argv)
    try:
        root = Path(a.root) if a.root else lib.find_root(Path.cwd())
        if a.cmd == "log":
            log_violation(root, a.rule, a.source, a.note)
        elif a.cmd == "summary":
            rows = summary(root, a.days)
            if a.json:
                print(json.dumps(rows, indent=2))
            for r in rows:
                if not a.json:
                    print(f"{r['rule']}: {r['count']}" + ("  ESCALATE" if r["escalate"] else ""))
        else:
            for e in entries(root):
                print(f"{e['ts']} {e['rule']} {e['source']}: {e['note']}")
    except lib.RulesError as e:
        print(e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
