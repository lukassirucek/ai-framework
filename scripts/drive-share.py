#!/usr/bin/env python3
"""Publish selected results and proposals to the Google Drive share folder (`rules/client-data-privacy.md`).

Purpose: put a clean copy of a doc (docs/*.md or any project .md) into the Drive project folder's
share subfolder, which Lukas shares with the client. The local Drive mirror syncs it to Drive.
Each copy is converted with pandoc (docx by default; Google Drive opens .docx in Docs), drops YAML
frontmatter and every block between <!-- internal --> and <!-- /internal -->, and gets a version line.
Every publish is logged in status/SHARED.md.
Language: the client gets Czech by default. Publishing docs/X.md sends its Czech version docs/cs/X.md (written in Czech,
not word for word, `rules/working-habits.md`). The Czech file's frontmatter holds `source_sha` of the English text; if the
English changed since, the publish is refused until the Czech is updated and re-stamped.
Usage:   python3 scripts/drive-share.py <publish|list|check> [options]
  publish FILE [FILE ...] [--lang cs|en|both] [--format docx|pdf|md] [--name NAME] [--allow-todo] [--go]
                 default --lang cs; dry run unless --go; refuses files with "TODO" unless --allow-todo
  stamp FILE ... record in docs/cs/X.md that it matches the current docs/X.md (after writing the Czech)
  list           files in the share folder, with the source and date of their last publish
  check FILE ... show what would be removed (internal blocks) and any TODO lines, write nothing
Example: python3 scripts/drive-share.py publish docs/strategy.md          # dry run
         python3 scripts/drive-share.py publish docs/strategy.md --go     # after Lukas's OK (rules/repos-and-releases.md)
Inputs/outputs: drive_path and drive_share_dir (default "share") from project.json.
Side effects: with --go writes into the Drive mirror (= uploads to Drive) and appends status/SHARED.md.
"""
import argparse, hashlib, json, re, shutil, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
PJ = json.loads((ROOT / "project.json").read_text())
TZ = ZoneInfo(PJ.get("timezone") or "Europe/Prague")
DRIVE = Path(PJ.get("drive_path") or "")
SHARE = DRIVE / (PJ.get("drive_share_dir") or "share")
LOG = ROOT / "status" / "SHARED.md"
INTERNAL = re.compile(r"<!--\s*internal\s*-->.*?<!--\s*/internal\s*-->\n?", re.S | re.I)
FRONT = re.compile(r"\A---\n.*?\n---\n", re.S)
LOG_HEAD = ("# Shared with the client\n\nEvery file published to the Drive share folder "
            "(`scripts/drive-share.py`, `rules/client-data-privacy.md`). Newest last.\n\n"
            "| Date | Source | Drive file | Root commit |\n| :-- | :-- | :-- | :-- |\n")

def clean(text):
    removed = INTERNAL.findall(text)
    text = FRONT.sub("", text)
    text = INTERNAL.sub("", text)
    return text, removed

def cs_path(src):
    return src.parent / "cs" / src.name

def sha(src):
    return hashlib.sha256(clean(src.read_text())[0].encode()).hexdigest()[:16]

def stamped(cs):
    m = FRONT.match(cs.read_text())
    m = m and re.search(r"^source_sha:\s*(\S+)", m.group(0), re.M)
    return m.group(1) if m else None

def variants(src, lang):
    """(path, suffix) pairs to publish for one English source; errors as strings."""
    out, errs = [], []
    if src.parent.name == "cs":
        sys.exit(f"give the English source, not {src}")
    if lang in ("en", "both"):
        out.append((src, "-en" if lang == "both" else ""))
    if lang in ("cs", "both"):
        cs = cs_path(src)
        if not cs.is_file():
            errs.append(f"no Czech version {rel(cs)} (write it, then `stamp`)")
        elif stamped(cs) != sha(src):
            errs.append(f"{rel(cs)} is not stamped for the current English text (update it, then `stamp`)")
        else:
            out.append((cs, ""))
    return out, errs

def todos(text):
    return [l.strip() for l in text.splitlines() if "TODO" in l]

def commit():
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    return (r.stdout.strip() or "none") + (" +uncommitted" if dirty else "")

def rel(p):
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        sys.exit(f"refused: {p} is outside the project")

def publish(a):
    if not DRIVE.is_dir():
        sys.exit(f"Drive mirror not found: {DRIVE} (project.json drive_path)")
    if a.name and len(a.files) > 1:
        sys.exit("--name works with one file only")
    now = datetime.now(TZ)
    plan, bad = [], False
    for f in a.files:
        src = Path(f)
        if not src.is_file() or src.suffix != ".md":
            sys.exit(f"not a markdown file: {f}")
        vs, errs = variants(src, a.lang)
        for e in errs:
            print(f"REFUSED {rel(src)}: {e}")
            bad = True
        for v, suffix in vs:
            r = rel(v)
            text, removed = clean(v.read_text())
            t = todos(text)
            if t and not a.allow_todo:
                print(f"REFUSED {r}: {len(t)} TODO line(s), e.g. {t[0][:80]!r} (finish them or --allow-todo)")
                bad = True
                continue
            name = (a.name or src.stem) + suffix + "." + a.format
            plan.append((v, r, text, removed, SHARE / name))
    for src, r, text, removed, dst in plan:
        print(f"{'PUBLISH' if a.go else 'would publish'} {r} -> {dst} "
              f"({len(removed)} internal block(s) removed)")
    if bad:
        sys.exit(1)
    if not a.go:
        print("dry run: nothing written. Add --go after Lukas confirmed this exact publish (`rules/repos-and-releases.md`).")
        return
    SHARE.mkdir(parents=True, exist_ok=True)
    if not LOG.exists():
        LOG.write_text(LOG_HEAD)
    c = commit()
    for src, r, text, removed, dst in plan:
        tag = f"Verze {now.day}. {now.month}. {now.year}" if src.parent.name == "cs" else f"Version {now:%Y-%m-%d}"
        body = text.rstrip() + f"\n\n---\n\n_{tag}._\n"
        if a.format == "md":
            dst.write_text(body)
        else:
            with tempfile.TemporaryDirectory() as td:
                tmp = Path(td) / "in.md"
                tmp.write_text(body)
                out = Path(td) / dst.name
                cmd = ["pandoc", str(tmp), "-f", "gfm", "-o", str(out), "--resource-path", str(src.parent)]
                if a.format == "pdf":
                    cmd += ["--pdf-engine=" + (shutil.which("weasyprint") or shutil.which("wkhtmltopdf") or "pdflatex")]
                subprocess.run(cmd, check=True)
                shutil.copyfile(out, dst)
        with LOG.open("a") as fh:
            fh.write(f"| {now:%Y-%m-%d %H:%M} | `{r}` | `{dst.relative_to(DRIVE)}` | {c} |\n")
        print(f"done: {dst}")

def list_(a):
    if not SHARE.is_dir():
        print(f"share folder not created yet: {SHARE}")
        return
    last = {}
    if LOG.exists():
        for line in LOG.read_text().splitlines():
            m = re.match(r"\| ([\d-]+ [\d:]+) \| `(.+?)` \| `(.+?)` \|", line)
            if m:
                last[Path(m.group(3)).name] = (m.group(1), m.group(2))
    for p in sorted(SHARE.iterdir()):
        d, s = last.get(p.name, ("?", "not logged"))
        print(f"{p.name}  <- {s}  ({d})")

def stamp(a):
    for f in a.files:
        src = Path(f)
        cs = cs_path(src)
        if not cs.is_file():
            sys.exit(f"no Czech version {rel(cs)}")
        text = cs.read_text()
        line = f"source_sha: {sha(src)}"
        m = FRONT.match(text)
        if m:
            fm = re.sub(r"^source_sha:.*\n", "", m.group(0), flags=re.M)
            text = fm[:-4] + line + "\n---\n" + text[m.end():]
        else:
            text = f"---\nsource: {rel(src)}\n{line}\n---\n" + text
        cs.write_text(text)
        print(f"stamped {rel(cs)} ({line})")

def check(a):
    for f in a.files:
        text, removed = clean(Path(f).read_text())
        print(f"{f}: {len(removed)} internal block(s) removed, {len(todos(text))} TODO line(s)")
        for t in todos(text):
            print(f"  TODO: {t[:100]}")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("publish"); p.add_argument("files", nargs="+")
    p.add_argument("--lang", choices=["cs", "en", "both"], default="cs")
    p.add_argument("--format", choices=["docx", "pdf", "md"], default="docx")
    p.add_argument("--name"); p.add_argument("--allow-todo", action="store_true"); p.add_argument("--go", action="store_true")
    sp.add_parser("list")
    st = sp.add_parser("stamp"); st.add_argument("files", nargs="+")
    c = sp.add_parser("check"); c.add_argument("files", nargs="+")
    a = ap.parse_args()
    {"publish": publish, "list": list_, "check": check, "stamp": stamp}[a.cmd](a)

if __name__ == "__main__":
    main()
