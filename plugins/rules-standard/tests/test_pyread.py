"""`python3 -c` code that only reads may name the rules files; everything else stays blocked."""
import shlex
import unittest

import test_shell_harmless as harmless
from rules_pyread import only_reads

READS = [
    "import json;g=json.load(open('rules/_system/guards.json'))\nprint(json.dumps([x for x in g['guards'] if x['rule']=='R1'],indent=1))",
    "import json; d=json.load(open('rules/_system/meta.json', encoding='utf-8')); print(len(d['rules']))",
    "import os; print([f for f in os.listdir('rules') if f.endswith('.md')])",
    "import glob\nfor f in sorted(glob.glob('rules/*.md')):\n    with open(f) as h:\n        print(f, len(h.read().split()))",
    "from pathlib import Path; print(sum(len(p.read_text().split()) for p in Path('rules').rglob('*.md')))",
    "import re; print(re.findall(r'R[0-9]+', open('RULES.md', 'r').read()))",
    "from collections import Counter; print(Counter(x[0] for x in open('RULES.md')).most_common(3))",
    "print('rules/ > x')",
    "import sys, json; print(sorted(json.load(sys.stdin), key=lambda k: k[0]))",
]
WRITES = [
    "open('RULES.md','w')", "open('RULES.md', mode='a')", "m='w'; open('RULES.md', m)", "open('RULES.md', *['w'])",
    "open('RULES.md', **{'mode': 'w'})", "open('RULES.md', 'r+')", "open('RULES.md', opener=print)", "open(*['RULES.md','w'])",
    "f=open; f('RULES.md','w')", "list(map(open, ['RULES.md'], ['w']))", "(lambda o: o('RULES.md','w'))(open)", "[open][0]('RULES.md','w')",
    "print=open; print('RULES.md','w')", "import json as print",
    "from pathlib import Path; Path('RULES.md').write_text('x')", "from pathlib import Path; Path('RULES.md').open('w')",
    "from pathlib import Path; Path('a').replace('RULES.md')", "from pathlib import Path; Path('RULES.md').unlink()",
    "import os; os.remove('RULES.md')", "import os; os.replace('a','RULES.md')", "import os; list(map(os.remove, ['RULES.md']))",
    "import os; os.system('rm RULES.md')", "import os; os.path.os.remove('RULES.md')", "import glob; glob.os.remove('RULES.md')",
    "import sys; sys.modules['os'].remove('RULES.md')", "import shutil; shutil.copy('a','RULES.md')", "import subprocess; subprocess.run('rm RULES.md')",
    "__import__('os').remove('RULES.md')", "exec(\"open('RULES.md','w')\")", "eval(\"open('RULES.md','w')\")", "import sys; exec(sys.stdin.read()); 'rules/a'",
    "getattr(1, 'rules/a')", "().__class__.__base__.__subclasses__(); 'RULES.md'", "import json; json.dump(1, open('RULES.md','w'))",
    "import json; json.load.__globals__['x']('RULES.md')", "import sys; sys.stdout = 1; 'RULES.md'",
    "import sys; sys.path[0]='x'; import json; 'RULES.md'", "if 1:\n import os\n 'RULES.md'", "from os import remove; remove('RULES.md')",
    "import io; io.open('RULES.md','w')", "def f():\n  pass\nf(); 'RULES.md'", "print('RULES.md'", "globals()['open']('RULES.md','w')",
    "import rules",
]


class TestPyRead(unittest.TestCase):
    setUp, sh = harmless.TestHarmless.setUp, harmless.TestHarmless.sh

    def test_reading_code(self):
        for code in READS:
            with self.subTest(code):
                self.assertTrue(only_reads(code))
                self.assertEqual(self.sh("python3 -c " + shlex.quote(code)), "none")

    def test_writing_or_unknown_code(self):
        for code in WRITES:
            with self.subTest(code):
                self.assertFalse(only_reads(code))
                if "rules" in code.lower():
                    self.assertEqual(self.sh("python3 -c " + shlex.quote(code)), "deny")

    def test_the_rest_of_the_line_is_still_judged(self):
        read = "python3 -c \"print(open('RULES.md').read())\""
        self.assertEqual(self.sh(read + " | head -3"), "none")
        self.assertEqual(self.sh(f"cd rules && {read} 2>/dev/null"), "none")
        for cmd in (read + " > RULES.md", read + " | tee rules/a.md", read + "; rm RULES.md", "python3 -i -c \"print('RULES.md')\"",
                    "python3 -c \"print('$X')\" RULES.md", "PYTHONPATH=x " + read, "python3 -c"  " $CODE RULES.md"):
            with self.subTest(cmd):
                self.assertEqual(self.sh(cmd), "deny")


if __name__ == "__main__":
    unittest.main()
