---
description: Start the agent team or a squad in cmux (profile probe, tabs, models)
---
Follow `agents/TEAM-STARTUP.md`. Argument: `$ARGUMENTS`. Empty -> `scripts/team-up.sh --probe`. A squad name from `scripts/data/squads.txt` (review, website, build, brand, release; several comma-separated) -> `scripts/team-up.sh --probe --squad <name>`. Anything else -> `scripts/team-up.sh --probe --only <names>`. Add `--replace` only if Lukas said restart, `--all` only if he asked for the full squad. Handle the cmux socket exactly as the runbook says. Then report profile, tab -> agent -> tool/model, and anything skipped or failed, in a few lines.
