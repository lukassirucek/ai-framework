# Where global skills write in this project

Rule: AGENTS.md invariant 7 and `rules/working-habits.md`. Every file made while working on the project stays inside this project folder, also when a global skill, plugin, subagent or connector produces it. When a skill names a default path, use the project path below instead. Read from the same place the skill would write to.

Enforced in Claude Code (CLI and desktop app) by `scripts/path-guard.py` (PreToolUse on Write/Edit) and the Bash sandbox. Gemini CLI, Antigravity and Claude desktop chat follow this file by rule.

| Skill default | In this project | Skills |
| :-- | :-- | :-- |
| `.agents/product-marketing.md`, `.claude/product-marketing.md` | `context/skill-context/product-marketing.md` | marketingskills (all read it; `product-marketing` writes it) |
| `.agents/<file>` or `.claude/<file>.md` (brand.md, design.md, media-list.md, listening-sources.md, …) | `context/skill-context/<file>` | marketingskills |
| `.agents/<folder>/…` (seo/, outbound/, loops/, voice/, brands/, advisors/) | `context/skill-context/<folder>/…` | marketingskills |
| `~/marketing-plans/…` | `docs/marketing-plans/…` | marketing-plan |
| `docs/superpowers/…` | unchanged (already in the project) | superpowers |
| Plan mode plans (`~/.claude/plans/`) | `docs/plans/` (`plansDirectory` in `.claude/settings.json`) | Claude Code |
| Scratch, temp files, downloads (`/tmp`, scratchpad, `~/Downloads`) | `.tmp/<topic>/` (git-ignored) | all |
| Memory | `memory/claude/`, `memory/gemini/`, `memory/shared/` (`rules/memory-handover.md`) | all |
| Anything else outside the project | the matching project folder (AGENTS.md repository map); ask if unclear | all |

Overlap: `context/skill-context/` is the skills' working copy. Findings and proposals still go to `docs/` (`rules/working-habits.md`); keep `product-marketing.md` consistent with `docs/brand.md`, `docs/marketing.md` and `docs/competition.md`, and cite them rather than inventing facts (`rules/working-habits.md`).

Exceptions, each with Lukas's OK: installing or updating tools and global skills (`~/.claude/skills`, npm, brew). Publishing outside the machine stays under `rules/repos-and-releases.md`.

New skill with another default path: add a row here in the same change.
