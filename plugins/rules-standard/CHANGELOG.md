# Changelog

## Unreleased
- `browser-chrome-only` can be limited to a list of websites, asked at `install init` or passed with `--chrome-sites`. No list: all browsing, as before.
- `rules.py sites list|add|remove|all` changes those websites after the install.
- `rules.py watch` (watched senders and subjects), `rules.py inbox`, `/inbox-check` and the `inbox-check-readonly` guard: a read-only inbox check that a scheduled task can run.
- `rules.py install guard NAME`: replaces an installed guard and its tests by the plugin's current template; `upgrade` leaves guards alone.
- `protected-rules` judges each command of a line instead of its words: prompt log, handover, knowledge and status scripts, commit messages, plain reads and unrelated neighbours pass even when their text mentions the rules (`engine/rules_shell.py`, guard option `allow_if.harmless`). Deleting or writing through `find` is now blocked too. Writes to protected files, and anything it cannot read for certain, stay blocked. Update an installed copy with `rules.py install guard protected-rules`.
- `rules.py settings FILE --draft PATH --origin "..."`: edits `CLAUDE.md` and the Claude and Gemini settings files, which the guard closes to direct edits. Settings that can loosen protection need two confirmations; the rules hooks cannot be removed with it.
- Installing a pack, module or guard, and the pre-commit check, no longer report a real project file named in a rule as missing.
- `rules.py recipients|mailboxes|repos|drives list|add|remove`: per-project lists that the email, repository and Drive packs now point to (`rules/_system/lists.json`).

## 1.0.0
First release.
- Engine: lint, sync, find, single-writer operations with rollback, violation log, guard and check test runner, review loop, installer.
- Hook dispatcher shared by Claude Code, Gemini CLI, Antigravity and Codex CLI through per-tool adapters.
- Starter guards: protected-rules, outbound, git-commit, mail-readonly, memory-home, browser-chrome-only.
- Codex CLI adapter (`.codex/hooks.json`, `apply_patch` path guards, `AGENTS.md` core block with a 32 KiB limit), `rules.py export` for ChatGPT, and the `prompt-history` check template.
- Rule packs (`rules.py install pack`): 17 ready-made modules distilled from earlier projects; custom pack folders via `--from`.
- Skill and commands for creating, changing, retiring and reviewing rules.
