# Architecture

## Layers
| Layer | File | Loaded | Edited by |
|---|---|---|---|
| L0 | `AGENTS.md` | always | you, by hand |
| L1 | guards and checks (`rules/_system/*.json`) | by hooks, zero tokens | writer plus your guard files |
| L2 | `RULES.md` core | always, at most 500 words and 40 lines | writer only |
| L3 | `rules/<module>.md` | on trigger word, path or skill | writer only |
| L4 | reference (skill, docs) | only when needed | plugin |

Precedence: L0 > L1 > L2 > L3.

## Levels
H > S > C > M, chosen in that order: a hook or permission can block it (H); a check can verify it after the turn (S); it applies to every task (C); everything else (M). A rule line is `- **<ID>** [H:guard|S:check|C|M] text`, ID `^[A-Z]\d+$`, permanent and never reused. Text: at most 25 words, no rule numbers, dates, names, or words such as because/should/try/ideally. Links between rules live in `meta.json` `related`; lint flags a broken link.

## Engine
One entry, `engine/rules.py <command>`, imports `engine/rules_<command>.py` lazily:

| Module | Job |
|---|---|
| `rules_lib` | parsing, JSON I/O, root discovery, word and token counts |
| `rules_lint` | grammar, budgets, metadata, enforcer, mirror and test checks; `--stats` |
| `rules_sync` | mirrors per tool and `REGISTRY.md` |
| `rules_find`, `rules_violation` | search; violation log and summary |
| `rules_add` | single writer: add, edit, merge, move, retire, promote, demote, with snapshot, rollback and new-error-only lint gate |
| `rules_sites` | websites of the `browser-chrome-only` guard: changes rule, guard and cases together through the writer |
| `rules_settings` | edits of `CLAUDE.md` and the Claude and Gemini settings files from a draft, through the writer's snapshot and lint gate |
| `rules_block` | gives an existing rule its own guard from a draft: validates it, runs its cases, writes guard, cases and level H through the writer |
| `rules_lists` | `recipients`, `mailboxes`, `watch`, `repos`, `drives`: values that rules point to, in `lists.json` |
| `rules_inbox` | inbox check: builds the searches, locks the session (`state/inbox/lock-<session>`, read by the guard's `no_session_flag`), remembers reported IDs |
| `rules_hook` | dispatcher for session-start, prompt, pre-tool, post-tool, stop |
| `rules_guards`, `rules_checks` | guard evaluation; end-of-turn checks |
| `rules_test` | guard and check test cases; coverage of guards by cases |
| `rules_review` | due date, proposals, report, mark-reviewed |
| `rules_export` | plain-text export for ChatGPT custom instructions and project file |
| `rules_install` | init, upgrade, new module; builds changes in a scratch copy and shows the diff |
| `adapters/` | per-tool payload parsing and output rendering |

## Hook flow
```
tool event -> adapter.parse -> Event(kind, tool, canon, input, prompt, ...)
           -> rules_hook (never raises) -> Decision
           -> adapter.render -> stdout JSON, exit code, stderr
```
- `session-start`: clears this session's record in `state/session-<hash>/` (other sessions in the folder keep theirs; records unused for 14 days are removed); prints at most five lines (review due, mirror drift, lint errors, configured commands).
- `prompt`: records the turn start; when a module trigger matches, injects "read rules/<module>.md" (at most two modules per prompt, and none that was already read this session); a standing phrase ("always", "from now on", ...) injects a "possible new rule" pointer.
- `pre-tool`: evaluates guards (deny > ask > inject > allow); a deny is logged as a violation.
- `post-tool`: records tools used this turn and module reads (`usage.jsonl`).
- `stop`: runs checks; blocks once, then logs a violation instead of blocking again.

Errors are logged to `state/hook-errors.log` and exit 0. A critical guard that cannot be evaluated blocks (exit 2; Antigravity: an explicit deny decision, because failing hooks are ignored there).

## Data files
- `meta.json`: modules (letter, file, load, trigger, budget) and per-rule metadata (home, level, enforcer, status, origin quote, why, last_reviewed, related).
- `guards.json`: `{id, rule, match{tool,canon,input,command,path}, decision, message, critical?, allow_if{script|flag|command_regex|harmless}} (`harmless`: regex of protected names; passes when `rules_shell` can show that no command of the line writes them; a passed allow_if means the guard does not fire; it never auto-approves)` or `{type: permission, ask|deny}`; messages start with the rule ID.
- `checks.json`: `{id, rule, if_changed, unless_changed, if_used_tool, run, message}`.
- `config.json`: history glob, mirrors, session-start commands, standing phrases.
- `lists.json`: `{recipients, mailboxes, watch, repos, drives}`, each a list of strings; may hold private addresses.
- `tests/guards.jsonl`, `tests/checks.jsonl`: cases run by `rules.py test`.

## Dynamic loading
Only the core is always loaded. A module's `load` is `always`, `on-demand` (trigger words), `path:<glob>` (mirrored into `.claude/rules/`), or `skill:<name>`. Hooks inject the read instruction; the routing table in the core is the fallback for tools without hooks and for chat.

## Budgets
Core 500 words and 40 lines; module 80 lines by default; every generated mirror file 12,000 characters or fewer (Antigravity). `lint --stats` reports always-loaded words and estimated tokens (characters / 4).

## Portability
The plugin folder holds no project paths. Everything project-specific lives in `RULES.md`, `rules/` and the three tool settings files, so a project is moved by copying those and the plugin.
