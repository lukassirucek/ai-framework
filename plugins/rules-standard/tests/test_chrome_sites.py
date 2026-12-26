import contextlib
import io
import unittest
from unittest import mock

import rules_guards as g
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
import rules_test as rt
from adapters import get_adapter
from test_install import InstallBase, snapshot

GUARDS = ["protected-rules", "browser-chrome-only"]


class TestChromeSites(InstallBase):
    def decide(self, url, tool="mcp__Claude_Browser__navigate"):
        guards = [x for x in lib.read_json(self.root / "rules/_system/guards.json")["guards"]
                  if x["id"] == "browser-chrome-only"]
        ev = get_adapter("claude").parse("pre-tool", {"tool_name": tool, "tool_input": {"url": url}})
        return g.evaluate(guards, ev, self.root).kind

    def healthy(self):
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])
        self.assertTrue(all(r["ok"] for r in rt.run_tests(self.root)))
        self.assertEqual(rt.untested(self.root), [])

    def cli(self, *args, answer="", tty=False):
        plugin = self.vendor()
        stdin = io.StringIO(answer)
        stdin.isatty = lambda: tty
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdin", stdin), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(inst, "PLUGIN", plugin):
            code = inst.main(["init", "--root", str(self.root), "--guards", ",".join(GUARDS), *args])
        return code, out.getvalue(), err.getvalue()

    def core(self):
        return (self.root / "RULES.md").read_text(encoding="utf-8")

    def test_parse_sites(self):
        self.assertEqual(inst.parse_sites("https://www.Example.com/a?b, *.shop.example.org  example.com:443"),
                         ["example.com", "shop.example.org"])
        self.assertEqual(inst.parse_sites("  "), [])
        for bad in ("gmail", "exa_mple.com", 'a".com', "a|b.com", "10.0.0.1"):
            with self.assertRaises(lib.RulesError, msg=bad):
                inst.parse_sites(bad)

    def test_no_list_covers_all_browsing(self):
        for sites in (None, []):
            self.init(guards=GUARDS, chrome_sites=sites)
            self.assertEqual(self.decide("https://anything.test"), "deny")
            self.assertIn("ALWAYS browse with the Chrome extension", self.core())
        self.healthy()

    def test_list_covers_only_those_sites(self):
        self.init(guards=GUARDS, chrome_sites=["example.com", "shop.example.org"])
        self.healthy()
        self.assertIn("never the built-in browser: example.com, shop.example.org.", self.core())
        for url in ("https://example.com", "example.com", "HTTPS://WWW.Example.COM/x", "http://example.com:8080/",
                    "https://a.b.example.com?q", "https://user:pw@example.com/", "https://shop.example.org#x",
                    "https://example.com./"):
            self.assertEqual(self.decide(url), "deny", url)
        for url in ("https://notexample.com", "https://example.com.other.test", "https://examplexcom.test",
                    "https://example.org", "https://other.test/example.com",
                    "https://other.test/?u=https://example.com/", "back", "http://localhost:3000"):
            self.assertEqual(self.decide(url), "none", url)
        self.assertEqual(self.decide("https://example.com", "mcp__claude-in-chrome__navigate"), "none")

    def test_rerun_keeps_list_and_refuses_another(self):
        self.init(guards=GUARDS, chrome_sites=["example.com"])
        before = snapshot(self.root)
        self.assertEqual(self.init(guards=GUARDS), [])
        self.assertEqual(self.init(guards=GUARDS, chrome_sites=["example.com"]), [])
        for other in (["example.org"], []):
            with self.assertRaises(lib.RulesError):
                self.init(guards=GUARDS, chrome_sites=other)
        self.assertEqual(snapshot(self.root), before)

    def test_sites_without_the_guard_is_refused(self):
        with self.assertRaises(lib.RulesError):
            self.init(chrome_sites=["example.com"])

    def test_setup_asks_in_a_terminal(self):
        code, out, _ = self.cli(answer="example.com\ny\n", tty=True)
        self.assertEqual(code, 0)
        self.assertIn("Which websites", out)
        self.assertEqual(self.decide("https://example.com"), "deny")
        self.assertEqual(self.decide("https://other.test"), "none")
        code, out, _ = self.cli(tty=True)                       # already installed: no second question
        self.assertEqual(code, 0)
        self.assertNotIn("Which websites", out)

    def test_setup_empty_answer_means_all(self):
        self.assertEqual(self.cli(answer="\ny\n", tty=True)[0], 0)
        self.assertEqual(self.decide("https://other.test"), "deny")

    def test_setup_without_terminal(self):
        code, out, err = self.cli("--yes")
        self.assertEqual(code, 0)
        self.assertNotIn("Which websites", out)
        self.assertIn("--chrome-sites", err)
        self.assertEqual(self.decide("https://other.test"), "deny")

    def test_flag_and_bad_flag(self):
        self.assertEqual(self.cli("--yes", "--chrome-sites", "gmail")[0], 1)
        self.assertFalse((self.root / "RULES.md").exists())
        self.assertEqual(self.cli("--yes", "--chrome-sites", "https://example.com/")[0], 0)
        self.assertEqual(self.decide("https://other.test"), "none")


if __name__ == "__main__":
    unittest.main()
