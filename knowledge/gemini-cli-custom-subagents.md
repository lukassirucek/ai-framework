---
title: "Gemini CLI custom subagents"
retrieved: 2026-10-21
fresh_until: 2026-11-20
query: "geminicli.com subagents project path format frontmatter"
sources:
  - https://geminicli.com/docs/core/subagents/
tags: [gemini, subagents]
---

# Gemini CLI custom subagents

Source: geminicli.com/docs/core/subagents/ (via WebFetch, 2026-10-21).

- Custom subagents are Markdown files with YAML frontmatter; the body is the system prompt. Project: `.gemini/agents/*.md` (shared with team). User: `~/.gemini/agents/*.md`.
- Frontmatter: `name` (required, lowercase letters/numbers/hyphens/underscores), `description` (required, read by the main agent to decide delegation), `kind` (`local` default | `remote`), `tools` (optional list, wildcards; omitted = inherit all), `model` (optional, default `inherit`).
- Enabled by default at feature level; disable with `experimental.enableAgents: false` in settings.json; per-agent via `agents.overrides`.
- Not confirmed on the page: whether Gemini CLI reads `.agents/skills`.
