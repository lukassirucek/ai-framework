"""Edit CLAUDE.md or a tool settings file, which the protection guard closes to direct edits.
Usage: rules.py settings FILE --draft PATH --origin "<the user's request>" [--confirm-1 Q --confirm-2 Q] [--dry-run] [--root P]
FILE: CLAUDE.md, .claude/settings.json, .claude/settings.local.json or .gemini/settings.json. PATH holds the whole new text.
CLAUDE.md, a few plain keys and stricter permissions need only the user's request. Every other settings key can loosen
protection or run commands, so it needs two confirmation quotes. The rules hooks themselves cannot be removed here."""
from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

import rules_install as inst
import rules_lib as lib
from rules_add import RuleWriter

CLAUDE_KEYS = {"model", "language", "outputStyle", "plansDirectory", "cleanupPeriodDays", "attribution", "includeCoAuthoredBy",
               "spinnerTipsEnabled"}
PLAIN_KEYS = {".claude/settings.json": CLAUDE_KEYS, ".claude/settings.local.json": CLAUDE_KEYS,
              ".gemini/settings.json": {"model", "ui"}}
FILES = ["CLAUDE.md", *PLAIN_KEYS]


def _no_twins(pairs: list) -> dict:
    keys = [k for k, _ in pairs]
    twin = next((k for k in keys if keys.count(k) > 1), None)
    if twin is not None:
        raise lib.RulesError(f"the draft holds the key '{twin}' twice")
    return dict(pairs)


def _load(text: str, what: str) -> dict:
    try:
        data = json.loads(text, object_pairs_hook=_no_twins) if text.strip() else {}
    except json.JSONDecodeError as e:
        raise lib.RulesError(f"{what} is not valid JSON ({e})") from e
    if not isinstance(data, dict):
        raise lib.RulesError(f"{what} must hold a JSON object")
    return data


def _our_hooks(data: dict) -> list[str]:
    """Each rules hook with its event and matcher, so a narrower matcher counts as a different hook."""
    out = []
    hooks = data.get("hooks")
    for event, entries in (hooks.items() if isinstance(hooks, dict) else ()):
        for e in entries if isinstance(entries, list) else ():
            handlers = e.get("hooks") if isinstance(e, dict) else None
            for h in handlers if isinstance(handlers, list) else ():
                if isinstance(h, dict) and inst.OURS.search(str(h.get("command", ""))):
                    rest = {k: v for k, v in e.items() if k != "hooks"}
                    out.append(json.dumps([event, rest, h], sort_keys=True))
    return out


def _hooks_off(data: dict) -> bool:
    cfg = data.get("hooksConfig")
    cfg = cfg if isinstance(cfg, dict) else {}
    hooks = data.get("hooks")
    named = [cfg.get("disabled"), hooks.get("disabled") if isinstance(hooks, dict) else None]
    return bool(data.get("disableAllHooks")) or cfg.get("enabled", True) is not True or any(named)


def _stricter(old, new) -> bool:
    """True when permissions only gained ask or deny entries."""
    old, new = {} if old is None else old, {} if new is None else new
    if not isinstance(old, dict) or not isinstance(new, dict):
        return False
    for k in {*old, *new}:
        a, b = old.get(k, []), new.get(k, [])
        if a == b:
            continue
        if k not in ("ask", "deny") or not isinstance(a, list) or not isinstance(b, list) or any(x not in b for x in a):
            return False
    return True


def needs_confirmation(rel: str, old: dict, new: dict) -> list[str]:
    """Changed keys that need two confirmations; refuses a draft that takes the rules hooks away."""
    left = _our_hooks(new)
    if any(h not in left for h in _our_hooks(old)) or (_hooks_off(new) and not _hooks_off(old)):
        raise lib.RulesError(f"this would switch off or change the rules hooks in {rel}; only the user can do that, by hand")
    changed = [k for k in sorted({*old, *new}) if (k in old) != (k in new) or old.get(k) != new.get(k)]
    return [k for k in changed if k not in PLAIN_KEYS[rel]
            and not (k == "permissions" and _stricter(old.get(k), new.get(k)))]


def _diff(rel: str, old: str, new: str) -> str:
    return "".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
        old.splitlines(True), new.splitlines(True), fromfile=f"a/{rel}", tofile=f"b/{rel}"))


class SettingsWriter(RuleWriter):
    def _candidates(self) -> list[str]:
        return sorted({*super()._candidates(), *FILES, "AGENTS.md"})

    def _text(self, rel: str) -> str:
        p = self.root / rel
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def plan(self, rel: str, draft: Path) -> tuple[str, str, list[str]]:
        """(current text, new text, keys that need confirmation)"""
        try:
            new = Path(draft).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise lib.RulesError(f"cannot read the draft: {e}") from e
        if not new.strip():
            raise lib.RulesError("the draft is empty; it must hold the whole new text")
        old = self._text(rel)
        need = [] if rel == "CLAUDE.md" else needs_confirmation(rel, _load(old, rel), _load(new, "the draft"))
        return old, new, need

    def apply(self, rel: str, draft: Path, origin: str, confirms=()) -> str:
        """Returns the diff of what changed in the file."""
        old, new, need = self.plan(rel, draft)
        if new == old:
            return ""
        self._check_origin(origin)
        if need:
            try:
                self._require_confirms(confirms)
            except lib.RulesError as e:
                why = str(e).replace("weakening an H rule", "that")
                raise lib.RulesError(f"changing {', '.join(need)} can loosen protection; {why}") from e
        with self._txn():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(new, encoding="utf-8")
            self._changelog("settings", "-", rel, "-", origin)
        return _diff(rel, old, self._text(rel))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py settings", description="Edit CLAUDE.md or a tool settings file.")
    ap.add_argument("file", choices=FILES)
    ap.add_argument("--draft", required=True, help="file that holds the whole new text")
    ap.add_argument("--origin", default="", help="the user's request, verbatim, at least five words")
    ap.add_argument("--confirm-1", default="")
    ap.add_argument("--confirm-2", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    try:
        w = SettingsWriter(lib.find_root(Path(a.root or Path.cwd())))
        if a.dry_run:
            old, new, need = w.plan(a.file, a.draft)
            print(_diff(a.file, old, new) or "nothing to change")
            print("needs two confirmations: " + ", ".join(need) if need else "needs only the user's request")
            return 0
        diff = w.apply(a.file, a.draft, a.origin, (a.confirm_1, a.confirm_2))
    except lib.RulesError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"not written: {e} (a sandboxed shell may not write this file; run the command outside the sandbox)", file=sys.stderr)
        return 1
    print(diff + f"{a.file} changed" if diff else "nothing to change")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
