# Rules System: design (proposal, not yet approved)

Status: APPROVED by the user 2026-12-16 (voice). Built as `plugins/rules-standard/` v1.0.0 (phases 1–6); phase 7 (pilot on this framework) done 2026-12-22, see `docs/decisions.md`. Source: review of the "Rules Standard v1.0" package (01 standard, 02 spec, 03 migration) plus the user's goal. Marked **[call]** = my decision, change if wrong.

## 1. Intent
A reusable system that manages AI-agent rules so they are cheaper in tokens, faster to follow, clearer, and enforced by machines instead of by the agent's memory. Project-agnostic. Works with Claude Code, Gemini CLI, Antigravity, and Claude desktop/cloud chat.

## 2. Goals / non-goals / anti-goals
Goals
- Always-loaded rule text <= 500 words (L0 + core). Everything else loads on trigger.
- Rules that can be matched are enforced by hooks or end-of-turn checks (H, S levels); prose (C, M) only for the rest.
- One engine; per-tool adapters only translate events, tool names and output schemas.
- Rules change only through one script, on explicit user instruction in chat.
- Measured: violations and module use are logged; a monthly review proposes escalate / merge / shorten / delete.
- Standard and procedures cost zero tokens until needed (they live in a skill).

Non-goals
- Migrating any specific project's rules (ai-framework is the first consumer; its migration is a separate task).
- Security against a hostile agent. Guards are strong speed bumps, not a sandbox.
- Replacing AGENTS.md; L0 stays user-edited by hand.

Anti-goals (failure even if it "works")
- More machinery than the rules it governs; a core that grows back; guards that block legitimate work so often that users disable them.

## 3. Constraints (verified 2026-12-16)
- Gemini CLI: hooks in `.gemini/settings.json` (BeforeTool, AfterTool, AfterAgent, SessionStart...), on by default from v0.26; stdout must be pure JSON. https://geminicli.com/docs/hooks/
- Antigravity: hooks in `.agents/hooks.json` (PreToolUse, PostToolUse); rules in `.agents/rules/*.md`, flat scan only. https://www.antigravity.google/docs/ide/hooks , https://antigravity.google/docs/rules.md
- Antigravity rule-file limit is inconsistent in sources: 12,000 chars (third-party guides) vs 24,000 bytes + 20,000-token aggregate (official docs). **[call]** design to the stricter 12,000 chars per file.
- Users report Antigravity agents sometimes ignore rules and hooks; Antigravity enforcement is backed by pre-commit lint.
- Claude desktop/cloud chat: no hooks. Coverage = core rules + the skill only.
- Claude Code permission syntax and hook output schema must be re-verified against current docs at build time; tests lock behaviour.

## 4. Approaches considered
- A. Copy scripts, data and standard into every project (original package). Drifts per project; every repo carries all machinery.
- B. Claude Code plugin: engine, skill, commands in one place; projects hold data only. One-command upgrades; standard costs no tokens until the skill triggers.
- C. B plus a standalone CLI/pre-commit path and generated adapter configs for Gemini CLI and Antigravity. **Chosen by the user.**

## 5. Architecture
Location **[call]**: `plugins/rules-standard/` inside ai-framework (user's choice), shaped so it can be moved to its own repo.

```
plugins/rules-standard/
  .claude-plugin/plugin.json
  skills/rules-standard/SKILL.md     create / change / retire / review procedures (loaded on trigger)
    references/STANDARD.md  SPEC.md
  commands/                          /rule, /rules-review, /rules-stats
  hooks/hooks.json                   Claude Code wiring -> engine
  engine/
    rules-hook.py                    dispatcher, normalises events from all tools
    adapters/{claude,gemini,antigravity}.py   event + schema translation
    rules-lint.py rules-sync.py rules-find.py rules-add.py
    rules-violation.py rules-review.py rules-test.py rules-install.py
  templates/                         core skeleton, module header, guards/checks examples
```

Project data (the only thing a project owns):
```
RULES.md                core, <=500 words incl. L0 share
rules/<module>.md       on-demand modules
rules/_system/{meta,guards,checks}.json, CHANGELOG.md, REGISTRY.md (generated), violations.jsonl, usage.jsonl, tests/
```

`rules-install.py` writes the per-tool wiring into the project (`.claude/settings.json` merge, `.gemini/settings.json` hooks, `.agents/hooks.json`, pre-commit). It always **merges** with existing hooks and shows a diff first.

Naming (plan decision): spec script names `rules-<cmd>.py` are implemented as modules `engine/rules_<cmd>.py`, run through one entry `engine/rules.py <cmd>`.

## 6. Key mechanisms
1. Levels H > S > C > M; choice ladder: can it be blocked -> H; can it be verified after -> S; applies to all tasks -> C; else M.
2. Guards (`guards.json`): deny / ask / inject, first deny wins; `critical` guards fail closed. Tool-name regexes are per adapter, rules stay tool-neutral.
3. Checks (`checks.json`): run at Stop / AfterAgent; block the turn end once, then log.
4. Just-in-time loading **[call]**: a prompt hook matches module trigger keywords and injects "read rules/<module>.md". Replaces reliance on the agent reading a routing table. Routing table stays in core as fallback for tools without hooks.
5. Single writer: `rules-add.py add|edit|merge|move|retire|promote|demote`; dedupe, budget, smell lint, sync, tests, rollback on failure.
6. Review loop: monthly `rules-review.py report`; proposals ESCALATE, CAN-HOOK, DEMOTE, DELETE?, MERGE, SPLIT, SHORTEN, STALE; user decides via choice dialog.
7. Token measurement **[call]**: `--stats` reports estimated tokens (chars/4), not only words, for always-loaded text and per-module load cost.

## 7. Changes against the original package
- Cross-rule references (agreed with the user): rule text never contains rule numbers. Exceptions are written in words inside the restrictive rule (e.g. "except the daily status email"). Procedures and borrowed definitions are named by concept or file (e.g. "the confidential information defined in the client data rule"). The numeric link goes in `meta.json` (`related`); lint flags it when a merge or retirement breaks it.
- `rules-protected` guard: exact-match the allowed command (`python3 scripts/rules-*.py` with no `;`, `&&`, `|`, redirects); also protect creation of `.bootstrap`.
- Two-confirmation weakening: quotes must exist in the prompt history; if history is unavailable, refuse (fail closed).
- Hook output and permission syntax: verify per tool at build time; use the non-deprecated Bash permission form.
- Settings are merged, never replaced; existing project hooks are preserved.
- Antigravity file budget 12,000 chars per generated file; core mirror must fit.
- Open decision 4 resolved: all three tools support hooks. H guards ported via adapters; Antigravity also gets pre-commit.
- Original open decisions kept: knowledge-first guard per session **[call]**; confidential-terms scan optional **[call: off]**.

## 7a. Portability and documentation (user requirement, approved)
- The plugin folder is self-contained: Python 3 standard library only, no paths into ai-framework. Copy `plugins/rules-standard/` into any new project, then run `python3 plugins/rules-standard/engine/rules-install.py init`.
- `init` instantiates the system: creates `RULES.md` core skeleton, `rules/` and `rules/_system/` data files, wires hooks for the tools it detects (Claude Code, Gemini CLI, Antigravity) by merging with existing settings after showing a diff, installs pre-commit, runs lint and tests. `init --dry-run` changes nothing.
- Plugin docs ship inside the plugin: `README.md` (what and why, 1 page), `INSTALL.md` (copy, init, verify), `USER-GUIDE.md` (add/change/retire a rule, handle a violation, run a review), `ARCHITECTURE.md` (layers, levels, dispatcher, adapters, data files), `ADAPTERS.md` (per-tool hook facts and limits), `CHANGELOG.md`, `VERSION`.
- Upgrade: replace the plugin folder, run `rules-install.py upgrade`; project data is never overwritten.
- Dynamic loading: only the core is always loaded. Modules carry `load: on-demand | path:<glob> | skill:<name>` and trigger keywords. Claude Code: prompt hook injects "read rules/<module>.md" on keyword match; path-scoped modules via `.claude/rules/`. Gemini CLI and Antigravity: the same hook where available, plus the routing table in core. Chat: routing table only.

## 8. Build phases (each ends with lint + tests green, 5-line report, wait for "go")
1. Foundation: engine skeleton, lint, sync, find, meta.json, core + module templates, stats.
2. Guards: dispatcher pre-tool, guards.json, rules-test, Claude adapter; outbound, git, mail-readonly, browser, memory-home guards as templates.
3. Verifier: stop checks, session-start (<=5 lines), prompt hook with module injection.
4. Writer: rules-add, violation log, rules-protected guard.
5. Adapters: Gemini CLI and Antigravity wiring, pre-commit, install script.
6. Review loop: rules-review, usage log, skill + commands, first report.
7. Pilot on ai-framework (separate approval): migrate its rules, measure before/after.

## 9. Left to the builder
Exact JSON schemas of each tool's hook I/O (verify live), token estimator details, similarity metric for dedupe, test fixtures, plugin packaging format.

## 10. Open for the user
- Approve this design (then: implementation plan).
- Confirm [call] items in sections 3, 5, 6, 7.
