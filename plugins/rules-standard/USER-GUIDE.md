# User guide

`rules.py` below means `python3 plugins/rules-standard/engine/rules.py`. Run it from the project root. Exit codes: 0 ok, 1 findings or refusal, 2 usage error. Rule files change only through the writer commands; the protection guard denies direct edits.

## Add a rule
Say it in chat ("always name files in snake case"). The skill (or `/rule`) will:
1. `rules.py find <terms>`: if a rule already covers it, edit that one.
2. Pick the level: can a tool call be blocked -> H (needs a guard); can it be verified after the turn -> S (needs a check); applies to every task -> C; otherwise M.
3. Pick the home: core only for rules every task needs, else a module (`rules.py install module` creates one).
4. `rules.py add --module jobs --level M --text "Name each application company-date-role in snake case." --origin "<your words, at least five>" --why "<reason>"`.

The writer refuses near-duplicates, an over-full core (pass `--demote ID --demote-to MODULE`), and an origin quote that is not in the prompt history. It syncs mirrors, lints, and rolls every file back on failure.

Rule text: imperative, at most 25 words, no rule numbers (state exceptions in words), no dates or names, NEVER only in H and C rules.

## Change a rule
- `rules.py edit ID --text "..."`
- `rules.py merge KEEP DROP`
- `rules.py move ID --module MODULE`
- `rules.py retire ID --reason "..."` (the ID is never reused)
- `rules.py promote ID --level H --enforcer GUARD_ID` and `rules.py demote ID --level C`

Weakening an H rule (edit, merge, retire, demote) needs `--confirm-1` and `--confirm-2`: two different verbatim quotes of yours (at least five words each), from two different prompts in the history. With no history available the writer refuses.

### Prompt history
The plugin does not write your prompt history; your tool or project does. `history_glob` in `rules/_system/config.json` points at it (for example `history/prompts-user-*.md`). Each prompt starts with a line beginning `### ` and the files are plain text. The writer checks origin and confirmation quotes against these entries. Without a history (`history_glob` unset or no match), an origin quote only needs five or more words, and weakening an H rule is refused because two confirmations cannot be verified. Keep the history files out of agents' write access: the protection guard covers `history/prompts-user-*`.

To make logging enforced, install the check: `rules.py install init --guards protected-rules,prompt-history`. It adds an S rule and an end-of-turn check that fails when no `history/prompts-user-*.md` file changed during the turn; the agent is blocked once and must log the prompt, and a second failure is recorded as a violation. Edit the glob in `rules/_system/checks.json` if your history lives elsewhere. Works on every tool that has hooks (Claude Code, Gemini CLI, Antigravity, Codex).

## Change CLAUDE.md or tool settings
The protection guard closes `CLAUDE.md`, `.claude/settings.json`, `.claude/settings.local.json` and `.gemini/settings.json` to direct edits by agents. Ask in chat; the agent writes the whole new text to a draft file and runs:

`rules.py settings FILE --draft PATH --origin "<your request, at least five words>"` (`--dry-run` shows the diff and what is needed)

- Your request alone is enough for `CLAUDE.md`, for plain keys (Claude: `model`, `language`, `outputStyle`, `plansDirectory`, `cleanupPeriodDays`, `attribution`, `includeCoAuthoredBy`, `spinnerTipsEnabled`; Gemini: `model`, `ui`), and for adding `ask` or `deny` permissions.
- Every other settings key can loosen protection or run commands (other permissions, hooks, sandbox, environment), so it also needs `--confirm-1` and `--confirm-2` as in "Change a rule".
- Removing, changing or disabling the rules hooks is refused even with confirmations. Do that by hand.
- The rules import in `CLAUDE.md` is put back if the draft leaves it out. A failed check restores the old file.
- In a sandboxed shell that may not write the settings files, the command has to run outside the sandbox.

## Guards and checks
- Starter guards come from `rules.py install init --guards NAME`. They are tested by cases in `rules/_system/tests/guards.jsonl` (`rules.py test`, `rules.py test --only ID`).
- `browser-chrome-only` covers all browsing, or only the websites given at setup (`--chrome-sites`, see INSTALL.md). With a list, the guard sees the address a tool call opens, not a link clicked inside the built-in browser.
- Change the websites later with `rules.py sites list`, `sites add SITE...`, `sites remove SITE...` and `sites all` (back to all browsing), or ask in chat. The rule, the guard and its cases change together or not at all. Covering less, by removing a site or by starting a list while all browsing is covered, needs `--confirm-1` and `--confirm-2` as in "Change a rule". The last site cannot be removed, because no list means all browsing.
- To block what an existing rule forbids, ask in chat ("add a block for F15"). The agent drafts the guard with its test cases, shows you what it stops and what it lets through, and after your yes runs `rules.py block RULE --draft FILE --ok "<your yes, at least five words, naming the rule>"` (`--dry-run` only shows it). Guard, cases and the rule's level H are written together or not at all. Refused: a draft whose tests fail or that breaks another guard's cases, that would stop everyday work, or that runs a script.
- `rules.py block` only adds. To change or remove such a guard, edit `rules/_system/guards.json` by hand.
- A custom check is added by you in `rules/_system/checks.json`, with one failing and one passing case. Lint reports an untested guard or check.
- Guard decisions: deny, ask, inject. `ask` degrades to deny on Gemini CLI and Codex. A `critical` guard that cannot be evaluated blocks.
- Checks run when the agent finishes a turn. A failed check blocks the end of the turn once; a second failure is logged as a violation.

## Lists that rules use
Some rules name a list that differs per project. Change it with one command, or ask in chat:

| Command | Holds | Used by the packs | Empty list |
|---|---|---|---|
| `rules.py recipients` | status email recipients | status-email | nothing is sent |
| `rules.py mailboxes` | monitored mailboxes | mail-routing | nothing is monitored |
| `rules.py watch` | watched mail: `from:<address, @domain or sender name>`, `subject:<words>` | mail-routing | nothing is reported |
| `rules.py repos` | git repositories (URL, `owner/name` or a path) | repos-and-releases, shared-app-repo | no limit; shared-app-repo asks |
| `rules.py drives` | Drive folders (folder URL, id or synced path) | drive-publish, drop-folder-ingest, client-data-privacy | the agent asks first |

- Each takes `list`, `add VALUE...` and `remove VALUE...`; quote a path with spaces. The values live in `rules/_system/lists.json`, not in rule text, and the changelog records only counts: keep that file out of public repos.
- A new status-email recipient needs `--confirmed`: the agent asks the user to confirm the address twice first.
- A list works when an active rule names it. Projects installed before this feature have the old wording: put `rules.py NAME list` in the rule with `rules.py edit` or `add`; until then `add` is refused.
- These rules instruct the agent; no guard blocks a tool call. The website list of `browser-chrome-only` (`rules.py sites`) does have a guard.

## Check inboxes on a schedule (Claude Code, Gmail connector)
1. `rules.py install pack mail-routing`, then `rules.py install init --guards protected-rules,inbox-check-readonly`.
2. `rules.py mailboxes add <address>` and `rules.py watch add "from:<sender>" "subject:<words>"`.
3. In the Claude app, create a scheduled task in this project's folder with the prompt "Follow .claude/commands/inbox-check.md". It runs while the app is open and the computer is awake.

- `rules.py inbox start` locks that session: the guard then denies every tool except mail search and reading, file reading, `rules.py inbox` and the prompt log. The lock lasts for the whole session, so run `/inbox-check` in a session of its own. Other sessions are not affected.
- `inbox new` and `inbox done` keep the IDs of reported messages in `rules/_system/state/inbox/`, so each message is reported once. The first check covers the last 7 days.
- It sees only mail in the Gmail account that is connected to Claude, including mail that arrives there through a group or alias, and says which mailboxes had no mail there in 30 days. Spam and trash are not searched.
- A mailing group can replace the sender's address with its own. `from:<address>` and `from:@domain` then find nothing: watch the sender's name (`from:Acme Store`) or the subject.

## Handle a violation
1. `rules.py violation log ID --source user --note "what happened"`.
2. Fix the work.
3. `rules.py violation summary`: two violations of one M or C rule within 30 days is marked ESCALATE. Promote it to a guard or check (`rules.py promote`) or move it to the core.

Hooks and checks log their own violations (`--source hook|check`).

## Monthly review
A new session prints `REVIEW DUE` after 30 days or 20 rule changes since the last report.
1. `rules.py review report` writes `rules/_system/reviews/YYYYMM.md` (budget, levels, violations, usage, proposals, decisions).
2. `rules.py review proposals` lists ESCALATE, CAN-HOOK, MERGE, SPLIT, SHORTEN, DEMOTE, DELETE? and STALE; the skill asks you at most four at a time.
3. Approved changes go through the writer commands above.
4. `rules.py review mark-reviewed ID...` stamps the rules you kept.

## Inspect
- `rules.py lint [--json] [--stats]`: grammar, budgets, metadata, enforcers, mirrors, tests. `--staged` is what the pre-commit hook runs.
- `rules.py sync [--check]`: regenerate mirrors and `rules/_system/REGISTRY.md`.
- `rules.py find TERM...`: ranked, accent-insensitive search.
- `rules.py export [--plan free|paid | --limit N] [--write]`: ChatGPT custom-instructions text and project file (no hooks there); see INSTALL.md.
- `rules.py hook <claude|gemini|antigravity|codex> <session-start|prompt|pre-tool|post-tool|stop>`: what the tools call; add `--dry-run` to test without side effects.
- `rules.py install init|upgrade|guard|module|pack`: see INSTALL.md (`pack --list` shows the ready-made rule packs).

## Files in your project
`RULES.md`, `rules/*.md`, `rules/_system/{meta,guards,checks,config,lists}.json`, `CHANGELOG.md` (one line per change), `violations.jsonl`, `usage.jsonl`, `tests/`, `reviews/`, and `state/` (per-session scratch, safe to delete).
