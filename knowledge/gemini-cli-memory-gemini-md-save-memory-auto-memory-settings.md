---
title: "Gemini CLI memory: GEMINI.md, save_memory, Auto Memory, settings"
retrieved: 2026-10-21
fresh_until: 2026-11-20
query: "Gemini CLI save_memory tool where stored GEMINI.md memory location configuration"
sources:
  - https://geminicli.com/docs/tools/memory
  - https://geminicli.com/docs/cli/gemini-md/
  - https://geminicli.com/docs/cli/auto-memory/
  - https://geminicli.com/docs/reference/configuration
tags: [gemini, memory]
---

# Gemini CLI memory: GEMINI.md, save_memory, Auto Memory, settings

Sources: geminicli.com docs pages (WebFetch 2026-10-21; answers extracted by the fetch tool, not full pages).

- Memory tool (`save_memory`): the agent routes each memory to one of three Markdown files: repository `GEMINI.md` files (team-shared), a "per-project private memory folder" (path not documented on the page), or `~/.gemini/GEMINI.md` (personal, cross-project). It edits them with `write_file` / `replace`. Stored facts are included in the hierarchical context for future sessions. Notice on the page: Gemini CLI was replaced by Antigravity for unpaid tier and Google One users as of 2026-06-18.
- Context loading: global `~/.gemini/GEMINI.md`; `GEMINI.md` in workspace dirs and parents; just-in-time scan of directories touched by tools, up to a trusted root. `/memory show` and `/memory reload` exist (no documented `add`). `@file.md` imports are supported by the "Memory import processor" (linked, not fetched).
- Settings (`settings.json`): `context.fileName` (string or list; default undefined), `context.includeDirectories`, `context.loadMemoryFromIncludeDirectories` (false), `context.discoveryMaxDirs` (200), `context.memoryBoundaryMarkers` ([".git"]), `context.importFormat`, `experimental.autoMemory` (false; restart required). No memory-directory setting is documented.
- Auto Memory (experimental, off by default): background review of past sessions drafts memory updates as `.patch` files and skills as SKILL.md; reviewed in an inbox (`/memory inbox`), nothing applied without approval. Inbox under `<projectMemoryDir>/.inbox/<kind>/` (exact location not documented). Transcripts read from `~/.gemini/tmp/<project>/chats/`. Global memory patches target `~/.gemini/GEMINI.md`. Enable: `"experimental": {"autoMemory": true}` in user or project `.gemini/settings.json`.
- `GEMINI_CLI_HOME`: root for user-level config/storage (default system home; CLI creates `.gemini` inside it). Shell history: `~/.gemini/tmp/<project_hash>/shell_history`.
- Not verified here: `tools.exclude` as the setting key to disable a tool (used in this repo's .gemini/settings.json from prior knowledge); Antigravity's own memory/knowledge stores (assumed under ~/.gemini/antigravity — report-only in memory-audit.py).
