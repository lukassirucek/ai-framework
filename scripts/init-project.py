#!/usr/bin/env python3
"""Initialise a copied project folder for a new project (procedure: INIT.md).

A new project starts as a copy of an older one (rules, scripts, hooks, memory layout). This script
does the mechanical part; the questions and the rewriting of RULES/AGENTS/README are in INIT.md.

Subcommands (all that move or write default to a dry run; add --go to act):
  status                         show project.json and what still looks like the previous project
  configure --name N --slug S [--owner O] [--description D] [--subject-prefix P] [--root-remote URL]
            [--drive-path PATH] [--drive-folder-id ID] [--from PATH] [--go]
                                 write project.json (keeps leftover_patterns and other keys already there)
  archive --label L PATH... [--go]
                                 move each PATH into _to_delete/<L>/<PATH> (git-ignored); never deletes
  reset --label L [--keep-prompt-since YYYY-MM-DD] [--keep FILE...] [--go]
                                 archive the old project's history, handovers, .tmp, rule lists (recipients,
                                 mailboxes, repos, drives) and project memory into
                                 _to_delete/<L>/ and write fresh empty files: history/README.md stays,
                                 memory/HANDOVER.md, memory/{claude,gemini,shared}/MEMORY.md are recreated
                                 (index lines whose file is kept stay). With --keep-prompt-since, history
                                 entries from that date on are copied into the new week file first.
                                 --keep names memory files to keep (e.g. memory/shared/communication-style.md).
  leftovers                      grep text files for project.json leftover_patterns (exit 1 if found); skips
                                 project.json, project.local.json, memory/shared/project-origin.md,
                                 memory/handovers/ and leftover_scan_skip

Examples:
  python3 scripts/init-project.py configure --name Acme --slug acme --subject-prefix "[Acme]" --go
  python3 scripts/init-project.py archive --label old-project notes drafts archive --go
  python3 scripts/init-project.py reset --label old-project --keep-prompt-since 2026-12-06 --go
  python3 scripts/init-project.py leftovers

Side effects: writes project.json, moves files into _to_delete/, rewrites memory index files.
"""
import argparse, datetime as dt, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PJ = os.path.join(ROOT, "project.json")
TEXT_EXT = (".md", ".py", ".sh", ".json", ".txt", ".mjs", ".js", ".toml", ".yaml", ".yml")
SKIP_DIRS = {".git", "_to_delete", ".tmp", "code", "node_modules", "history", "knowledge", "__pycache__", "tools"}

# These name the old project on purpose: the patterns themselves, where the folder came from, and the dated
# archive of old handovers (a record like history/, never rewritten)
ALWAYS_SKIP = {"project.json", "project.local.json", "memory/shared/project-origin.md", "memory/handovers/"}

MEMORY_INDEX = "# Memory index — %s\n\nOne line per memory: `- [Title](file.md) — hook`. Keep ≤ 200 lines. Format: `../README.md`.\n\n"
HANDOVER = """# Handover
- id: none
- status: none

No handover yet. Write one with `python3 scripts/memory-handover.py write --from <tool> --to <tool> --summary "…" --next "…"`.
"""


def load():
    return json.load(open(PJ, encoding="utf-8")) if os.path.exists(PJ) else {}


def rel(p):
    return os.path.relpath(os.path.abspath(os.path.join(ROOT, p)), ROOT)


def move(src, label, go):
    s = os.path.join(ROOT, rel(src))
    if not os.path.lexists(s):
        print("skip (missing): %s" % rel(src)); return
    if rel(src).startswith(("_to_delete", "..")):
        sys.exit("refusing to archive %s" % src)
    d = os.path.join(ROOT, "_to_delete", label, rel(src))
    if os.path.lexists(d):
        d = d + ".dup-" + dt.datetime.now().strftime("%H%M%S")
    print("%s %s -> %s" % ("move" if go else "would move", rel(src), os.path.relpath(d, ROOT)))
    if go:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.move(s, d)


def cmd_configure(a):
    pj = load()
    for k, v in (("name", a.name), ("slug", a.slug), ("owner", a.owner), ("description", a.description),
                 ("status_subject_prefix", a.subject_prefix or ("[%s]" % a.name if a.name else None)),
                 ("root_remote", a.root_remote), ("drive_path", a.drive_path), ("drive_folder_id", a.drive_folder_id),
                 ("initialised_from", getattr(a, "from"))):
        if v:
            pj[k] = v
    pj.setdefault("timezone", "Europe/Prague")
    pj["initialised"] = dt.date.today().isoformat()
    pj.setdefault("leftover_patterns", [])
    pj.setdefault("leftover_scan_skip", [])
    out = json.dumps(pj, indent=2, ensure_ascii=False) + "\n"
    print(out if not a.go else "wrote project.json")
    if a.go:
        open(PJ, "w", encoding="utf-8").write(out)


def cmd_archive(a):
    for p in a.paths:
        move(p, a.label, a.go)
    if not a.go:
        print("dry run: add --go to move")


def cmd_reset(a):
    keep = {rel(k) for k in (a.keep or [])}
    hist = os.path.join(ROOT, "history")
    kept_entries = []
    if a.keep_prompt_since and os.path.isdir(hist):
        for f in sorted(os.listdir(hist)):
            if not f.startswith("prompts-"):
                continue
            text = open(os.path.join(hist, f), encoding="utf-8").read()
            parts = re.split(r"(?m)^(?=### \d{4}-\d{2}-\d{2} )", text)
            for part in parts[1:]:
                m = re.match(r"### (\d{4}-\d{2}-\d{2}) ", part)
                if m and m.group(1) >= a.keep_prompt_since:
                    kept_entries.append((f, parts[0].rstrip() + "\n", part.rstrip() + "\n"))
    for f in sorted(os.listdir(hist)) if os.path.isdir(hist) else []:
        if f.startswith("prompts-"):
            move(os.path.join("history", f), a.label, a.go)
    hand = os.path.join(ROOT, "memory", "handovers")
    for f in sorted(os.listdir(hand)) if os.path.isdir(hand) else []:
        if f != ".gitkeep":
            move(os.path.join("memory", "handovers", f), a.label, a.go)
    move("memory/HANDOVER.md", a.label, a.go)
    for tool in ("claude", "gemini", "shared"):
        d = os.path.join(ROOT, "memory", tool)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join("memory", tool, f)
            if f == "MEMORY.md" or rel(p) in keep:
                continue
            move(p, a.label, a.go)
    # the old project's recipients, mailboxes, watch list, repos, Drive folders, and the mail it already reported
    for old in ("rules/_system/lists.json", "rules/_system/state/inbox"):
        if os.path.exists(os.path.join(ROOT, old)):
            move(old, a.label, a.go)
    tmp = os.path.join(ROOT, ".tmp")
    for f in sorted(os.listdir(tmp)) if os.path.isdir(tmp) else []:
        move(os.path.join(".tmp", f), a.label, a.go)
    if not a.go:
        print("would keep memory: %s" % (", ".join(sorted(keep)) or "none"))
        print("would carry over %d history entries" % len(kept_entries))
        print("dry run: add --go to act"); return
    # fresh files
    open(os.path.join(ROOT, "memory", "HANDOVER.md"), "w", encoding="utf-8").write(HANDOVER)
    os.makedirs(hand, exist_ok=True); open(os.path.join(hand, ".gitkeep"), "a").close()
    for tool in ("claude", "gemini", "shared"):
        d = os.path.join(ROOT, "memory", tool); os.makedirs(d, exist_ok=True)
        idx = os.path.join(d, "MEMORY.md")
        old = open(idx, encoding="utf-8").read() if os.path.exists(idx) else ""
        lines = [l for l in old.splitlines() if l.startswith("- [") and
                 re.search(r"\]\(([^)]+)\)", l) and os.path.exists(os.path.join(d, re.search(r"\]\(([^)]+)\)", l).group(1)))]
        open(idx, "w", encoding="utf-8").write(MEMORY_INDEX % tool + "\n".join(lines) + ("\n" if lines else ""))
    os.makedirs(tmp, exist_ok=True)
    for f, hdr, part in kept_entries:
        path = os.path.join(hist, f)
        if not os.path.exists(path):
            open(path, "w", encoding="utf-8").write(hdr)
        open(path, "a", encoding="utf-8").write("\n" + part)
    print("reset done; carried over %d history entries" % len(kept_entries))


def text_files():
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            if f.endswith(TEXT_EXT):
                yield os.path.relpath(os.path.join(dp, f), ROOT)


def cmd_leftovers(a):
    pj = load(); pats = pj.get("leftover_patterns") or []
    skip = ALWAYS_SKIP | set(pj.get("leftover_scan_skip") or [])
    if not pats:
        print("no leftover_patterns in project.json"); return 0
    rx = re.compile("|".join(pats), re.I); hits = 0
    for f in sorted(text_files()):
        if f in skip or any(x.endswith("/") and f.startswith(x) for x in skip):
            continue
        try:
            for n, line in enumerate(open(os.path.join(ROOT, f), encoding="utf-8"), 1):
                if rx.search(line):
                    hits += 1; print("%s:%d: %s" % (f, n, line.strip()[:140]))
        except UnicodeDecodeError:
            pass
    print("leftovers: %d" % hits if hits else "leftovers: none")
    return 1 if hits else 0


def cmd_status(a):
    pj = load()
    print(json.dumps(pj, indent=2, ensure_ascii=False) if pj else "no project.json: run configure")
    arch = os.path.join(ROOT, "_to_delete")
    if os.path.isdir(arch):
        print("_to_delete/: %s" % ", ".join(sorted(os.listdir(arch))))
    git = subprocess.run(["git", "-C", ROOT, "remote", "-v"], capture_output=True, text=True)
    print("git remote: %s" % (git.stdout.split("\n")[0] if git.returncode == 0 and git.stdout else "none (not a repo or no remote)"))
    return cmd_leftovers(a)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("configure")
    for k in ("name", "slug", "owner", "description", "subject-prefix", "root-remote", "drive-path", "drive-folder-id", "from"):
        c.add_argument("--" + k)
    c.add_argument("--go", action="store_true")
    r = sub.add_parser("archive"); r.add_argument("--label", required=True); r.add_argument("paths", nargs="+"); r.add_argument("--go", action="store_true")
    s = sub.add_parser("reset"); s.add_argument("--label", required=True); s.add_argument("--keep-prompt-since")
    s.add_argument("--keep", nargs="*", help="memory files to keep"); s.add_argument("--go", action="store_true")
    sub.add_parser("leftovers"); sub.add_parser("status")
    a = p.parse_args()
    rc = {"configure": cmd_configure, "archive": cmd_archive, "reset": cmd_reset,
          "leftovers": cmd_leftovers, "status": cmd_status}[a.cmd](a)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
