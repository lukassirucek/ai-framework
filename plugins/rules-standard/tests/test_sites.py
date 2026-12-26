import contextlib
import io
import json

import rules
import rules_guards as g
import rules_lib as lib
import rules_lint as lint
import rules_sites as rs
import rules_test as rt
from adapters import get_adapter
from test_install import InstallBase, snapshot

GUARDS = ["protected-rules", "browser-chrome-only"]
Q1, Q2 = "stop using chrome for that shop", "yes drop the shop from the list"


class TestSites(InstallBase):
    def setup_project(self, sites, history=True):
        self.init(guards=GUARDS, chrome_sites=sites)
        if history:
            (self.root / "history").mkdir()
            (self.root / "history/prompts-user-1.md").write_text(f"### a\n{Q1}\n### b\n{Q2}\n", encoding="utf-8")
            cfg = lib.read_json(self.root / "rules/_system/config.json", {})
            cfg["history_glob"] = "history/prompts-user-*.md"
            lib.write_json(self.root / "rules/_system/config.json", cfg)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rules.main(["sites", *args, "--root", str(self.root)])
        return code, out.getvalue() + err.getvalue()

    def blocked(self, url):
        guards = lib.read_json(self.root / "rules/_system/guards.json")["guards"]
        ev = get_adapter("claude").parse("pre-tool", {"tool_name": "mcp__Claude_Browser__navigate",
                                                      "tool_input": {"url": url}})
        return g.evaluate(guards, ev, self.root).kind == "deny"

    def core(self):
        return (self.root / "RULES.md").read_text(encoding="utf-8")

    def healthy(self):
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])
        self.assertTrue(all(r["ok"] for r in rt.run_tests(self.root)))
        self.assertEqual(rt.untested(self.root), [])

    def test_add_needs_no_confirmation_and_updates_everything(self):
        self.setup_project(["example.com"], history=False)
        self.assertFalse(self.blocked("https://shop.test"))
        code, out = self.run_cli("add", "https://www.shop.test/x", "example.com")
        self.assertEqual((code, out), (0, "Chrome extension required for: example.com, shop.test\n"))
        self.assertTrue(self.blocked("https://shop.test") and self.blocked("https://example.com"))
        self.assertIn("built-in browser: example.com, shop.test.", self.core())
        self.assertIn("websites: example.com, shop.test",
                      (self.root / "rules/_system/CHANGELOG.md").read_text(encoding="utf-8"))
        self.healthy()
        self.assertEqual(self.run_cli("list")[1], out)

    def test_remove_needs_two_confirmations(self):
        self.setup_project(["shop.test", "example.com"])
        before = snapshot(self.root)
        for args in ((), ("--confirm-1", Q1), ("--confirm-1", Q1, "--confirm-2", "words the user never typed at all")):
            self.assertEqual(self.run_cli("remove", "shop.test", *args)[0], 1)
        self.assertEqual(snapshot(self.root), before)
        code, out = self.run_cli("remove", "shop.test", "--confirm-1", Q1, "--confirm-2", Q2)
        self.assertEqual(code, 0, out)
        self.assertFalse(self.blocked("https://shop.test"))
        self.assertTrue(self.blocked("https://example.com"))
        self.assertNotIn("shop.test", self.core())
        self.assertNotIn("shop.test", (self.root / "rules/_system/tests/guards.jsonl").read_text(encoding="utf-8"))
        self.healthy()

    def test_remove_last_or_unknown_is_refused(self):
        self.setup_project(["example.com"])
        before = snapshot(self.root)
        for site in ("example.com", "shop.test"):
            self.assertEqual(self.run_cli("remove", site, "--confirm-1", Q1, "--confirm-2", Q2)[0], 1)
        self.assertEqual(snapshot(self.root), before)

    def test_first_list_after_all_browsing_needs_confirmation(self):
        self.setup_project(None)
        self.assertIn("all browsing", self.run_cli("list")[1])
        self.assertEqual(self.run_cli("add", "example.com")[0], 1)
        self.assertTrue(self.blocked("https://other.test"))
        self.assertEqual(self.run_cli("add", "example.com", "--confirm-1", Q1, "--confirm-2", Q2)[0], 0)
        self.assertFalse(self.blocked("https://other.test"))
        self.healthy()

    def test_all(self):
        self.setup_project(["example.com"], history=False)
        self.assertEqual(self.run_cli("all")[0], 0)
        self.assertTrue(self.blocked("https://other.test"))
        self.assertIn("ALWAYS browse with the Chrome extension", self.core())
        self.healthy()

    def test_not_installed(self):
        self.init()
        code, out = self.run_cli("add", "example.com")
        self.assertEqual(code, 1)
        self.assertIn("not installed", out)

    def test_user_cases_and_wording_survive_and_a_failure_rolls_back(self):
        self.setup_project(["example.com"], history=False)
        p = self.root / "RULES.md"
        p.write_text(self.core().replace("ALWAYS open these websites", "ALWAYS visit these sites"), encoding="utf-8")
        cases = self.root / "rules/_system/tests/guards.jsonl"
        rid = next(x["rule"] for x in lib.read_json(self.root / "rules/_system/guards.json")["guards"]
                   if x["id"] == "browser-chrome-only")
        mine = json.dumps({"name": "mine", "event": "pre-tool", "tool": "mcp__Claude_Browser__navigate",
                           "input": {"url": "https://free.test"}, "expect": "allow", "rule": rid})
        cases.write_text(cases.read_text(encoding="utf-8") + mine + "\n", encoding="utf-8")
        self.assertEqual(self.run_cli("add", "shop.test")[0], 0)
        self.assertIn("ALWAYS visit these sites", self.core())
        self.assertIn(mine, cases.read_text(encoding="utf-8"))
        before = snapshot(self.root)
        code, out = self.run_cli("add", "free.test")
        self.assertEqual(code, 1)
        self.assertIn("mine", out)
        self.assertEqual(snapshot(self.root), before)
