# rules-standard

Manage AI-agent rules so they are cheap, fast to follow and enforced by machines. One small always-loaded core, modules that load on trigger, hooks and end-of-turn checks for anything a tool can verify, one script that is the only writer, and a monthly review. Works with Claude Code, Gemini CLI, Antigravity and Codex CLI; Claude desktop/cloud chat gets the core plus the skill; ChatGPT desktop gets an exported instructions block (`rules.py export`), text only.

## Quick start

```bash
cp -r rules-standard my-project/plugins/rules-standard    # self-contained, Python 3 standard library only
cd my-project
python3 plugins/rules-standard/engine/rules.py install init --dry-run   # preview every change
python3 plugins/rules-standard/engine/rules.py install init              # apply after confirming the diff
python3 plugins/rules-standard/engine/rules.py lint                      # verify: exit 0
python3 plugins/rules-standard/engine/rules.py test                      # guard tests pass
```

A fresh project starts with about 45 always-loaded words and one protection rule. Add rules with the skill (`/rule`) or `rules.py add`.

## What you get

| Piece | Role |
|---|---|
| `RULES.md` | Core: at most 500 words, always loaded |
| `rules/<module>.md` | Modules, loaded when a trigger word appears |
| `rules/_system/` | Data: metadata, guards, checks, logs, tests |
| `engine/` | Lint, sync, find, writer, hooks, review, installer |
| `skills/`, `commands/` | The standard and procedures, loaded only when needed |

## Documents

- [INSTALL.md](INSTALL.md): copy, init, verify, upgrade, remove
- [USER-GUIDE.md](USER-GUIDE.md): add, change, retire a rule; handle a violation; run a review
- [ARCHITECTURE.md](ARCHITECTURE.md): layers, levels, dispatcher, data files
- [ADAPTERS.md](ADAPTERS.md): verified hook facts and limits per tool
- [CHANGELOG.md](CHANGELOG.md)

Guards are strong speed bumps, not a sandbox: they stop an agent that is trying to follow the rules, not one that is trying to break them.
