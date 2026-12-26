"""Periodic rule review. Usage: rules.py review due | report | proposals [--json] | mark-reviewed <ID>... [--root P]"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import rules_lib as lib
import rules_lint
import rules_violation

REVIEW_EVERY_DAYS = 30
REVIEW_EVERY_CHANGES = 20
QUIET_DAYS = 90
MERGE_JACCARD = 0.6
ORDER = ("ESCALATE", "CAN-HOOK", "MERGE", "SPLIT", "SHORTEN", "DEMOTE", "DELETE?", "STALE")
# Tool names are case-sensitive, and Write, Edit and Bash count only as "the Write tool": they are common words too.
TOOL = re.compile(r"\b(WebSearch|WebFetch)\b|\b(Bash|Write|Edit)`? tool\b|\bmcp__\w+")
FORBIDDEN_FLAG = re.compile(r"\b(never|not)\b[^.;]*`--[\w-]+`", re.I)
HAS_HOOK = re.compile(r"\bhook\b", re.I)
NEVER_ACTION = re.compile(r"\bnever\s+(send|post|delete|commit)\b", re.I)
REPORT_HEAD = re.compile(r"^# Rules review (\d{4}-\d{2}-\d{2})")


@dataclass
class Proposal:
    type: str
    rule: str
    reason: str


def _today() -> datetime.date:
    return rules_lint._today()


def _date(s) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _reviews(root: Path) -> Path:
    return Path(root) / lib.SYSTEM / "reviews"


def _last_report(root: Path) -> datetime.date | None:
    best = None
    for f in sorted(_reviews(root).glob("*.md")) if _reviews(root).is_dir() else []:
        first = f.read_text(encoding="utf-8").splitlines()[:1]
        m = REPORT_HEAD.match(first[0]) if first else None
        d = _date(m.group(1)) if m else datetime.date.fromtimestamp(f.stat().st_mtime)
        if d and (best is None or d > best):
            best = d
    return best


def _changelog_dates(root: Path) -> list[datetime.date]:
    p = Path(root) / lib.SYSTEM / "CHANGELOG.md"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        d = _date(line.split("|")[0].strip()) if "|" in line else None
        if d:
            out.append(d)
    return out


def due(root: Path) -> bool:
    root = Path(root)
    today = _today()
    last = _last_report(root)
    changes = _changelog_dates(root)
    if last is None:
        if len(changes) >= REVIEW_EVERY_CHANGES:
            return True
        meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"rules": {}})
        added = [d for m in meta.get("rules", {}).values() if m.get("status", "active") == "active"
                 for d in [_date(m.get("added"))] if d]
        return bool(added) and (today - min(added)).days > REVIEW_EVERY_DAYS
    if (today - last).days > REVIEW_EVERY_DAYS:
        return True
    return sum(1 for d in changes if d > last) >= REVIEW_EVERY_CHANGES


def _jsonl(path: Path) -> list[dict]:
    out = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _within(rows: list[dict], days: int) -> list[dict]:
    cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
    out = []
    for r in rows:
        try:
            if datetime.datetime.fromisoformat(r["ts"]) >= cutoff:
                out.append(r)
        except (KeyError, ValueError):
            continue
    return out


def _can_hook(text: str) -> str:
    if NEVER_ACTION.search(text) or FORBIDDEN_FLAG.search(text):
        return "names an action a hook can block"
    return "names a tool a guard can match" if TOOL.search(text) and not HAS_HOOK.search(text) else ""


def proposals(root: Path) -> list[Proposal]:
    root = Path(root)
    meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"rules": {}, "modules": {}})
    mrules, mmods = meta.get("rules", {}), meta.get("modules", {})
    rules = [r for r in lib.load_rules(root) if mrules.get(r.id, {}).get("status", "active") == "active"]
    today = _today()
    v30 = Counter(r["rule"] for r in _within(rules_violation.entries(root), 30))
    v90 = Counter(r["rule"] for r in _within(rules_violation.entries(root), QUIET_DAYS))
    used90 = {r.get("module") for r in _within(_jsonl(root / lib.SYSTEM / "usage.jsonl"), QUIET_DAYS)}
    guarded = {g.get("rule") for g in lib.read_json(root / lib.SYSTEM / "guards.json", {"guards": []})["guards"]}
    out: list[Proposal] = []

    def old(rid: str) -> bool:
        d = _date(mrules.get(rid, {}).get("added"))
        return d is not None and (today - d).days > QUIET_DAYS

    for r in rules:
        m = mrules.get(r.id, {})
        module = m.get("module") or Path(r.file).stem
        if r.level in ("M", "C") and v30[r.id] >= 2:
            out.append(Proposal("ESCALATE", r.id, f"{v30[r.id]} violations in 30 days; make it a hook or check"))
        why = _can_hook(r.text)
        if r.level in ("M", "C") and why and r.id not in guarded:
            out.append(Proposal("CAN-HOOK", r.id, why))
        if r.level == "C" and v90[r.id] == 0 and old(r.id):
            out.append(Proposal("DEMOTE", r.id, "no violations in 90 days; move it to a module"))
        if r.level != "H" and module != "core" and v90[r.id] == 0 and old(r.id) and module not in used90:
            out.append(Proposal("DELETE?", r.id, f"no violations and module {module} unused for 90 days"))
        if lib.count_words(r.text) > rules_lint.TEXT_MAX_WORDS:
            out.append(Proposal("SHORTEN", r.id, f"{lib.count_words(r.text)} words (max {rules_lint.TEXT_MAX_WORDS})"))
        lr = _date(m.get("last_reviewed"))
        if lr and (today - lr).days > rules_lint.STALE_DAYS:
            out.append(Proposal("STALE", r.id, f"not reviewed since {lr.isoformat()}"))
    toks = {r.id: rules_lint._tokens(r.text) for r in rules}
    ids = sorted(toks)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            u = toks[a] | toks[b]
            if u and len(toks[a] & toks[b]) / len(u) >= MERGE_JACCARD:
                out.append(Proposal("MERGE", b, f"near-duplicate of {a}; merge into {a}"))
    for name, mod in mmods.items():
        if mod.get("load") == "always":
            continue
        f = root / mod.get("file", f"rules/{name}.md")
        budget = int(mod.get("budget", 80))
        n = len(f.read_text(encoding="utf-8").splitlines()) if f.exists() else 0
        if n > budget:
            out.append(Proposal("SPLIT", name, f"{n} lines (budget {budget}); split by topic"))
    return sorted(out, key=lambda p: (ORDER.index(p.type), p.rule))


def report(root: Path) -> Path:
    root = Path(root)
    today = _today()
    st = rules_lint.stats(root)
    meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"modules": {}})
    core = (root / "RULES.md").read_text(encoding="utf-8") if (root / "RULES.md").exists() else ""
    lines = [f"# Rules review {today.isoformat()}", "", "## Budget",
             f"- core: {lib.count_words(core)} words / {rules_lint.CORE_MAX_WORDS}, "
             f"{len(core.splitlines())} lines / {rules_lint.CORE_MAX_LINES}, about {st['always_loaded_tokens']} tokens always loaded"]
    for name, m in meta.get("modules", {}).items():
        if m.get("load") == "always":
            continue
        f = root / m.get("file", f"rules/{name}.md")
        lines.append(f"- {name}: {len(f.read_text(encoding='utf-8').splitlines()) if f.exists() else 0} lines / {m.get('budget', 80)}")
    lines += ["", "## Levels"] + [f"- {k}: {v}" for k, v in sorted(st["rules_per_level"].items())]
    lines += ["", "## Violations (30 days)"]
    viol = rules_violation.summary(root, 30)
    lines += [f"- {v['rule']}: {v['count']}" + ("  ESCALATE" if v["escalate"] else "") for v in viol] or ["- none"]
    lines += ["", "## Usage (90 days, module reads)"]
    use = Counter(r.get("module") for r in _within(_jsonl(root / lib.SYSTEM / "usage.jsonl"), QUIET_DAYS))
    lines += [f"- {k}: {n}" for k, n in sorted(use.items(), key=lambda x: (-x[1], str(x[0])))] or ["- none"]
    lines += ["", "## Proposals"]
    lines += [f"- {p.type} {p.rule}: {p.reason}" for p in proposals(root)] or ["- none"]
    out = _reviews(root) / f"{today:%Y%m}.md"
    decisions = ["- (record each decision here as: ID - action - reason)", ""]
    if out.exists():                       # a second report in the same month keeps what was already decided
        old = out.read_text(encoding="utf-8")
        if "\n## Decisions\n" in old:
            decisions = old.split("\n## Decisions\n", 1)[1].rstrip("\n").split("\n") + [""]
    lines += ["", "## Decisions"] + decisions
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def mark_reviewed(root: Path, ids: list[str]) -> None:
    root = Path(root)
    meta = lib.read_json(root / lib.SYSTEM / "meta.json")
    unknown = [i for i in ids if i not in meta.get("rules", {})]
    if unknown:
        raise lib.RulesError(f"unknown rule(s): {', '.join(unknown)}")
    for i in ids:
        meta["rules"][i]["last_reviewed"] = _today().isoformat()
    lib.write_json(root / lib.SYSTEM / "meta.json", meta)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py review")
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("due")
    sub.add_parser("report")
    pp = sub.add_parser("proposals")
    pp.add_argument("--json", action="store_true")
    mr = sub.add_parser("mark-reviewed")
    mr.add_argument("ids", nargs="+")
    # --root may follow the subcommand too
    for p in sub.choices.values():
        p.add_argument("--root", dest="root_sub")
    a = ap.parse_args(argv)
    try:
        root = Path(a.root_sub or a.root) if (a.root_sub or a.root) else lib.find_root(Path.cwd())
        if a.cmd == "due":
            print("due" if due(root) else "not due")
        elif a.cmd == "report":
            print(report(root))
        elif a.cmd == "proposals":
            ps = proposals(root)
            if a.json:
                print(json.dumps([asdict(p) for p in ps], indent=2, ensure_ascii=False))
            else:
                for p in ps:
                    print(f"{p.type} {p.rule}: {p.reason}")
        else:
            mark_reviewed(root, a.ids)
            print("reviewed: " + " ".join(a.ids))
    except lib.RulesError as e:
        print(f"rules review: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
