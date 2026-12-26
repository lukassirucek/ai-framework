"""Read-only inbox check: which mail to look for, and what was already reported. It never reads mail itself.
Usage: rules.py inbox start | new ID... | done [ID...] [--incomplete] [--session S] [--root P]
start  lock this session to reading (guard inbox-check-readonly) and print one search per monitored mailbox
new    print the message IDs that no earlier check reported
done   remember these IDs as reported; the next check starts from today (--incomplete: a search failed, keep the old date)
Mailboxes and watch entries come from `rules.py mailboxes` and `rules.py watch`. State: rules/_system/state/inbox/."""
from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import time
from pathlib import Path

import rules_lib as lib
import rules_lists

GUARD = "inbox-check-readonly"
FIRST_DAYS = 7                 # how far back the first check looks
KEEP = 5000                    # reported IDs remembered
LOCK_DAYS = 7


def _dir(root: Path) -> Path:
    return Path(root) / lib.SYSTEM / "state" / "inbox"


def _seen(root: Path) -> dict:
    p = _dir(root) / "seen.json"
    if not p.exists():
        return {"last": None, "ids": []}
    d = lib.read_json(p)
    if not isinstance(d, dict) or not isinstance(d.get("ids"), list):
        raise lib.RulesError(f"{lib.SYSTEM / 'state/inbox/seen.json'} is damaged; delete it to start over")
    return d


def term(entry: str) -> str:
    """'from:x' or 'subject:some words' as a Gmail search term."""
    kind, value = entry.split(":", 1)
    return f'{kind}:"{value}"' if " " in value or kind == "subject" else f"{kind}:{value.lstrip('@')}"


def query(mailbox: str, watch: list[str], after: datetime.date) -> str:
    """to/cc as well as deliveredto: mail that reaches the connected account through a group or alias has no deliveredto match."""
    return (f"{{to:{mailbox} cc:{mailbox} deliveredto:{mailbox}}} after:{after:%Y/%m/%d} "
            f"{{{' '.join(term(w) for w in watch)}}}")


def start(root: Path, session: str, today: datetime.date | None = None) -> str:
    root = Path(root)
    today = today or datetime.date.today()
    guards = lib.read_json(root / lib.SYSTEM / "guards.json", {"guards": []})["guards"]
    if GUARD not in {g.get("id") for g in guards}:
        raise lib.RulesError(f"the {GUARD} guard is not installed: rules.py install init --guards protected-rules,{GUARD}")
    if not re.fullmatch(r"[\w-]{8,}", session or ""):
        raise lib.RulesError("no session id, so the check cannot be locked to reading; run it in Claude Code")
    boxes, watch = rules_lists.read(root, "mailboxes"), rules_lists.read(root, "watch")
    missing = [f"rules.py {k} add" for k, v in (("mailboxes", boxes), ("watch", watch)) if not v]
    if missing:
        return "NOTHING TO CHECK: empty list; fill it with " + " and ".join(missing)
    last = _seen(root)["last"]
    d = _dir(root)
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("lock-*"):
        if time.time() - f.stat().st_mtime > LOCK_DAYS * 86400:
            f.unlink()
    (d / f"lock-{session}").write_text(today.isoformat(), encoding="utf-8")
    # one day of overlap covers time zones and mail that arrived during the last check; `new` drops the repeats
    after = (datetime.date.fromisoformat(last) if last else today - datetime.timedelta(days=FIRST_DAYS - 1)) - datetime.timedelta(days=1)
    lines = [f"READ-ONLY: this session can now only search and read mail. Looking at mail since {after.isoformat()}."]
    for b in boxes:
        lines += [f"mailbox {b}", f"  search: {query(b, watch, after)}",
                  f"  if nothing matches, reachable: {{to:{b} cc:{b} deliveredto:{b}}} newer_than:30d"]
    return "\n".join(lines)


def new(root: Path, ids: list[str]) -> list[str]:
    seen = set(_seen(root)["ids"])
    return [i for i in dict.fromkeys(ids) if i not in seen]


def done(root: Path, ids: list[str], incomplete: bool = False, today: datetime.date | None = None) -> int:
    s = _seen(root)
    fresh = new(root, ids)
    s["ids"] = (s["ids"] + fresh)[-KEEP:]
    if not incomplete:
        s["last"] = (today or datetime.date.today()).isoformat()
    _dir(root).mkdir(parents=True, exist_ok=True)
    lib.write_json(_dir(root) / "seen.json", s)
    return len(fresh)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py inbox")
    ap.add_argument("op", choices=("start", "new", "done"))
    ap.add_argument("id", nargs="*")
    ap.add_argument("--incomplete", action="store_true")
    ap.add_argument("--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    if any(not re.fullmatch(r"[\w-]+", i) for i in a.id):
        ap.error("message IDs hold only letters, digits, - and _")
    try:
        root = lib.find_root(Path(a.root or Path.cwd()))
        if a.op == "start":
            print(start(root, a.session))
        elif a.op == "new":
            print("\n".join(new(root, a.id)) or "none new")
        else:
            print(f"{done(root, a.id, a.incomplete)} recorded")
    except lib.RulesError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
