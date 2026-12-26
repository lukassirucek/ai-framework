import contextlib
import io
import json

import fixtures
import rules
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
import rules_lists as rl
from test_install import InstallBase, snapshot

PACKS = {"recipients": ["status-email"], "mailboxes": ["mail-routing"], "watch": ["mail-routing"],"repos": ["repos-and-releases", "shared-app-repo"],
         "drives": ["drive-publish", "drop-folder-ingest", "client-data-privacy"]}


class TestValues(InstallBase):
    def test_repos(self):
        want = "https://github.com/acme/shop"
        for v in ("acme/shop", "https://GitHub.com/acme/shop.git", "git@github.com:acme/shop.git",
                  "ssh://git@github.com/acme/shop", "https://github.com/acme/shop/"):
            self.assertEqual(rl._repo(v), want, v)
        self.assertEqual(rl._repo("code/shop/"), "code/shop")
        for v in ("shop", "https://token@github.com/acme/shop", "https://u:pw@github.com/acme/shop", "https://github.com"):
            with self.assertRaises(lib.RulesError, msg=v) as c:
                rl._repo(v)
            self.assertNotIn("token@", str(c.exception))
            self.assertNotIn("pw", str(c.exception))

    def test_drives(self):
        fid = "1AbCdEfGhIjKlMnOpQrStUv"
        want = f"https://drive.google.com/drive/folders/{fid}"
        for v in (fid, want, want + "?usp=sharing", f"https://drive.google.com/drive/u/0/folders/{fid}",
                  f"https://drive.google.com/open?id={fid}"):
            self.assertEqual(rl._drive(v), want, v)
        self.assertEqual(rl._drive("~/My Drive/Shop reports/"), "~/My Drive/Shop reports")
        for v in ("reports", "https://example.com/drive/folders/" + fid, "https://drive.google.com/file/d/" + fid):
            with self.assertRaises(lib.RulesError, msg=v):
                rl._drive(v)

    def test_emails(self):
        self.assertEqual(rl._email("Me@Example.com"), "me@example.com")
        for v in ("me", "me@example", "a b@example.com", "a@example.com,b@example.com"):
            with self.assertRaises(lib.RulesError, msg=v):
                rl._email(v)


class TestLists(InstallBase):
    def setUp(self):
        super().setUp()
        self.init(tools=["claude"])

    def pack(self, name):
        inst.install_pack(self.root, name, plugin_dir=self.vendor())

    def cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = rules.main([*args, "--root", str(self.root)])
        return code, out.getvalue()

    def test_every_related_pack_names_its_list(self):
        for kind, packs in PACKS.items():
            for p in packs:
                text = (fixtures.PLUGIN / "templates/packs" / f"{p}.json").read_text(encoding="utf-8")
                self.assertIn(f"rules.py {kind} list", text, p)

    def test_add_list_remove(self):
        self.pack("mail-routing")
        self.assertIn("none listed", self.cli("mailboxes", "list")[1])
        self.assertEqual(self.cli("mailboxes", "add", "Shop@example.com", "me@example.com")[0], 0)
        self.assertEqual(self.cli("mailboxes", "add", "shop@example.com")[0], 0)
        self.assertEqual(self.cli("mailboxes", "list")[1],
                         "monitored mailboxes: 2\n- shop@example.com\n- me@example.com\n")
        self.assertEqual(self.cli("mailboxes", "remove", "SHOP@example.com")[0], 0)
        self.assertEqual(rl.read(self.root, "mailboxes"), ["me@example.com"])
        self.assertEqual(self.cli("mailboxes", "remove", "me@example.com")[0], 0)
        self.assertEqual(rl.read(self.root, "mailboxes"), [])
        self.assertEqual([f for f in lint.lint(self.root) if f.severity == "error"], [])

    def test_changelog_has_no_values(self):
        self.pack("mail-routing")
        self.cli("mailboxes", "add", "shop@example.com")
        log = (self.root / "rules/_system/CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("| list | - | mailboxes | - | added 1, 1 listed", log)
        self.assertNotIn("shop@example.com", log)

    def test_new_recipient_needs_confirmation_but_removal_does_not(self):
        self.pack("status-email")
        self.assertEqual(self.cli("recipients", "add", "me@example.com")[0], 1)
        self.assertEqual(rl.read(self.root, "recipients"), [])
        self.assertEqual(self.cli("recipients", "add", "me@example.com", "--confirmed")[0], 0)
        self.assertEqual(self.cli("recipients", "remove", "me@example.com")[0], 0)

    def test_refusals_change_nothing(self):
        before = snapshot(self.root)
        code, out = self.cli("repos", "add", "acme/shop")            # no installed rule uses it
        self.assertEqual(code, 1)
        self.assertIn("repos-and-releases", out)
        self.assertEqual(snapshot(self.root), before)
        self.pack("repos-and-releases")
        before = snapshot(self.root)
        for args in (("add", "acme/shop", "nope"), ("remove", "acme/shop"), ("add", " ")):
            self.assertEqual(self.cli("repos", *args)[0], 1, args)
        self.assertEqual(snapshot(self.root), before)

    def test_lists_are_independent_and_damage_is_reported(self):
        self.pack("repos-and-releases")
        self.pack("drive-publish")
        self.cli("repos", "add", "acme/shop")
        self.cli("drives", "add", "~/Drive/Shop reports")
        p = self.root / "rules/_system/lists.json"
        self.assertEqual(json.loads(p.read_text(encoding="utf-8")),
                         {"repos": ["https://github.com/acme/shop"], "drives": ["~/Drive/Shop reports"]})
        p.write_text("{", encoding="utf-8")
        self.assertEqual(self.cli("repos", "add", "acme/blog")[0], 1)
        self.assertEqual(p.read_text(encoding="utf-8"), "{")
