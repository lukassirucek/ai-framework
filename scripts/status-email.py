#!/usr/bin/env python3
"""Status email helper (`rules/status-email.md`).

Purpose: read and validate the status-email config (context/status-email.md), build the subject,
and track the once-per-day send. It does not send mail; Claude sends through the Gmail connector.
Usage:   python3 scripts/status-email.py <show|check|subject|to|due|mark-sent|set> [options]
  show                      print the config
  check                     SessionStart hook: prints "SETUP PENDING" if the config file is missing (always exit 0)
  subject                   print "<status_subject_prefix> Status - YYYYMMDD" (prefix from project.json, today in its timezone)
  to                        print the confirmed recipients, one per line; exit 1 and print nothing if disabled or none
  due                       print "yes" if enabled and no status email was sent today, else "no"
  mark-sent                 record that today's status email was sent (.tmp/status-email-last-sent, git-ignored)
  set --to ADDR --confirmed enable and add ADDR to the recipients; --confirmed means both confirmations in SETUP.md were answered yes
  set --disable             disable (kept as an answered "no", so setup is not asked again); the recipients stay listed
Recipients: `rules.py recipients list|add|remove` (rules/_system/lists.json). A `recipient:` line in an old
context/status-email.md counts only until that list exists.
Example: python3 scripts/status-email.py subject
Side effects: `set` rewrites context/status-email.md and adds to the recipients list; `mark-sent` writes .tmp/status-email-last-sent.
"""
import json, re, subprocess, sys, argparse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "context" / "status-email.md"
LAST = ROOT / ".tmp" / "status-email-last-sent"
LISTS = ROOT / "rules" / "_system" / "lists.json"
RULES_PY = ROOT / "plugins" / "rules-standard" / "engine" / "rules.py"
PJ = json.loads((ROOT / "project.json").read_text()) if (ROOT / "project.json").exists() else {}
PREFIX = PJ.get("status_subject_prefix") or "[%s]" % PJ.get("name", "Project")
TZ = ZoneInfo(PJ.get("timezone") or "Europe/Prague")
OWNER = PJ.get("owner") or "the owner"
ADDR = re.compile(r"^[^@\s,;<>()\"']+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

def today():
    return datetime.now(TZ).strftime("%Y%m%d")

def read():
    cfg = {}
    if CFG.exists():
        for line in CFG.read_text().splitlines():
            m = re.match(r"^(enabled|recipient|confirmed_on):\s*(.*)$", line)
            if m:
                cfg[m.group(1)] = m.group(2).strip()
    return cfg

def recipients(cfg):
    listed = None
    if LISTS.exists():
        try:
            listed = json.loads(LISTS.read_text()).get("recipients")
        except (ValueError, AttributeError):
            sys.exit(f"error: {LISTS.relative_to(ROOT)} is damaged; no status email until it is fixed")
    if listed is None:                       # no list yet: an older project's single recipient
        listed = [cfg.get("recipient", "")]
    return [r for r in listed if isinstance(r, str) and ADDR.match(r)]

def active(cfg):
    return cfg.get("enabled") == "yes" and bool(recipients(cfg))

def write(enabled, confirmed_on):
    CFG.parent.mkdir(exist_ok=True)
    CFG.write_text(
        "# Status email config\n\n"
        "Rules: `RULES.md` `rules/status-email.md`. Set up by `SETUP.md`; change only through `scripts/status-email.py set` after the two confirmations in `SETUP.md`. Recipients: `rules.py recipients list`.\n\n"
        f"enabled: {enabled}\nconfirmed_on: {confirmed_on}\n")

def add(address):
    """Through the rules engine, the only writer of the list."""
    r = subprocess.run([sys.executable, str(RULES_PY), "recipients", "add", address, "--confirmed", "--root", str(ROOT)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"error: recipient not saved: {r.stderr.strip()}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["show", "check", "subject", "to", "due", "mark-sent", "set"])
    p.add_argument("--to")
    p.add_argument("--confirmed", action="store_true")
    p.add_argument("--disable", action="store_true")
    a = p.parse_args()
    cfg = read()
    if a.cmd == "check":
        if not CFG.exists():
            print("SETUP PENDING: context/status-email.md is missing. Run SETUP.md (ask " + OWNER + " about status emails) before other work.")
    elif a.cmd == "show":
        print(CFG.read_text() if CFG.exists() else "not configured")
        print("recipients: " + (", ".join(recipients(cfg)) or "none"))
    elif a.cmd == "subject":
        print(f"{PREFIX} Status - {today()}")
    elif a.cmd == "to":
        if not active(cfg):
            sys.exit(1)
        print("\n".join(recipients(cfg)))
    elif a.cmd == "due":
        sent = LAST.read_text().strip() if LAST.exists() else ""
        print("yes" if active(cfg) and sent != today() else "no")
    elif a.cmd == "mark-sent":
        LAST.parent.mkdir(exist_ok=True)
        LAST.write_text(today() + "\n")
        print("marked", today())
    elif a.cmd == "set":
        if a.disable:
            write("no", datetime.now(TZ).strftime("%Y-%m-%d"))
            print("status emails disabled")
            return
        if not a.to or not ADDR.match(a.to):
            sys.exit("error: --to must be one valid email address")
        if not a.confirmed:
            sys.exit("error: refused without --confirmed (both confirmations in SETUP.md must be answered yes)")
        old = cfg.get("recipient", "-").lower()
        add(a.to)
        if ADDR.match(old) and old != a.to.lower():      # may be a copied project's address: never carried over
            print("note: the old single recipient", old, "is dropped; add it again if it should stay")
        write("yes", datetime.now(TZ).strftime("%Y-%m-%d"))
        print("status emails enabled ->", ", ".join(recipients(read())))

main()
