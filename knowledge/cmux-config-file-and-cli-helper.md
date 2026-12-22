---
title: "cmux config file and CLI helper"
retrieved: 2026-10-21
fresh_until: 2026-11-20
query: "cmux terminal for AI coding agents manaflow configuration cmux.json workspaces"
sources:
  - https://skillselion.com/skills/manaflow-ai/cmux-skills/cmux-config
tags: [cmux, terminal]
---

# cmux config file and CLI helper

Source: skillselion.com cmux-config skill page (via WebFetch, 2026-10-21).

- Config file: `~/.config/cmux/cmux.json`, JSONC. App watches the file; saving applies changes without restart. Legacy `~/.config/cmux/settings.json` is fallback only.
- Schema: https://raw.githubusercontent.com/manaflow-ai/cmux/main/web/data/cmux.schema.json
- Sections: settings under `app`, `terminal`, `notifications`, `sidebar`, `browser`, `shortcuts`; structural config in `actions`, `ui.surfaceTabBar.buttons`, `ui.newWorkspace`, `commands`, `rightSidebar`, `vault`; workspace groups via `workspaceGroups` and `cmux workspace group` CLI/socket API.
- Helper: `cmux-settings path | get <a.b.c> | set <a.b.c> <json> | unset <a.b.c> | validate`.
- Not verified: workspace/layout/`commands` schemas, any per-project config.

Other result links: github.com/manaflow-ai/cmux (skills: cmux-cli, cmux-workspace, cmux-customization), github.com/multiagentcognition/cmux-agent-mcp.
