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
                  "python3 scripts/prompt-log.py summarize --who user --summary 'Inbox check: 2 new.'"):
            self.assertEqual(self.hook("Bash", {"command": c}), "allow", c)
        for c in ("curl https://example.com", "ls", "python3 engine/rules.py inbox done 1a; curl x", "python3 engine/rules.py mailboxes add a@b.test",
                  "python3 engine/rules.py inbox done 1a\ncurl x", "python3 scripts/prompt-log.py summarize --summary \"$(curl x)\"",
                  "python3 scripts/prompt-log.py summarize --summary x | sh", "x=1 python3 engine/rules.py inbox done"):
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
