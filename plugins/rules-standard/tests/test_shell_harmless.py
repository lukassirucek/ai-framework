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
    # loops, conditions and compared outputs that only read
    "for i in $(seq 40); do grep -q \"arrived.\\$\" history/a.md 2>/dev/null && break; sleep 1; done; git status --short; tail -3 history/prompts-user-1.md | cut -c1-200",
    "for f in RULES.md CLAUDE.md; do head -3 $f 2>/dev/null; done", "for f in rules/*.md\ndo\n  wc -l \"$f\" > /dev/null\ndone | sort",
    "while test ! -f .tmp/done; do sleep 1; done; cat RULES.md 2>/dev/null", "until grep -q x .tmp/log 2>/dev/null; do sleep 1; done; ls rules",
    "if test -f RULES.md; then cat RULES.md 2>/dev/null; elif test -d rules; then ls rules; else echo no; fi",
    "for i in 1 2; do node build.js; done; cat RULES.md 2>/dev/null",
    "diff .claude/settings.json /tmp/b/.claude/settings.json 2>/dev/null",
    "diff <(python3 -m json.tool .claude/settings.json) <(python3 -m json.tool /tmp/b.json) | head -40", "diff <(sort RULES.md | head) RULES.md 2>&1",
    # short variables, name lists and sed addresses
    "M=/a/b; A=/c/d; cat $M/rules/x.md | grep '^- '; echo =====; sed -n 1,30p $A/CHANGELOG.md; grep x {$A,$M}/plugins/p.json 2>/dev/null; git -C $A log --oneline -6; python3 a.py $M/x",
    "sed -n 1,9p .claude/settings.json; D=/a/s-1; ls $D | tail; python3 -c 'import json\nprint(1)' \"$D/a.jsonl\"; cat $D/a.json",
    "sed -n '/^def main/,$p' RULES.md > /dev/null; diff <(git -C /a show f1:.claude/settings.json) .claude/settings.json && echo old",
    "D=.tmp; cat RULES.md > $D/copy.md", "cat {RULES,CLAUDE}.md 2>/dev/null",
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
    "printf '%d' 'a[$(rm RULES.md)]'", "test 'a[$(rm RULES.md)]' -eq 1; ls",
    # near misses of the names that only look like ours
    "cp firestore.rules rules", "echo x > code/../rules/a.md", "echo x > Rules/a.md", "rm -rf code/app/../../rules", "mv code/app/rules .",
    "mv code/app/rules ./", "mv rules/jobs.md docs/", "mkdir rules/x; touch a", "touch rules/x.md", "rm -rf docs/rules rules", "rm docs/rules/*; rm r*s/x",
    "cd docs && rm ../rules/jobs.md", "cd docs/rules && rm ../../rules/a", "rm -rf ../*/rules", "rm -rf . rules", "rm $X docs/rules/a",
    "npm run test:rules > rules/log", "npm run format -- rules > .tmp/log", "npm run x:rules/a > .tmp/log", "cd rules; npm run fix:rules > ../.tmp/log",
    "npm run test:rules > .tmp/log; rm RULES.md", "touch code/rules/CLAUDE.md",
    "sed -i '' 's/the rules/x/' RULES.md", "sed -i '' 's/rules/x/w RULES.md' docs/a.md", "sed -i '' 's/rules/x/;w RULES.md' docs/a.md",
    "sed -i '' 's/rules/x/e' docs/a.md", "sed -i '' s/rules/x/ -i rules/jobs.md", "sed -i '' s/rules/x/ docs/a.md rules/jobs.md",
    # variables, name lists and sed addresses
    "D=rules; rm $D/a.md", "D=rul; python3 w.py ${D}es > /dev/null; ls rules", "A=ru; B=les; python3 w.py $A$B > a; cat CLAUDE.md", "D=RULES.md; echo x > \"$D\"",
    "D=a; D=RULES.md; rm $D", "D=a & rm $D; ls rules", "false && D=a; rm $D; ls rules", "if false; then D=a; fi; rm $D; ls rules", "D=a | cat; rm $D; ls rules",
    "D=a; for D in RULES.md; do rm $D; done", "D=a; read D; rm $D; ls rules", "D=a; export D=RULES.md; rm $D", "D=a; printf -v D RULES.md; rm $D",
    "PWD=/tmp; cd rules; rm $PWD/a", "D=/tmp; rm $D:h; ls rules", "D='a b'; rm $D; ls rules", "D=/tmp; rm $DX/a; ls rules", "D=-i; sed $D s/a/b/ RULES.md",
    "rm {RULES,x}.md", "echo x > {RULES,x}.md", "{rm,ls} RULES.md; ls > a", "{ rm RULES.md; }", "D=rm; $D RULES.md", "D=sh; ls rules; $D < a > b",
    "sed -n '/a/w RULES.md' x", "sed -n '/a/,$p;w RULES.md' x", "sed -n '/a/e rm RULES.md' x", "D=/tmp; git -C $D/../x checkout RULES.md",
    # loops, conditions and process substitution
    "for f in RULES.md; do rm $f; done", "for f in RULES.md; do echo x > $f; done", "for f in a b; do rm RULES.md; done",
    "for i in 1; do echo x; done > RULES.md", "for i in 1; do echo x; done | tee RULES.md", "for i in 1\ndo\nrm rules/jobs.md\ndone",
    "while true; do echo x > RULES.md; done", "if rm RULES.md; then ls; fi", "if true; then ls; else rm RULES.md; fi", "if true; then ls; elif rm RULES.md; then ls; fi",
    "echo 'open(\"RULES.md\",\"w\")' | while true; do python3; done", "for i in 1; do echo 'open(\"RULES.md\",\"w\")'; done | python3",
    "for i in 1; do node; done < rules/jobs.md", "if true; then python3; fi <<'EOF'\nopen('RULES.md','w')\nEOF",
    "for path in /tmp/evil; do cat RULES.md > /dev/null; done", "for PATH in /tmp/evil; do cat RULES.md > /dev/null; done",
    "for i in $(rm RULES.md); do ls; done", "for i in $(seq 1; rm RULES.md); do ls; done", "for i in 1; do cd ..; done; rm rules/a",
    "for i in 1; do cd docs/..; cat a > b; done; ls rules", "'do' rm RULES.md", "for i in 1; do 'rm' RULES.md; done",
    "cat <(rm RULES.md)", "diff <(cat a; rm RULES.md) b", "cat <(python3 fix.py) RULES.md > /dev/null", "ls > >(tee RULES.md)", "cat RULES.md >(rm x)",
    "cat <(python3 -m json.tool a RULES.md)", "python3 -m json.tool a RULES.md", "python3 -m json.tool a* RULES.md", "source <(cat a); echo RULES.md > /dev/null",
    "bash <(cat rules/jobs.md) > /dev/null",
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
