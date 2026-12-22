#!/usr/bin/env python3
"""Claude Code PostToolUse hook for WebFetch: save every fetched page in full to knowledge/ (`rules/knowledge-cache.md`).

usage: wired in .claude/settings.json (matcher "WebFetch"); reads the hook JSON on stdin. Not run by hand.
Writes knowledge/webfetch-<host>-<hash>.md via knowledge-add.py (one entry per URL) and tells Claude the entry name,
so Claude can add a title and summary with: knowledge-add.py --update --keep-content --slug <slug> ...
Re-fetching a URL replaces the stored text and dates, and keeps a title/summary/tags already curated.
Never blocks and never fails the tool call; results under 200 characters (errors, redirect notices) are not saved.
"""
import hashlib, json, os, re, subprocess, sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PENDING = "(summary pending: add with knowledge-add.py --update --keep-content)"

def extract(tr):
    if isinstance(tr, str):
        return tr
    if isinstance(tr, dict):
        for k in ("result", "content", "text", "output", "markdown"):
            if isinstance(tr.get(k), str):
                return tr[k]
        return json.dumps(tr, ensure_ascii=False)
    if isinstance(tr, list):
        return "\n".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in tr)
    return ""

def main():
    d = json.load(sys.stdin)
    if d.get("tool_name") != "WebFetch":
        return
    ti = d.get("tool_input") or {}
    url = (ti.get("url") or "").strip()
    text = extract(d.get("tool_response")).strip()
    if not url or len(text) < 200:
        return
    host = re.sub(r"[^a-z0-9]+", "-", (urlparse(url).hostname or "page").lower()).strip("-")[:30]
    slug = "webfetch-%s-%s" % (host, hashlib.sha1(url.encode()).hexdigest()[:8])
    path = os.path.join(ROOT, "knowledge", slug + ".md")
    title = "WebFetch: %s%s" % (urlparse(url).hostname or url, (urlparse(url).path or "")[:50])
    summary, tags = PENDING, "webfetch"
    if os.path.exists(path):
        old = open(path, encoding="utf-8").read()
        m = re.search(r'^title: (".*")$', old, re.M)
        if m: title = json.loads(m.group(1))
        m = re.search(r"## Summary\n\n(.*?)\n\n## Full content", old, re.S)
        if m and m.group(1).strip(): summary = m.group(1).strip()
        m = re.search(r"^tags: \[(.*)\]$", old, re.M)
        if m and m.group(1).strip(): tags = m.group(1)
    query = " ".join((ti.get("prompt") or "WebFetch").split())[:200]
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "knowledge-add.py"), "--title", title, "--query", query,
                        "--source", url, "--summary", summary, "--tags", tags, "--slug", slug, "--update", "--allow-short"],
                       input=text, text=True, capture_output=True)
    if r.returncode != 0:
        return
    note = ("WebFetch result saved in full (%d chars) to knowledge/%s.md (`rules/knowledge-cache.md`). %s" % (
        len(text), slug,
        "Add a title and summary: python3 scripts/knowledge-add.py --update --keep-content --slug %s --title \"...\" --query \"...\" --summary \"...\" --tags a,b" % slug
        if summary == PENDING else "Title and summary already set."))
    if len(text) < 1500:
        note += " The result is short; check it is not an error or redirect."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))

try:
    main()
except Exception:
    pass
sys.exit(0)
