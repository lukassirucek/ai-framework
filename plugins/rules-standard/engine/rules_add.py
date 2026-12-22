"""The only writer of rules. Usage: rules.py add|edit|merge|move|retire|promote|demote ... (see --help)"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import re
import sys
from pathlib import Path

import rules_lib as lib
import rules_lint
import rules_sync

RANK = {"M": 0, "C": 1, "S": 2, "H": 3}
DEDUPE = 0.55


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def _tok(s: str) -> set:
    return set(re.findall(r"\w+", s.lower()))


class RuleWriter:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.sysdir = self.root / lib.SYSTEM

    # ---- data access
    def _meta(self) -> dict:
        return lib.read_json(self.sysdir / "meta.json", {"modules": {}, "rules": {}})

    def _save_meta(self, m: dict) -> None:
        lib.write_json(self.sysdir / "meta.json", m)

    def _file_of(self, module: str, meta: dict | None = None) -> Path:
        if module == "core":
            return self.root / "RULES.md"
        m = (meta or self._meta())["modules"].get(module)
        if not m:
            raise lib.RulesError(f"unknown module '{module}'")
        return self.root / m["file"]

    def _find(self, rule_id: str):
        for f in lib.rule_files(self.root):
            lines = f.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                r = lib.parse_rule_line(line)
                if r and r.id == rule_id:
                    return f, lines, i, r
        raise lib.RulesError(f"rule {rule_id} not found")

    @staticmethod
    def _line(rid, level, enforcer, text) -> str:
        return f"- **{rid}** [{level}{':' + enforcer if enforcer else ''}] {text}"

    def _write_lines(self, f: Path, lines: list[str]) -> None:
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _insert(self, module: str, line: str) -> None:
        f = self._file_of(module)
        lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
        last = max((i for i, l in enumerate(lines) if lib.parse_rule_line(l)), default=len(lines) - 1)
        lines.insert(last + 1, line)
        self._write_lines(f, lines)

    def _changelog(self, op, rid, home, level, quote) -> None:
        p = self.sysdir / "CHANGELOG.md"
        old = p.read_text(encoding="utf-8") if p.exists() else ""
        quote = " ".join(str(quote).split()).replace("|", "/")
        p.write_text(old + f"{datetime.date.today().isoformat()} | {op} | {rid} | {home} | {level} | {quote}\n",
                     encoding="utf-8")

    # ---- transaction
    def _candidates(self) -> list[str]:
        meta = self._meta()
        rel = [str(f.relative_to(self.root)) for f in lib.rule_files(self.root)]
        rel += ["rules/_system/meta.json", "rules/_system/CHANGELOG.md", "rules/_system/REGISTRY.md",
                "CLAUDE.md", ".gemini/settings.json", ".agents/rules/00-RULES.md"]
        rel += [f".claude/rules/{m}.md" for m in meta.get("modules", {})]
        return sorted(set(rel))

    def _errors(self) -> set:
        return {f"{f.code} {f.rule or '-'} {f.message}" for f in rules_lint.lint(self.root) if f.severity == "error"}

    @contextlib.contextmanager
    def _txn(self):
        snap = {}
        absent_dirs = set()
        for rel in self._candidates():
            p = self.root / rel
            snap[rel] = p.read_bytes() if p.exists() else None
            for d in p.parents:
                if d == self.root or d in absent_dirs:
                    continue
                if not d.exists():
                    absent_dirs.add(d)
        before = self._errors()
        try:
            yield
            rules_sync.sync(self.root)
            new = self._errors() - before
            if new:
                raise lib.RulesError("change refused: " + "; ".join(sorted(new)))
        except BaseException:
            for rel, content in snap.items():
                p = self.root / rel
                if content is None:
                    if p.exists():
                        p.unlink()
                else:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(content)
            for d in sorted(absent_dirs, key=lambda x: len(str(x)), reverse=True):
                try:
                    d.rmdir()
                except OSError:
                    pass
            raise

    # ---- history / confirmations
    def _history(self):
        pat = lib.read_json(self.sysdir / "config.json", {}).get("history_glob")
        files = sorted(self.root.glob(pat)) if pat else []
        entries = []
        for f in files:
            parts = re.split(r"(?m)^### ", f.read_text(encoding="utf-8"))
            entries += [_norm(p) for p in (parts[1:] if len(parts) > 1 else parts)]
        return bool(files), entries

    def _check_origin(self, origin: str) -> None:
        if len(origin.split()) < 5:
            raise lib.RulesError("origin must be a verbatim quote of at least 5 words")
        has, entries = self._history()
        if has and not any(_norm(origin) in e for e in entries):
            raise lib.RulesError("origin quote not found in the prompt history")

    def _require_confirms(self, confirms) -> None:
        quotes = [c for c in confirms if c and c.strip()]
        if any(len(q.split()) < 5 for q in quotes):
            raise lib.RulesError("each confirmation must be a verbatim quote of at least 5 words")
        if len(quotes) < 2 or len({_norm(q) for q in quotes}) < 2:
            raise lib.RulesError("weakening an H rule needs two distinct confirmation quotes")
        has, entries = self._history()
        if not has:
            raise lib.RulesError("cannot verify confirmations: no prompt history found")
        used = set()
        for q in quotes:
            idx = next((i for i, e in enumerate(entries) if i not in used and _norm(q) in e), None)
            if idx is None:
                raise lib.RulesError(f"confirmation not found in a separate prompt: '{q}'")
            used.add(idx)

    # ---- operations
    def _next_id(self, letter: str, meta: dict) -> str:
        nums = [int(i[1:]) for i in meta["rules"] if i[0] == letter]
        nums += [int(r.id[1:]) for r in lib.load_rules(self.root) if r.id[0] == letter]
        return f"{letter}{max(nums, default=0) + 1}"

    @staticmethod
    def _clean_text(text: str) -> None:
        if re.search(r"[\x00-\x1f\x7f]", text):
            raise lib.RulesError("rule text must be one line without control characters")

    def add(self, module, level, enforcer, text, origin, why, force=False, demote=None, demote_to=None) -> str:
        self._clean_text(text)
        if level not in RANK:
            raise lib.RulesError("level must be H, S, C or M")
        if level in ("H", "S") and not enforcer:
            raise lib.RulesError("H and S rules need an enforcer (guard or check id)")
        meta = self._meta()
        letter = "R" if module == "core" else meta["modules"].get(module, {}).get("letter")
        if not letter:
            raise lib.RulesError(f"unknown module '{module}'")
        if not force:
            t = _tok(text)
            for r in lib.load_rules(self.root):
                u = t | _tok(r.text)
                if u and len(t & _tok(r.text)) / len(u) >= DEDUPE:
                    raise lib.RulesError(f"near-duplicate of {r.id}; extend that rule instead (or use --force)")
        self._check_origin(origin)
        rid = self._next_id(letter, meta)
        line = self._line(rid, level, enforcer, text)
        if module == "core":
            core = (self.root / "RULES.md").read_text(encoding="utf-8")
            over = (lib.count_words(core) + lib.count_words(line) > rules_lint.CORE_MAX_WORDS
                    or len(core.splitlines()) + 1 > rules_lint.CORE_MAX_LINES)
            if over and not demote:
                raise lib.RulesError("core is full: pass a rule to demote (--demote ID --demote-to MODULE)")
        with self._txn():
            if demote:
                self._move(demote, demote_to)
            meta = self._meta()
            self._insert(module, line)
            meta["rules"][rid] = {"home": module, "module": module, "level": level, "enforcer": enforcer,
                                  "status": "active", "added": datetime.date.today().isoformat(),
                                  "origin": "user chat", "quote": origin, "why": why,
                                  "last_reviewed": datetime.date.today().isoformat(),
                                  "replaced_by": None, "related": []}
            self._save_meta(meta)
            self._changelog("add", rid, module, level, origin)
        return rid

    def edit(self, rule_id: str, text: str, confirms=()) -> None:
        self._clean_text(text)
        f, lines, i, r = self._find(rule_id)
        if r.level == "H":
            self._require_confirms(confirms)
        with self._txn():
            lines[i] = self._line(r.id, r.level, r.enforcer, text)
            self._write_lines(f, lines)
            m = self._meta()["rules"][rule_id]
            self._changelog("edit", rule_id, m["home"], r.level, text)

    def _retire(self, rule_id, reason, replaced_by=None, op="retire") -> None:
        f, lines, i, r = self._find(rule_id)
        del lines[i]
        self._write_lines(f, lines)
        meta = self._meta()
        m = meta["rules"][rule_id]
        m.update(status="retired", replaced_by=replaced_by, reason=reason)
        self._save_meta(meta)
        self._changelog(op, rule_id, m["home"], r.level, reason)

    def retire(self, rule_id: str, reason: str, confirms=()) -> None:
        if self._find(rule_id)[3].level == "H":
            self._require_confirms(confirms)
        with self._txn():
            self._retire(rule_id, reason)

    def merge(self, keep_id: str, drop_id: str, confirms=()) -> tuple:
        if keep_id == drop_id:
            raise lib.RulesError("cannot merge a rule into itself")
        keep, drop = sorted([keep_id, drop_id], key=lambda i: (i[0], int(i[1:])))
        levels = {r.id: r.level for r in lib.load_rules(self.root)}
        if levels.get(drop) == "H":                 # dropping any H rule weakens the system, even into another H rule
            self._require_confirms(confirms)
        with self._txn():
            self._retire(drop, f"merged into {keep}", replaced_by=keep, op="merge")
        return keep, drop

    def _move(self, rule_id: str, module: str | None) -> None:
        meta = self._meta()
        f, lines, i, r = self._find(rule_id)
        m = meta["rules"][rule_id]
        module = module or (m["module"] if m["module"] != "core" else None)
        if not module:
            raise lib.RulesError("name the target module (--demote-to / move target)")
        target = self._file_of(module, meta)
        del lines[i]
        self._write_lines(f, lines)
        self._insert(module, self._line(r.id, r.level, r.enforcer, r.text))
        meta = self._meta()
        meta["rules"][rule_id]["home"] = module
        meta["rules"][rule_id]["module"] = module
        self._save_meta(meta)
        self._changelog("move", rule_id, module, r.level, f"{f.name} -> {target.name}")

    def move(self, rule_id: str, module: str) -> None:
        with self._txn():
            self._move(rule_id, module)

    def _relevel(self, rule_id, level, enforcer, op) -> None:
        f, lines, i, r = self._find(rule_id)
        lines[i] = self._line(r.id, level, enforcer, r.text)
        self._write_lines(f, lines)
        meta = self._meta()
        meta["rules"][rule_id].update(level=level, enforcer=enforcer)
        self._save_meta(meta)
        self._changelog(op, rule_id, meta["rules"][rule_id]["home"], level, f"{r.level}->{level}")

    def promote(self, rule_id: str, level: str, enforcer: str) -> None:
        r = self._find(rule_id)[3]
        if level not in ("S", "H") or RANK[level] <= RANK[r.level]:
            raise lib.RulesError("promote needs a higher level (S or H)")
        src = "guards" if level == "H" else "checks"
        ids = {x.get("id") for x in lib.read_json(self.sysdir / f"{src}.json", {src: []})[src]}
        if enforcer not in ids:
            raise lib.RulesError(f"{enforcer} not found in {src}.json; create it first")
        try:
            import rules_test
            bad = [x for x in rules_test.run_tests(self.root, only=enforcer) if not x["ok"]]
            if bad:
                raise lib.RulesError(f"tests for {enforcer} fail: {bad[0]['name']}")
        except ImportError:
            pass
        with self._txn():
            self._relevel(rule_id, level, enforcer, "promote")

    def demote_rule(self, rule_id: str, level: str, confirms=()) -> None:
        r = self._find(rule_id)[3]
        if level not in ("C", "M") or RANK[level] >= RANK[r.level]:
            raise lib.RulesError("demote needs a lower level (C or M)")
        if r.level == "H":
            self._require_confirms(confirms)
        with self._txn():
            self._relevel(rule_id, level, None, "demote")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py")
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=argparse.SUPPRESS)       # accepted before or after the operation

    def conf(p):
        p.add_argument("--confirm-1", default="")
        p.add_argument("--confirm-2", default="")

    a_ = sub.add_parser("add", parents=[common])
    for f in ("--module", "--level", "--text", "--origin", "--why"):
        a_.add_argument(f, required=True)
    a_.add_argument("--enforcer")
    a_.add_argument("--force", action="store_true")
    a_.add_argument("--demote")
    a_.add_argument("--demote-to")
    e_ = sub.add_parser("edit", parents=[common]); e_.add_argument("id"); e_.add_argument("--text", required=True); conf(e_)
    m_ = sub.add_parser("merge", parents=[common]); m_.add_argument("keep"); m_.add_argument("drop"); conf(m_)
    v_ = sub.add_parser("move", parents=[common]); v_.add_argument("id"); v_.add_argument("--module", required=True)
    r_ = sub.add_parser("retire", parents=[common]); r_.add_argument("id"); r_.add_argument("--reason", required=True); conf(r_)
    p_ = sub.add_parser("promote", parents=[common]); p_.add_argument("id"); p_.add_argument("--level", required=True); p_.add_argument("--enforcer", required=True)
    d_ = sub.add_parser("demote", parents=[common]); d_.add_argument("id"); d_.add_argument("--level", required=True); conf(d_)
    a = ap.parse_args(argv)
    try:
        root = Path(a.root) if a.root else lib.find_root(Path.cwd())
        w = RuleWriter(root)
        cf = tuple(c for c in (getattr(a, "confirm_1", ""), getattr(a, "confirm_2", "")) if c)
        if a.cmd == "add":
            rid = w.add(a.module, a.level, a.enforcer, a.text, a.origin, a.why, a.force, a.demote, a.demote_to)
            print(f"{rid} added · level {a.level} · module {a.module}")
        elif a.cmd == "edit":
            w.edit(a.id, a.text, cf); print(f"{a.id} edited")
        elif a.cmd == "merge":
            keep, drop = w.merge(a.keep, a.drop, cf); print(f"merged {drop} into {keep}")
        elif a.cmd == "move":
            w.move(a.id, a.module); print(f"{a.id} moved to {a.module}")
        elif a.cmd == "retire":
            w.retire(a.id, a.reason, cf); print(f"{a.id} retired")
        elif a.cmd == "promote":
            w.promote(a.id, a.level, a.enforcer); print(f"{a.id} promoted to {a.level}")
        else:
            w.demote_rule(a.id, a.level, cf); print(f"{a.id} demoted to {a.level}")
    except lib.RulesError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
