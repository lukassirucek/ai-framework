"""Shared library for the rules-standard engine: rule parsing, JSON IO, project root, counting."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SYSTEM = Path("rules/_system")
RULE_RE = re.compile(r"^- \*\*([A-Z]\d+)\*\* \[(H|S|C|M)(?::([\w-]+))?\] (.+)$")


class RulesError(Exception):
    pass


@dataclass(frozen=True)
class Rule:
    id: str
    level: str
    enforcer: str | None
    text: str
    file: str
    lineno: int


def parse_rule_line(line: str, file: str = "", lineno: int = 0) -> Rule | None:
    m = RULE_RE.match(line.rstrip("\n"))
    if not m:
        return None
    return Rule(m.group(1), m.group(2), m.group(3), m.group(4), file, lineno)


def rule_files(root: Path) -> list[Path]:
    files = [root / "RULES.md"] if (root / "RULES.md").exists() else []
    rdir = root / "rules"
    if rdir.is_dir():
        files += sorted(p for p in rdir.glob("*.md") if p.is_file())
    return files


def load_rules(root: Path) -> list[Rule]:
    out: list[Rule] = []
    for f in rule_files(root):
        rel = str(f.relative_to(root))
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            r = parse_rule_line(line, rel, n)
            if r:
                out.append(r)
    return out


def session_state(root: Path, session_id: str, create: bool = False) -> Path:
    """Where the hooks keep what belongs to one session (files read, turn start). Tools that send no session ID share one place."""
    d = Path(root) / SYSTEM / "state"
    if session_id:
        d = d / ("session-" + hashlib.sha1(str(session_id).encode("utf-8")).hexdigest()[:16])
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, obj: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def find_root(start: Path) -> Path:
    cur = Path(start).resolve()
    for d in [cur, *cur.parents]:
        if (d / SYSTEM).is_dir():
            return d
    raise RulesError("no rules/_system found; run: rules.py install init")


def count_words(text: str) -> int:
    return len(text.split())


def est_tokens(text: str) -> int:
    return math.ceil(len(text) / 4)

