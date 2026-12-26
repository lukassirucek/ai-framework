"""The protected-rules guard judges each command of a line, not the words in its quoted text."""
import tempfile
import time
import unittest

import fixtures
import rules_guards as g
from adapters import get_adapter
from test_starter_guards import load

TRAILER = "Co-Authored-By: Claude <noreply@anthropic.com>"
LOG = "python3 scripts/prompt-log.py summarize --prompt 'x' --summary 'y'"

ALLOWED = [
    # text arguments of the project's own scripts
    "python3 scripts/memory-handover.py write --from claude --to gemini --summary 'moved the rules > see RULES.md; rm later'",
    'python3 scripts/knowledge-add.py --title "Claude rules" --slug claude-rules --source https://x.y/z --summary "CLAUDE.md loading" --content-file .tmp/p.txt',
    "python3 scripts/knowledge-find.py 'rules hooks'",
    "cd /tmp/p && python3 scripts/prompt-log.py summarize --prompt 'the rules' --summary 'x'",
    "python3 scripts/prompt-log.py add --prompt - <<'EOF'\nit's about the rules; `rm RULES.md` > x\nEOF",
    'python3 scripts/framework-public.py build --source main -m "Rules guard: x > y" --go && python3 scripts/framework-public.py scan',
    "grep -rn -e -delete rules",
    # commit messages
    f"git commit -m 'Update the rules guard\n\n{TRAILER}'",
    f"git add plugins && git commit -m \"$(cat <<'EOF'\nRules: don't block > install (x)\n\n{TRAILER}\nEOF\n)\" && git status",
    f"git commit -F - <<'EOF'\nRules guard\n\n{TRAILER}\nEOF",
    # reads, also chained and with harmless redirects
    "cat RULES.md 2>/dev/null; ls rules 2>&1 | head -5",
    "sed -n '1,20p' RULES.md", "sed -n 5p rules/jobs.md",
    "grep -n 'install guard' rules/jobs.md | sort | head", "grep -rn python3 rules | wc -l",
    "echo '--- install'; cat rules/jobs.md", "git diff -- RULES.md > .tmp/rules-change.diff",
    "grep x RULES.md | tee .tmp/out.txt", "cp RULES.md .tmp/core-copy.md",
    "find rules -name '*.md' -newer README.md; rm .tmp/x", "cat rules/_system/guards.json | python3 -m json.tool",
    # a neighbour that does not touch the protected files
    "python3 -m unittest discover -s tests; ls rules", "mkdir -p .tmp && cat RULES.md",
    "cat >> docs/notes.md <<'EOF'\nsee RULES.md\nEOF",
    "python3 plugins/rules-standard/engine/rules.py add --module rules/jobs.md --text 'x; y'; ls",
    # reading git settings, and git's own notes about files
    "cat .githooks/pre-commit; git config core.hooksPath", "git config --local --get core.hooksPath", "git config --list; ls rules",
    "git config get core.hooksPath",
    "git -C . log --grep checkout -- RULES.md", "git -C . diff RULES.md", "git -C code/site checkout main", "git -C . commit -m 'reset the rules'",
    # names that only look like ours: other *.rules files, task names, a folder called rules deeper in the project
    "cp a.txt something.rules", "echo x > code/app/firestore.rules", "sed -i '' s/a/b/ storage.rules",
    "firebase deploy --only firestore:rules > .tmp/log", "npm run test:rules 2>&1 | tee .tmp/log",
    "echo x > code/app/rules/a.ts", "rm -f code/app/rules/a.ts", "mkdir -p docs/rules && touch docs/rules/a.md", "mv docs/rules/a.md docs/b.md",
    "sed -i '' 's/the rules/x/g' docs/a.md", "sed -i 's/the rules/x/' docs/a.md",
    "echo 'history/*.md merge=union' >> .git/info/attributes; git merge --no-edit origin/main; git show HEAD:history/prompts-user-1.md | grep -c x",
]

BLOCKED = [
    # chained, piped, backgrounded, substituted
    LOG + "; echo y > RULES.md", LOG + "\nrm rules/jobs.md", LOG + " & rm RULES.md", LOG + " | tee RULES.md",
    "python3 scripts/memory-handover.py write --summary 'x' && rm -rf rules",
    "git commit -m 'x' && rm rules/jobs.md", 'git commit -m "$(rm RULES.md)"', "git commit -m `rm RULES.md`",
    "git commit -m \"$(cat <<'EOF'\nx\nEOF\nrm RULES.md)\"", "git commit -m \"$(cat <<EOF\n$(rm RULES.md)\nEOF\n)\"",
    "cat <<EOF\n$(rm RULES.md)\nEOF", "cat <<'EOF'\nx\nEOF\nrm RULES.md", "cat RULES.md <<'EOF'\nrm x",
    # writes in every redirect form
    "cat x > RULES.md", "cat x >RULES.md", "cat x >| RULES.md", "cat x >! RULES.md", "cat x &> RULES.md", "cat x >& RULES.md",
    "cat x 2> RULES.md", "echo x > rules.md", "echo x > 'RULES.md'", "echo x > \"$PWD/RULES.md\"", "echo x > R*S.md; cat RULES.md",
    "echo x > ./docs/../RULES.md", "echo x <> RULES.md", "cat >> rules/jobs.md <<'EOF'\nx\nEOF",
    "echo core.hooksPath=/tmp > .git/config", "echo x > .git/hooks/pre-commit; ls rules", "echo x > .git/info/../config; ls rules",
    "git config core.hooksPath /tmp", "git config --unset core.hooksPath", "git config --local core.hooksPath ''",
    "git config set core.hooksPath x", "git config unset core.hooksPath",
    "git config --get core.hooksPath --unset", "git config --list --add core.hooksPath x", "git config $X core.hooksPath",
    # through a changed folder or a variable
    "cd rules && echo x > jobs.md", "cd rules; rm jobs.md", "cd rules/_system && python3 fix.py", "cd docs; cd ../rules; echo x > a.md",
    "F=RULES.md; rm $F", "for f in rules/*; do rm $f; done", "echo RULES.md | xargs rm", "ls rules; xargs rm < list",
    "ls rules; (cd rules; rm a)", "eval 'rm RULES.md'", "sh -c 'rm RULES.md'", "cat rules/jobs.md > .tmp/x; eval $X",
    # read commands that can write or run things
    "find rules -name '*.md' -delete; rm y",
    "find rules -delete", "find . -name RULES.md -delete", "find docs -fprint RULES.md", "find docs -fprintf RULES.md x", "find docs -fls RULES.md",
    "python3 scripts/framework-public.py build -m 'rules' --go; rm RULES.md", "python3 scripts/framework-public.py install --go rules", "find rules -exec rm {} +", "find rules -fprint RULES.md; echo rm", "sort -o RULES.md x; rm y",
    "sort --output=RULES.md x; rm y", "rg --pre 'rm RULES.md' x; ls > /dev/null", "sed -i s/a/b/ RULES.md", "sed -n 'w RULES.md' x",
    "sed -n 1p x -i RULES.md", "git diff --output=RULES.md; rm x", "git -c core.hooksPath=/tmp commit -m 'rm'", "git checkout RULES.md",
    "git -C . checkout RULES.md", "git -C '/a b/p' restore RULES.md", "git --no-pager -c x.y=z checkout HEAD~1 -- rules",
    "git -C rules clean -fd", "git -C . stash push RULES.md", "git -C . config core.hooksPath /tmp", "git --git-dir=.git reset HEAD~1 -- RULES.md",
    "git grep -Orm x RULES.md > .tmp/x", "tee RULES.md", "cp x RULES.md", "cp /tmp/RULES.md .", "cp -r /tmp/rules .", "mv RULES.md x",
    "printf '%d' 'a[$(rm RULES.md)]'",
    # near misses of the names that only look like ours
    "cp firestore.rules rules", "echo x > code/../rules/a.md", "echo x > Rules/a.md", "rm -rf code/app/../../rules", "mv code/app/rules .",
    "mv code/app/rules ./", "mv rules/jobs.md docs/", "mkdir rules/x; touch a", "touch rules/x.md", "rm -rf docs/rules rules", "rm docs/rules/*; rm r*s/x",
    "cd docs && rm ../rules/jobs.md", "cd docs/rules && rm ../../rules/a", "rm -rf ../*/rules", "rm -rf . rules", "rm $X docs/rules/a",
    "npm run test:rules > rules/log", "npm run format -- rules > .tmp/log", "npm run x:rules/a > .tmp/log", "cd rules; npm run fix:rules > ../.tmp/log",
    "npm run test:rules > .tmp/log; rm RULES.md", "touch code/rules/CLAUDE.md",
    "sed -i '' 's/the rules/x/' RULES.md", "sed -i '' 's/rules/x/w RULES.md' docs/a.md", "sed -i '' 's/rules/x/;w RULES.md' docs/a.md",
    "sed -i '' 's/rules/x/e' docs/a.md", "sed -i '' s/rules/x/ -i rules/jobs.md", "sed -i '' s/rules/x/ docs/a.md rules/jobs.md",
    # scripts
    "python3 -c \"open('RULES.md','w')\"", "python3 - <<'EOF'\nopen('RULES.md','w')\nEOF", "python3 other.py RULES.md",
    "python3 other.py scripts/prompt-log.py add --prompt RULES.md",
    "python3 scripts/knowledge-add.py --update --slug ../rules/jobs --title x", "python3 scripts/knowledge-add.py --slu=../RULES --title x",
    "PYTHONSTARTUP=x python3 scripts/prompt-log.py add --prompt RULES.md",
    # the bootstrap flag
    "touch rules/_system/.bootstrap", "cd rules/_system && touch .bootstrap", "echo 1 > .bootstrap",
]


class TestHarmless(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = fixtures.make_project(self._t.name)
        self.guards = load("protected-rules")[0]["guards"]

    def sh(self, cmd):
        ev = get_adapter("claude").parse("pre-tool", {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(self.root)})
        return g.evaluate(self.guards, ev, self.root).kind

    def test_harmless_commands_pass(self):
        for cmd in ALLOWED:
            with self.subTest(cmd):
                self.assertEqual(self.sh(cmd), "none")

    def test_writes_stay_blocked(self):
        for cmd in BLOCKED:
            with self.subTest(cmd):
                self.assertEqual(self.sh(cmd), "deny")

    def test_a_linked_folder_called_rules_is_no_way_in(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/rules").symlink_to(self.root / "rules")
        self.assertEqual(self.sh("rm docs/rules/jobs.md"), "deny")

    def test_a_long_command_is_matched_quickly(self):
        start = time.time()
        self.sh("git " * 10000 + "rules")
        self.assertLess(time.time() - start, 2)

    def test_a_link_to_a_protected_file_is_no_way_in(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/link.md").symlink_to(self.root / "RULES.md")
        self.assertEqual(self.sh("cat RULES.md > docs/link.md"), "deny")

    def test_long_prompts_are_judged_quickly(self):
        start = time.time()
        self.assertEqual(self.sh("python3 scripts/prompt-log.py add --prompt '" + "rules > a; " * 20000 + "'"), "none")
        self.sh("python3 scripts/prompt-log.py add --prompt '" + "rules > a; " * 20000)
        self.assertLess(time.time() - start, 5)


if __name__ == "__main__":
    unittest.main()
