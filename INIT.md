# INIT — initialise a new project from the AI Framework

How to turn a copy of this folder into a new project with the same rules, scripts, hooks, memory, history and status emails. Run it with `/init-project` (Claude Code) or by saying "initialise this project". The agent asks the questions in step 1, then does steps 2 to 9. Each init writes its log to `history/init-log.md` (private).

Lessons from earlier projects are built in (checklist at the end).

## 0. Before you start (Lukas)
1. Copy the framework: `git clone https://github.com/lukassirucek/ai-framework ~/Projects/<new>` (or `cp -R` a recent project folder). Leave out `.git` (`rm -rf ~/Projects/<new>/.git`), or the new project inherits the old history.
2. Create an empty private GitHub repo for the root (e.g. `<new>-project`), and the Drive folder if the project has one.
3. Open `~/Projects/<new>` in Claude Code and say "initialise this project" or `/init-project`.

The SessionStart hook will report the old project's pending handover and status-email config. Ignore both: step 4 archives them.

## 1. Questions (choice dialog; free text only where needed)
| # | Question | Goes to |
| :-- | :-- | :-- |
| 1 | Project name, slug, one-line description | `project.json`, README, AGENTS |
| 2 | Which folder was copied (source project)? Check it yourself first: `README.md`, `project.json` and the folder list tell which project it was. The source may not be the one Lukas remembers. | archive label, leftover patterns |
| 3 | Root git remote; Drive folder path and id | `project.json`, `context/SOURCES.md` |
| 4 | Will the project build websites or apps? Then `code/` holds one git repo each, ignored by the root | RULES §F, `code/README.md`, `.gitignore` |
| 5 | Agent team (roles in cmux) and QA release gate? Which roles fit this project? (default: the 8 roles in `agents/team/`) | `agents/team/`, `scripts/data/*`, `releases/`, `scripts/release-gate.py` |
| 5b | How will sites be built? (default: the Python + YAML template, `code/README.md`) | `code/README.md`, `docs/decisions.md` |
| 6 | What counts as confidential or personal data here, and what must never leave the machine | RULES §F, AGENTS hard invariants |
| 7 | Old content: move to `_to_delete/<label>/` (default) or delete | step 3 |
| 8 | Source material to copy in now (Drive docs, step 5c) or later | `context/research/`, `context/SOURCES.md` |
| 9 | Status emails: yes/no; the address is asked and confirmed twice in `SETUP.md`, never copied from the old project | `context/status-email.md` |

## 2. Configure
```
python3 scripts/init-project.py configure --name "<Name>" --slug <slug> --owner Lukas \
  --description "<one line>" --subject-prefix "[<Name>]" --root-remote <url> \
  --drive-path "<local Drive path>" --drive-folder-id <id> --from <source path> --go
```
Then edit `leftover_patterns` in `project.json`. Use words that only the old project used (old project name, old domains, old folder names, old email subject prefix). Keep the previous patterns too, so leftovers from the grandparent project are caught as well.

## 3. Archive the old project's content (never delete)
1. List every top-level folder and file and sort each into one of three groups. **Infrastructure** stays: rules, scripts, hooks, memory layout, generic knowledge. **Old project content** goes. **Unsure** is asked about.
2. Dry run, then move:
   `python3 scripts/init-project.py archive --label <old-slug> <paths…>` → check → add `--go`.
3. Old content usually includes the domain folders (jobs, companies, docs, releases, agents, status), the old project's `code/*` repos (they may hold secrets such as `.ftp.env`; `_to_delete/` is git-ignored), the old `context/` files (but keep the generic playbooks), project-specific scripts and slash commands, project-specific knowledge entries, and the old root docs (README, AGENTS, CLAUDE, GEMINI, RULES, SETUP, OPERATING-GUIDE, SCRIPTS).
4. **Sandbox:** Bash cannot write or move anything inside `.claude/`. Do not pass `.claude/...` paths to the script. Move old slash commands with `mv` run outside the sandbox (it needs Lukas's approval) into `_to_delete/<label>/dot-claude/commands/`, and edit `.claude/settings.json` and `.claude/commands/*` with the Edit/Write tools.

## 4. Reset history, memory, handovers, scratch
```
python3 scripts/init-project.py reset --label <old-slug> --keep-prompt-since <today> \
  --keep memory/shared/communication-style.md memory/shared/knowledge-storage.md \
         memory/claude/feedback-files-inside-project.md memory/claude/feedback-prompt-log-hook.md \
         memory/gemini/antigravity-setup.md
```
Dry run first, then `--go`. This keeps the general facts about Lukas and the tools, and carries today's prompts into the new history. Everything else goes to `_to_delete/<label>/`. Then add `memory/shared/project-origin.md` (where the folder came from, the stage, where the old content is) with its index line.

## 5. Bring in the newest shared infrastructure
Compare the shared scripts across the sister projects (`wc -l`, `md5`, `diff`) and take the newest version of each. On 2026-12-06 that meant:
| Script | Take from | Why |
| :-- | :-- | :-- |
| `prompt-log.py` | investassist, then owner from `project.json` | `summarize --prompt` logs on surfaces without hooks; agent logging; IBAN/card redaction |
| `knowledge-add.py`, `knowledge-find.py` | versever | file locking, atomic writes, damaged-index guard |
| `check-rules.sh` | this folder (generalised) | optional team/gate checks, leftovers via `project.json` |
| `status-email.py` | this folder | subject prefix and timezone from `project.json` |
| `init-project.py` | this folder | this procedure |
| `memory-handover.py`, `memory-audit.py`, `webfetch-save.py`, `sync-agent-rules.sh` | any (identical) | |
| `check-site-consent.mjs` | cv (URL now required) | only for projects with websites |
| `release-gate.py` | this folder (components from `scripts/data/release-components.json`) | gate per site; deploy commands, production branch and uploads are data, not code |
| `test-release-gate.py`, `qa-guard.py`, `test-qa-guard.py` | this folder / versever | run both tests after any change |
| `build-agent-adapters.py`, `agent.sh`, `team-up.sh`, `team-mode.sh`, `dispatch.sh` | versever | agent team in cmux; data in `scripts/data/` (models, rosters, squads) |
Copy generic knowledge entries the new project can use, such as web standards, hosting, SEO and consent from versever. Add their `KNOWLEDGE.md` lines and leave out product-specific ones.

## 5b. Agent team and release gate (when the project has them)
1. Copy `agents/` (README, TEAM-STARTUP, `team/<slug>/` with SOUL, STYLE, SKILL, MEMORY) and rewrite each role for the new project: drive, what it watches for, owned paths, procedure, hand-offs. Empty every `MEMORY.md` episodic log.
2. `scripts/data/`: `agent-models.txt` (+ `.no-argon`), `team-roster.txt` (+ `.no-argon`), `squads.txt`, `release-components.json` (one entry per site: repo, production branch, deploy commands), `release-checks.json`.
3. `releases/README.md` (components, checklist), empty `RELEASE-LOG.md`, `releases/qa/` and `releases/gate/` with `.gitkeep`.
4. `python3 scripts/build-agent-adapters.py` outside the sandbox (it writes `.claude/agents/`), then `python3 scripts/test-release-gate.py` (outside the sandbox for the git record flow) and `python3 scripts/test-qa-guard.py`.
5. `.claude/settings.json` needs `PreToolUse` (matcher `Bash`) → `release-gate.py hook`, SessionStart → `release-gate.py install --quiet`, and `sandbox.network.allowUnixSockets` for the cmux socket. Claude's auto mode may refuse to add the PreToolUse hook itself (it did on 2026-12-06): then Lukas adds it.
6. RULES §F: release gate, verdicts, QA deletes (F4, F9, F10 here); AGENTS: agent list and the gate invariant; CLAUDE/GEMINI: subagents, team startup, gate without hooks; slash commands `/standup`, `/release-check`, `/start-team`, `/team-mode`.

## 5c. Source material
Export Google Docs with the Drive connector (`download_file_content`, `exportMimeType` `text/markdown`). Save each as `context/research/<name>.md`: frontmatter (title, source URL, retrieved, fresh_until, language, status "leads to verify"), `## Summary`, then `## Full content (verbatim)`. Read the file before saving it.

## 6. Rewrite the root files for the new project
- `RULES.md`: sections A to E and G stay (subject prefix in G1). Rewrite §F for the project's own risks: repos, branches, outside actions, confidentiality, personal data, languages, secrets. Keep it under 12,000 characters.
- `AGENTS.md`: what the project is, deliverables table, hard invariants, repository map, working agreement, tools. Unknown facts become `TODO: confirm`. Keep it under 12,000 characters.
- `CLAUDE.md`: imports (`@RULES.md`, `@AGENTS.md`, `@memory/HANDOVER.md`, `@memory/shared/MEMORY.md`, `@memory/gemini/MEMORY.md`), hooks, memory path, end-of-turn line with `--prompt`, repos, sandbox note, slash commands.
- `GEMINI.md`, `README.md`, `OPERATING-GUIDE.md` (say this → this happens), `SETUP.md`, `SCRIPTS.md`, `KNOWLEDGE.md` header, `history/README.md`, `memory/README.md`.
- Project folders with README or stub files, for example `docs/`, `context/research/`, `status/` (BOARD, BLOCKERS), `code/README.md`, `context/SOURCES.md`, and a first entry in `docs/decisions.md`.
- `.gitignore`: `/code/*` with `!/code/README.md`, secrets (`.env*`, `.ftp.env`, keys), `_to_delete/`, `.tmp/`, `node_modules/`.
- `.claude/settings.json`: `autoMemoryDirectory`, deny reads of `.env*` and `.ftp.env` (root and `code/**`), hooks: UserPromptSubmit `prompt-log.py hook`, PostToolUse `Task|Agent|SendMessage` and SubagentStop `prompt-log.py hook-agent`, PostToolUse WebFetch `webfetch-save.py`, SessionStart `memory-handover.py status --for claude` and `status-email.py check`.
- `.claude/commands/`: keep `setup.md`, `status.md`, `init-project.md`; add project commands.
- `.gemini/settings.json`: `context.fileName` = AGENTS, GEMINI, RULES; `save_memory` excluded; autoMemory off.

## 7. Check
```
bash scripts/sync-agent-rules.sh
bash scripts/check-rules.sh          # must print check-rules: OK (status-email WARN is fine until SETUP)
python3 scripts/init-project.py leftovers
python3 scripts/memory-handover.py status --for claude
python3 scripts/status-email.py subject
```

## 8. Git (only when Lukas asks)
`git init -b main`, `git remote add origin <root_remote>`. Check that `git status` lists no secrets, no `code/*` and no `_to_delete/`. Then commit, and push when Lukas says so.

## 9. Setup and handover
Run `SETUP.md` (status emails, confirmed twice). Write the first handover: `python3 scripts/memory-handover.py write --from claude --to claude --summary "Project initialised" --next "<first real task>"`.

## Things that were forgotten before (checklist)
- [ ] The copied folder is not the project Lukas named: check the content, not the name.
- [ ] A secrets file in an old `code/*` repo (`.ftp.env`): archived and git-ignored, never opened.
- [ ] Old pending handover and old status-email config: archived, not acted on.
- [ ] Prompt from the current session kept in the new history (`--keep-prompt-since`).
- [ ] Memory index lines pointing to archived files: removed (`reset` rewrites the indexes).
- [ ] `.agents/rules/00-RULES.md` regenerated after the RULES rewrite.
- [ ] `KNOWLEDGE.md` lines of archived entries removed; index and files agree.
- [ ] Logging works without hooks (`summarize --prompt`) for project threads, Gemini and Antigravity.
- [ ] Nothing committed or pushed without Lukas's OK.

## Log
Each init appends its log (source folder, what was archived, kept and added) to `history/init-log.md`. History is private: it never goes to the public framework repo (`scripts/framework-public.py`).
