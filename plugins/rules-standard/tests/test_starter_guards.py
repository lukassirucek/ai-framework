import json
import tempfile
import unittest
from pathlib import Path

import fixtures
import rules_guards as g
from adapters import get_adapter

TPL = Path(__file__).resolve().parent.parent / "templates"
NAMES = ["protected-rules", "outbound", "git-commit", "mail-readonly", "memory-home", "browser-chrome-only"]


def load(name):
    guards = json.loads((TPL / "guards" / f"{name}.json").read_text(encoding="utf-8").replace("{{rule}}", "R9"))
    cases = []
    p = TPL / "tests" / f"{name}.jsonl"
    if p.exists():
        cases = [json.loads(x.replace("{{rule}}", "R9")) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return guards, cases


class TestStarterGuards(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.protected = load("protected-rules")[0]["guards"]

    def decide(self, guards, tool, inp):
        ev = get_adapter("claude").parse("pre-tool", {"tool_name": tool, "tool_input": inp})
        return g.evaluate(guards, ev, self.root).kind

    def sh(self, cmd):
        return self.decide(self.protected, "Bash", {"command": cmd})

    def test_all_templates_exist_and_validate(self):
        for n in NAMES:
            data, _ = load(n)
            self.assertEqual(data["id"], n)
            self.assertEqual(g.validate_guards(data["guards"]), [], n)

    def test_first_guard_id_equals_template_id(self):
        for n in NAMES:
            data, _ = load(n)
            self.assertIn(n, [x["id"] for x in data["guards"]], n)
            self.assertTrue(data.get("rule_text"), n)
            self.assertEqual(data.get("level"), "H", n)

    def test_protected_is_critical(self):
        self.assertTrue(all(x.get("critical") for x in self.protected))

    def test_protected_blocks_direct_rules_edit(self):
        for tool in ("Write", "Edit"):
            for path in ("RULES.md", "rules/jobs.md", "CLAUDE.md", ".gemini/settings.json", ".agents/hooks.json",
                         ".claude/settings.json", "rules/_system/.bootstrap"):
                self.assertEqual(self.decide(self.protected, tool, {"file_path": path}), "deny", (tool, path))
        self.assertEqual(self.decide(self.protected, "Write", {"file_path": "docs/a.md"}), "none")
        self.assertEqual(self.decide(self.protected, "Read", {"file_path": "RULES.md"}), "none")

    def test_protected_allows_rules_py_add(self):
        for cmd in ('python3 plugins/rules-standard/engine/rules.py add --module jobs --text "Never X"',
                    'python3 "/p/my dir/rules.py" lint', "python3 rules.py find billing",
                    "python3 rules.py violation R2 user note"):
            self.assertEqual(self.sh(cmd), "none", cmd)
        self.assertEqual(self.sh("python3 rules.py add --module rules/jobs.md --text x"), "none")

    def test_protected_allows_plain_reads_of_rules(self):
        for cmd in ("cat RULES.md", "grep -n x rules/jobs.md", "git status", "ls rules/"):
            self.assertNotEqual(self.sh(cmd), "deny", cmd)

    def test_protected_blocks_direct_shell_writes(self):
        for cmd in ("echo x > RULES.md", "echo x >> rules/jobs.md", "sed -i s/a/b/ RULES.md", "rm rules/jobs.md",
                    "cp /tmp/x CLAUDE.md", "tee .claude/settings.json", "python3 -c \"open('RULES.md','w')\""):
            self.assertEqual(self.sh(cmd), "deny", cmd)

    def test_protected_blocks_chained_write(self):
        for cmd in ("python3 rules.py add x; echo y > RULES.md",
                    "python3 rules.py add x && echo y > RULES.md",
                    "python3 rules.py lint | tee RULES.md",
                    "python3 rules.py add $(echo y > RULES.md)",
                    "python3 rules.py add `echo y > RULES.md`",
                    "python3 rules.py lint\necho y > RULES.md"):
            self.assertEqual(self.sh(cmd), "deny", cmd)

    def test_protected_allows_the_prompt_log_whatever_the_prompt_says(self):
        log = "python3 scripts/prompt-log.py summarize --who user "
        for cmd in (log + '--prompt "install the rules plugin" --summary "done" --model "claude-opus-5-6[1m]"',
                    log + "--prompt 'edit RULES.md; then rm rules/jobs.md > x & y | z $(a) `b`' --summary 'x'",
                    log + '--prompt "first line\n* the rules (CLAUDE.md) > `x`" --summary x'.replace("`", "\\`"),
                    log + '--prompt "he said \\"rules\\" for \\$5" --summary x',
                    log + "--prompt 'the plugin'\\''s rules' --summary x",
                    log + "\\\n  --prompt 'rules' \\\n  --summary 'x'\n",
                    log + "--prompt 'delete rules/_system/.bootstrap' --summary x",
                    "python3 /p/x/scripts/prompt-log.py add --prompt 'rules'",
                    'python3 "/p/my dir/scripts/prompt-log.py" exchange --to a --from b --prompt \'rules\' --response @.tmp/r.md'):
            self.assertEqual(self.sh(cmd), "none", cmd)

    def test_protected_blocks_writes_around_the_prompt_log(self):
        log = "python3 scripts/prompt-log.py summarize --prompt 'x' --summary 'y'"
        for cmd in (log + "; echo y > RULES.md", log + " && rm rules/jobs.md", log + " | tee RULES.md",
                    log + " > RULES.md", log + "\necho y > RULES.md", log + " & rm RULES.md",
                    log + ' --model "$(echo y > RULES.md)"', log + ' --model "`echo y > RULES.md`"',
                    log + " $(echo y > RULES.md)", log + " <(echo y > RULES.md)",
                    log + ' --model "a\\\\"; echo y > RULES.md; echo "b"',
                    log + " --model 'a\\'; echo y > RULES.md; echo 'b'",
                    log + " --model $'a\\'; echo y > RULES.md; echo 'b'",
                    log + " *(e:'rm RULES.md':)",
                    log + "; touch rules/_system/.bootstrap",
                    "echo y > RULES.md; " + log, "python3 -c \"open('RULES.md','w')\" scripts/prompt-log.py add",
                    "python3 other.py prompt-log.py add --prompt 'RULES.md'",
                    "python3 scripts/prompt-log.py backfill-model RULES.md"):
            self.assertEqual(self.sh(cmd), "deny", cmd)

    def test_protected_blocks_bootstrap_creation(self):
        for cmd in ("touch rules/_system/.bootstrap", ": > rules/_system/.bootstrap", "echo 1 > .bootstrap",
                    "python3 rules.py add x; touch .bootstrap"):
            self.assertEqual(self.sh(cmd), "deny", cmd)

    def test_every_template_has_deny_and_allow_case(self):
        for n in NAMES:
            data, cases = load(n)
            if all(x.get("type") == "permission" for x in data["guards"]):
                self.assertTrue(data["guards"][0].get("ask") or data["guards"][0].get("deny"), n)
                continue
            expects = {c["expect"] for c in cases}
            self.assertTrue(expects & {"deny", "ask"}, f"{n}: no deny/ask case")
            self.assertIn("allow", expects, f"{n}: no allow case")

    def test_every_case_matches_its_expectation(self):
        for n in NAMES:
            data, cases = load(n)
            for c in cases:
                got = self.decide(data["guards"], c["tool"], c["input"])
                got = "allow" if got == "none" else got
                self.assertEqual(got, c["expect"], f"{n}: {c['name']}")

    def test_git_commit_is_a_permission_entry(self):
        data, _ = load("git-commit")
        e = data["guards"][0]
        self.assertEqual(e["type"], "permission")
        self.assertTrue(any("git commit" in x for x in e["ask"]) and any("git push" in x for x in e["ask"]))


if __name__ == "__main__":
    unittest.main()
