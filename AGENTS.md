# AI Framework — project context (shared by Claude Code, Gemini CLI, Antigravity)

Single source of project context. `CLAUDE.md` and `GEMINI.md` import or complement it. Keep it under 12,000 characters.

## What this project is
**AI Framework**: Lukas's reusable setup for AI-assisted projects (rules, scripts, hooks, memory, prompt history, agent team, marketing skills, release gate, status email). It holds no project content. To start a project: copy this folder (or clone `https://github.com/lukassirucek/ai-framework`), then run `/init-project` (`INIT.md`). Init rewrites this section with the project's goal, client, sites and starting material.

Placeholders used until init: **the client** = whoever the project is for; **the site language** = default Czech (RULES §F7).

Owner: **Lukas** (senior product leader, technical, can code). Communicate short, direct, no filler.

## Hard invariants (override everything else)
1. Nothing leaves the machine without Lukas's OK for that one action: no push, deploy, upload, DNS change, email or message to the client, its customers or anyone else (RULES §F3). Only exception: the status email (§G).
2. No commit or push in any repo unless Lukas asks.
3. No credentials, keys or secrets in files, prompts or logs. Never open `.env*`, `.ftp.env` or `secrets/`.
4. The client's confidential information and customers' personal data stay private (RULES §F5–F6).
5. No invented facts in anything written for the client or published: customers, references, prices, numbers, quotes (RULES §D6).
6. No production deploy of a site without a `qa-tester` PASS on that commit (RULES §F4).
7. Everything made while working on this project is written inside this project folder, also by global skills, plugins and subagents: scratch in `.tmp/`, skills' default paths remapped by `context/skill-paths.md` (RULES §D7).

## Repository map (root repo)
| Path | Purpose |
| :-- | :-- |
| `code/` | One git repo per website, ignored by the root repo (`code/README.md`) |
| `docs/` | Findings and proposals: `business.md`, `products.md`, `customers.md`, `competition.md`, `market.md`, `brand.md`, `marketing.md`, `websites.md`, `strategy.md`, `decisions.md` |
| `context/research/` | Source material: research copies, site captures, competitor pages (`context/research/README.md`) |
| `status/` | `BOARD.md` (tasks), `BLOCKERS.md`, `SHARED.md` (what went to Drive for the client) |
| `releases/` | Release procedure, `RELEASE-LOG.md`, QA reports (`qa/`), gate records (`gate/`) |
| `agents/` | `team/<slug>/` (SOUL, STYLE, SKILL, MEMORY), `README.md`, `TEAM-STARTUP.md` |
| `context/` | `SOURCES.md` (where things live), website playbook, status-email config |
| `knowledge/` `KNOWLEDGE.md` | Persisted general research (web standards, hosting, SEO) and its index |
| `history/` | Prompt history per actor per week |
| `memory/` | Claude and Gemini project memory plus `HANDOVER.md` |
| `scripts/` `SCRIPTS.md` | Helper scripts and their catalogue |
| `project.json` | Project name, owner, status-email prefix, Drive and git locations; read by scripts |
| `INIT.md` | How to initialise a new project from this framework |
| `.tmp/` `_to_delete/` | Scratch; files Lukas will delete (both git-ignored) |

## Project agents (8 workers + 1 simulation persona)
`strategist` (business, products, market, strategy) · `researcher` (research, competition, customers) · `tech-lead` (site architecture, template, security, decisions) · `web-dev` (site repos) · `ux-visual-designer` (brand visuals, design) · `marketing-seo` (messaging, site copy, SEO) · `qa-tester` (release gate) · `devops-coordinator` (status, hosting and DNS preparation, coordination). Simulation persona: `independent-brand-strategist` (Clara Lindqvist, fictional brand advisor in `agents/business/`; pressure-tests positioning and brand architecture, output is hypothesis only).
Canonical definition: `agents/team/<slug>/`. Wrappers in `.claude/agents/`, `.gemini/agents/`, `.agents/skills/` are generated: edit the canonical files, then run `python3 scripts/build-agent-adapters.py`. Sites use Lukas's Python + YAML template (`code/README.md`). Init keeps, trims or replaces the team.

## Working agreement
- Read order for a new session: `RULES.md` → this file → `memory/HANDOVER.md` → `status/BOARD.md` → your agent's `SKILL.md`.
- Stay in your owned paths; leave a board note before touching another agent's area.
- Claude and Gemini can work at the same time on different sites or branches. Never two tools on the same branch; hand over instead (RULES §E4).
- Before touching a site: clean tree, `pull --ff-only`, new branch (RULES §F2).
- Docs in English; site copy in the site language first (RULES §F7).

## Tools
Claude Code (`CLAUDE.md`, hooks in `.claude/settings.json`, slash commands `/standup`, `/release-check`, `/start-team`, `/team-mode`, `/setup`, `/status`, `/init-project`), cmux as the terminal (one tab per role, `agents/TEAM-STARTUP.md`), Google Antigravity (`agy`; reads `AGENTS.md`, `GEMINI.md`, `.agents/rules/00-RULES.md`, `.agents/skills/`), Gemini CLI (`.gemini/`). Google Drive (project folder, mirrored locally), Docs, Gmail and Calendar connectors through Claude when Lukas asks; drafts only, nothing sent without his OK (RULES §F3).
Marketing skills (coreyhaines31/marketingskills): use them whenever a task fits; map and rules in `agents/MARKETING-SKILLS.md`, shared context `context/skill-context/product-marketing.md` (RULES §D7, `context/skill-paths.md`).
