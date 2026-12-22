#!/usr/bin/env python3
"""Rewrite references to the classic lettered rules file (e.g. "RULES §F3", "RULES.md B6", "(§G4)")
into references to the rules-standard modules (e.g. "rules/repos-and-releases.md").

Purpose: migrate a project from the classic RULES.md (sections A-G) to plugins/rules-standard.
Usage:   python3 scripts/rules-refs-migrate.py [--go] [PATH ...]
         Without PATH it scans the project's text files (skips .git, history, knowledge, plugins,
         rules, _to_delete, .tmp, code). Dry run by default: prints each change; --go writes.
Mapping: scripts/data/rules-refs-map.json (classic section -> module file).
"""
import json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP_DIRS = {".git", "history", "knowledge", "plugins", "rules", "_to_delete", ".tmp", "code", "node_modules", "__pycache__",
             ".agents", ".githooks"}
# Files the protected-rules guard owns, and generated agent wrappers (rebuild with build-agent-adapters.py instead).
SKIP_FILES = {"CLAUDE.md", ".claude/settings.json", ".claude/settings.local.json", ".gemini/settings.json"}
SKIP_PREFIX = (".claude/agents/", ".gemini/agents/", ".claude/skills/")
EXT = {".md", ".py", ".sh", ".json", ".txt", ".mjs", ""}

MAP = json.load(open(os.path.join(ROOT, "scripts", "data", "rules-refs-map.json")))

def target(letter, num):
    key = f"{letter}{num}" if num else letter
    return MAP.get(key) or MAP.get(letter)

# "RULES.md §F4, §F9" / "RULES §F5–F6" / "RULES F11" / "RULES.md B6" / "(§G4)" / "§F" / "RULES §F"
REF = re.compile(r"(?:RULES(?:\.md)?\s*)?§([A-G])(\d{1,2})?(?:[–-][A-G]?\d{1,2})?|RULES(?:\.md)?\s+([A-G])(\d{1,2})(?:[–-][A-G]?\d{1,2})?")

def rewrite(text):
    def sub(m):
        letter = m.group(1) or m.group(3)
        num = m.group(2) or m.group(4)
        t = target(letter, num)
        return f"`{t}`" if t else m.group(0)
    new = REF.sub(sub, text)
    # collapse repeats such as "`rules/a.md`, `rules/a.md`" produced from "§F4, §F9"
    new = re.sub(r"(`rules/[a-z-]+\.md`)(?:(?:,\s*|\s+and\s+)\1)+", r"\1", new)
    return new

def files(paths):
    if paths:
        yield from paths; return
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS and not (dp == ROOT and d == "rules")]
        for f in fn:
            if os.path.splitext(f)[1] in EXT:
                yield os.path.join(dp, f)

def main():
    go = "--go" in sys.argv
    paths = [a for a in sys.argv[1:] if a != "--go"]
    n = 0
    for p in files(paths):
        rel = os.path.relpath(p, ROOT)
        if os.path.basename(p) in ("rules-refs-migrate.py", "rules-refs-map.json") or rel in SKIP_FILES or rel.startswith(SKIP_PREFIX):
            continue
        try:
            s = open(p, encoding="utf-8").read()
        except (UnicodeDecodeError, IsADirectoryError):
            continue
        new = rewrite(s)
        if new != s:
            n += 1
            print(("write " if go else "would change ") + os.path.relpath(p, ROOT))
            if go:
                open(p, "w", encoding="utf-8").write(new)
    print(f"{n} file(s) {'changed' if go else 'would change (dry run; add --go)'}")

if __name__ == "__main__":
    main()
