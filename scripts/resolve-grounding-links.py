#!/usr/bin/env python3
"""Replace Gemini/agy grounding redirect links with the real target URLs.

Purpose: Gemini (agy) research output cites sources as
  https://vertexaisearch.cloud.google.com/grounding-api-redirect/...
which expire and hide the real page (`rules/knowledge-cache.md`). This script follows each
redirect once (HTTP HEAD/GET, no body read) and rewrites the Markdown file.

Usage:
  python3 scripts/resolve-grounding-links.py IN.md            # dry run: report only
  python3 scripts/resolve-grounding-links.py IN.md --out OUT.md
Unresolved links are kept and listed on stderr. Needs network access.
"""
import argparse, re, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

PAT = re.compile(r"https://vertexaisearch\.cloud\.google\.com/grounding-api-redirect/[A-Za-z0-9_\-=]+")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def resolve(url):
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": "Mozilla/5.0"})
            OPENER.open(req, timeout=20)
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if loc:
                return url, loc
        except Exception:
            pass
    return url, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("infile")
    ap.add_argument("--out")
    a = ap.parse_args()
    text = open(a.infile, encoding="utf-8").read()
    urls = sorted(set(PAT.findall(text)))
    with ThreadPoolExecutor(12) as ex:
        res = dict(ex.map(resolve, urls))
    ok = {u: l for u, l in res.items() if l}
    bad = [u for u, l in res.items() if not l]
    print(f"{len(urls)} links, {len(ok)} resolved, {len(bad)} unresolved", file=sys.stderr)
    for u in bad:
        print("UNRESOLVED", u, file=sys.stderr)
    if a.out:
        for u in sorted(ok, key=len, reverse=True):
            text = text.replace(u, ok[u])
        open(a.out, "w", encoding="utf-8").write(text)
        print("wrote", a.out, file=sys.stderr)


if __name__ == "__main__":
    main()
