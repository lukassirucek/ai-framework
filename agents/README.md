# Project agents

Eight worker roles in `team/<slug>/`:

| File | Content |
| :-- | :-- |
| `SOUL.md` | Frontmatter (name, role, description), drive, what it watches for, boundaries |
| `STYLE.md` | How it writes |
| `SKILL.md` | What it owns, procedure, handoffs |
| `MEMORY.md` | Reflections and one line per session (never overwrites the others) |

| Slug | Owns |
| :-- | :-- |
| `strategist` | `docs/business.md`, `docs/products.md`, `docs/market.md`, `docs/strategy.md` |
| `researcher` | `context/research/`, `docs/competition.md`, `docs/customers.md` |
| `tech-lead` | `docs/websites.md` (technical), technical decisions, the site template |
| `web-dev` | `code/<site>/` repos |
| `ux-visual-designer` | `docs/brand.md` (visual), design assets |
| `marketing-seo` | `docs/marketing.md`, messaging in `docs/brand.md`, site copy |
| `qa-tester` | `releases/qa/`, `releases/gate/`, the release gate |
| `devops-coordinator` | `status/`, hosting and DNS preparation, team scripts, release log |

Generated from these files by `python3 scripts/build-agent-adapters.py` (run outside the Bash sandbox: it writes `.claude/agents/`): `.claude/agents/`, `.gemini/agents/`, `.agents/skills/`. Never edit the generated ones.
Use: as a Claude subagent, as an Antigravity skill, or as a cmux tab (`scripts/agent.sh <slug>`). Model per role: `scripts/data/agent-models*.txt`. Squads: `scripts/data/squads.txt`. Every exchange is logged (`rules/prompt-history.md`).

## Simulation personas (`business/<slug>/`)
Fictional outside voices to pressure-test proposals. They read only their own files (plus `PROFILE.md`, or the full `SOURCE.md` on `[full-profile]`), stay in character, and every answer is a hypothesis, never a fact (`rules/working-habits.md`). Use as a Claude subagent only; no cmux tab, not in squads. Whoever asks logs the exchange (`rules/prompt-history.md`).

| Slug | Persona | Use for |
| :-- | :-- | :-- |
| `independent-brand-strategist` | Clara Lindqvist, fractional CBO (fictional), adapted from an earlier project 2026-12-06 | Pressure-testing positioning, brand architecture (company vs products vs microsites), naming, claims |

Adding a role: copy a folder, change the four files, add a line to `scripts/data/agent-models.txt` and `team-roster.txt`, run the generator and `scripts/check-rules.sh`.
