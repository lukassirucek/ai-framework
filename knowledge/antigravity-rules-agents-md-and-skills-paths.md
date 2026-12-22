---
title: "Antigravity rules, AGENTS.md and skills paths"
retrieved: 2026-10-21
fresh_until: 2026-11-20
query: "Google Antigravity workspace rules AGENTS.md GEMINI.md .agent/rules workflows skills configuration"
sources:
  - https://thepromptshelf.dev/blog/google-antigravity-agents-md-rules-guide-2026
tags: [antigravity, gemini, rules, skills]
---

# Antigravity rules, AGENTS.md and skills paths

Source: thepromptshelf.dev guide (via WebFetch, 2026-10-21) + verified against Antigravity built-in `agy-customizations` and `antigravity-guide` docs (2026-10-27).

- Antigravity reads both `AGENTS.md` and `GEMINI.md` as Directory-Based Rules. `AGENTS.md` support arrived in IDE 1.20.5; before that only `GEMINI.md`.
- Rule locations: global `~/.gemini/config/` (and `~/.gemini/GEMINI.md`); workspace folder `.agents/rules/` (also `.agent/`, `_agents/`, `_agent/`); directory/workspace root `GEMINI.md` and `AGENTS.md`.
- Precedence (highest to lowest): Workspace Project (`.agents/`, `AGENTS.md`, `GEMINI.md`) > Declared Configurations (`.agents/skills.json`, `.agents/plugins.json`) > Global Discovery (`~/.gemini/config/`) > Built-in Customizations > Global Declared Configurations. Rules are deduplicated by resolved file path.
- Limit: per-file rule limit is **24 KB (24,000 bytes)** after expanding `@[label](path)` includes; aggregate always-on/global rules budget is **20,000 tokens** (this repo keeps a stricter 12,000-character limit per rule file).Note: plain `@path` in `GEMINI.md` is rewritten to `@/abs/path` rather than inlined; `@[label](path)` is the inline include syntax.
- Skills (`SKILL.md`): workspace `.agents/skills/<skill-name>/SKILL.md` (loaded via progressive disclosure: name + description in system prompt, full `SKILL.md` read on demand); global `~/.gemini/config/skills/<skill-name>/`.
- Hooks: `.agents/hooks.json` supports `SessionStart`, `PreToolUse`, `PostToolUse`, `PreInvocation`, `PostInvocation`, `Stop` (JSON stdin/stdout contract, camelCase keys).
- CLI & surfaces: Antigravity CLI binary is `agy` (config `~/.gemini/antigravity-cli/settings.json`), alongside Antigravity IDE and Antigravity 2.0 desktop app. Per-conversation artifacts, scratch files, and transcripts live in `~/.gemini/antigravity/brain/<conversation-id>/`.

Other result links from the search: codelabs.developers.google.com/getting-started-with-antigravity-skills, petronellatech.com Antigravity setup guide 2026, agentpedia.codes/blog/antigravity-rules-examples.
