---
title: "Per-agent model selection: Claude Code subagents and Antigravity CLI (agy)"
retrieved: 2026-10-28
fresh_until: 2026-11-27
query: "claude code subagent model frontmatter; agy --model flag custom agents"
sources:
  - https://code.claude.com/docs/en/sub-agents
  - https://computingforgeeks.com/antigravity-cli-cheat-sheet/
  - https://www.gradually.ai/en/antigravity-cli-commands/
  - https://antigravity.google/docs/subagents/
tags: [models, claude-code, antigravity, agents]
---

# Per-agent model selection: Claude Code subagents and Antigravity CLI (agy)

Retrieved 2026-10-28.

Claude Code (code.claude.com/docs/en/sub-agents): subagent frontmatter `model` accepts aliases sonnet, opus, haiku, fable, a full model ID (e.g. claude-opus-5-5), or inherit. Resolution order: per-invocation model parameter, then frontmatter, then env CLAUDE_CODE_SUBAGENT_MODEL, then main model (CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1 forces one model on all subagents, v2.1.257+). `claude --agent <name>` starts the main session as that agent and takes on its tool restrictions and model. Aliases opus/sonnet/haiku/fable resolve to 5.x models on the Anthropic API.

Antigravity CLI (agy) (computingforgeeks, gradually.ai): `agy --model <slug|name>` selects the model for the session (e.g. agy --model "Gemini 3.8 Flash"); `agy models` lists ids; `/model` switches in the TUI; `--effort low|medium|high`; `-p/--print/--prompt` one-shot, `-i/--prompt-interactive "<text>"` opening prompt then stays interactive; `--agent <name>` picks an agent (see `agy agents`); `/usage` quota; settings ~/.gemini/antigravity-cli/settings.json; skills in .agents/skills/. Custom subagents (antigravity.google/docs/subagents): .agents/agents/<name>.md or <name>/agent.md, frontmatter name, description, tools, model = inherit | flash | pro, subagent: true to be invokable via invoke_subagent.
