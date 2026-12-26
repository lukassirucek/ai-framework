"""Give an existing rule its own guard, from a draft the user has seen.
Usage: rules.py block RULE --draft FILE --dry-run | rules.py block RULE --draft FILE --ok "<the user's yes, naming the rule>" [--root P]
FILE holds JSON: {"id": "no-verify", "decision": "deny" or "ask", "match": {...}, "allow_if": {...}, "message": "...",
"tests": [{"name": "...", "tool": "Bash", "input": {"command": "..."}, "expect": "deny"}, ... "expect": "allow"}]}.
allow_if and message may be left out. The guard, its test cases and the rule's level H are written together or not at all."""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path

import rules_guards
import rules_lib as lib
import rules_test
from adapters import get_adapter
from rules_add import RuleWriter

KEYS = {"id", "decision", "match", "allow_if", "message", "tests"}
CASE_KEYS = {"name", "tool", "input", "expect", "adapter"}
CANON = {"shell", "write", "edit", "read", "web", "other"}
# Work that must stay possible: a guard that hits one of these would lock the agent out of its own rules.
DAILY = [("Bash", {"command": "ls"}), ("Read", {"file_path": "RULES.md"}),
         ("Bash", {"command": "python3 plugins/rules-standard/engine/rules.py test"}),
         ("Bash", {"command": "python3 scripts/prompt-log.py summarize --prompt 'x' --summary 'y'"})]


def _need(ok, message: str) -> None:
    if not ok:
        raise lib.RulesError(message)


def _regex(value, what: str) -> None:
    _need(isinstance(value, str) and value, f"{what} must be a regular expression")
    try:
        re.compile(value)
    except re.error as e:
        raise lib.RulesError(f"{what} is not a valid regular expression: {e}") from e


def _shape(d) -> None:
    """Refuse anything but a plain deny or ask guard: no scripts, no flags, no unknown keys."""
    _need(isinstance(d, dict), "the draft must hold a JSON object")
    _need(not set(d) - KEYS, f"unknown key(s) in the draft: {', '.join(sorted(set(d) - KEYS))}")
    _need(isinstance(d.get("id"), str) and re.fullmatch(r"[a-z][a-z0-9-]*", d["id"]), "id must be lowercase words joined by hyphens")
    _need(d.get("decision") in ("deny", "ask"), "decision must be deny or ask")
    _need(isinstance(d.get("message", ""), str), "message must be text")
    m = d.get("match")
    _need(isinstance(m, dict) and m, "match is required")
    _need(not set(m) - {"tool", "canon", "input", "command", "path"}, "match may hold only tool, canon, input, command and path")
    for k in ("tool", "input", "command"):
        if k in m:
            _regex(m[k], f"match.{k}")
    for k in ("canon", "path"):
        if k in m:
            values = m[k] if isinstance(m[k], list) else [m[k]]
            _need(values and all(isinstance(v, str) and v for v in values), f"match.{k} must be a text or a list of texts")
            _need(k == "path" or set(values) <= CANON, f"match.canon must be one of: {', '.join(sorted(CANON))}")
    a = d.get("allow_if", {})
    _need(isinstance(a, dict) and not set(a) - {"command_regex", "harmless"}, "allow_if may hold only command_regex and harmless")
    for k, v in a.items():
        _regex(v, f"allow_if.{k}")
    tests = d.get("tests")
    _need(isinstance(tests, list) and all(isinstance(c, dict) for c in tests), "tests must be a list of cases")
    for c in tests:
        _need(not set(c) - CASE_KEYS and isinstance(c.get("name"), str) and c["name"] and isinstance(c.get("tool"), str)
              and isinstance(c.get("input"), dict) and c.get("expect") in (d["decision"], "allow"),
              f"each test needs a name, tool, input and expect ({d['decision']} or allow)")
    names = [c["name"] for c in tests]
    _need(len(set(names)) == len(names), "two tests have the same name")
    _need({c["expect"] for c in tests} == {d["decision"], "allow"}, f"tests need at least one {d['decision']} case and one allow case")


class BlockWriter(RuleWriter):
    def _candidates(self) -> list[str]:
        return sorted({*super()._candidates(), "rules/_system/guards.json", "rules/_system/tests/guards.jsonl"})

    def _hits(self, guard: dict, tool: str, inp: dict, adapter: str = "claude") -> str:
        ev = get_adapter(adapter).parse("pre-tool", rules_test._payload(adapter, tool, inp))
        return rules_guards.evaluate([guard], ev, self.root).kind

    def plan(self, rule_id: str, draft: Path) -> tuple[dict, list[dict], list[str]]:
        """(guard, its test cases, warnings); refuses a draft that is malformed or does not do what its tests say."""
        rule = self._find(rule_id)[3]
        try:
            d = json.loads(Path(draft).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise lib.RulesError(f"cannot read the draft: {e}") from e
        _shape(d)
        guards = lib.read_json(self.sysdir / "guards.json", {"guards": []})["guards"]
        _need(d["id"] not in {g.get("id") for g in guards}, f"a guard named {d['id']} already exists")
        text = d.get("message") or rule.text
        guard = {"id": d["id"], "rule": rule_id, "decision": d["decision"],
                 "message": text if text.startswith(f"{rule_id}:") else f"{rule_id}: {text}", "match": d["match"]}
        if d.get("allow_if"):
            guard["allow_if"] = d["allow_if"]
        old = rules_test._cases(self.root, "guards.jsonl")
        taken = {c.get("name") for c in old if c.get("rule") == rule_id}
        cases = [{"name": c["name"], "event": "pre-tool", **{k: c[k] for k in ("adapter", "tool", "input", "expect") if k in c},
                  "rule": rule_id} for c in d["tests"]]
        for c in cases:
            _need(c["name"] not in taken, f"{rule_id} already has a test named '{c['name']}'")
            try:
                got = self._hits(guard, c["tool"], c["input"], c.get("adapter", "claude"))
            except (KeyError, TypeError, ValueError) as e:
                raise lib.RulesError(f"test '{c['name']}' cannot run: {e}") from e
            got = "allow" if got == "none" else got
            _need(got == c["expect"], f"test '{c['name']}': expected {c['expect']}, got {got}")
        for tool, inp in DAILY:
            _need(self._hits(guard, tool, inp) == "none", f"this would also block everyday work: {tool} {' '.join(inp.values())}")
        warnings = []
        for c in cases:
            command = c["input"].get("command")
            if c["expect"] == "allow" or not isinstance(command, str):
                continue
            quoted = shlex.quote(command)
            for what, probe in (("a prompt log entry", f"python3 scripts/prompt-log.py summarize --prompt {quoted} --summary 'x'"),
                                ("a search", f"grep -rn {quoted} docs")):
                if self._hits(guard, "Bash", {"command": probe}) != "none":
                    warnings.append(f"false alarm: {what} that only quotes '{command}' would be stopped too")
        return guard, cases, warnings

    def apply(self, rule_id: str, draft: Path, ok: str) -> tuple[dict, list[dict], list[str]]:
        guard, cases, warnings = self.plan(rule_id, draft)
        _need(re.search(rf"\b{re.escape(rule_id)}\b", ok, re.I),
              f"the user's yes must name the rule, for example: \"yes, add the block for {rule_id}\"")
        self._check_origin(ok)
        with self._txn():
            p = self.sysdir / "guards.json"
            data = lib.read_json(p, {"version": 1, "guards": []})
            data["guards"].append(guard)
            lib.write_json(p, data)
            t = self.sysdir / "tests" / "guards.jsonl"
            t.parent.mkdir(parents=True, exist_ok=True)
            old = t.read_text(encoding="utf-8") if t.exists() else ""
            old += "\n" if old and not old.endswith("\n") else ""
            t.write_text(old + "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8")
            if self._find(rule_id)[3].level != "H":
                self._relevel(rule_id, "H", guard["id"], "promote")
            self._changelog("block", rule_id, self._meta()["rules"][rule_id]["home"], "H", f"{guard['id']}: {ok}")
            bad = [x for x in rules_test.run_tests(self.root) if not x["ok"]]
            _need(not bad, "tests fail with this guard: " + "; ".join(f"{x['name']} ({x['detail']})" for x in bad[:3]))
        return guard, cases, warnings


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py block", description="Give a rule its own guard, from a draft with tests.")
    ap.add_argument("rule")
    ap.add_argument("--draft", required=True, help="JSON file with the guard and its tests")
    ap.add_argument("--ok", default="", help="the user's yes, verbatim, at least five words, naming the rule")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    try:
        w = BlockWriter(lib.find_root(Path(a.root or Path.cwd())))
        guard, cases, warnings = w.plan(a.rule, a.draft) if a.dry_run else w.apply(a.rule, a.draft, a.ok)
    except (lib.RulesError, OSError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    if a.dry_run:
        print(json.dumps(guard, indent=2, ensure_ascii=False))
        for c in cases:
            print(f"{c['expect']:5}  {c['tool']} {json.dumps(c['input'], ensure_ascii=False)}")
    for x in warnings:
        print(x)
    print(f"{len(cases)} tests pass; nothing written" if a.dry_run
          else f"{guard['id']} added for {a.rule}; the rule is now level H")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
