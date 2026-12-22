---
title: "Claude Code auto memory and autoMemoryDirectory"
retrieved: 2026-10-21
fresh_until: 2026-11-20
query: "Claude Code auto memory autoMemoryDirectory setting MEMORY.md location project"
sources:
  - https://code.claude.com/docs/en/memory
  - https://github.com/anthropics/claude-code/issues/36636
tags: [claude-code, memory]
---

# Claude Code auto memory and autoMemoryDirectory

Sources: code.claude.com/docs/en/memory (WebFetch 2026-10-21, extracted lines) and GitHub issue anthropics/claude-code#36636.

Docs (extract):
- Two memory systems, both loaded each session: CLAUDE.md (you write) and auto memory (Claude writes). Auto memory: "Every session (first 200 lines or 25KB)". Subagents can have their own auto memory (subagent `memory` field, separate directory); the main conversation's auto memory is not loaded into subagents.
- On by default in local sessions. Toggle in `/memory` (saves `autoMemoryEnabled` to ~/.claude/settings.json); per project via `"autoMemoryEnabled": false`; env `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- Default location: `~/.claude/projects/<project>/memory/`, `<project>` derived from the git repo (worktrees share it). `CLAUDE_CODE_PROJECT_DIR_NAME` beside `CLAUDE_CONFIG_DIR` renames the project dir (v2.1.234+).
- Relocate: set `autoMemoryDirectory` in settings.json; "read from any settings scope: user, project, local, policy, or --settings". Example in docs: `"autoMemoryDirectory": "~/my-custom-memory-dir"`. In project `.claude/settings.json` or `.claude/settings.local.json` it is honored under the workspace-trust rule for hooks. With `permissions.blockReadsOutsideWorkingDirectories` on, no auto memory is loaded from/saved to a directory chosen by a repository-supplied settings file.
- Directory holds `MEMORY.md` (index, one line per memory) plus one topic file per memory (frontmatter `type`: four kinds). Machine-local; not shared across machines. Excluded from the transcript cleanup (`cleanupPeriodDays`).
- MEMORY.md: only first 200 lines / 25KB loaded; Claude Code warns when near the limit. CLAUDE.md files load up to 4 MiB; target <200 lines.
- `/memory` lists CLAUDE.md files and memory locations, toggles auto memory, opens the memory folder.

Issue #36636 (bug report): with `"autoMemoryDirectory": ".claude/memory"` in project `.claude/settings.json`, the `# auto memory` section of the system prompt still named the default `~/.claude/projects/<encoded-path>/memory/`, so the model used the default. No official fix recorded; workaround: put an explicit override in the project CLAUDE.md ("Use `.claude/memory/` at the project root as the auto memory directory. Do not use the default ~/.claude/projects/... memory path."). Relative-path support is implied by the report but not documented.
