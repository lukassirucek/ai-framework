"""Lists that rules point to: who gets the status email, which mailboxes, watched senders and subjects, repositories and Drive folders a project uses.
Usage: rules.py recipients|mailboxes|watch|repos|drives list | add VALUE... | remove VALUE... [--confirmed] [--root P]
The values live in rules/_system/lists.json, never in rule text or the changelog. A list works only when an active rule
names it (`rules.py <name> list`). Adding a status-email recipient needs --confirmed (two confirmations by the user)."""
from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

import rules_lib as lib

FILE = "lists.json"
EMAIL = re.compile(r"[^@\s,;:{}<>()\"'`|]+@([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}")


def _email(v: str) -> str:
    v = v.lower()
    if not EMAIL.fullmatch(v):
        raise lib.RulesError(f"'{v}' is not an email address")
    return v


def _repo(v: str) -> str:
    """https URL, git@host:owner/name, owner/name (GitHub) or a local path (./x, ~/x, /x or code/x)."""
    m = re.fullmatch(r"(?:ssh://)?git@([\w.-]+)[:/](.+)", v)
    if m:
        v = f"https://{m.group(1)}/{m.group(2)}"
    if "://" in v:
        m = re.fullmatch(r"https?://([^/?#]+)/([^?#\s]+)", v)
        if not m:
            raise lib.RulesError("not a repository URL (expected https://host/owner/name)")
        if "@" in m.group(1):
            raise lib.RulesError("the repository URL holds a user name or token; give it without")
        v = f"https://{m.group(1).lower()}/{m.group(2)}"
    elif re.match(r"(\.{0,2}/|~/|code/)", v):
        return v.rstrip("/") or "/"
    elif re.fullmatch(r"[\w.-]+/[\w.-]+", v):
        v = f"https://github.com/{v}"
    else:
        raise lib.RulesError(f"'{v}' is not a repository (URL, owner/name, or a path such as code/shop)")
    v = v.rstrip("/")
    return v[:-4] if v.endswith(".git") else v


def _drive(v: str) -> str:
    """Drive folder URL or id, or the path of a locally synced folder."""
    m = re.fullmatch(r"https://drive\.google\.com/(?:drive/(?:u/\d+/)?(?:mobile/)?folders/|open\?id=)([\w-]{10,})(?:[/?&#].*)?", v)
    if m or re.fullmatch(r"[\w-]{20,}", v):
        return f"https://drive.google.com/drive/folders/{m.group(1) if m else v}"
    if "://" not in v and re.match(r"(\.{0,2}/|~/)", v):
        return v.rstrip("/") or "/"
    raise lib.RulesError(f"'{v}' is not a Drive folder (folder URL, folder id, or a path starting with / or ~/)")


def _watch(v: str) -> str:
    """from:<address, @domain or sender name> or subject:<words>; a bare address or @domain means from."""
    v = " ".join(v.split())
    m = re.fullmatch(r"(?i)(from|subject): ?(.+)", v)
    kind, value = (m.group(1).lower(), m.group(2)) if m else ("from", v)
    if not m and "@" not in v:
        raise lib.RulesError(f"'{v}' is not a watch entry (from:<address, @domain or name>, or subject:<words>)")
    if kind == "from" and "@" in value:
        value = "@" + _email("x" + value)[2:] if value.startswith("@") else _email(value)
    elif not re.fullmatch(r"[\w][\w .,&'/+#-]*", value):        # keeps search operators out of the query
        raise lib.RulesError(f"'{value}' may hold only letters, digits, spaces and . , & ' / + # -")
    return f"{kind}:{value}"


# name: (what it holds, value check, packs whose rules use it)
KINDS = {
    "recipients": ("status email recipients", _email, "status-email"),
    "mailboxes": ("monitored mailboxes", _email, "mail-routing"),
    "watch": ("watched senders and subjects", _watch, "mail-routing"),
    "repos": ("git repositories", _repo, "repos-and-releases or shared-app-repo"),
    "drives": ("Drive folders", _drive, "drive-publish, drop-folder-ingest or client-data-privacy"),
}


def read(root: Path, kind: str) -> list[str]:
    p = Path(root) / lib.SYSTEM / FILE
    if not p.exists():
        return []
    data = lib.read_json(p)
    values = data.get(kind, []) if isinstance(data, dict) else None
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        raise lib.RulesError(f"{lib.SYSTEM / FILE} is damaged; fix it by hand")
    return values


def _write(root: Path, kind: str, values: list[str], note: str) -> None:
    p = Path(root) / lib.SYSTEM / FILE
    lib.write_json(p, {**(lib.read_json(p, {}) or {}), kind: values})
    with (p.parent / "CHANGELOG.md").open("a", encoding="utf-8") as f:       # counts only: values may be private
        f.write(f"{datetime.date.today().isoformat()} | list | - | {kind} | - | {note}, {len(values)} listed\n")


def change(root: Path, kind: str, op: str, given: list[str], confirmed: bool = False) -> list[str]:
    root = Path(root)
    _, check, packs = KINDS[kind]
    if not any(f"rules.py {kind} list" in r.text for r in lib.load_rules(root)):
        raise lib.RulesError(f"no rule in this project uses the {kind} list; install a pack that does ({packs}), "
                             f"or put `rules.py {kind} list` in the rule that should")
    values = read(root, kind)
    named: list[str] = []
    for v in given:
        if re.search(r"[\x00-\x1f\x7f]", v) or not v.strip():
            raise lib.RulesError("a value must be one non-empty line")
        v = check(v.strip())
        if v.casefold() not in {x.casefold() for x in named}:
            named.append(v)
    known = {x.casefold() for x in values}
    if op == "add":
        named = [v for v in named if v.casefold() not in known]
        if named and kind == "recipients" and not confirmed:
            raise lib.RulesError("a new recipient gets internal information without a further question: "
                                 "ask the user to confirm the address twice, then pass --confirmed")
        new = values + named
    else:
        missing = [v for v in named if v.casefold() not in known]
        if missing:
            raise lib.RulesError(f"not in the list: {', '.join(missing)}")
        gone = {v.casefold() for v in named}
        new = [v for v in values if v.casefold() not in gone]
    if new != values:
        _write(root, kind, new, f"{'added' if op == 'add' else 'removed'} {abs(len(new) - len(values))}")
    return new


def main(argv: list[str]) -> int:
    kind, rest = argv[0], argv[1:]
    ap = argparse.ArgumentParser(prog=f"rules.py {kind}", description=f"The project's {KINDS[kind][0]}.")
    ap.add_argument("op", choices=("list", "add", "remove"))
    ap.add_argument("value", nargs="*")
    ap.add_argument("--confirmed", action="store_true", help="recipients only: the user confirmed the address twice")
    ap.add_argument("--root")
    a = ap.parse_args(rest)
    if bool(a.value) != (a.op != "list"):
        ap.error("add and remove need at least one value; list takes none")
    try:
        root = lib.find_root(Path(a.root or Path.cwd()))
        now = read(root, kind) if a.op == "list" else change(root, kind, a.op, a.value, a.confirmed)
    except lib.RulesError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    print(f"{KINDS[kind][0]}: " + ("none listed" if not now else str(len(now))))
    for v in now:
        print(f"- {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
