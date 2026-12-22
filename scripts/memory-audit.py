#!/usr/bin/env python3
"""Find Claude/Gemini/Antigravity memory stored OUTSIDE the project and optionally import it (rules/memory-handover.md).

usage: memory-audit.py [--import]
  Checks (HOME can be overridden with the HOME env var):
   1. Claude default auto memory: ~/.claude/projects/<encoded repo path>/memory and ~/.claude/projects/*<repo name>*/memory
   2. Claude subagent memory: ~/.claude/agent-memory/ and <repo>/.claude/agent-memory/ (report only)
   3. Gemini added memories: '## Gemini Added Memories' in ~/.gemini/GEMINI.md
   4. Gemini project memory: ~/.gemini/tmp/*/memory/ (report only unless it holds .md files)
   5. Antigravity: ~/.gemini/antigravity/{knowledge,brain} (report only)
   6. In-repo config: autoMemoryDirectory = memory/claude; Gemini save_memory excluded and autoMemory off
  --import  copy found Claude memory files into memory/claude/ (conflicts -> <name>.imported.md) and Gemini added
            memories into memory/gemini/imported-save-memory.md; index lines are added. Originals are NOT deleted.
exit code: 0 = nothing outside the project, 1 = outside memory found or config wrong.
"""
import glob, json, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser(os.environ.get("HOME", "~"))
DO_IMPORT = "--import" in sys.argv
findings = []

def add_index(folder, line):
    p = os.path.join(ROOT, "memory", folder, "MEMORY.md")
    cur = open(p, encoding="utf-8").read() if os.path.exists(p) else "# Memory index\n\n"
    if line not in cur:
        open(p, "w", encoding="utf-8").write(cur.rstrip("\n") + "\n" + line + "\n")

# 1 Claude default dirs
enc = re.sub(r"[^A-Za-z0-9]", "-", ROOT)
cands = set(glob.glob(os.path.join(HOME, ".claude", "projects", enc, "memory")))
cands |= set(glob.glob(os.path.join(HOME, ".claude", "projects", "*" + os.path.basename(ROOT) + "*", "memory")))
for d in sorted(cands):
    files = [f for f in glob.glob(os.path.join(d, "*.md"))]
    if files:
        findings.append("Claude auto memory outside project: %s (%d files)" % (d, len(files)))
        if DO_IMPORT:
            dest = os.path.join(ROOT, "memory", "claude")
            for f in files:
                name = os.path.basename(f)
                target = os.path.join(dest, name)
                if name == "MEMORY.md":
                    for l in open(f, encoding="utf-8"):
                        if l.startswith("- "):
                            add_index("claude", l.rstrip("\n"))
                    continue
                if os.path.exists(target) and open(target, "rb").read() != open(f, "rb").read():
                    target = os.path.join(dest, name[:-3] + ".imported.md")
                shutil.copy(f, target)
            print("imported Claude memory from", d)

# 2 subagent memory
for d in (os.path.join(HOME, ".claude", "agent-memory"), os.path.join(ROOT, ".claude", "agent-memory")):
    if os.path.isdir(d) and os.listdir(d):
        findings.append("Claude subagent memory directory present: %s (do not set 'memory:' in agent frontmatter; move content into memory/ manually)" % d)

# 3 Gemini added memories
g = os.path.join(HOME, ".gemini", "GEMINI.md")
if os.path.exists(g):
    t = open(g, encoding="utf-8").read()
    m = re.search(r"## Gemini Added Memories\s*\n(.*?)(?=\n## |\Z)", t, re.S)
    items = [l for l in (m.group(1).splitlines() if m else []) if l.strip().startswith("-")]
    if items:
        findings.append("Gemini added memories in %s (%d items)" % (g, len(items)))
        if DO_IMPORT:
            out = os.path.join(ROOT, "memory", "gemini", "imported-save-memory.md")
            open(out, "w", encoding="utf-8").write(
                "---\nname: Imported Gemini save_memory items\ndescription: Items previously saved to ~/.gemini/GEMINI.md\ntype: reference\nsource: gemini\nupdated: %s\n---\n%s\n"
                % (__import__("datetime").date.today(), "\n".join(items)))
            add_index("gemini", "- [Imported save_memory items](imported-save-memory.md) — memories previously stored in ~/.gemini/GEMINI.md")
            print("imported Gemini added memories")

# 4 Gemini project memory dirs
for d in glob.glob(os.path.join(HOME, ".gemini", "tmp", "*", "memory")):
    if os.path.isdir(d) and os.listdir(d):
        findings.append("Gemini project memory directory present: %s (auto memory inbox? keep experimental.autoMemory=false; review and move useful content into memory/gemini/)" % d)

# 5 Antigravity
for sub in ("knowledge", "brain"):
    d = os.path.join(HOME, ".gemini", "antigravity", sub)
    try:
        entries = os.listdir(d) if os.path.isdir(d) else []
    except PermissionError:
        continue
    if entries:
        if sub == "brain":
            # brain/ holds Antigravity's per-conversation runtime artifacts/scratch/transcripts, not project memory.
            continue
        findings.append("Antigravity %s store present: %s (%d entries; report only — review manually)" % (sub, d, len(entries)))

# 6 config
try:
    c = json.load(open(os.path.join(ROOT, ".claude", "settings.json")))
    if c.get("autoMemoryDirectory") != "memory/claude":
        findings.append(".claude/settings.json: autoMemoryDirectory is not 'memory/claude'")
except Exception as e:
    findings.append(".claude/settings.json unreadable: %s" % e)
try:
    c = json.load(open(os.path.join(ROOT, ".gemini", "settings.json")))
    if "save_memory" not in c.get("tools", {}).get("exclude", []):
        findings.append(".gemini/settings.json: tools.exclude does not contain save_memory")
    if c.get("experimental", {}).get("autoMemory", False):
        findings.append(".gemini/settings.json: experimental.autoMemory must be false")
except Exception as e:
    findings.append(".gemini/settings.json unreadable: %s" % e)

if findings:
    print("\n".join("FOUND: " + f for f in findings))
    sys.exit(1)
print("memory-audit: OK — no memory outside the project")
