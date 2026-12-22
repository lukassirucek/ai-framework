import re
import unittest
from pathlib import Path

import fixtures

PLUGIN = fixtures.PLUGIN
DOCS = ["README.md", "INSTALL.md", "USER-GUIDE.md", "ARCHITECTURE.md", "ADAPTERS.md", "CHANGELOG.md"]
FILES = DOCS + ["skills/rules-standard/SKILL.md", "skills/rules-standard/references/STANDARD.md",
                "commands/rule.md", "commands/rules-review.md", "commands/rules-stats.md"]
HOST = "ai" + "-framework"                       # built by concatenation so this file does not trip its own check


def read(rel):
    return (PLUGIN / rel).read_text(encoding="utf-8")


class TestDocs(unittest.TestCase):
    def test_every_file_exists_and_is_not_empty(self):
        for rel in FILES:
            self.assertTrue((PLUGIN / rel).is_file() and read(rel).strip(), rel)

    def test_skill_frontmatter(self):
        text = read("skills/rules-standard/SKILL.md")
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(m)
        fm = dict(re.findall(r"^(\w+):\s*(.+)$", m.group(1), re.M))
        self.assertEqual(fm["name"], "rules-standard")
        self.assertLessEqual(len(fm["description"]), 1024)
        for word in ("create", "change", "retire", "review", "violation"):
            self.assertIn(word, fm["description"].lower())

    def test_skill_holds_the_procedures(self):
        body = read("skills/rules-standard/SKILL.md")
        for needle in ("rules.py find", "rules.py add", "rules.py violation", "rules.py review report",
                       "mark-reviewed", "two", "30 days", "4 proposals"):
            self.assertIn(needle, body, needle)

    def test_commands_have_description_frontmatter(self):
        for rel in ("commands/rule.md", "commands/rules-review.md", "commands/rules-stats.md"):
            self.assertRegex(read(rel), r"(?s)^---\n.*?description:\s*\S.*?\n---\n", rel)

    def test_readme_quickstart_is_short_and_has_init(self):
        text = read("README.md")
        self.assertIn("rules.py install init", text)
        block = re.search(r"```[a-z]*\n(.*?)```", text, re.S).group(1)
        self.assertLessEqual(len([l for l in block.splitlines() if l.strip()]), 15)

    def test_no_host_project_names_or_absolute_user_paths(self):
        for f in PLUGIN.rglob("*"):
            if not f.is_file() or "__pycache__" in f.parts or f.name == "test_docs.py" or f.suffix == ".pyc":
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("/Users/", text, str(f))
            self.assertNotIn(HOST, text.lower(), str(f))

    def test_every_command_is_documented(self):
        guide = read("USER-GUIDE.md") + read("ARCHITECTURE.md")
        import rules
        for cmd in rules.COMMANDS:
            self.assertIn(f"rules.py {cmd}", guide, cmd)

    def test_adapters_cites_the_tool_docs(self):
        text = read("ADAPTERS.md")
        for needle in ("geminicli.com/docs/hooks", "antigravity.google/docs/hooks", "fail open", "12,000",
                       "$GEMINI_PROJECT_DIR", "$CLAUDE_PROJECT_DIR"):
            self.assertIn(needle, text, needle)

    def test_changelog_names_current_version(self):
        self.assertIn((PLUGIN / "VERSION").read_text(encoding="utf-8").strip(), read("CHANGELOG.md"))

    def test_standard_reference_states_the_limits(self):
        text = read("skills/rules-standard/references/STANDARD.md")
        for needle in ("500 words", "40 lines", "25 words", "12,000", "H > S > C > M"):
            self.assertIn(needle, text, needle)

    def test_install_doc_covers_upgrade_and_dry_run(self):
        text = read("INSTALL.md")
        for needle in ("--dry-run", "upgrade", "git"):
            self.assertIn(needle, text, needle)


if __name__ == "__main__":
    unittest.main()
