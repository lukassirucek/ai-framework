# Changelog

## 1.1.7
2027-01-02. Update a project: copy the plugin folder over the old one and run `rules.py install upgrade`. The installed guards need no update.
- `protected-rules` lets `python3 -c "<code>"` name the rules files when the code can only read and print (`json.load(open(...))`, `Path(...).read_text()`, `glob`, `re`). Every name, call and import must be on a short list in `engine/rules_pyread.py`; any other code, and scripts on stdin (`python3 - <<EOF`), stay blocked.
- Antigravity hooks find the engine. Antigravity starts hooks in `.agents/`, so the old path did not exist and every tool call was blocked. The commands now work from `.agents/` and from the project root.

## 1.1.6
2027-01-01. Update a project: copy the plugin folder over the old one and run `rules.py install init` once in each clone. The installed guards need no update. Also take the new `scripts/init-project.py`, `scripts/check-rules.sh` and `scripts/build-agent-adapters.py`.
- `rules.py install init` and `upgrade` turn on the pre-commit lint (`core.hooksPath`) also when no file needs a change. Before, a fresh clone got "already up to date" and the lint never ran.
- `scripts/init-project.py leftovers` no longer reports the files that name the old project on purpose (`project.json`, `memory/shared/project-origin.md`, archived handovers), so the final init check can pass.
- `scripts/check-rules.sh` compares the generated agent wrappers by content (`build-agent-adapters.py --check`), so a fresh clone no longer prints a warning for each of them.
- `INIT.md` starts from a clone of the public framework, treats a copied project as the second case, and changes `CLAUDE.md` and tool settings through `rules.py settings`.

## 1.1.5
2026-12-27. The plugin's own code is unchanged. This release carries fixes to `scripts/prompt-log.py`, the prompt logger that ships with the framework next to the plugin. Update a project: copy the plugin folder over the old one and take the new `scripts/prompt-log.py` and `scripts/test-prompt-log.py`; a project that changed its logger keeps its own additions.
- When an agent stops, every answer in its transcript that has no entry yet is logged, not only the last one. A follow-up that arrives just as the agent finishes no longer hides the answer before it.
- An answer's entry shows how its prompt starts, next to the time the prompt was logged.
- The entry of a follow-up message is no longer left with a pending summary, and it names the agent's own model.

## 1.1.4
2026-12-27. Update a project: copy the plugin folder over the old one and run `rules.py install upgrade`. The installed guards need no update. Also take the new `scripts/prompt-log.py` and `scripts/test-prompt-log.py`; a project that changed its logger keeps its own additions.
- `protected-rules` reads simple `for`, `while`, `until` and `if` blocks, `$(seq N)`, `diff <(command) <(command)`, short variables set earlier in the line (`D=/some/path; cat $D/x`), `{a,b}` lists and `sed -n '/text/,$p'`, so commands that only read the rules files pass in them. Every command inside is still judged, and writes stay blocked. Inline scripts (`python3 -c`, `python3 - <<EOF`) that name a protected file stay blocked too, because the guard cannot check them.
- Prompt logger: an answer is no longer skipped because its text already stands in the history file, for example quoted in the prompt or given before to another prompt ("PASS"). Entries now carry an `Agent` line with the id of the agent run, which tells a report that arrives twice from a new, identical answer.
- Prompt logger: a follow-up message to a running agent is logged once, not twice.

## 1.1.3
2026-12-27. The plugin's own code is unchanged. This release carries a fix to `scripts/prompt-log.py`, the prompt logger that ships with the framework next to the plugin. Update a project: take the new `scripts/prompt-log.py` and `scripts/test-prompt-log.py`; if the project changed its logger, carry over only the agent logging part.
- Claude Code's internal helpers (context summary, recap, suggested prompt) are no longer logged as agents without a prompt.
- An agent's prompt and full report come from its own transcript, and follow-up messages to a running agent go into the file of its type.

## 1.1.2
2026-12-26. Update a project: copy the plugin folder over the old one, then run `rules.py install upgrade`. From 1.1.0 or older, also run the commands listed under 1.1.1.
- The prompt reminder names every topic file that matches the prompt and was not read yet this session, not only the first two.

## 1.1.1
2026-12-26. Update a project: copy the plugin folder over the old one, then run `rules.py install upgrade` and `rules.py install guard protected-rules`; with the `git-commit` guard also `rules.py install guard git-commit`.
- `git-commit` also asks when options come before the subcommand (`git -C <path> commit`, `git -c key=value push`). Update an installed copy with `rules.py install guard git-commit`, which now also works for this guard and only adds permission entries.
- `protected-rules` also blocks `git -C <path> checkout`, `restore`, `reset`, `clean`, `stash` and `config` on protected files. Update with `rules.py install guard protected-rules`.
- Sessions that run in parallel in one folder no longer share the record of rules files already read or the start of the turn, so each gets its own reminders and end-of-turn checks.
- `protected-rules` no longer blocks work on a folder called `rules` deeper in the project (`rm code/app/rules/a.ts`), task names such as `npm run test:rules` with output to a file, or a plain `sed -i` substitution in other files whose text mentions the rules.

## 1.1.0
2026-12-26. Update a project: copy the plugin folder over the old one, then run `rules.py install upgrade` and `rules.py install guard protected-rules`.
- `rules.py block RULE --draft FILE --ok "..."`: gives an existing rule its own guard from a tested draft, after the user's yes, instead of a hand edit of `guards.json`.
- `browser-chrome-only` can be limited to a list of websites, asked at `install init` or passed with `--chrome-sites`. No list: all browsing, as before.
- `rules.py sites list|add|remove|all` changes those websites after the install.
- `rules.py watch` (watched senders and subjects), `rules.py inbox`, `/inbox-check` and the `inbox-check-readonly` guard: a read-only inbox check that a scheduled task can run.
- `rules.py install guard NAME`: replaces an installed guard and its tests by the plugin's current template; `upgrade` leaves guards alone.
- `protected-rules` judges each command of a line instead of its words: prompt log, handover, knowledge and status scripts, commit messages, plain reads and unrelated neighbours pass even when their text mentions the rules (`engine/rules_shell.py`, guard option `allow_if.harmless`). Deleting or writing through `find` is now blocked too. Writes to protected files, and anything it cannot read for certain, stay blocked. Update an installed copy with `rules.py install guard protected-rules`.
- `rules.py settings FILE --draft PATH --origin "..."`: edits `CLAUDE.md` and the Claude and Gemini settings files, which the guard closes to direct edits. Settings that can loosen protection need two confirmations; the rules hooks cannot be removed with it.
- Installing a pack, module or guard, and the pre-commit check, no longer report a real project file named in a rule as missing.
- The review proposes a guard (CAN-HOOK) only for a forbidden action or flag, or a tool named as a tool. Common words such as "write" or "edit" no longer count, nor do rules that already have a hook or guard. ESCALATE is no longer set on H rules, which are already blocked.
- `protected-rules` lets `git config` reads and writes to `.git/info/attributes` and `.git/info/exclude` pass; setting `core.hooksPath` stays blocked.
- `rules.py recipients|mailboxes|repos|drives list|add|remove`: per-project lists that the email, repository and Drive packs now point to (`rules/_system/lists.json`).

## 1.0.0
First release.
- Engine: lint, sync, find, single-writer operations with rollback, violation log, guard and check test runner, review loop, installer.
- Hook dispatcher shared by Claude Code, Gemini CLI, Antigravity and Codex CLI through per-tool adapters.
- Starter guards: protected-rules, outbound, git-commit, mail-readonly, memory-home, browser-chrome-only.
- Codex CLI adapter (`.codex/hooks.json`, `apply_patch` path guards, `AGENTS.md` core block with a 32 KiB limit), `rules.py export` for ChatGPT, and the `prompt-history` check template.
- Rule packs (`rules.py install pack`): 17 ready-made modules distilled from earlier projects; custom pack folders via `--from`.
- Skill and commands for creating, changing, retiring and reviewing rules.
