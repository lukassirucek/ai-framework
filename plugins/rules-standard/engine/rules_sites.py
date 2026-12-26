"""Websites covered by the browser-chrome-only guard, changed together in the rule, the guard and its test cases.
Usage: rules.py sites list | add SITE... | remove SITE... | all [--confirm-1 Q --confirm-2 Q] [--root P]
Covering less (remove, or a first list while all browsing is covered) weakens an H rule: two confirmation quotes."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import rules_install as inst
import rules_lib as lib
import rules_test
from rules_add import RuleWriter

GUARD = inst.CHROME_GUARD


class SiteWriter(RuleWriter):
    def _candidates(self) -> list[str]:
        return sorted({*super()._candidates(), "rules/_system/guards.json", "rules/_system/tests/guards.jsonl"})

    def _entry(self) -> tuple[dict, dict]:
        data = lib.read_json(self.sysdir / "guards.json", {"guards": []})
        g = next((x for x in data["guards"] if x.get("id") == GUARD), None)
        if g is None:
            raise lib.RulesError(f"{GUARD} is not installed; run: rules.py install init --guards {GUARD}")
        if "input" in g.get("match", {}) and not g.get("sites"):
            raise lib.RulesError(f"{GUARD} was changed by hand (match.input without sites); edit it by hand")
        return data, g

    def sites(self) -> list[str]:
        """The listed domains; empty: all browsing."""
        return inst.parse_sites(self._entry()[1].get("sites", ""))

    def add_sites(self, new: list[str], confirms=()) -> list[str]:
        old = self.sites()
        return self._set(old, old + [s for s in new if s not in old], confirms)

    def remove_sites(self, gone: list[str], confirms=()) -> list[str]:
        old = self.sites()
        missing = [s for s in gone if s not in old]
        if missing:
            raise lib.RulesError(f"not in the list: {', '.join(missing)}")
        left = [s for s in old if s not in gone]
        if not left:
            raise lib.RulesError("that would empty the list, and no list means all browsing; "
                                 "use 'sites all' for that, or retire the rule")
        return self._set(old, left, confirms)

    def cover_all(self) -> list[str]:
        return self._set(self.sites(), [])

    def _set(self, old: list[str], new: list[str], confirms=()) -> list[str]:
        if new == old:
            return new
        data, g = self._entry()
        f, lines, i, r = self._find(g["rule"])
        if new and (not old or set(old) - set(new)):
            self._require_confirms(confirms)
        tpl = inst.fill_guard(inst.PLUGIN, GUARD, r.id, new)
        entry = next(x for x in tpl["guards"] if x["id"] == GUARD)
        g.pop("sites", None)
        g.update({k: entry[k] for k in ("match", "message", "sites") if k in entry})
        was, now = ", ".join(old), ", ".join(new)
        text = r.text.replace(was, now) if old and new and was in r.text else tpl["rule_text"]
        with self._txn():
            lib.write_json(self.sysdir / "guards.json", data)
            lines[i] = self._line(r.id, r.level, r.enforcer, text)
            self._write_lines(f, lines)
            self._swap_cases(r.id, old, new)
            self._changelog("edit", r.id, self._meta()["rules"][r.id]["home"], r.level,
                            f"websites: {now or 'all browsing'}")
            bad = [x["name"] for x in rules_test.run_tests(self.root, only=GUARD) if not x["ok"]]
            if bad:
                raise lib.RulesError(f"guard tests fail: {', '.join(bad)}")
        return new

    def _swap_cases(self, rid: str, old: list[str], new: list[str]) -> None:
        """Replace the template's own cases; cases added by the user stay."""
        p = self.sysdir / "tests" / "guards.jsonl"
        ours = set(inst.guard_cases(inst.PLUGIN, GUARD, rid, old).splitlines())
        have = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
        keep = [line for line in have if line not in ours]
        p.write_text("".join(line + "\n" for line in keep) + inst.guard_cases(inst.PLUGIN, GUARD, rid, new),
                     encoding="utf-8")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py sites")
    ap.add_argument("op", choices=("list", "add", "remove", "all"))
    ap.add_argument("site", nargs="*")
    ap.add_argument("--confirm-1", default="")
    ap.add_argument("--confirm-2", default="")
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    if bool(a.site) != (a.op in ("add", "remove")):
        ap.error("add and remove need at least one website; list and all take none")
    try:
        w = SiteWriter(lib.find_root(Path(a.root or Path.cwd())))
        confirms = (a.confirm_1, a.confirm_2)
        if a.op == "list":
            now = w.sites()
        elif a.op == "all":
            now = w.cover_all()
        else:
            named = inst.parse_sites(" ".join(a.site))
            if not named:
                raise lib.RulesError("name at least one website")
            now = (w.add_sites if a.op == "add" else w.remove_sites)(named, confirms)
    except lib.RulesError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    print("Chrome extension required for: " + (", ".join(now) or "all browsing"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
