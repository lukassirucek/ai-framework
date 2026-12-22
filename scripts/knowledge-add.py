#!/usr/bin/env python3
"""Persist retrieved online content to knowledge/<slug>.md and index it in KNOWLEDGE.md (rules/knowledge-cache.md).

The entry holds a short summary AND the full retrieved text verbatim (`rules/knowledge-cache.md`). The summary never replaces the text.

usage: knowledge-add.py --title T --query Q --source URL [--source URL ...] --summary "1-2 lines"
                        [--tags a,b] [--ttl-days 30] [--slug s] [--update] [--content-file F] [--allow-short]
                        (content: stdin by default; it is stored under the first --source)
       knowledge-add.py --append --slug s [--source URL] [--content-file F]        add a further part / another source's text
       knowledge-add.py --update --keep-content --slug s --title T --query Q --summary S [--tags ..]   change title/summary only
  --ttl-days     freshness window; 30 for fast-changing topics (versions, prices, regulations), 180 for stable ones
  --update       overwrite an existing entry (file + index line) instead of failing; new content replaces the old text
  --append       add content as a new block at the end of an existing entry (long pages read in parts, extra sources)
  --keep-content with --update: keep the stored full text untouched, change only title, summary, tags, ttl, index line
  --allow-short  accept content under 1500 characters (otherwise rejected so a short note cannot replace the text)
example: python3 scripts/knowledge-add.py --title "Gemini CLI subagents" --query "gemini cli custom subagents" \\
           --source https://geminicli.com/docs/core/subagents/ --summary "Project subagents live in .gemini/agents/*.md" \\
           --tags gemini,agents --content-file .tmp/page.txt
"""
import argparse, datetime as dt, fcntl, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KDIR = os.path.join(ROOT, "knowledge")
INDEX = os.path.join(ROOT, "KNOWLEDGE.md")
FULL = "## Full content (verbatim)"
MIN_CHARS = 1500

def slugify(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "entry"

def split_full(txt):
    i = txt.find("\n" + FULL + "\n")
    return (txt[:i + 1], txt[i + 1:]) if i >= 0 else (txt, None)

def block(src, today, content, part=None):
    label = "### Source: %s%s (retrieved %s)" % (src, " - part %d" % part if part else "", today)
    return "%s\n\n%s\n" % (label, content.strip())

_held = []

def lock():
    """One writer at a time: parallel WebFetch hooks would otherwise overwrite each other's index lines. Released at exit."""
    if not _held:
        fd = os.open(KDIR, os.O_RDONLY)
        fcntl.flock(fd, fcntl.LOCK_EX)
        _held.append(fd)

def write_file(path, text):
    """Replace the file in one step, so a reader never sees it empty or half written."""
    tmp = "%s.tmp%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)

def write_index(slug, title, today, fresh, tags, summary):
    line = "- [%s](knowledge/%s.md) · retrieved %s · fresh until %s · tags: %s — %s" % (
        title, slug, today, fresh, ", ".join(tags) or "-", " ".join(summary.split()))
    lines = open(INDEX, encoding="utf-8").read().rstrip("\n").split("\n")
    if "## Entries" not in lines:
        sys.exit("KNOWLEDGE.md has no '## Entries' heading (damaged?); restore it from git, then run again. Entry file written, index unchanged.")
    marker = "](knowledge/%s.md)" % slug
    for i, l in enumerate(lines):
        if marker in l:
            lines[i] = line
            break
    else:
        lines.append(line)
    write_file(INDEX, "\n".join(lines) + "\n")

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--title"); ap.add_argument("--query"); ap.add_argument("--source", action="append")
ap.add_argument("--summary"); ap.add_argument("--tags", default=""); ap.add_argument("--ttl-days", type=int, default=30)
ap.add_argument("--slug"); ap.add_argument("--update", action="store_true"); ap.add_argument("--content-file")
ap.add_argument("--append", action="store_true"); ap.add_argument("--keep-content", action="store_true")
ap.add_argument("--allow-short", action="store_true")
a = ap.parse_args()

today = dt.date.today()
os.makedirs(KDIR, exist_ok=True)

# ---- append: add a block to an existing entry
if a.append:
    if not a.slug: sys.exit("--append needs --slug")
    path = os.path.join(KDIR, a.slug + ".md")
    if not os.path.exists(path): sys.exit("no entry knowledge/%s.md" % a.slug)
    content = open(a.content_file, encoding="utf-8").read() if a.content_file else sys.stdin.read()
    if not content.strip(): sys.exit("no content given (stdin or --content-file)")
    lock()
    txt = open(path, encoding="utf-8").read()
    head, full = split_full(txt)
    if full is None: sys.exit("entry has no '%s' section; recreate it with --update" % FULL)
    m = re.search(r"^sources:\n((?:  - .*\n)+)", txt, re.M)
    srcs = [s[4:] for s in m.group(1).splitlines()] if m else []
    src = (a.source or [srcs[-1] if srcs else "unknown"])[0]
    n = len(re.findall(r"^### Source: " + re.escape(src) + r"(?: |$)", full, re.M))
    txt = txt.rstrip("\n") + "\n\n" + block(src, today, content, part=n + 1 if n else None)
    if m and src not in srcs:
        txt = txt.replace(m.group(0), m.group(0) + "  - " + src + "\n", 1)
    write_file(path, txt)
    print("appended %d chars to knowledge/%s.md" % (len(content.strip()), a.slug))
    sys.exit(0)

# ---- create / update
for k in ("title", "query", "summary"):
    if not getattr(a, k): sys.exit("--%s is required" % k)
if not a.source and not a.keep_content: sys.exit("--source is required")
slug = a.slug or slugify(a.title)
path = os.path.join(KDIR, slug + ".md")
exists = os.path.exists(path)
if exists and not a.update:
    sys.exit("exists: knowledge/%s.md (use --update to refresh)" % slug)
fresh = today + dt.timedelta(days=a.ttl_days)
tags = [t.strip() for t in a.tags.split(",") if t.strip()]

if a.keep_content:
    if not exists: sys.exit("--keep-content needs an existing entry")
    lock()
    txt = open(path, encoding="utf-8").read()
    _, full = split_full(txt)
    if full is None: sys.exit("entry has no '%s' section; give new content instead of --keep-content" % FULL)
    m = re.search(r"^sources:\n((?:  - .*\n)+)", txt, re.M)
    sources = [s[4:] for s in m.group(1).splitlines()] if m else (a.source or [])
    r = re.search(r"^retrieved: (\S+)", txt, re.M)
    today_kept = r.group(1) if r else today
    body = full.rstrip("\n") + "\n"
else:
    content = open(a.content_file, encoding="utf-8").read() if a.content_file else sys.stdin.read()
    if not content.strip(): sys.exit("no content given (stdin or --content-file)")
    if len(content.strip()) < MIN_CHARS and not a.allow_short:
        sys.exit("content is %d chars (< %d): store the full retrieved text, not a note (use --allow-short if the source really is that short)"
                 % (len(content.strip()), MIN_CHARS))
    sources = a.source
    today_kept = today
    body = FULL + "\n\n" + block(sources[0], today, content)

fm = "---\ntitle: %s\nretrieved: %s\nfresh_until: %s\nquery: %s\nsources:\n%s\ntags: [%s]\n---\n\n# %s\n\n## Summary\n\n%s\n\n" % (
    json.dumps(a.title, ensure_ascii=False), today_kept, fresh, json.dumps(a.query, ensure_ascii=False),
    "\n".join("  - " + s for s in sources), ", ".join(tags), a.title, a.summary.strip())
lock()
write_file(path, fm + body)
write_index(slug, a.title, today_kept, fresh, tags, a.summary)
print("wrote knowledge/%s.md and updated KNOWLEDGE.md" % slug)
