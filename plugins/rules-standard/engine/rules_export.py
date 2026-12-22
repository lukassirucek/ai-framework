"""Export the rules for tools without hooks (ChatGPT desktop/web). Usage: rules.py export [--plan free|paid | --limit N] [--write] [--root P]
Writes rules/_system/export/chatgpt-custom-instructions.txt (always-on core rules, plain text, within the character limit)
and chatgpt-project-rules.md (core + all module rules, for a ChatGPT project file). No enforcement: text only."""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import rules_lib as lib
from rules_sync import _strip_frontmatter

LIMITS = {"free": 1500, "paid": 5000}                 # custom instructions: Free/Go 1,500; Plus/Pro/business 5,000 characters
ORDER = "HSCM"
HEAD = "Follow these rules in every reply (most important first):\n"
OUT = "rules/_system/export"


@dataclass
class Export:
    custom: str
    project: str
    dropped: list[str]


def _custom(rules: list, limit: int) -> tuple[str, list[str]]:
    ranked = sorted(rules, key=lambda r: ORDER.index(r.level) if r.level in ORDER else len(ORDER))
    keep = list(ranked)
    dropped: list[str] = []

    def render(rs):
        return HEAD + "".join(f"- {r.text}\n" for r in rs)

    while len(render(keep)) > limit:
        if not keep or keep[-1].level == "H":
            hard = [r for r in keep if r.level == "H"]
            raise lib.RulesError(f"the {len(hard)} hard stop(s) need {len(render(hard))} characters; limit is {limit}. "
                                 "Shorten the hard stop texts or use a larger plan")
        dropped.append(keep.pop().id)
    return render(keep), dropped


def _plain(text: str) -> str:
    """Rule lines without ids and tags; no precedence line and no routing table (ChatGPT cannot load files on demand)."""
    out, skip = [], False
    for line in _strip_frontmatter(text).splitlines():
        if line.startswith("## "):
            skip = line.strip() == "## Routing"
        if skip or line.startswith("Precedence:"):
            continue
        r = lib.parse_rule_line(line)
        out.append(f"- {r.text}" if r else line)
    return "\n".join(out).strip() + "\n"


def build_chatgpt(root: Path, limit: int) -> Export:
    root = Path(root)
    rules = lib.load_rules(root)
    custom, dropped = _custom([r for r in rules if r.file == "RULES.md"], limit)
    parts = [_plain((root / f).read_text(encoding="utf-8")) for f in
             [p.relative_to(root).as_posix() for p in lib.rule_files(root)]]
    return Export(custom, "\n".join(parts), dropped)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py export")
    ap.add_argument("--root")
    ap.add_argument("--plan", choices=sorted(LIMITS), default="paid")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    try:
        root = Path(a.root) if a.root else lib.find_root(Path.cwd())
        limit = a.limit or LIMITS[a.plan]
        r = build_chatgpt(root, limit)
    except lib.RulesError as e:
        print(e, file=sys.stderr)
        return 2
    if r.dropped:
        print(f"over {limit} characters: left out {', '.join(r.dropped)} (lowest levels first); they stay in the project file",
              file=sys.stderr)
    if a.write:
        d = root / OUT
        d.mkdir(parents=True, exist_ok=True)
        (d / "chatgpt-custom-instructions.txt").write_text(r.custom, encoding="utf-8")
        (d / "chatgpt-project-rules.md").write_text(r.project, encoding="utf-8")
        print(f"wrote {OUT}/chatgpt-custom-instructions.txt ({len(r.custom)} chars) and chatgpt-project-rules.md")
    else:
        print(r.custom, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
