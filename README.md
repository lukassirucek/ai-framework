# AI Framework

Lukas's reusable framework for AI-assisted projects: rules, scripts, hooks, memory, prompt history, agent team, marketing skills, release gate and status email, with no project content.

## Start a new project (3 steps)
1. `git clone https://github.com/lukassirucek/ai-framework ~/Projects/<new> && rm -rf ~/Projects/<new>/.git`
2. Create an empty **private** GitHub repo for it (it will hold research, prompt history and the client's internal information).
3. Open the folder in Claude Code and run `/init-project` (or say "initialise this project"); it follows `INIT.md`, then `SETUP.md`.

## Repos
- Public framework: `https://github.com/lukassirucek/ai-framework` (clean copy, one commit per publish, made by `scripts/framework-public.py`).
- The framework's own private working copy keeps history, memory and status; projects made from the framework each have their own private repo. The root repo holds rules, docs, research, memory and status. Each website lives in its own git repo under `code/` (ignored here).

```
code/  docs/  status/  context/(research/)  knowledge/  history/  memory/  scripts/  plugins/
```

| File | Purpose |
| :-- | :-- |
| `OPERATING-GUIDE.md` | **Start here.** Say this → this happens |
| `AGENTS.md` | Project context for every AI tool |
| `RULES.md` | Rules core, always loaded: hard stops, checks, routing table to `rules/<module>.md` |
| `rules/` | Rule modules (scripts, knowledge, history, habits, memory, repos and releases, QA gate, privacy, status email, surfaces) and `rules/_system/` (guards, checks, registry) |
| `plugins/rules-standard/` | Rules engine: `rules.py` CLI, hooks, skill, rule packs; change rules only through it (start with its `USER-GUIDE.md`) |
| `CLAUDE.md` / `GEMINI.md` | Tool-specific instructions (Claude Code; Antigravity and Gemini CLI) |
| `docs/` | Findings and proposals: business, products, customers, competition, market, brand, marketing, websites, strategy, decisions |
| `context/research/` | Source material with source and date |
| `code/README.md` | The site repos and how to clone them |
| `status/` | Board, blockers |
| `releases/` | Release procedure, log, QA reports and gate records |
| `agents/` | The eight project agents, marketing-skills map; `TEAM-STARTUP.md` for cmux |
| `SETUP.md` | First-run setup: status emails |
| `INIT.md` | How to initialise a new project from this framework |
| `context/skill-paths.md` | Where global skills write inside the project (`rules/working-habits.md`) |
| `project.json` | Project name, owner, status-email prefix, Drive and git locations |
| `SCRIPTS.md` / `KNOWLEDGE.md` | Indexes of `scripts/` and `knowledge/` |
| `scripts/framework-public.py` | Builds the public framework copy (private words refused) |
| `memory/` | Claude and Gemini project memory plus `HANDOVER.md` |
| `scripts/check-rules.sh` | Verifies the rules are followed |

Tools: Claude Code, Google Antigravity (`agy`), Gemini CLI, cmux.
