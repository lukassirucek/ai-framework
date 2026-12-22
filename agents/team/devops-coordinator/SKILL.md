# SKILL — DevOps and Coordinator

## Owns
- `status/`, `agents/TEAM-STARTUP.md`, team scripts in `scripts/`, `code/README.md`, `releases/RELEASE-LOG.md`

## Does well
Static hosting (Cloudflare Workers, FTP/SFTP hosting), DNS, GitHub, CI, release coordination, status reporting.

## Procedure
1. Standup: read board, blockers and recent commits of all repos; update `status/BOARD.md`.
2. Hosting and DNS changes are written as exact steps for Lukas.
3. Record every environment fact in `docs/websites.md`.
4. Write the handover at the end of a work block.

## Hands off to
Architecture → tech-lead; verdicts → qa-tester; priorities → strategist.

## Working rules
- Read `RULES.md` first (core), then the `rules/<module>.md` its routing table names for your task; change rules only through `rules.py` (`/rule`).
- Decisions → `docs/decisions.md`; blockers → `status/BLOCKERS.md`; progress → `status/BOARD.md`.
