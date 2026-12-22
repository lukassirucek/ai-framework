import contextlib
import io
import json
import unittest
from pathlib import Path

import fixtures
import rules_install as inst
import rules_lib as lib
import rules_lint as lint
from test_install import InstallBase

PACKS = fixtures.PLUGIN / "templates" / "packs"


def all_packs():
    return sorted(PACKS.glob("*.json"))


class TestPackTemplates(unittest.TestCase):
    def test_packs_exist_and_have_the_required_shape(self):
        self.assertGreaterEqual(len(all_packs()), 10)
        letters = []
        for p in all_packs():
            d = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(d["name"], p.stem)
            for k in ("description", "letter", "trigger", "rules"):
                self.assertTrue(d.get(k), f"{p.stem}: {k}")
            letters.append(d["letter"])
            for r in d["rules"]:
                self.assertIn(r["level"], ("C", "M"), p.stem)
                self.assertLessEqual(lib.count_words(r["text"]), 25, r["text"])
                if r["level"] == "M":
                    self.assertNotIn("NEVER", r["text"], r["text"])
        self.assertEqual(len(letters), len(set(letters)), "pack letters must be unique")
        self.assertNotIn("R", letters)


class TestInstallPack(InstallBase):
    def setUp(self):
        super().setUp()
        self.init(tools=["claude"])

    def pack(self, name, **kw):
        return inst.install_pack(self.root, name, plugin_dir=self.vendor(), **kw)

    def errors(self):
        return [f for f in lint.lint(self.root) if f.severity == "error"]

    def test_every_pack_installs_clean_and_adds_a_routing_row(self):
        for p in all_packs():
            with self.subTest(pack=p.stem):
                letter = self.pack(p.stem)
                self.assertEqual(self.errors(), [])
                warn = [f for f in lint.lint(self.root) if f.code in ("L08", "L09", "L20")]
                self.assertEqual(warn, [], p.stem)
                self.assertIn(f"rules/{p.stem}.md", (self.root / "RULES.md").read_text(encoding="utf-8"))
                meta = lib.read_json(self.root / "rules/_system/meta.json")
                self.assertEqual(meta["modules"][p.stem]["letter"], letter)

    def test_rule_ids_use_the_letter_and_origin_names_the_pack(self):
        first = json.loads(all_packs()[0].read_text(encoding="utf-8"))
        letter = self.pack(first["name"])
        meta = lib.read_json(self.root / "rules/_system/meta.json")["rules"]
        ids = [i for i in meta if i.startswith(letter)]
        self.assertEqual(len(ids), len(first["rules"]))
        self.assertEqual(meta[ids[0]]["origin"], f"template pack {first['name']}")
        self.assertEqual(meta[ids[0]]["module"], first["name"])

    def test_installing_twice_is_refused_and_changes_nothing(self):
        name = all_packs()[0].stem
        self.pack(name)
        before = (self.root / "RULES.md").read_text(encoding="utf-8")
        with self.assertRaises(lib.RulesError):
            self.pack(name)
        self.assertEqual((self.root / "RULES.md").read_text(encoding="utf-8"), before)

    def test_taken_letter_moves_to_the_next_free_one(self):
        inst.new_module(self.root, "mine", json.loads(all_packs()[0].read_text())["letter"], "x", plugin_dir=self.vendor())
        letter = self.pack(all_packs()[0].stem)
        self.assertNotEqual(letter, json.loads(all_packs()[0].read_text())["letter"])
        self.assertEqual(self.errors(), [])

    def test_unknown_pack_is_an_error(self):
        with self.assertRaises(lib.RulesError) as c:
            self.pack("nope")
        self.assertIn("nope", str(c.exception))

    def test_pack_can_bring_its_enforced_check(self):
        self.pack("prompt-history")
        checks = lib.read_json(self.root / "rules/_system/checks.json")["checks"]
        self.assertEqual([c["id"] for c in checks], ["prompt-history"])
        self.assertEqual(self.errors(), [])

    def test_all_packs_fit_in_one_project(self):
        for p in all_packs():
            self.pack(p.stem)
        self.assertEqual(self.errors(), [])

    def test_user_pack_directory_is_searched_first(self):
        d = self.root / "mypacks"
        d.mkdir()
        (d / "mine.json").write_text(json.dumps({
            "name": "mine", "description": "d", "letter": "Q", "trigger": "my thing",
            "rules": [{"level": "M", "text": "Keep notes short."}]}), encoding="utf-8")
        self.assertEqual(self.pack("mine", packs_dir=d), "Q")
        names = [x["name"] for x in inst.list_packs(self.vendor(), packs_dir=d)]
        self.assertIn("mine", names)

    def test_cli_list_and_install(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(inst.main(["pack", "--list", "--root", str(self.root)]), 0)
        self.assertIn(all_packs()[0].stem, out.getvalue())


if __name__ == "__main__":
    unittest.main()
