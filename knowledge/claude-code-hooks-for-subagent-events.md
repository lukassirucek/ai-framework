---
title: "Claude Code hooks for subagent events"
retrieved: 2026-10-21
fresh_until: 2026-11-20
query: "claude code hooks PostToolUse SubagentStop input fields"
sources:
  - https://code.claude.com/docs/en/hooks
tags: [claude-code, hooks, subagents]
---

# Claude Code hooks for subagent events

Confirmed from the hooks reference (first ~100k chars; PostToolUse, SubagentStart and SubagentStop sections were truncated and NOT read):
- Common fields: session_id, prompt_id, transcript_path, cwd, permission_mode, hook_event_name.
- Tool events (PreToolUse, PostToolUse, PostToolUseFailure, PermissionRequest, PermissionDenied) add tool_name, tool_input, tool_use_id; matcher matches tool_name. tool_input shape depends on the tool.
- Subagent fields: agent_id, agent_type (e.g. "Explore", custom names). Tool hooks fired inside a subagent also get agent_id/agent_type. SubagentStart/SubagentStop match on agent type.
- Stop and SubagentStop: use last_assistant_message for the final text (transcript may lag).
Not confirmed: whether the subagent tool is named Task or Agent; the exact tool_input fields (prompt, subagent_type, description assumed) and tool_response structure; whether SubagentStop has agent_transcript_path.
Design consequence: scripts/prompt-log.py hook-agent matches Task|Agent|SendMessage and SubagentStop, parses defensively, never fails, and dedupes. Verify on Lukas's machine that history/ gets an entry after a subagent call.
