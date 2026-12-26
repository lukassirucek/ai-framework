"""Validate a project's rules: grammar, budgets, metadata, references. Usage: rules.py lint [--root P] [--json] [--stats] [--staged]"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

import rules_lib as lib

CORE_MAX_WORDS, CORE_MAX_LINES, TEXT_MAX_WORDS, STALE_DAYS = 500, 40, 25, 90
RULE_NO = re.compile(r"\b[A-Z]\d{1,3}\b")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
SMELL = re.compile(r"\b(because|should|try|ideally|mandatory|important)\b", re.I)
BACKTICK_PATH = re.compile(r"`([^`\s]*/[^`\s]*)`")


@dataclass
class Finding:
    code: str
    severity: str
    rule: str | None
    message: str


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def _today() -> datetime.date:
    return datetime.date.today()


def lint(root: Path, project: Path | None = None) -> list[Finding]:
    """project: the real folder when root is a temporary copy without the other project files; paths may exist in either."""
    root = Path(root)
    out: list[Finding] = []

    def add(code, sev, rule, msg):
        out.append(Finding(code, sev, rule, msg))

    sysdir = root / lib.SYSTEM
    meta = lib.read_json(sysdir / "meta.json", {"modules": {}, "rules": {}})
    gp = sysdir / "guards.json"
    gdata = lib.read_json(gp, {"guards": []})
    if gp.exists() and (not isinstance(gdata, dict) or lib.read_json(gp, None) is None):
        add("L22", "error", None, "rules/_system/guards.json is not valid JSON; every tool call is blocked until it is fixed")
        gdata = {"guards": []}
    guards = gdata.get("guards", [])
    try:
        import rules_guards
        for msg in rules_guards.validate_guards(guards):
            add("L22", "error", None, f"guards.json: {msg}")
    except ImportError:
        pass
    checks = lib.read_json(sysdir / "checks.json", {"checks": []})["checks"]
    guard_ids = {g.get("id") for g in guards}
    check_ids = {c.get("id") for c in checks}
    mrules = meta.get("rules", {})
    mmods = meta.get("modules", {})

    rules = lib.load_rules(root)
    # L02 lines that look like rules but do not parse
    for f in lib.rule_files(root):
        rel = str(f.relative_to(root))
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("- **") and lib.parse_rule_line(line) is None:
                add("L02", "error", None, f"{rel}:{n} does not match the rule grammar")
    # L03 duplicates / retired reuse
    seen = Counter(r.id for r in rules)
    for rid, n in seen.items():
        if n > 1:
            add("L03", "error", rid, f"{rid} defined {n} times")
        if mrules.get(rid, {}).get("status") == "retired":
            add("L03", "error", rid, f"{rid} is retired but still has a rule line")
    # L04 meta consistency
    for r in rules:
        if r.id not in mrules:
            add("L04", "error", r.id, f"{r.id} has no meta.json entry")
    for rid, m in mrules.items():
        if m.get("status", "active") == "active" and rid not in seen:
            add("L04", "error", rid, f"{rid} is active in meta.json but has no rule line")
    for r in rules:
        # L05 enforcer exists
        if r.level == "H" and (not r.enforcer or r.enforcer not in guard_ids):
            add("L05", "error", r.id, f"{r.id}: guard '{r.enforcer}' not in guards.json")
        if r.level == "S" and (not r.enforcer or r.enforcer not in check_ids):
            add("L05", "error", r.id, f"{r.id}: check '{r.enforcer}' not in checks.json")
        words = lib.count_words(r.text)
        if words > TEXT_MAX_WORDS:
            add("L08", "warn", r.id, f"{r.id}: {words} words (max {TEXT_MAX_WORDS})")
        if any(m in mrules for m in RULE_NO.findall(r.text)):
            add("L09", "error", r.id, f"{r.id}: rule text refers to a rule number")
        if DATE.search(r.text) or SMELL.search(r.text):
            add("L09", "warn", r.id, f"{r.id}: date or smell word in text")
        for p in BACKTICK_PATH.findall(r.text):
            if any(c in p for c in "<>*{}") or "://" in p or p.endswith("/"):
                continue
            if not any((d / p).exists() for d in (root, Path(project or root))):
                add("L10", "error", r.id, f"{r.id}: path {p} does not exist")
        if "NEVER" in r.text and r.level in ("S", "M"):
            add("L20", "warn", r.id, f"{r.id}: NEVER only belongs in H or C rules")
    # L06 core budget
    core_path = root / "RULES.md"
    core = core_path.read_text(encoding="utf-8") if core_path.exists() else ""
    if lib.count_words(core) > CORE_MAX_WORDS:
        add("L06", "error", None, f"core has {lib.count_words(core)} words (max {CORE_MAX_WORDS})")
    if len(core.splitlines()) > CORE_MAX_LINES:
        add("L06", "error", None, f"core has {len(core.splitlines())} lines (max {CORE_MAX_LINES})")
    # L07 module budgets, L14 routing
    for name, m in mmods.items():
        if m.get("load") == "always":
            continue
        f = root / m.get("file", f"rules/{name}.md")
        budget = int(m.get("budget", 80))
        if f.exists() and len(f.read_text(encoding="utf-8").splitlines()) > budget:
            add("L07", "error", None, f"module {name} over {budget} lines")
        if m.get("load") == "on-demand" and m.get("file", "") not in core:
            add("L14", "error", None, f"routing table in core misses module {name}")
    # L11 related, L16 staleness
    today = _today()
    for rid, m in mrules.items():
        for rel in m.get("related", []) or []:
            if mrules.get(rel, {}).get("status", "missing") != "active":
                add("L11", "error", rid, f"{rid}: related {rel} is missing or retired")
        lr = m.get("last_reviewed")
        if lr and m.get("status", "active") == "active":
            try:
                if (today - datetime.date.fromisoformat(lr)).days > STALE_DAYS:
                    add("L16", "warn", rid, f"{rid}: not reviewed since {lr}")
            except ValueError:
                add("L16", "warn", rid, f"{rid}: bad last_reviewed '{lr}'")
    # L12 near duplicates
    toks = {r.id: _tokens(r.text) for r in rules}
    ids = sorted(toks)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            u = toks[a] | toks[b]
            if u and len(toks[a] & toks[b]) / len(u) >= 0.6:
                add("L12", "warn", a, f"{a} and {b} look like duplicates")
    # L13 mirror drift (module may not exist yet)
    try:
        import rules_sync
        for p in rules_sync.check(root):
            add("L13", "error", None, f"mirror out of date: {p}")
        rules_sync.sync(root, write=False)            # would a regenerate fail (for example a mirror over its size limit)?
    except ImportError:
        pass
    except lib.RulesError as e:
        add("L13", "error", None, f"mirrors cannot be generated: {e}")
    # L18 double import
    cm = root / "CLAUDE.md"
    if cm.exists() and cm.read_text(encoding="utf-8").split().count("@RULES.md") > 1:
        add("L18", "error", None, "CLAUDE.md imports @RULES.md more than once")
    # L21 untested guards (module arrives later)
    try:
        import rules_test
        for g in rules_test.untested(root):
            add("L21", "error", None, f"{g} has no deny/ask and allow test case")
    except ImportError:
        pass
    return out


def stats(root: Path) -> dict:
    root = Path(root)
    core_path = root / "RULES.md"
    core = core_path.read_text(encoding="utf-8") if core_path.exists() else ""
    meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"rules": {}})
    rules = lib.load_rules(root)
    per_module: Counter = Counter()
    for r in rules:
        per_module[meta.get("rules", {}).get(r.id, {}).get("module") or Path(r.file).stem] += 1
    cutoff = _today() - datetime.timedelta(days=STALE_DAYS)
    stale = 0
    for m in meta.get("rules", {}).values():
        try:
            if m.get("status", "active") == "active" and datetime.date.fromisoformat(m["last_reviewed"]) < cutoff:
                stale += 1
        except (KeyError, ValueError):
            stale += 1
    return {"always_loaded_words": lib.count_words(core), "always_loaded_tokens": lib.est_tokens(core),
            "rules_per_level": dict(Counter(r.level for r in rules)),
            "rules_per_module": dict(per_module), "unreviewed_90d": stale}


STAGED_TRIGGERS = ("RULES.md", "CLAUDE.md", "rules/", ".claude/settings.json", ".claude/rules/",
                   ".gemini/settings.json", ".agents/", ".githooks/")


def _staged_touches_rules(root: Path) -> bool:
    try:
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "-z"], cwd=root, capture_output=True,
                             text=True, timeout=20).stdout.split("\0")
    except (OSError, subprocess.SubprocessError):
        return True
    return any(p == t or p.startswith(t) for p in out for t in STAGED_TRIGGERS)


def _lint_index(root: Path) -> list:
    """Lint what will be committed (the index), not the working tree."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        r = subprocess.run(["git", "checkout-index", "-a", f"--prefix={t}/"], cwd=root, capture_output=True,
                           text=True, timeout=120)
        if r.returncode != 0:
            return lint(root)
        return lint(Path(t), root)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py lint")
    ap.add_argument("--root")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--staged", action="store_true")
    a = ap.parse_args(argv)
    try:
        root = Path(a.root) if a.root else lib.find_root(Path.cwd())
    except lib.RulesError as e:
        print(e, file=sys.stderr)
        return 2
    if a.staged and not _staged_touches_rules(root):
        return 0
    findings = _lint_index(root) if a.staged else lint(root)
    st = stats(root) if a.stats else None
    if a.json:
        print(json.dumps({"findings": [asdict(f) for f in findings], "stats": st}, indent=2))
    else:
        for f in findings:
            print(f"{f.code} {f.severity} {f.rule or '-'}: {f.message}")
        if st:
            for k, v in st.items():
                print(f"{k}: {v}")
    return 1 if any(f.severity == "error" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
