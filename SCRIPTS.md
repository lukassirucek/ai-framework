# Scripts catalogue

Every script in `scripts/` is listed here (`rules/scripts-registry.md`). **Check this file before writing a script**; extend a close match with a parameter instead of creating a new one; update the entry whenever a script changes. Verify with `scripts/check-rules.sh`.

Conventions: run from the repo root. Scripts that write outside the repo default to dry run.

## Entry template
```
### `name`
Purpose · Usage · Parameters · Example · Inputs/outputs · Side effects · Owner · Added
```

---

### `prompt-log.py`
**Purpose:** prompt history (`rules/prompt-history.md`). Logs the owner's prompts and all agent communication to `history/prompts-<who>-YYYYMMWW.md`.
**Usage:** `python3 scripts/prompt-log.py <add|summarize|exchange|show|path|hook|hook-agent|backfill-model> [options]`
**Parameters:**
- `add [--who user|slug] --prompt TEXT|- [--from NAME] [--summary TEXT] [--time "YYYY-MM-DD HH:MM"] [--model ID]`
- `summarize [--who user] --summary TEXT [--prompt TEXT|@file] [--date D] [--model ID]`: replaces the last `_pending_` summary, corrects the model line; with `--prompt` it first creates the entry when no hook logged this prompt (Gemini, Antigravity, Claude desktop/cloud, project threads). Use `--prompt @.tmp/prompt.txt` when the prompt names protected paths (`.agents`, `rules`, `CLAUDE.md`): the rules guard blocks a shell command that names them next to `python3`.
- `exchange --to SLUG --from SENDER --prompt TEXT|@file [--response TEXT|@file] [--model ID] [--from-model ID]`: logs an agent exchange in full in the receiver's file, a pointer in the sender's.
- `show [--who all|user|slug] [--date D | --since D] [--until D] [--full]` · `path [--who W] [--date D]`
- `hook` (UserPromptSubmit) and `hook-agent` (PostToolUse Task/Agent/SendMessage, SubagentStop): JSON on stdin, never block. Prompts and reports of subagents come from their transcripts; a message to a running agent goes to the file of its type; Claude Code's internal helpers (no agent type) are not logged.
**Example:** `python3 scripts/prompt-log.py show --since 2026-11-23 --who all`
**Side effects:** creates/appends `history/`; redacts common key patterns. **Owner:** Lukas. **Added:** 2026-10-21 (agent logging 2026-11-23; `summarize --prompt`, owner from `project.json`, IBAN/card redaction from investassist 2026-12-06).

### `knowledge-add.py`
**Purpose:** persist retrieved online content to `knowledge/<slug>.md` (a `## Summary` plus the full text verbatim under `## Full content (verbatim)`, one block per source URL) and index it in `KNOWLEDGE.md` (`rules/knowledge-cache.md`).
**Usage:** `knowledge-add.py --title T --query Q --source URL [--source URL ...] --summary "1-2 lines" [--tags a,b] [--ttl-days 30] [--slug s] [--update] [--content-file F] [--allow-short]` (content on stdin by default). Also `--append --slug S [--source URL]` (add another part or source) and `--update --keep-content --slug S --title T --query Q --summary S` (change title/summary only, text untouched).
**Parameters:** `--ttl-days` freshness window (30 fast-changing, 180 stable); `--update` overwrites an existing entry instead of failing; content under 1500 characters is rejected unless `--allow-short`.
**Example:** `echo "text" | python3 scripts/knowledge-add.py --title "App Store review guidelines 4.2" --query "app store minimum functionality" --source https://example.com --summary "What a wrapped web app must add" --tags ios,store`
**Side effects:** writes `knowledge/<slug>.md`, edits `KNOWLEDGE.md`; parallel runs wait for each other, files are replaced in one step, and a damaged index (no `## Entries`) is refused. **Owner:** Lukas. **Added:** 2026-10-21 (full-content storage 2026-11-10, locking 2026-11-24).

### `resolve-grounding-links.py`
**Purpose:** replace Gemini/agy grounding redirect links (`vertexaisearch.cloud.google.com/grounding-api-redirect/…`) in a Markdown report with the real target URLs (`rules/knowledge-cache.md`).
**Usage:** `python3 scripts/resolve-grounding-links.py IN.md [--out OUT.md]`; without `--out` it only reports. Needs network (run outside the sandbox).
**Example:** `python3 scripts/resolve-grounding-links.py .tmp/agy-auto/standards-out.md --out .tmp/agy-auto/standards-resolved.md` · **Side effects:** HTTP requests; writes `--out` only. **Owner:** researcher. **Added:** 2026-12-12.

### `webfetch-save.py`
**Purpose:** Claude Code `PostToolUse` hook for WebFetch: saves every fetched page in full to `knowledge/webfetch-<host>-<hash>.md` (one entry per URL) and indexes it (`rules/knowledge-cache.md`).
**Usage:** wired in `.claude/settings.json` (matcher `WebFetch`); reads the hook JSON on stdin; not run by hand. Tells Claude the entry name so it adds title and summary with `knowledge-add.py --update --keep-content`.
**Behaviour:** re-fetching a URL replaces the text and dates, keeps a curated title/summary/tags; results under 200 characters are not saved; never blocks or fails the tool call.
**Side effects:** writes `knowledge/`, edits `KNOWLEDGE.md` (via `knowledge-add.py`). **Owner:** Lukas. **Added:** 2026-11-10.

### `knowledge-find.py`
**Purpose:** look up persisted knowledge before searching online (`rules/knowledge-cache.md`).
**Usage:** `knowledge-find.py TERM [TERM ...]` — case-insensitive; matches index lines first, then file contents.
**Output:** one line per hit `[fresh|STALE] knowledge/<file>.md — title — summary`; exit 1 if nothing found.
**Example:** `python3 scripts/knowledge-find.py cloudflare headers`
**Side effects:** none. **Owner:** Lukas. **Added:** 2026-10-21.

### `memory-handover.py`
**Purpose:** handover between tools (Claude Code ⇄ Gemini CLI / Antigravity), `rules/memory-handover.md`.
**Usage:** `write --from FROM --to TO --summary TEXT [--decision T]... [--wip T]... [--blocker T]... [--next T]... [--note T]... [--body-file F]` · `status [--for TOOL]` · `read` · `ack --by TOOL`. FROM/TO: claude | gemini | antigravity | lukas.
**Example:** `python3 scripts/memory-handover.py write --from claude --to gemini --summary "Rules spec done" --next "Review branch fullstack/firestore-rules"`
**Side effects:** replaces `memory/HANDOVER.md`, archives the previous one in `memory/handovers/`. **Owner:** Lukas. **Added:** 2026-10-21.

### `memory-audit.py`
**Purpose:** find Claude/Gemini/Antigravity memory stored outside the project and check the memory config (`rules/memory-handover.md`).
**Usage:** `memory-audit.py [--import]` — `--import` copies found memory into `memory/claude/` and `memory/gemini/` (originals untouched). Exit 0 = nothing outside, 1 = findings.
**Side effects:** with `--import`, writes into `memory/`. **Owner:** Lukas. **Added:** 2026-10-21.

### `sync-agent-rules.sh`
**Purpose:** regenerate the rule mirrors (`.agents/rules/00-RULES.md`, `CLAUDE.md` import block, Gemini context) and `rules/_system/REGISTRY.md`; thin wrapper around `rules.py sync`.
**Usage:** `scripts/sync-agent-rules.sh` — only for repair; `rules.py add|edit|retire` already syncs.
**Side effects:** overwrites the mirrors. **Owner:** Lukas. **Added:** 2026-11-09. **Changed:** 2026-12-22 (plugin).

### `rules-refs-migrate.py`
**Purpose:** rewrite references to the classic lettered rules file ("RULES §F3", "RULES.md B6") into module references (`rules/repos-and-releases.md`). One-off migration helper for projects that move from the classic file to the plugin.
**Usage:** `python3 scripts/rules-refs-migrate.py [--go] [PATH …]` — dry run by default.
**Side effects:** with `--go`, edits text files (skips history, knowledge, plugins, rules, generated wrappers and guarded files). Map: `scripts/data/rules-refs-map.json`. **Owner:** Lukas. **Added:** 2026-12-22.

### `check-rules.sh`
**Purpose:** verify RULES.md compliance: scripts documented, knowledge indexed, autoload wired, Antigravity mirror current, memory files and index links present, `project.json` valid, root repo ignores `code/` and `_to_delete/`, required docs present, agent team and release gate only when the project has them, no leftovers of the previous project (`init-project.py leftovers`), history entries carry a model line.
**Usage:** `scripts/check-rules.sh` — exit 0 = ok, 1 = findings printed.
**Side effects:** none (uses `.tmp/` for a temporary file). **Owner:** Lukas. **Added:** 2026-10-21 (rewritten 2026-11-23; generalised for any project 2026-12-06).

### `status-email.py`
**Purpose:** helper for the status email (`rules/status-email.md`): config in `context/status-email.md`, subject, once-per-day tracking. Does not send mail.
**Usage:** `python3 scripts/status-email.py <show|check|subject|to|due|mark-sent|set> [options]`
**Parameters:** `set --to ADDR --confirmed` enables and adds the recipient (refuses without `--confirmed`); `set --disable` disables; recipients are listed, added and removed with `rules.py recipients`; `subject` prints `<status_subject_prefix> Status - YYYYMMDD` (prefix and timezone from `project.json`, here `[AI Framework]`); `to` prints the recipients, one per line, or exits 1; `due` prints yes/no; `check` is the SessionStart hook (`SETUP PENDING` if the config is missing).
**Example:** `python3 scripts/status-email.py subject`
**Side effects:** `set` rewrites `context/status-email.md` and adds to `rules/_system/lists.json`; `mark-sent` writes `.tmp/status-email-last-sent`. **Owner:** Lukas. **Added:** 2026-11-15.

### `drive-share.py`
**Purpose:** publish selected results and proposals for the client to the Drive project folder's `share/` subfolder (`rules/client-data-privacy.md`). Converts with pandoc (docx default; Drive opens it in Docs), removes YAML frontmatter and `<!-- internal -->…<!-- /internal -->` blocks, adds a version line, logs each publish in `status/SHARED.md`.
**Usage:** `python3 scripts/drive-share.py <publish|list|check> [options]`
**Parameters:** `publish FILE... [--lang cs|en|both] [--format docx|pdf|md] [--name NAME] [--allow-todo] [--go]` (default Czech: sends `docs/cs/X.md` for `docs/X.md`, refused if missing or not stamped for the current English text; dry run without `--go`; refuses `TODO` unless `--allow-todo`); `stamp FILE...` records in `docs/cs/X.md` (`source_sha`) that it matches the current English; `list` share folder with source and last publish; `check FILE...` internal blocks and TODO lines, writes nothing.
**Example:** `python3 scripts/drive-share.py publish docs/strategy.md` then, after Lukas's OK, the same with `--go`.
**Inputs/outputs:** `drive_path`, `drive_share_dir` (default `share`) from `project.json`.
**Side effects:** `--go` writes into the Drive mirror (syncs to Drive, F3) and appends `status/SHARED.md`. **Owner:** Lukas. **Added:** 2026-12-06.

### `check-site-consent.mjs`
**Purpose:** check that analytics on a live site respect Google Consent Mode: cookies and hits with no choice, stored Decline, stored Allow, and Allow then Decline.
**Usage:** `node scripts/check-site-consent.mjs URL` (required). Needs Google Chrome and Node 22+; from Claude Code run it outside the sandbox.
**Example:** `node scripts/check-site-consent.mjs https://www.example.com/`
**Inputs/outputs:** prints hits (`gcs`), cookies and ok/FAIL lines; exit 0 = ok, 1 = a check failed, 2 = could not run.
**Side effects:** none; throwaway Chrome profile in the temp dir (removed), analytics hits are blocked. **Owner:** Lukas. **Added:** 2026-11-24 (URL required 2026-12-06).

### `init-project.py`
**Purpose:** mechanical part of initialising a copied project folder for a new project (procedure: `INIT.md`).
**Usage:** `python3 scripts/init-project.py <status|configure|archive|reset|leftovers> [options]`
**Parameters:**
- `configure --name N --slug S [--owner O] [--description D] [--subject-prefix P] [--root-remote URL] [--drive-path P] [--drive-folder-id ID] [--from PATH] [--go]`: writes `project.json`, keeps keys already there (e.g. `leftover_patterns`).
- `archive --label L PATH... [--go]`: moves each path into `_to_delete/<L>/<path>` (git-ignored). Never deletes.
- `reset --label L [--keep-prompt-since D] [--keep FILE...] [--go]`: archives old history, handovers, `.tmp/`, the lists of `rules.py recipients|mailboxes|watch|repos|drives`, the inbox check's memory and project memory (except `--keep` files), writes a fresh `HANDOVER.md` and memory indexes; carries history entries from date D on into the new files.
- `leftovers`: lists lines matching `project.json` `leftover_patterns` (skips `leftover_scan_skip` files, or folders when the entry ends in `/`, `code/`, `history/`, `knowledge/`, `_to_delete/`); exit 1 if any. Used by `check-rules.sh`.
- `status`: `project.json`, archive labels, git remote, leftovers.
**Example:** `python3 scripts/init-project.py archive --label old-project notes drafts archive --go`
**Side effects:** with `--go`: moves files into `_to_delete/`, writes `project.json` and memory index files. Cannot move files inside `.claude/` from the Bash sandbox (see `INIT.md`). **Owner:** Lukas. **Added:** 2026-12-06.

### `release-gate.py`
**Purpose:** release gate (`rules/qa-gate.md`): production deploys and uploads of a site need a `qa-tester` PASS on the exact commit. Components, deploy commands and production branches come from `scripts/data/release-components.json`; checks from `release-checks.json`.
**Usage:** `python3 scripts/release-gate.py <status [COMP]|run COMP|record COMP --verdict pass|fail --report releases/qa/F.md --by qa-tester|verify COMP|install [--quiet]|hook|git-hook COMP>`; COMP = a key of `scripts/data/release-components.json` (examples: www, app).
**Behaviour:** needs a clean working tree in the component's own repo; a new commit voids the PASS. `hook` (Claude PreToolUse) blocks each component's deploy commands (a deploy command outside every repo gates all components it could deploy), pushes to its production branch, and uploads (`lftp`, `sftp`, `scp`, `rsync`, `rclone`, `ncftpput`, `wput`) from or naming its repo; unparsable commands fail closed. `install` adds a pre-push hook to every component repo that exists. The override is for Lukas's own terminal only.
**Example:** `python3 scripts/release-gate.py verify www`
**Side effects:** writes `releases/gate/`; `install` writes `code/<site>/.git/hooks/pre-push`; `run` runs the component's checks (build output). **Owner:** qa-tester. **Added:** 2026-11-23 (versever; components from a data file 2026-12-06).

### `qa-guard.py`
**Purpose:** `rules/qa-gate.md`: blocks `qa-tester` from deleting anything outside `.tmp/qa/`. Runs inside `release-gate.py hook` (Claude Code PreToolUse, Bash), acts only when the hook data names the agent `qa-tester`. Does not see what a script file deletes when run; tools without hooks rely on the written rule.
**Usage:** `python3 scripts/qa-guard.py check "<command>" [--cwd DIR]`; exit 0 = allowed, 2 = blocked. **Example:** `python3 scripts/qa-guard.py check "rm -rf node_modules"`
**Side effects:** none. **Owner:** qa-tester. **Added:** 2026-11-24.

### `path-guard.py`
**Purpose:** AGENTS.md invariant 7 / `rules/working-habits.md`: Claude Code PreToolUse hook (Write, Edit, MultiEdit, NotebookEdit) that blocks writes outside the project root (home, `/tmp`, other projects; symlinks resolved), under generated `.agents/`, and to top-level `.claude/*.md` skill context files. Remapped skill paths: `context/skill-paths.md`. Bash writes are limited by the sandbox; tools without hooks follow the written rule.
**Usage:** wired in `.claude/settings.json`; test with `python3 scripts/path-guard.py check PATH…` (exit 0 = allowed, 2 = blocked). **Example:** `python3 scripts/path-guard.py check ~/marketing-plans/x.md`
**Side effects:** none. **Owner:** tech-lead. **Added:** 2026-12-12.

### `test-prompt-log.py`
**Purpose:** tests for the agent logging in `prompt-log.py` (invented transcripts in a temporary folder). **Usage:** `python3 scripts/test-prompt-log.py`; exit 0 = passed. Run after every change to the logger. **Side effects:** none. **Owner:** devops-coordinator. **Added:** 2026-12-27.

### `test-qa-guard.py`
**Purpose:** tests for `qa-guard.py` (command strings are only parsed, nothing is deleted). **Usage:** `python3 scripts/test-qa-guard.py`; exit 0 = passed. Run after every change to the guard. **Side effects:** none. **Owner:** qa-tester. **Added:** 2026-11-24.

### `test-release-gate.py`
**Purpose:** tests for `release-gate.py` (command detection for the example components, hook, record flow in a throwaway repo under `.tmp/`; the record flow needs git, so run it outside the Bash sandbox). **Usage:** `python3 scripts/test-release-gate.py`; exit 0 = passed. Run after every change to the gate. **Side effects:** none left behind. **Owner:** qa-tester. **Added:** 2026-11-23.

### `build-agent-adapters.py`
**Purpose:** generate `.claude/agents/`, `.gemini/agents/`, `.agents/skills/` from `agents/team/<slug>/`; model for the Claude wrapper from `scripts/data/agent-models.txt`.
**Usage:** `python3 scripts/build-agent-adapters.py` after any change in `agents/` or the model table. In a sandboxed Claude session `.claude/agents` is write-protected: approve the unsandboxed run or run it with `!`.
**Side effects:** overwrites the generated wrappers. **Owner:** devops-coordinator. **Added:** 2026-11-23 (from versever 2026-12-06).

### `agent.sh`
**Purpose:** start a role as the main session of the current terminal (cmux tab).
**Usage:** `scripts/agent.sh <slug> [claude|gemini|agy] [--model M] [--dry-run]`; tool and model default to the active profile.
**Example:** `scripts/agent.sh qa-tester --dry-run` · **Side effects:** starts the tool. **Owner:** devops-coordinator. **Added:** 2026-11-23 (from versever 2026-12-06).

### `team-up.sh`
**Purpose:** open one cmux tab per role. **Usage:** `scripts/team-up.sh [--squad NAME[,NAME] [--all]] [--squads] [--only a,b] [--roster FILE] [--tool T] [--replace] [--probe] [--dry-run]`.
**Side effects:** opens tabs; `--replace` closes running sessions; `--probe` makes one model request. Needs the cmux socket. **Owner:** devops-coordinator. **Added:** 2026-11-23 (from versever 2026-12-06).

### `team-mode.sh`
**Purpose:** model profile `normal` / `no-argon`. **Usage:** `scripts/team-mode.sh <status|profile|model SLUG|set PROFILE [--apply]|probe [--apply]>`.
**Side effects:** writes `.git/agent-profile`; `--apply` relaunches the team. **Owner:** devops-coordinator. **Added:** 2026-11-23 (from versever 2026-12-06).

### `dispatch.sh`
**Purpose:** message a role's cmux tab and log it first (`rules/prompt-history.md`). **Usage:** `scripts/dispatch.sh [--from SENDER] [--model ID] [--no-footer] [--dry-run] <tab|slug|coordinator> <message|->`.
**Side effects:** writes `history/`, sends to the tab. **Owner:** devops-coordinator. **Added:** 2026-11-23 (from versever 2026-12-06).

### `framework-public.py`
**Purpose:** keep the public framework repo clean. This folder is the private working copy; the public repo gets a cleaned copy, one commit per publish, on the local branch `framework-main` (pushed to remote `framework`, branch `main`). Leaves out history, memory topic files, status-email config and research; puts the starters from `scripts/data/public-starters/` in place of private files; refuses any tree with private words (`project.json` `leftover_patterns`, git-ignored `project.local.json` `private_patterns`, manifest `always_patterns`).
**Usage:** `python3 scripts/framework-public.py <build [--source REF] [-m MSG] [--go]|scan [REF]|status|install [--go]|guard REMOTE URL>`. `install --go` adds the pre-push guard (`.git/hooks/pre-push`) and the push refspec `framework-main:main`; the guard refuses a push to the public URL of anything not on `framework-main` or with a finding.
**Example:** `python3 scripts/framework-public.py build -m "Add the rules-standard plugin"` (dry run), then `--go`, then Lukas pushes: `git push framework`.
**Side effects:** `build --go` writes git objects and the refs `framework-main` and `refs/framework/last-source`; `install --go` writes the hook and git config (outside the Bash sandbox). Never pushes. Config: `scripts/data/public-manifest.json`. **Owner:** Lukas. **Added:** 2026-12-22.

### Plugins (not in `scripts/`)
`plugins/rules-standard/engine/rules.py` — rules engine CLI (`lint|sync|find|add|edit|retire|test|review|install|hook|export …`), Python standard library only, with its own tests (`python3 -m unittest discover -s plugins/rules-standard/tests`). Documented in `plugins/rules-standard/README.md`, `INSTALL.md`, `USER-GUIDE.md`; installed in this folder (`project.json` `rules_engine` = plugin); hooks call `rules.py hook <tool> <event>`. **Owner:** Lukas. **Added:** 2026-12-18.

### Data files (`scripts/data/`)
`agent-models.txt`, `agent-models.no-argon.txt` (tool and model per role) · `team-roster.txt`, `team-roster.no-argon.txt` (tabs) · `squads.txt` · `release-checks.json` (automated checks per component) · `release-components.json` (components: repo, production branch, deploy commands) · `public-manifest.json`, `public-starters/` (public framework copy, `framework-public.py`).
