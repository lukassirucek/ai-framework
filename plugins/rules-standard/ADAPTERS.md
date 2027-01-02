# Adapters: verified hook facts per tool

Verified against the vendor documentation on 2026-12-16. Tool-specific facts live only in `engine/adapters/`; rules stay tool-neutral.

## Claude Code
Docs: https://code.claude.com/docs/en/hooks
- Config: `.claude/settings.json` `hooks`: `{Event: [{matcher, hooks: [{type: "command", command}]}]}`. Events used: SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, Stop.
- Project path variable: `$CLAUDE_PROJECT_DIR`. Our commands are `python3 "$CLAUDE_PROJECT_DIR/<plugin>/engine/rules.py" hook claude <kind>`.
- stdin fields: `session_id`, `cwd`, `hook_event_name`, `tool_name`, `tool_input`, `prompt`, `stop_hook_active`.
- Output: PreToolUse `hookSpecificOutput.permissionDecision` = allow, deny or ask, with `permissionDecisionReason`; context via `hookSpecificOutput.additionalContext`; Stop `{"decision": "block", "reason"}`. Exit 2 blocks and shows stderr.
- `ask` is supported. Permission entries (`Bash(git commit *)`) belong to the Claude permissions system; the `git-commit` starter is merged into `permissions.ask` of `.claude/settings.json` by `install init` and has no effect on the other tools.

## Gemini CLI
Docs: https://geminicli.com/docs/hooks/ and https://geminicli.com/docs/hooks/reference/
- Config: `.gemini/settings.json` `hooks`: `{Event: [{matcher, hooks: [{name, type: "command", command, timeout?}]}]}`. A matcher of `"*"` or `""` matches everything; lifecycle events match exact strings. Events used: SessionStart, BeforeAgent, BeforeTool, AfterTool, AfterAgent.
- Project path variable: `$GEMINI_PROJECT_DIR`.
- stdin fields: `session_id`, `cwd`, `hook_event_name`, `tool_name`, `tool_input`, `prompt`, `stop_hook_active`.
- Exit 2 blocks, with stderr as the reason; stdout must be pure JSON, so a no-op prints `{}`.
- `ask` is not supported: the adapter turns it into a deny with the guard message.
- Rules files: `RULES.md` is added to `context.fileName`; other keys of the settings file keep their order.
- Unverified: names of the web tools (`google_web_search`, `web_fetch`); a wrong name only means those calls are classed `other`.

## Antigravity
Docs: https://antigravity.google/docs/hooks?tab=ide and https://antigravity.google/docs/rules.md
- Config: `.agents/hooks.json` maps a hook name to an object: `{"rules-standard": {"enabled": true, "PreToolUse": [{matcher, hooks: [handler]}], "PostToolUse": [...], "SessionStart": [handler], "PreInvocation": [handler], "Stop": [handler]}}`. Handlers are `{type: "command", command, timeout?}`; events other than the two tool events take handlers directly. Matchers are regexes on the exact tool name.
- No project path variable is documented, and hooks start in `.agents/`, not in the project root (seen in a live session on 2027-01-01). Our commands step up to the root first and also work when started there.
- stdin (camelCase): `conversationId`, `cwd`, `hookEventName`, `lastUserInput`, `toolCall{name, args}`, `continuationActive`.
- Output: PreToolUse `{"decision": "allow|deny|ask|...", "reason"}`; PostToolUse `{}`; Stop `{"decision": "continue", "reason"}`; context via `injectSteps` from SessionStart or PreInvocation. The prompt kind is wired to PreInvocation and de-duplicated by prompt hash, because injected steps persist in the conversation.
- The docs say hooks fail open (a non-zero exit, timeout or invalid JSON is logged and ignored), but in that live session a PreToolUse command that exited 2 blocked every tool call. Policy decisions must be JSON with exit 0, so an internal error with a critical guard prints a deny decision instead of exiting 2.
- Rules directory `.agents/rules/` is scanned flat. Sources disagree on the file limit (12,000 characters per file vs 24,000 bytes plus a 20,000-token total); the generated mirror stays at or below 12,000 characters, and sync refuses to write a larger one.
- If a hook misbehaves, check `rules/_system/state/hook-errors.log`, and rely on the pre-commit lint as backstop. An `inject` guard has no effect on Antigravity `PreToolUse` (context can only be injected at session start or before a prompt); use `deny` or `ask` there.
- Reports say agents sometimes ignore rules and hooks, so the pre-commit lint hook backs enforcement.
- Tool names: `run_command`, `write_to_file`, `replace_file_content`, `multi_replace_file_content`, `view_file` and similar are mapped; an unknown name is classified from its words (write, create, replace, edit, command, ...) so a new file tool is guarded rather than ignored. Argument names for paths and commands (`TargetFile`, `AbsolutePath`, `CommandLine`, `path`, `command`) are all accepted. Still unverified against a live session.

## Codex CLI
Docs: https://developers.openai.com/codex/hooks (redirects to learn.chatgpt.com/docs/hooks); checked 2026-12-18.
- Config: `.codex/hooks.json` in the project (loaded only from trusted projects), or `~/.codex/hooks.json`; same shape as Claude Code: `{"hooks": {Event: [{matcher, hooks: [{type: "command", command, timeout}]}]}}`. Events used: SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, Stop. Hooks are on by default.
- Trust: a new or changed hook must be reviewed once with `/hooks` in the CLI. Until then it does not run, so guards do nothing: run `/hooks` after `install init` and after every `upgrade`.
- Project path: no environment variable. Hooks run from the session `cwd`, so our commands are `python3 "$(git rev-parse --show-toplevel)/<plugin>/engine/rules.py" hook codex <kind>` (a project must be a git repo, or the hook cannot find the engine).
- stdin fields: `session_id`, `cwd`, `hook_event_name`, `tool_name`, `tool_input`, `prompt`, `stop_hook_active`. Shell is `Bash` (`tool_input.command`). File edits are `apply_patch`: the patch text is in `tool_input.command` and may touch several files; the adapter reads every `*** Add/Update/Delete File:` and `*** Move to:` path and a path guard fires when any of them matches.
- Output: PreToolUse `hookSpecificOutput.permissionDecision` = deny, with `permissionDecisionReason`; context via `hookSpecificOutput.additionalContext`; Stop `{"decision": "block", "reason"}`. Exit 2 blocks. No `ask` is documented, so `ask` degrades to deny (as on Gemini CLI). Hosted tools such as web search do not trigger hooks.
- Rules file: Codex has no import syntax and stops reading project docs at 32 KiB (`project_doc_max_bytes`) without a warning. The `codex` mirror therefore inlines the core in a marked block of `AGENTS.md` (your own text outside the block is kept) and `sync` fails when the file would pass 32 KiB (lint L13). The `codex` mirror is opt-in (`--tools codex`) because Claude Code and others also read `AGENTS.md`.

## ChatGPT desktop and web
No hooks. `rules.py export` writes a plain-text block for Custom Instructions (limit 1,500 characters on Free and Go, 5,000 on Plus, Pro and business plans; `--plan free|paid`) and a project file with the core and all module rules without IDs. Lowest levels are left out first when the limit is too small; hard stops are never cut (error instead). Text only: nothing is enforced.

## Claude desktop and cloud chat
No hooks. Coverage is the core file plus the skill; see INSTALL.md.
