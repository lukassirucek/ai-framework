"""Search rules by keyword. Usage: rules.py find <terms...> [--level H|S|C|M] [--module M] [--json] [--root P]"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from dataclasses import asdict
from pathlib import Path

import rules_lib as lib


def fold(text: str) -> str:
    d = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in d if not unicodedata.combining(c))


def find_rules(root: Path, terms: list[str], level: str | None = None, module: str | None = None) -> list[lib.Rule]:
    meta = lib.read_json(Path(root) / lib.SYSTEM / "meta.json", {"rules": {}})["rules"]
    folded = [fold(t) for t in terms if t.strip()]
    scored = []
    for r in lib.load_rules(Path(root)):
        if level and r.level != level:
            continue
        mod = meta.get(r.id, {}).get("module") or Path(r.file).stem
        if module and mod != module:
            continue
        hay = fold(r.text + " " + (r.enforcer or ""))
        hits = sum(hay.count(t) for t in folded)
        if hits:
            scored.append((-hits, r.id, r))
    return [r for _, _, r in sorted(scored, key=lambda x: (x[0], x[1]))]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py find")
    ap.add_argument("terms", nargs="+")
    ap.add_argument("--level", choices=["H", "S", "C", "M"])
    ap.add_argument("--module")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    try:
        root = Path(a.root) if a.root else lib.find_root(Path.cwd())
    except lib.RulesError as e:
        print(e, file=sys.stderr)
        return 2
    found = find_rules(root, a.terms, a.level, a.module)
    if a.json:
        print(json.dumps([asdict(r) for r in found], indent=2, ensure_ascii=False))
    else:
        for r in found:
            tag = r.level + (f":{r.enforcer}" if r.enforcer else "")
            print(f"{r.id} [{tag}] {r.text}  ({r.file}:{r.lineno})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
