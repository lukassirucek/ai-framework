@RULES.md
@AGENTS.md
@memory/HANDOVER.md
@memory/shared/MEMORY.md
@memory/gemini/MEMORY.md

## Claude Code specifics
- **Autoload:** `RULES.md` and `AGENTS.md` are imported above, so they apply to every session and prompt. Hooks in `.claude/settings.json`: `UserPromptSubmit` logs Lukas's prompts; `PostToolUse` (Task/Agent/SendMessage) and `SubagentStop` log delegations in full (RULES §C8); `PostToolUse` (WebFetch) saves pages to `knowledge/` (RULES §B6); `PreToolUse` (Bash) runs the release gate and the QA delete guard (RULES §F4, §F10); `SessionStart` reports handovers and pending setup, and keeps the sites' pre-push hooks installed.
- **Index files (read on demand, not imported):** `OPERATING-GUIDE.md` (how each workflow runs), `docs/`, `context/research/`, `status/`, `SCRIPTS.md` (check before writing any script), `KNOWLEDGE.md` (check before any web search), `history/` (`python3 scripts/prompt-log.py show`), `memory/`, `INIT.md`.
- **Memory lives in the project:** `autoMemoryDirectory` is `memory/claude` (`.claude/settings.json`). Use `memory/claude/` at the project root as the auto memory directory. Do not use the default `~/.claude/projects/...` memory path (known issue: the system prompt may still name the default path; this line overrides it). Shared facts go to `memory/shared/`. Do not set `memory:` in subagent frontmatter.
- **Handover to/from Gemini:** `HANDOVER.md` is imported above; the SessionStart hook reports if one is pending for you. Act on it, then `python3 scripts/memory-handover.py ack --by claude`. When switching tools or ending a work block: `python3 scripts/memory-handover.py write --from claude --to gemini --summary "…" --next "…"`. Details: `memory/README.md`.
- **End of every turn:** `python3 scripts/prompt-log.py summarize --who user --prompt "<the prompt verbatim>" --summary "<max 2 lines>" --model "<your exact model id>"` (RULES §C5), then the status-email check (RULES §G4). In project threads and remote sessions the hook may not fire: `--prompt` creates the entry.
- **Site repos:** `code/*` are separate git repos, ignored by the root repo (RULES §F1). Use `git -C code/<site>`. Before editing: clean tree, `pull --ff-only`, short branch (RULES §F2). Keep your shell in the project root.
- **Subagents** live in `.claude/agents/` (generated from `agents/team/`). Run a role as the main session with `scripts/agent.sh <slug>`. Delegate only when Lukas asks for it or names a role.
- **Team startup (cmux):** when Lukas says "start the team", "restart the team", "start the review/website/build/brand/release team", "start <role>" or "team status", read `agents/TEAM-STARTUP.md` and run what it says (`/start-team`, `/team-mode`). If cmux's socket is blocked, ask for the `!` prefix instead of improvising.
- **Sandbox:** Bash cannot write inside `.claude/` (settings, commands, agents). Edit those files with the Edit/Write tools; `build-agent-adapters.py` runs outside the sandbox.
- **Slash commands:** `/standup`, `/release-check <site>`, `/start-team [squad|roles]`, `/team-mode <status|normal|no-argon|probe>`, `/setup`, `/status`, `/init-project`. Definitions in `.claude/commands/`.
- **Setup:** the SessionStart hook prints `SETUP PENDING` until `SETUP.md` is done. `/status` sends today's status email now.
- Prefer small diffs; never commit or push unless asked; never read `.env*`, `.ftp.env` or `secrets/` (denied in `.claude/settings.json`).
- When asked for a plan or a decision, answer in the shortest form that is complete; use AskUserQuestion when ambiguous.
