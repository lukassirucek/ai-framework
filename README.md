# AI Framework

Lukas's reusable framework for AI-assisted projects: rules, scripts, hooks, memory, prompt history, agent team, marketing skills, release gate and status email, with no project content. Start a project: copy this folder (or clone it), then `/init-project` (`INIT.md`).

Git: `https://github.com/lukassirucek/ai-framework`. A project made from it gets its own private repo (it will hold research, prompt history and the client's internal information). The root repo holds rules, docs, research, memory and status. Each website lives in its own git repo under `code/` (ignored here).

```
code/  docs/  status/  context/(research/)  knowledge/  history/  memory/  scripts/
```

| File | Purpose |
| :-- | :-- |
| `OPERATING-GUIDE.md` | **Start here.** Say this → this happens |
| `AGENTS.md` | Project context for every AI tool |
| `RULES.md` | Mandatory rules: scripts, knowledge, history, memory, sites and outside actions, status email |
| `CLAUDE.md` / `GEMINI.md` | Tool-specific instructions (Claude Code; Antigravity and Gemini CLI) |
| `docs/` | Findings and proposals: business, products, customers, competition, market, brand, marketing, websites, strategy, decisions |
| `context/research/` | Source material with source and date |
| `code/README.md` | The site repos and how to clone them |
| `status/` | Board, blockers |
| `releases/` | Release procedure, log, QA reports and gate records |
| `agents/` | The eight project agents, marketing-skills map; `TEAM-STARTUP.md` for cmux |
| `SETUP.md` | First-run setup: status emails |
| `INIT.md` | How to initialise a new project from this framework |
| `context/skill-paths.md` | Where global skills write inside the project (RULES §D7) |
| `project.json` | Project name, owner, status-email prefix, Drive and git locations |
| `SCRIPTS.md` / `KNOWLEDGE.md` | Indexes of `scripts/` and `knowledge/` |
| `memory/` | Claude and Gemini project memory plus `HANDOVER.md` |
| `scripts/check-rules.sh` | Verifies the rules are followed |

Tools: Claude Code, Google Antigravity (`agy`), Gemini CLI, cmux.
