# history

Prompt history, one file per actor per week: `prompts-<user|agent-slug>-YYYYMMWW.md`. Mechanism and format: `rules/prompt-history.md`. Written by the Claude Code hooks; on surfaces without hooks close each turn with `prompt-log.py summarize --prompt …`. Read with `python3 scripts/prompt-log.py show --since YYYY-MM-DD [--who all] [--full]`.
