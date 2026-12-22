# memory

All project memory of Claude Code and Gemini CLI / Antigravity lives here, inside the project. Rules: `RULES.md` `rules/memory-handover.md`. The only memory kept outside is the vendors' online memory (e.g. claude.ai memory on Anthropic's servers).

```
memory/
  HANDOVER.md      latest handover between tools (autoloaded by CLAUDE.md and GEMINI.md)
  handovers/       archive of past handovers: <id>.md
  claude/          Claude Code auto memory (autoMemoryDirectory) — MEMORY.md index + topic files
  gemini/          Gemini / Antigravity memory — same format, written by Gemini by hand (save_memory disabled)
  shared/          facts both tools need — MEMORY.md index + topic files
```

## Format (identical for all three folders)
`MEMORY.md` = index, one line per memory, ≤ 200 lines: `- [Title](file.md) — one-line hook`.
Topic file frontmatter: `name`, `description`, `type` (user | feedback | project | reference), `source` (claude | gemini | lukas), `updated` (YYYY-MM-DD). Body: the fact, why it matters, how to apply. No secrets, no credentials.

## Handover (Claude ⇄ Gemini)
1. Sender: `python3 scripts/memory-handover.py write --from claude --to gemini --summary "…" --next "…" [--decision … --wip … --blocker … --note …]`. The previous handover is archived; `HANDOVER.md` is replaced with `status: pending`.
2. Receiver (session start): `HANDOVER.md` is already loaded; run `python3 scripts/memory-handover.py status --for gemini`, act on it, then `… ack --by gemini`.
3. Facts worth keeping beyond the handover go to `memory/<tool>/` or `memory/shared/`.

## Other memory-like files (different purpose)
`history/` — prompt history. `knowledge/` — persisted general research. `context/research/` — source material about the client, competitors and customers. `docs/` — findings, proposals, decisions. `status/` — tasks and blockers.

## Audit
`python3 scripts/memory-audit.py` finds memory stored outside the project (Claude default dir, `~/.gemini/GEMINI.md` added memories, `~/.gemini/tmp/*/memory`, Antigravity) and `--import` copies it in.
