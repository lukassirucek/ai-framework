#!/usr/bin/env python3
"""Entry point: python3 rules.py <lint|sync|find|violation|review|test|install|hook|export|sites|settings|block|inbox|recipients|mailboxes|watch|repos|drives|add|edit|merge|move|retire|promote|demote> [args]."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

WRITER_OPS = ("add", "edit", "merge", "move", "retire", "promote", "demote")      # all handled by rules_add
LISTS = ("recipients", "mailboxes", "watch", "repos", "drives")                   # all handled by rules_lists
COMMANDS = ("lint", "sync", "find", "violation", "review", "test", "install", "hook", "export", "sites", "settings", "block", "inbox") + LISTS + WRITER_OPS


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in COMMANDS:
        print("usage: rules.py <" + "|".join(COMMANDS) + "> [args]", file=sys.stderr)
        return 2
    if argv[0] in WRITER_OPS + LISTS:
        name, rest = ("add" if argv[0] in WRITER_OPS else "lists"), argv
    else:
        name, rest = argv[0], argv[1:]
    try:
        mod = importlib.import_module("rules_" + name)
    except ImportError as e:
        print(f"rules.py: command {argv[0]} unavailable: {e}", file=sys.stderr)
        return 2
    return int(mod.main(rest) or 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
