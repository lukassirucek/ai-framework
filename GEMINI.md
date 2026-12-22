# Gemini / Antigravity specifics

@memory/HANDOVER.md
@memory/shared/MEMORY.md
@memory/gemini/MEMORY.md
@memory/claude/MEMORY.md

Shared project context is in `AGENTS.md`; mandatory rules are in `RULES.md`. Gemini CLI loads both via `.gemini/settings.json` → `context.fileName`; Antigravity (`agy` CLI, IDE, App) reads `AGENTS.md` and `GEMINI.md` natively and gets `RULES.md` through the generated rule `.agents/rules/00-RULES.md` (written by the rules plugin on every rule change). `RULES.md` is only the core: read the `rules/<module>.md` its routing table names for your task. Do not duplicate them here.

**Read `RULES.md` first on every session and prompt.** In short: check `SCRIPTS.md` before writing any script and register new ones; check `KNOWLEDGE.md` and `context/research/` before any web search and persist results; nothing leaves the machine without Lukas's OK; log everything (below).

- **No hooks outside Claude Code.** Log by hand: close every turn with `python3 scripts/prompt-log.py summarize --who user --prompt "<the prompt verbatim>" --summary "…" --model "<exact model id>"` (creates the entry), and log agent exchanges with `prompt-log.py exchange …`. The release gate hook does not run either: run `python3 scripts/release-gate.py verify <component>` yourself before any deploy (`rules/qa-gate.md`).
- **Working in parallel with Claude:** different site or branch, never the same branch. `git -C code/<site> status` first; site work starts with `pull --ff-only` and a branch `gemini/<topic>` (`rules/repos-and-releases.md`). Cross-tool work goes through a handover.
- **Memory lives in the project (`memory/`), never in `~/.gemini`.** Do NOT use `save_memory` (excluded in `.gemini/settings.json`) or Auto Memory, and do not edit `~/.gemini/GEMINI.md`. (`~/.gemini/antigravity/brain/<id>/` is ephemeral session state.) Write topic files in `memory/gemini/` (frontmatter: name, description, type, source, updated) and one line in `memory/gemini/MEMORY.md`; shared facts go to `memory/shared/`. In Antigravity, `@path` imports are resolved to paths, not inlined, so read the four memory files above at session start.
- **Handover to/from Claude:** `python3 scripts/memory-handover.py status --for gemini` at session start; if pending, act on it and run `… ack --by gemini`. When switching or ending a work block: `… write --from gemini --to claude --summary "…" --next "…"`.
- **Roles:** Gemini CLI subagents in `.gemini/agents/`, Antigravity skills in `.agents/skills/` (both generated). A cmux tab started with `scripts/agent.sh <slug>` already adopts its role.
- **Rules plugin** `plugins/rules-standard/` is installed: its hooks are wired in `.gemini/settings.json` and `.agents/hooks.json` (guards before tool calls, the prompt-history check at the end of a turn). Change a rule only with `python3 plugins/rules-standard/engine/rules.py add|edit|retire …`; never edit `RULES.md`, `rules/` or the mirrors by hand. Never push to the `framework` remote.
- **Public repo:** never push to the remote `framework` yourself; publishing goes through `scripts/framework-public.py` (Lukas).
- Keep rule files under 12,000 characters. Never commit or push unless asked. Never read `.env*`, `.ftp.env` or `secrets/`.
- Be short and direct. Ask Lukas when ambiguous (`ask_question` in Antigravity).
