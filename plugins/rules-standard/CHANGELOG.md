# Changelog

## 1.0.0
First release.
- Engine: lint, sync, find, single-writer operations with rollback, violation log, guard and check test runner, review loop, installer.
- Hook dispatcher shared by Claude Code, Gemini CLI, Antigravity and Codex CLI through per-tool adapters.
- Starter guards: protected-rules, outbound, git-commit, mail-readonly, memory-home, browser-chrome-only.
- Codex CLI adapter (`.codex/hooks.json`, `apply_patch` path guards, `AGENTS.md` core block with a 32 KiB limit), `rules.py export` for ChatGPT, and the `prompt-history` check template.
- Rule packs (`rules.py install pack`): 17 ready-made modules distilled from earlier projects; custom pack folders via `--from`.
- Skill and commands for creating, changing, retiring and reviewing rules.
