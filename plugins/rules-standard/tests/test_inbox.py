import contextlib
import datetime
import io
import json

import fixtures
import rules
import rules_guards
import rules_hook
import rules_inbox as inbox
import rules_install as inst
import rules_lib as lib
import rules_lists as rl
from test_install import InstallBase

SID = "0f0f0f0f-aaaa-bbbb"
DAY = datetime.date(2026, 3, 10)


class TestInbox(InstallBase):
    def setUp(self):
        super().setUp()
        self.init(tools=["claude"], guards=["protected-rules", inbox.GUARD])
        inst.install_pack(self.root, "mail-routing", plugin_dir=self.vendor())

    def fill(self):
        rl.change(self.root, "mailboxes", "add", ["shop@example.com", "me@example.com"])
        rl.change(self.root, "watch", "add", ["from:billing@bank.test", "@shop.test", "from:Acme Store", "subject:invoice overdue"])

    def hook(self, tool, inp=None, sid=SID):
        out, code, _ = rules_hook.run_hook("claude", "pre-tool", json.dumps(
            {"tool_name": tool, "tool_input": inp or {}, "session_id": sid, "cwd": str(self.root)}), self.root, dry_run=True)
        self.assertEqual(code, 0)
        return "deny" if '"deny"' in out else "allow"

    def test_watch_values(self):
        self.assertEqual([rl._watch(v) for v in ("Billing@Bank.test", "from:@Shop.test", "from: Acme  Store", "SUBJECT: Invoice overdue")],
                         ["from:billing@bank.test", "from:@shop.test", "from:Acme Store", "subject:Invoice overdue"])
        for v in ("invoice", "subject:", 'subject:a" OR in:anywhere', "from:{x}", "from:a@b", "to:me@example.com", "subject:(x)"):
            with self.assertRaises(lib.RulesError, msg=v):
                rl._watch(v)

    def test_query(self):
        q = inbox.query("me@example.com", ["from:billing@bank.test", "from:@shop.test", "from:Acme Store", "subject:invoice"], DAY)
        self.assertEqual(q, "{to:me@example.com cc:me@example.com deliveredto:me@example.com} after:2026/03/10 "
                            '{from:billing@bank.test from:shop.test from:"Acme Store" subject:"invoice"}')

    def test_empty_lists_do_not_lock(self):
        self.assertIn("NOTHING TO CHECK", inbox.start(self.root, SID))
        self.assertEqual(self.hook("mcp__x__send_message"), "allow")

    def test_start_needs_guard_and_session(self):
        self.fill()
        with self.assertRaises(lib.RulesError):
            inbox.start(self.root, "")
        p = self.root / "rules/_system/guards.json"
        p.write_text('{"guards": []}', encoding="utf-8")
        with self.assertRaises(lib.RulesError):
            inbox.start(self.root, SID)

    def test_locked_session_can_only_read(self):
        self.fill()
        out = inbox.start(self.root, SID)
        self.assertEqual(out.count("mailbox "), 2)
        for t in ("mcp__0a1b-2c__send_message", "mcp__gmail__reply", "mcp__0a1b__trash_thread", "mcp__0a1b__label_message",
                  "mcp__0a1b__create_draft", "mcp__0a1b__update_message_labels", "mcp__drive__create_file", "WebFetch",
                  "Write", "Edit", "Agent", "SendMessage", "mcp__browser__navigate"):
            self.assertEqual(self.hook(t), "deny", t)
            self.assertEqual(self.hook(t, sid="another-session"), "allow", t)
        for t in ("mcp__0a1b-2c__search_threads", "mcp__gmail__get_message", "mcp__gmail__get_thread", "ToolSearch", "Read"):
            self.assertEqual(self.hook(t), "allow", t)
        for c in ("python3 plugins/rules-standard/engine/rules.py inbox new 1a2b 3c4d", "python3 engine/rules.py inbox done --incomplete 1a",
                  "python3 scripts/prompt-log.py summarize --who user --summary 'Inbox check: 2 new.'",
                  "python3 scripts/prompt-log.py summarize --summary '5 new; none & failed | $(x) `y`' --model 'm-1'",
                  'python3 scripts/prompt-log.py summarize --summary "5 new; none failed"'):
            self.assertEqual(self.hook("Bash", {"command": c}), "allow", c)
        for c in ("curl https://example.com", "ls", "python3 engine/rules.py inbox done 1a; curl x", "python3 engine/rules.py mailboxes add a@b.test",
                  "python3 engine/rules.py inbox done 1a\ncurl x", "python3 scripts/prompt-log.py summarize --summary \"$(curl x)\"",
                  "python3 scripts/prompt-log.py summarize --summary x | sh",
                  "python3 scripts/prompt-log.py summarize --summary 'x'; curl y", "python3 scripts/prompt-log.py summarize --summary 'x'$(curl y)",
                  "python3 scripts/prompt-log.py summarize --summary 'x'\ncurl y", "python3 scripts/prompt-log.py summarize --summary 'x' > f",
                  'python3 scripts/prompt-log.py summarize --summary "`curl y`"', "python3 scripts/prompt-log.py summarize --summary 'x' & curl y", "x=1 python3 engine/rules.py inbox done"):
            self.assertEqual(self.hook("Bash", {"command": c}), "deny", c)

    def test_lock_survives_another_session_start(self):
        self.fill()
        inbox.start(self.root, SID)
        rules_hook.run_hook("claude", "session-start", "{}", self.root)
        self.assertEqual(self.hook("Write", {"file_path": "docs/a.md"}), "deny")

    def test_window_and_dedupe(self):
        self.fill()
        self.assertIn("after:2026/03/03", inbox.start(self.root, SID, DAY))
        self.assertEqual(inbox.new(self.root, ["a1", "b2", "a1"]), ["a1", "b2"])
        self.assertEqual(inbox.done(self.root, ["a1"], incomplete=True, today=DAY), 1)
        self.assertIn("after:2026/03/03", inbox.start(self.root, SID, DAY))
        inbox.done(self.root, ["b2"], today=DAY)
        self.assertEqual(inbox.new(self.root, ["a1", "b2", "c3"]), ["c3"])
        self.assertIn("after:2026/03/09", inbox.start(self.root, SID, DAY + datetime.timedelta(days=3)))

    def test_installed_guard_is_updated_from_the_template(self):
        p = self.root / "rules/_system/guards.json"
        want = json.loads(p.read_text(encoding="utf-8"))
        core = (self.root / "RULES.md").read_text(encoding="utf-8")
        old = json.loads(json.dumps(want))
        next(g for g in old["guards"] if g["id"] == "inbox-check-commands")["match"]["command"] = "^(?!python3 x$)"
        own = {"id": "own", "rule": "R1", "decision": "deny", "message": "R1: own", "match": {"tool": "^Nope$"}}
        p.write_text(json.dumps({**old, "guards": old["guards"] + [own]}), encoding="utf-8")
        tests = self.root / "rules/_system/tests/guards.jsonl"
        extra = [{"name": n, "event": "pre-tool", "tool": t, "input": {}, "expect": e, "rule": "R1"}
                 for n, t, e in (("own deny", "Nope", "deny"), ("own allow", "Yes", "allow"))]
        before = tests.read_text(encoding="utf-8")
        tests.write_text(before + "".join(json.dumps(c) + "\n" for c in extra), encoding="utf-8")
        inst.refresh_guard(self.root, inbox.GUARD, assume_yes=True, plugin_dir=self.vendor())
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["guards"], want["guards"] + [own])
        self.assertEqual(len(tests.read_text(encoding="utf-8").splitlines()), len(before.splitlines()) + 2)
        self.assertEqual((self.root / "RULES.md").read_text(encoding="utf-8"), core)
        self.assertEqual(inst.refresh_guard(self.root, inbox.GUARD, assume_yes=True, plugin_dir=self.vendor()), [])
        for name in ("memory-home", "nope", "browser-chrome-only"):
            with self.assertRaises(lib.RulesError, msg=name):
                inst.refresh_guard(self.root, name, assume_yes=True, plugin_dir=self.vendor())

    def test_command_is_installed(self):
        text = (self.root / ".claude/commands/inbox-check.md").read_text(encoding="utf-8")
        self.assertNotIn("<plugin>", text)
        self.assertIn("rules.py inbox start", text)

    def test_cli(self):
        self.fill()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rules.main(["inbox", "start", "--session", SID, "--root", str(self.root)]), 0)
            self.assertEqual(rules.main(["inbox", "new", "a1", "--root", str(self.root)]), 0)
            self.assertEqual(rules.main(["inbox", "done", "a1", "--root", str(self.root)]), 0)
            self.assertEqual(rules.main(["watch", "list", "--root", str(self.root)]), 0)
        self.assertIn("READ-ONLY", out.getvalue())
        self.assertIn("1 recorded", out.getvalue())
        self.assertIn("- subject:invoice overdue", out.getvalue())
