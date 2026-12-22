"""Shared test helpers: puts engine/ on sys.path and builds a minimal valid project."""
import datetime
import json
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "engine"
PLUGIN = ENGINE.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

TODAY = datetime.date.today().isoformat()

CORE = """# RULES (core) - rules-standard 1.0
Precedence: AGENTS.md > guards > this file > rules/<module>.md.

## Session
- **R1** [C] Lead with the result; ask with the choice dialog when ambiguous.

## Hard stops
- **R2** [H:outbound] NEVER send or post without the user's explicit approval.

## Routing
| Task | Read |
|---|---|
| job posting, application, CV | rules/jobs.md |
"""

MODULE = """---
module: jobs
letter: F
load: on-demand
trigger: job posting, application, CV
budget: 80
---
- **F1** [M] Name each application company-date-role in snake case.
"""


def _meta_rule(home, module, level, enforcer, text_quote):
    return {"home": home, "module": module, "level": level, "enforcer": enforcer,
            "status": "active", "added": TODAY, "origin": "user chat",
            "quote": text_quote, "why": "test", "last_reviewed": TODAY,
            "replaced_by": None, "related": []}


def make_project(tmp):
    root = Path(tmp)
    (root / "rules" / "_system" / "tests").mkdir(parents=True)
    (root / "RULES.md").write_text(CORE, encoding="utf-8")
    (root / "rules" / "jobs.md").write_text(MODULE, encoding="utf-8")
    sysdir = root / "rules" / "_system"
    meta = {
        "standard": "1.0",
        "modules": {
            "core": {"letter": "R", "file": "RULES.md", "load": "always", "trigger": "", "budget": 40},
            "jobs": {"letter": "F", "file": "rules/jobs.md", "load": "on-demand",
                     "trigger": "job posting, application, CV", "budget": 80},
        },
        "rules": {
            "R1": _meta_rule("core", "core", "C", None, "lead with the result"),
            "R2": _meta_rule("core", "core", "H", "outbound", "nothing leaves without approval"),
            "F1": _meta_rule("jobs", "jobs", "M", None, "name each application"),
        },
    }
    guards = {"version": 1, "guards": [{
        "id": "outbound", "rule": "R2", "critical": True,
        "match": {"tool": "^send$"}, "decision": "ask",
        "message": "R2: outbound needs the user's explicit approval."}]}
    config = {"history_glob": "history/prompts-user-*.md", "session_start_commands": [],
              "standing_patterns": ["always", "never", "from now on", "going forward",
                                    "every time", "make it a rule", "add a rule",
                                    "vzdy", "nikdy", "od ted", "pokazde", "pravidlo"]}
    for name, obj in (("meta.json", meta), ("guards.json", guards),
                      ("checks.json", {"version": 1, "checks": []}), ("config.json", config)):
        (sysdir / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (sysdir / "CHANGELOG.md").write_text("", encoding="utf-8")
    cases = [{"name": "send asks", "event": "pre-tool", "tool": "send", "input": {}, "expect": "ask", "rule": "R2"},
             {"name": "read allowed", "event": "pre-tool", "tool": "Read", "input": {"file_path": "a.md"},
              "expect": "allow", "rule": "R2"}]
    (sysdir / "tests" / "guards.jsonl").write_text(
        "".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    return root
