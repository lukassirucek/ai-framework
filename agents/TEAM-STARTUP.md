# Team startup runbook (cmux)

Source of truth for "start the team"; `/start-team` and `/team-mode` run it. Copied from versever on 2026-12-06.

## Requirements
- Run inside cmux (`$CMUX_WORKSPACE_ID` set); `cmux`, `claude` and `agy` on PATH. The coordinator tab must be titled `Coordinator` for replies.
- The root must be a git repo (profile state is in `.git/agent-profile`).
- `.claude/settings.json` allows the socket `~/.local/state/cmux/cmux.sock`. If it fails with "cannot reach cmux socket", ask Lukas to run the command with the `!` prefix. No other workarounds.

## Phrase → action
| Lukas says | Run |
| :-- | :-- |
| "start the team" | `scripts/team-up.sh --probe` |
| "restart the team" | handover, then `scripts/team-up.sh --replace --probe` (closes running sessions) |
| "Argon is gone" / "Argon is back" | handover, then `scripts/team-mode.sh set no-argon --apply` / `set normal --apply` |
| "start the review / website / build / brand / release team" | `scripts/team-up.sh --probe --squad <name>` (`--all` adds on-demand members) |
| "start <role>" | `scripts/team-up.sh --only <tab title or slug>` |
| "team status" | `scripts/team-mode.sh status` and `cmux list-pane-surfaces` |
| "tell <role> to …" | `scripts/dispatch.sh <tab or slug> "<task>"` (logs the message) |

## Tabs, models, squads
Tabs: `scripts/data/team-roster.txt`. Models: `agent-models.txt` (normal) and `agent-models.no-argon.txt`. Squads: `squads.txt` (`team-up.sh --squads`); the first slug is the lead.
- normal: Opus = strategist, tech-lead, qa-tester · Gemini 4 Argon = web-dev, devops-coordinator · Sonnet = researcher, ux-visual-designer, marketing-seo.
- no-argon: web-dev on Sonnet; devops-coordinator on Gemini Flash.
- One Claude pool is shared by all Claude tabs: prefer one squad at a time, about three Claude tabs at once.

## Working rules
The coordinator sends a task to the squad lead; the lead splits it; members report to the lead. Builders on a site use separate branches (`rules/repos-and-releases.md`); two tools never share a branch or a working folder at the same time. If two roles must work in the same repo in parallel, use `git worktree` folders under `.tmp/worktrees/`. Releases end with `qa-tester` (`rules/qa-gate.md`). Antigravity tabs have no Claude hooks: they log by hand and run `release-gate.py verify` themselves.

## After starting, report to Lukas
Profile and why; tab → agent → tool/model; skipped or failed tabs; anything he must do.

## Troubleshooting
Model rejected: run `agy models`, fix `scripts/data/agent-models*.txt`, regenerate. Claude tab: `/model`. Antigravity quota: `/usage`. Probe wrong: `scripts/team-mode.sh set <profile>`.
