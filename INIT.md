# INIT — initialise a new project from the AI Framework

How to turn a clone of the public framework (or a copy of an older project) into a new project with the same rules, scripts, hooks, memory, history and status emails. Run it with `/init-project` (Claude Code) or by saying "initialise this project". The agent asks the questions in step 1, then does steps 2 to 9. Each init writes its log to `history/init-log.md` (private).

Lessons from earlier projects are built in (checklist at the end).

## 0. Before you start (Lukas)
1. Clone the framework: `git clone https://github.com/lukassirucek/ai-framework ~/Projects/<new> && rm -rf ~/Projects/<new>/.git` (without the `rm`, the new project inherits the framework's history). Second choice: `cp -R` of an older project folder, also without `.git`.
2. Create an empty private GitHub repo for the root (e.g. `<new>-project`), and the Drive folder if the project has one.
3. Open `~/Projects/<new>` in Claude Code and say "initialise this project" or `/init-project`.

Which steps apply:
| Started from | Steps | Leave out |
| :-- | :-- | :-- |
| **Clone** of the public framework (`project.json` has an empty `initialised`) | 1, 2, 5b to 9 | 3, 4 and 5: there is no old project to archive, and the shared files are the newest. `leftover_patterns` stays empty |
| **Copy** of an older project | all | nothing. The SessionStart hook reports the old project's handover and status-email config: ignore both, step 4 archives them |

At the first session start of a clone, `SETUP PENDING` is step 9, and `REVIEW DUE` counts the framework's own rule changes: leave it until init is done.

What a clone of the public framework contains: the rules (plugin `plugins/rules-standard/`: core `RULES.md`, modules in `rules/`, guards and checks in `rules/_system/`, hooks for Claude Code, Gemini CLI and Antigravity, checked by `scripts/check-rules.sh`), all scripts, the 8-role agent team, the release gate with example components `www` and `app`, generic knowledge, doc stubs and empty memory indexes. It has no history, no memory topic files and no status-email config.

## 1. Questions (choice dialog; free text only where needed)
| # | Question | Goes to |
| :-- | :-- | :-- |
| 1 | Project name, slug, one-line description | `project.json`, README, AGENTS |
| 2 | Copy only: which folder was copied (source project)? Check it yourself first: `README.md`, `project.json` and the folder list tell which project it was. The source may not be the one Lukas remembers. | archive label, leftover patterns |
| 3 | Root git remote; Drive folder path and id | `project.json`, `context/SOURCES.md` |
| 4 | Will the project build websites or apps? Then `code/` holds one git repo each, ignored by the root | `rules/repos-and-releases.md`, `code/README.md`, `.gitignore` |
| 5 | Agent team (roles in cmux) and QA release gate? Which roles fit this project? (default: the 8 roles in `agents/team/`) | `agents/team/`, `scripts/data/*`, `releases/`, `scripts/release-gate.py` |
| 5b | How will sites be built? (default: the Python + YAML template, `code/README.md`) | `code/README.md`, `docs/decisions.md` |
| 6 | What counts as confidential or personal data here, and what must never leave the machine | `rules/repos-and-releases.md`, AGENTS hard invariants |
| 7 | Copy only: old content: move to `_to_delete/<label>/` (default) or delete | step 3 |
| 8 | Source material to copy in now (Drive docs, step 5c) or later | `context/research/`, `context/SOURCES.md` |
| 9 | Status emails: yes/no; the address is asked and confirmed twice in `SETUP.md`, never copied from the old project | `context/status-email.md` |
| 10 | Rules: which modules fit (default: all 11 that ship) and which project rules to add now (step 5d) | `rules/`, `RULES.md` routing, `docs/decisions.md` |

## 2. Configure
```
python3 scripts/init-project.py configure --name "<Name>" --slug <slug> --owner Lukas \
  --description "<one line>" --subject-prefix "[<Name>]" --root-remote <url> \
  --drive-path "<local Drive path>" --drive-folder-id <id> --from <"ai-framework (public clone)" or source path> --go
```
Copy only: then edit `leftover_patterns` in `project.json`. Use words that only the old project used (old project name, old domains, old folder names, old email subject prefix). Keep the previous patterns too, so leftovers from the grandparent project are caught as well. `project.json`, `project.local.json`, `memory/shared/project-origin.md` and the archived `memory/handovers/` are never scanned; list any other file that names the old project on purpose in `leftover_scan_skip`.

## 3. Archive the old project's content (copy only; never delete)
1. List every top-level folder and file and sort each into one of three groups. **Infrastructure** stays: rules, scripts, hooks, memory layout, generic knowledge. **Old project content** goes. **Unsure** is asked about.
2. Dry run, then move:
   `python3 scripts/init-project.py archive --label <old-slug> <paths…>` → check → add `--go`.
3. Old content usually includes the domain folders (jobs, companies, docs, releases, agents, status), the old project's `code/*` repos (they may hold secrets such as `.ftp.env`; `_to_delete/` is git-ignored), the old `context/` files (but keep the generic playbooks), project-specific scripts and slash commands, project-specific knowledge entries, and the old root docs (README, AGENTS, GEMINI, SETUP, OPERATING-GUIDE, SCRIPTS). Leave `CLAUDE.md`, `RULES.md` and `rules/` in place: guard R1 blocks moving them. `CLAUDE.md` is rewritten in step 6, rules are retired in step 5d.
4. **Sandbox:** Bash cannot write or move anything inside `.claude/`. Do not pass `.claude/...` paths to the script. Move old slash commands with `mv` run outside the sandbox (it needs Lukas's approval) into `_to_delete/<label>/dot-claude/commands/`, and edit `.claude/commands/*` with the Edit/Write tools. `.claude/settings.json` changes only through `rules.py settings` (step 6).

## 4. Reset history, memory, handovers, scratch (copy only)
```
python3 scripts/init-project.py reset --label <old-slug> --keep-prompt-since <today> \
  --keep memory/shared/communication-style.md memory/shared/knowledge-storage.md \
         memory/claude/feedback-files-inside-project.md memory/claude/feedback-prompt-log-hook.md \
         memory/gemini/antigravity-setup.md
```
Dry run first, then `--go`. Name in `--keep` the memory files that exist and hold general facts. This keeps the general facts about Lukas and the tools, and carries today's prompts into the new history. Everything else goes to `_to_delete/<label>/`. Then add `memory/shared/project-origin.md` (where the folder came from, the stage, where the old content is) with its index line.

## 5. Bring in the newest shared infrastructure (copy only)
The public framework holds the newest shared files. Clone it to `.tmp/framework` and compare:
1. `plugins/rules-standard/`: copy the folder over the old one, then `rules.py install upgrade` and what its `CHANGELOG.md` names for the versions in between.
2. `scripts/` (with `scripts/data/`), `agents/`, `releases/README.md`: `diff -r`, take the framework's version, keep additions the project made on purpose. Data that differs per project stays in `project.json` and `scripts/data/`, not in code.
3. `knowledge/`: copy generic entries the new project can use (web standards, hosting, SEO, consent) with their `KNOWLEDGE.md` lines.
4. Run `python3 scripts/test-prompt-log.py`, `python3 scripts/test-qa-guard.py` and `python3 scripts/test-release-gate.py`.

## 5b. Agent team and release gate (when the project has them)
1. `agents/` (README, TEAM-STARTUP, `team/<slug>/` with SOUL, STYLE, SKILL, MEMORY) is in the framework. Rewrite each role for the new project: drive, what it watches for, owned paths, procedure, hand-offs. Empty every `MEMORY.md` episodic log. Archive roles that do not fit, with their lines in `scripts/data/`.
2. `scripts/data/`: `agent-models.txt` (+ `.no-argon`), `team-roster.txt` (+ `.no-argon`), `squads.txt`, `release-components.json` (one entry per site: repo, production branch, deploy commands), `release-checks.json`.
3. `releases/README.md` (components, checklist), empty `RELEASE-LOG.md`, `releases/qa/` and `releases/gate/` with `.gitkeep`.
4. `python3 scripts/build-agent-adapters.py` outside the sandbox (it writes `.claude/agents/`), then `python3 scripts/test-release-gate.py` (outside the sandbox for the git record flow) and `python3 scripts/test-qa-guard.py`.
5. `.claude/settings.json` already has the release gate hooks. Only `sandbox.network.allowUnixSockets` (the cmux socket path) differs per machine; change it with `rules.py settings` (step 6).
6. AGENTS: agent list and the gate invariant; CLAUDE/GEMINI: subagents, team startup, gate without hooks. The rules (`rules/qa-gate.md`, `rules/repos-and-releases.md`) and slash commands `/standup`, `/release-check`, `/start-team`, `/team-mode` are in place.

## 5c. Source material
Export Google Docs with the Drive connector (`download_file_content`, `exportMimeType` `text/markdown`). Save each as `context/research/<name>.md`: frontmatter (title, source URL, retrieved, fresh_until, language, status "leads to verify"), `## Summary`, then `## Full content (verbatim)`. Read the file before saving it.

## 5d. Rules (rules-standard plugin, already installed)
Rules change only through `rules.py` (`python3 plugins/rules-standard/engine/rules.py`); `RULES.md`, `rules/`, `CLAUDE.md`, `.agents/`, tool settings and `.githooks/` are write-protected (guard R1). Guide: `plugins/rules-standard/USER-GUIDE.md`.
1. Check the install: `rules.py lint`, `rules.py test`. The pre-commit lint is turned on in step 8, once the folder is a git repo.
2. Modules: keep the shipped ones (`scripts-registry`, `knowledge-cache`, `prompt-history`, `working-habits`, `memory-handover`, `repos-and-releases`, `qa-gate`, `client-data-privacy`, `status-email`, `every-surface`, `mail-routing`); retire rules that do not fit (`rules.py retire <ID> --reason …`; G7, publishing the public framework, never fits a new project), add packs that do (`rules.py install pack --list`, e.g. `bilingual-static-site`, `drive-publish`).
3. Project rules from questions 4–6: `rules.py add --module <m> --level M --text "…" --origin "<Lukas's words, verbatim, five or more, already in history/prompts-user-*.md>" --why "…"`. The origin must be a real logged prompt, so log the init prompt first (`prompt-log.py summarize --prompt …`). Never invent it.
4. Hard stops (H) and checks (S) need a guard or check in `rules/_system/`; see `plugins/rules-standard/ADAPTERS.md`. The `outbound` guard is not installed in the framework because it would also stop thread replies; add it only for a project with no chat surface. `browser-chrome-only` is not installed either; if Lukas wants it, ask which websites need the Chrome extension (none named = all browsing), then `rules.py install init --guards browser-chrome-only --chrome-sites "a.com,b.org"` (`--dry-run` first; omit `--chrome-sites` for all browsing).
5. Lists the rules use, from questions 3, 4 and 9 (only what Lukas names): `rules.py repos add <root remote and site repos>`, `rules.py drives add <Drive folder>`; with the `mail-routing` pack also `rules.py mailboxes add <address>` and `rules.py watch add "from:<sender>" "subject:<words>"` (scheduled read-only check: plugin `USER-GUIDE.md`, "Check inboxes on a schedule"; create the task anew per project). Status-email recipients come from `SETUP.md`. The same commands take `list` and `remove` later. `reset` (step 4) archives the old project's lists.
## 6. Rewrite the root files for the new project
- Rules: not by hand. Project-specific risks (repos, branches, outside actions, confidentiality, personal data, languages, secrets) become rules through `rules.py add` (step 5d); the status-email subject prefix lives in `project.json`.
- `AGENTS.md`: what the project is, deliverables table, hard invariants, repository map, working agreement, tools. Unknown facts become `TODO: confirm`. Keep it under 12,000 characters.
- `CLAUDE.md`: closed to direct edits (guard R1). Write the whole new text to `.tmp/CLAUDE.md`, then `rules.py settings CLAUDE.md --draft .tmp/CLAUDE.md --origin "<Lukas's init request, verbatim, five or more words, already logged>"` (`--dry-run` first). Keep the imports (`@RULES.md`, `@AGENTS.md`, `@memory/HANDOVER.md`, `@memory/shared/MEMORY.md`, `@memory/gemini/MEMORY.md`), hooks, memory path, end-of-turn line with `--prompt`, repos, sandbox note, slash commands.
- Framework-only texts to take out: the "Remotes" line in `CLAUDE.md`, "Two repos" in `AGENTS.md`, the `framework` remote lines in `GEMINI.md`, "Repos" in `README.md`, the two "framework folder only" rows in `OPERATING-GUIDE.md`.
- `GEMINI.md`, `README.md`, `OPERATING-GUIDE.md` (say this → this happens), `SETUP.md`, `SCRIPTS.md`, `KNOWLEDGE.md` header, `history/README.md`, `memory/README.md`.
- Project folders with README or stub files, for example `docs/`, `context/research/`, `status/` (BOARD, BLOCKERS), `code/README.md`, `context/SOURCES.md`, and a first entry in `docs/decisions.md`.
- `.gitignore`: `/code/*` with `!/code/README.md`, secrets (`.env*`, `.ftp.env`, keys), `_to_delete/`, `.tmp/`, `node_modules/`.
- `.claude/settings.json` (already wired in the framework; check, do not rebuild): `autoMemoryDirectory: memory/claude`, `plansDirectory: docs/plans`, deny reads of `.env*` and `.ftp.env` (root and `code/**`), hooks: UserPromptSubmit `prompt-log.py hook` and `rules.py hook claude prompt`; PreToolUse `*` `rules.py hook claude pre-tool` (guards); PreToolUse Bash `release-gate.py hook` (also the QA delete guard) and Write|Edit `path-guard.py hook`; PostToolUse `Task|Agent|SendMessage` and SubagentStop `prompt-log.py hook-agent`; PostToolUse WebFetch `webfetch-save.py`; SessionStart `memory-handover.py status --for claude`, `status-email.py check`, `release-gate.py install --quiet`, `rules.py hook claude session-start`; permissions `ask` for `git commit` and `git push` (guard R2). Changes go through `rules.py settings .claude/settings.json --draft …`: most keys need two confirmations from Lukas (plugin `USER-GUIDE.md`), and the command runs outside the sandbox.
- `.claude/commands/`: keep `setup.md`, `status.md`, `init-project.md`, and the plugin's `rule.md`, `rules-review.md`, `rules-stats.md`; add project commands. The skill `.claude/skills/rules-standard/` comes with the plugin.
- `.gemini/settings.json`: `context.fileName` = AGENTS, GEMINI, RULES; `save_memory` excluded; autoMemory off; the plugin's hooks (already wired; changes through `rules.py settings .gemini/settings.json`). Antigravity: `.agents/hooks.json` and `.agents/rules/00-RULES.md` (generated).

## 7. Check
```
python3 plugins/rules-standard/engine/rules.py lint
python3 plugins/rules-standard/engine/rules.py test
bash scripts/check-rules.sh          # must print check-rules: OK (status-email WARN is fine until SETUP)
python3 scripts/init-project.py leftovers
python3 scripts/memory-handover.py status --for claude
python3 scripts/status-email.py subject
```

## 8. Git (only when Lukas asks)
`git init -b main`, `git remote add origin <root_remote>`, then `python3 plugins/rules-standard/engine/rules.py install init`: it turns on the pre-commit lint, and `git config core.hooksPath` must print `.githooks`. Check that `git status` lists no secrets, no `code/*` and no `_to_delete/`. Then commit, and push when Lukas says so.

## 9. Setup and handover
Run `SETUP.md` (status emails, confirmed twice). Write the first handover: `python3 scripts/memory-handover.py write --from claude --to claude --summary "Project initialised" --next "<first real task>"`.

## Things that were forgotten before (checklist)
- [ ] The copied folder is not the project Lukas named: check the content, not the name.
- [ ] A secrets file in an old `code/*` repo (`.ftp.env`): archived and git-ignored, never opened.
- [ ] Old pending handover and old status-email config: archived, not acted on.
- [ ] Prompt from the current session kept in the new history (`--keep-prompt-since`).
- [ ] Memory index lines pointing to archived files: removed (`reset` rewrites the indexes).
- [ ] Rules changed only through `rules.py`; `rules.py lint` and `test` pass; `.agents/rules/00-RULES.md` is the generated mirror.
- [ ] `KNOWLEDGE.md` lines of archived entries removed; index and files agree.
- [ ] Logging works without hooks (`summarize --prompt`) for project threads, Gemini and Antigravity.
- [ ] `scripts/data/release-components.json` and `release-checks.json`: the example components `www` and `app` replaced or removed.
- [ ] `project.json` `leftover_patterns` list the old project's words (copy only; empty for a clone).
- [ ] No remote `framework` in the new project: `framework-public.py` is only for the framework's own folder.
- [ ] Nothing committed or pushed without Lukas's OK.

## Log
Each init appends its log (source folder, what was archived, kept and added) to `history/init-log.md`. History is private: it never goes to the public framework repo (`scripts/framework-public.py`).
