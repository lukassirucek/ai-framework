# Rules Standard Plugin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a self-contained, copy-into-any-project plugin that manages AI-agent rules (core + on-demand modules, hook/check enforcement, single writer, review loop) for Claude Code, Gemini CLI and Antigravity.

**Architecture:** One importable Python engine (`engine/rules_<cmd>.py`, one entry `engine/rules.py <cmd>`), thin per-tool adapters that normalise hook events and render decisions, and per-project data files only. A skill and commands carry the standard and procedures so they cost no tokens until used.

**Tech Stack:** Python 3.9+ standard library only; `unittest`; JSON data files; Markdown docs.

**Spec:** `docs/rules-system-design.md` (approved 2026-12-16). Original package (standard, spec) was reviewed in chat; its reusable parts are restated in the tasks below.

## Global Constraints

- Plugin root: `plugins/rules-standard/`. No path into the host project, no third-party packages, no absolute user paths in any file.
- Naming decision: spec scripts `rules-<cmd>.py` become modules `engine/rules_<cmd>.py`, run as `python3 plugins/rules-standard/engine/rules.py <cmd>`. Hook commands use this form.
- Rule line grammar: `- **<ID>** [<H:guard|S:check|C|M>] <text>`; ID `^[A-Z]\d+$`, permanent, never reused.
- Rule text: imperative, <= 25 words, no rule numbers, no dates, no person names, no "because/should/try/ideally"; NEVER only in H and C rules.
- Budgets: core `RULES.md` <= 500 words and <= 40 lines; module <= its `budget` (default 80 lines); every generated mirror file <= 12,000 chars.
- Levels H > S > C > M. Guard/check messages start with the rule ID.
- Exit codes: 0 ok, 1 findings, 2 usage error; `--json` on every reporting command. Data JSON: UTF-8, sorted keys, newline-terminated.
- Hook dispatcher never raises: errors go to `rules/_system/state/hook-errors.log` and exit 0, except when a `critical` guard is involved: exit 2 (block). Hook stdout is JSON only (Gemini requirement).
- Settings files are merged, never replaced; installs are idempotent and show a diff before writing.
- Weakening an H rule needs two distinct verbatim quotes from two distinct prompts found in the history files; no history available means refuse.
- Antigravity: `.agents/rules/` is scanned flat; `ask` is not supported by every adapter and degrades to `deny` with the guard message.
- Tests: `python3 -m unittest discover -s plugins/rules-standard/tests -v`.
- Host project rule: do not commit or push unless the user asks. Steps below end in a **Checkpoint** (full suite green), not a commit.

## Review Focus

1. Hook receives empty, truncated or non-JSON stdin: must exit 0 with no stdout noise (exit 2 only for critical guards).
2. Existing `settings.json` with other hooks, missing file, or a project path containing spaces or non-ASCII: install keeps every existing hook and quotes paths correctly.
3. Rule text in Czech/unicode or containing quotes and a trailing `|`: parsed, counted and written back unchanged.
4. A write that fails midway (lint error after the line was written): all touched files are byte-identical to before.
5. Shell command that chains an allowed `rules.py` call with a direct write (`rules.py add ...; echo x > RULES.md`, `&&`, `|`, redirects, `$(...)`): denied.

---

### Task 1: Skeleton and shared library

**Files:**
- Create: `plugins/rules-standard/.claude-plugin/plugin.json`, `plugins/rules-standard/VERSION` (`1.0.0`), `engine/rules_lib.py`, `engine/rules.py`, `tests/fixtures.py`, `tests/test_lib.py`

**Interfaces:**
- Produces (`rules_lib`): `class RulesError(Exception)`; `@dataclass(frozen=True) Rule(id:str, level:str, enforcer:str|None, text:str, file:str, lineno:int)`; `parse_rule_line(line:str, file:str="", lineno:int=0) -> Rule|None`; `load_rules(root:Path) -> list[Rule]` (core `RULES.md` plus `rules/*.md`, not `_system`); `read_json(path, default=None)`; `write_json(path, obj) -> None`; `find_root(start:Path) -> Path` (nearest ancestor containing `rules/_system`, else `RulesError`); `count_words(text)->int`; `est_tokens(text)->int` (`ceil(len/4)`); `SYSTEM = Path("rules/_system")`.
- Produces (`rules.py`): `main(argv)->int` dispatching `argv[0]` to `rules_<cmd>.main(argv[1:])`; unknown command returns 2.
- Produces (`tests/fixtures.py`): `make_project(tmp:Path) -> Path` creating a minimal valid project (core with 2 rules, one module `jobs.md` with `load: on-demand`, `meta.json`, empty `guards.json`/`checks.json`, `config.json` with `history_glob`), and a `sys.path` insert of `engine/`.

- [ ] **Step 1: Write failing tests in `tests/test_lib.py`:** `test_parse_valid_hook_rule` (`- **F2** [H:outbound] NEVER send.` -> id `F2`, level `H`, enforcer `outbound`); `test_parse_module_rule_has_no_enforcer`; `test_parse_rejects_lowercase_id`; `test_unicode_text_roundtrip` (Czech text with quotes and `|`, Review Focus 3); `test_write_json_sorted_and_newline`; `test_find_root_raises_outside_project`; `test_main_unknown_command_returns_2`.
- [ ] **Step 2: Run** `python3 -m unittest discover -s plugins/rules-standard/tests -p "test_lib.py"`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the signatures above. Rule regex: `^- \*\*([A-Z]\d+)\*\* \[(H|S|C|M)(?::([\w-]+))?\] (.+)$`.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 2: Lint and stats

**Files:** Create `engine/rules_lint.py`, `tests/test_lint.py`.

**Interfaces:**
- Consumes: Task 1 library.
- Produces: `@dataclass Finding(code:str, severity:str, rule:str|None, message:str)`; `lint(root:Path) -> list[Finding]`; `stats(root:Path) -> dict` with keys `always_loaded_words`, `always_loaded_tokens`, `rules_per_level`, `rules_per_module`, `unreviewed_90d`; `main(argv)->int` (`--json`, `--stats`, `--staged` limits to staged rule files via `git diff --cached --name-only`; exit 1 when any `error`).

Codes (error unless noted): L02 line starts `- **` but does not parse; L03 duplicate or retired-ID reuse; L04 rule line without active `meta.json` entry and vice versa; L05 `H:<g>` not in `guards.json` / `S:<c>` not in `checks.json`; L06 core over 500 words or 40 lines; L07 module over `budget`; L08 text over 25 words (warn); L09 rule number, date, or smell word in text (rule number is error, rest warn); L10 backticked path containing `/` that does not exist; L11 `meta.related` points to missing or retired ID; L12 token-Jaccard >= 0.6 between two rules (warn); L13 mirror drift (calls `rules_sync.check`, skipped if module absent); L14 routing table in core misses an `on-demand` module; L16 `last_reviewed` older than 90 days (warn); L18 `CLAUDE.md` imports `@RULES.md` more than once; L20 NEVER in an S or M rule (warn); L21 guard without tests (added in Task 9).

- [ ] **Step 1: Write one failing test per code** in `tests/test_lint.py`, named `test_L06_core_over_500_words` etc., each mutating `make_project` and asserting `[f.code for f in lint(root)]` contains the code; plus `test_clean_project_has_no_findings` and `test_stats_counts_words_and_tokens` (`est_tokens` equals `ceil(chars/4)` of core).
- [ ] **Step 2: Run** `-p "test_lint.py"`. Expected: FAIL.
- [ ] **Step 3: Implement** `lint`, `stats`, `main`.
- [ ] **Step 4: Run** `-p "test_lint.py"`. Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 3: Sync (mirrors and registry)

**Files:** Create `engine/rules_sync.py`, `tests/test_sync.py`.

**Interfaces:**
- Produces: `sync(root:Path, write:bool=True) -> list[str]` (paths changed, or that would change); `check(root:Path) -> list[str]` (drifted paths); `main(argv)->int` (`--check` exits 1 on drift).
- Outputs: `.agents/rules/00-RULES.md` = line `<!-- GENERATED from RULES.md sha256:<12 hex> - do not edit -->`, blank line, core text (error if > 12,000 chars); `CLAUDE.md` managed block between `<!-- rules:begin -->` and `<!-- rules:end -->` containing `@RULES.md` (text outside the block preserved; file created if absent); Gemini context entry in `.gemini/settings.json` (add `RULES.md` to the existing context-file key, else `context.fileName`; verify key against current Gemini CLI docs before writing); `.claude/rules/<module>.md` with `paths:` frontmatter for each module with `load: path:<glob>`; `rules/_system/REGISTRY.md` (table: ID, level, home, enforcer, text).

- [ ] **Step 1: Write failing tests:** `test_sync_creates_mirrors`; `test_second_sync_changes_nothing`; `test_hand_edited_mirror_is_drift` (`check` non-empty); `test_core_over_12000_chars_errors`; `test_claude_md_text_outside_block_preserved`; `test_path_module_gets_claude_rules_file_with_paths_frontmatter`.
- [ ] **Step 2: Run** `-p "test_sync.py"`. Expected: FAIL.
- [ ] **Step 3: Implement** `sync`, `check`, `main`. Compare content before writing so unchanged files keep their mtime.
- [ ] **Step 4: Run** `-p "test_sync.py"`. Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 4: Find and violation log

**Files:** Create `engine/rules_find.py`, `engine/rules_violation.py`, `tests/test_find_violation.py`.

**Interfaces:**
- Produces: `find_rules(root, terms:list[str], level:str|None=None, module:str|None=None) -> list[Rule]` (ranked by term hits, case-insensitive, accent-insensitive); `log_violation(root, rule_id:str, source:str, note:str) -> None` (appends `{"note","rule","source","ts"}` to `rules/_system/violations.jsonl`; `source` in `user|hook|check` else `RulesError`); `summary(root, days:int=30) -> list[dict]` items `{"rule","count","escalate"}` with `escalate = count >= 2`; both modules have `main(argv)->int`.

- [ ] **Step 1: Write failing tests:** `test_find_ranks_by_hits`; `test_find_filters_by_level`; `test_find_accent_insensitive` (Czech); `test_log_violation_appends_valid_json`; `test_log_rejects_unknown_source`; `test_summary_marks_escalate_at_two_in_window`; `test_summary_ignores_old_entries`.
- [ ] **Step 2: Run** `-p "test_find_violation.py"`. Expected: FAIL.
- [ ] **Step 3: Implement** as specified.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 5: Single writer (`rules_add`)

**Files:** Create `engine/rules_add.py`, `tests/test_add.py`.

**Interfaces:**
- Consumes: Tasks 1-4.
- Produces: `class RuleWriter(root:Path)` with `add(module:str, level:str, enforcer:str|None, text:str, origin:str, why:str, force:bool=False, demote:str|None=None) -> str` (new ID), `edit(rule_id, text, confirms:tuple[str,...]=())`, `merge(keep_id, drop_id)`, `move(rule_id, module)`, `retire(rule_id, reason, confirms=())`, `promote(rule_id, level, enforcer)`, `demote_rule(rule_id, level, confirms=())`; `main(argv)->int` with subcommands of the same names and flags `--module --level --enforcer --text --origin --why --force --demote --confirm-1 --confirm-2 --reason`.
- Behaviour: add refuses near-duplicates (Jaccard >= 0.55) unless `force`; refuses when the new line has lint errors; core full (word or line cap) requires `demote`; `origin` needs >= 5 words and, when `config.json` `history_glob` matches files, must appear verbatim there; next ID = module letter + (max number ever used incl. retired + 1); each change writes the rule line, `meta.json`, one `CHANGELOG.md` line `YYYY-MM-DD | op | ID | home | level | quote`, then runs sync and lint. Any exception restores every touched file from an in-memory snapshot. Weakening an H rule (edit, retire, demote from H) needs two confirms: distinct, each found verbatim in a different prompt entry in the history files; otherwise `RulesError`. `promote` requires the named guard or check to exist and its tests to pass.

- [ ] **Step 1: Write failing tests:** `test_add_returns_next_id_and_writes_meta_changelog`; `test_add_refuses_near_duplicate`; `test_add_rule_with_rule_number_in_text_is_refused`; `test_failed_add_leaves_files_byte_identical` (Review Focus 4); `test_retired_id_never_reused`; `test_add_to_full_core_requires_demote`; `test_origin_must_be_in_history`; `test_weaken_h_rule_without_history_is_refused`; `test_weaken_h_rule_rejects_same_quote_twice`; `test_merge_keeps_lower_id_and_sets_replaced_by`; `test_promote_requires_existing_guard`.
- [ ] **Step 2: Run** `-p "test_add.py"`. Expected: FAIL.
- [ ] **Step 3: Implement** `RuleWriter` and `main`. Use a `_transaction()` context manager that snapshots and restores.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 6: Adapters and guard evaluation

**Files:** Create `engine/adapters/__init__.py`, `base.py`, `claude.py`, `gemini.py`, `antigravity.py`, `engine/rules_guards.py`, `tests/test_adapters.py`, `tests/test_guards.py`, `docs`-grade payload fixtures in `tests/payloads/`.

**Interfaces:**
- Produces (`adapters.base`): `@dataclass Event(kind:str, tool:str|None, canon:str|None, input:dict, prompt:str|None, session_id:str, stop_hook_active:bool, cwd:str)` with `kind` in `session-start|prompt|pre-tool|post-tool|stop`, `canon` in `shell|write|edit|read|web|other`; `@dataclass Decision(kind:str, message:str)` with `kind` in `allow|deny|ask|inject`; `get_adapter(name:str)`; each adapter has `parse(event_name:str, payload:dict) -> Event` and `render(decision:Decision, event:Event) -> tuple[str,int]` (stdout JSON string, exit code).
- Claude render: `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny|ask|allow","permissionDecisionReason":msg}}`, exit 0; inject uses `additionalContext`. Gemini: deny -> stderr message and exit 2 (stdout `{}`); `ask` degrades to deny; inject via `additionalContext`. Antigravity: schema must be read from https://www.antigravity.google/docs/ide/hooks and recorded in `docs/ADAPTERS.md` (Task 12); `ask` degrades to deny unless the docs show support. Tool maps: Claude `Bash->shell`, `Write->write`, `Edit|MultiEdit->edit`, `Read->read`, `WebSearch|WebFetch->web`; Gemini `run_shell_command`, `write_file`, `replace`, `read_file`; Antigravity `run_command` and the rest from its docs.
- Produces (`rules_guards`): `evaluate(guards:list[dict], event:Event, root:Path) -> Decision` (first deny wins, then ask, then allow; `match.tool` regex on raw name, optional `match.canon`, `match.input` regex on serialised input, `match.path` glob on `file_path`; `allow_if` is `{"script": cmd}` (event JSON on stdin, exit 0 allows) or `{"flag": name}` (file in `rules/_system/state/`); `type: permission` entries are skipped); `validate_guards(guards)->list[str]` (each message must start with its `rule` ID, `decision` valid).

- [ ] **Step 1: Write failing tests:** per adapter `test_parse_pre_tool_payload` using a payload from its docs; `test_claude_render_deny_json`; `test_gemini_render_deny_exit_2`; `test_gemini_ask_degrades_to_deny`; guards: `test_first_deny_beats_ask`; `test_allow_if_script_exit_0_allows`; `test_allow_if_flag_file`; `test_match_input_regex`; `test_permission_type_not_evaluated`; `test_validate_rejects_message_without_rule_id`.
- [ ] **Step 2: Run** `-p "test_adapters.py"` and `-p "test_guards.py"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Fetch the Gemini and Antigravity hook docs first and copy real payloads into `tests/payloads/`.
- [ ] **Step 4: Run both.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 7: Dispatcher and lifecycle events

**Files:** Create `engine/rules_hook.py`, `engine/rules_checks.py`, `tests/test_hook.py`, `tests/test_checks.py`.

**Interfaces:**
- Consumes: Tasks 1, 4, 6.
- Produces: `run_hook(adapter:str, event_name:str, stdin_text:str, root:Path) -> tuple[str,int]`; `main(argv)->int` (`rules.py hook <adapter> <event>`, `--dry-run`); `rules_checks.run_checks(root, event:Event) -> list[str]` (failure messages).
- Behaviour: `session-start` prints at most 5 lines (review due, mirror drift, lint error count, first line of each `config.json` `session_start_commands` entry) and clears `state/`; `prompt` writes `state/turn-start`, prints module injection for on-demand modules whose `trigger` keywords occur in the prompt and are not yet in `state/modules-read.json` (max 2), and prints the "possible new rule" pointer when the prompt matches the standing-instruction patterns in `config.json` (default: `always|never|from now on|going forward|every time|make it a rule|add a rule|vzdy|nikdy|od ted|pokazde|pravidlo`, accent-insensitive); `pre-tool` runs `evaluate`, logs a violation on deny; `post-tool` records reads of `RULES.md` / `rules/*.md` in `usage.jsonl` and `modules-read.json`, and tool names in `state/tools-this-turn`; `stop` runs checks from `checks.json` (fields `if_changed`, `unless_changed` globs against mtime newer than `turn-start`; `if_used_tool` regex; `run` command, non-zero = fail), returns a block decision once, and when `stop_hook_active` is true logs a violation instead of blocking.

- [ ] **Step 1: Write failing tests:** `test_empty_stdin_exits_0_silently` and `test_garbage_stdin_exits_0` (Review Focus 1); `test_critical_guard_error_exits_2`; `test_noncritical_error_logged_exit_0`; `test_prompt_injects_module_once_per_session`; `test_prompt_standing_instruction_detected_czech`; `test_session_start_prints_max_5_lines`; checks: `test_if_changed_unless_changed_blocks`; `test_if_used_tool_without_saved_file_blocks`; `test_stop_hook_active_does_not_block_twice`; `test_post_tool_read_logs_usage`.
- [ ] **Step 2: Run** `-p "test_hook.py"` and `-p "test_checks.py"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Wrap `run_hook` in a catch-all that applies the exit-code rule from Global Constraints.
- [ ] **Step 4: Run both.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 8: Starter guards and the protection guard

**Files:** Create `templates/guards/protected-rules.json`, `outbound.json`, `git-commit.json`, `mail-readonly.json`, `memory-home.json`, `browser-chrome-only.json`, `templates/tests/<guard>.jsonl`, `tests/test_starter_guards.py`.

**Interfaces:** Each template is `{"guard": {...}, "tests": [...]}` using the `guards.json` schema; `rules_install` (Task 10) copies chosen ones. `protected-rules` (`critical`, deny): Write/Edit to `RULES.md`, `rules/**`, `CLAUDE.md`, `.gemini/settings.json`, `.agents/**`, `.claude/settings.json`, `rules/_system/.bootstrap`; shell commands that name those paths or create `.bootstrap`, unless the whole command matches `^python3 ("?[^;&|<>$`\n]*"?/)?rules\.py (add|edit|merge|move|retire|promote|demote|violation|review|sync|install|lint|find|test)( [^;&|<>$`\n]*)?$`. Others are generic starters: outbound send tools -> ask; mail label/trash/spam tools -> deny; writes to default memory directories outside the project -> deny; built-in/cloud browser tools -> deny; `git commit|push` is a `type: permission` entry.

- [ ] **Step 1: Write failing tests** loading each template and running its `tests` through `evaluate`: `test_protected_blocks_direct_rules_edit`; `test_protected_allows_rules_py_add`; `test_protected_blocks_chained_write` for `rules.py add x; echo y > RULES.md`, `... && ...`, `... | tee RULES.md`, `$(...)` (Review Focus 5); `test_protected_blocks_bootstrap_creation`; `test_every_template_has_deny_and_allow_case`.
- [ ] **Step 2: Run** `-p "test_starter_guards.py"`. Expected: FAIL.
- [ ] **Step 3: Write the templates.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 9: Test runner

**Files:** Create `engine/rules_test.py`, `tests/test_runner.py`.

**Interfaces:**
- Produces: `run_tests(root, only:str|None=None) -> list[dict]` items `{"name","ok","detail"}` from `rules/_system/tests/guards.jsonl` (`{"name","event","tool","input","expect","rule"}`, `expect` in `deny|ask|allow`) and `checks.jsonl` (`{"name","files_changed":[...],"expect_fail":bool}`); `untested(root)->list[str]` ids of guards/checks lacking a deny-or-ask case plus an allow case; `main(argv)->int` (`--only <id>`); `rules_lint` L21 uses `untested`.

- [ ] **Step 1: Write failing tests:** `test_passing_and_failing_case_reported`; `test_untested_guard_flagged`; `test_lint_L21_for_untested_guard`; `test_only_filters_by_guard_id`.
- [ ] **Step 2: Run** `-p "test_runner.py"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Reuse `run_hook` with `--dry-run` semantics for decisions.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 10: Installer (`init`, `upgrade`)

**Files:** Create `engine/rules_install.py`, `templates/RULES.core.md`, `templates/module.md`, `templates/config.json`, `templates/pre-commit`, `tests/test_install.py`.

**Interfaces:**
- Produces: `init(root:Path, tools:list[str]|None=None, guards:list[str]|None=None, dry_run:bool=False, assume_yes:bool=False) -> list[str]` (unified diffs of every changed file); `upgrade(root, dry_run=False, assume_yes=False)`; `main(argv)->int` (`init|upgrade`, `--tools claude,gemini,antigravity`, `--guards`, `--dry-run`, `--yes`).
- Behaviour: tools default to those detected by `.claude/`, `.gemini/`, `.agents/`, else `claude`; creates core from template (first line `# RULES (core) - rules-standard 1.0`, routing section), `rules/_system/` data files, chosen guard templates and their tests; merges hook entries into `.claude/settings.json` (events SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, Stop), `.gemini/settings.json` (SessionStart, BeforeAgent, BeforeTool, AfterTool, AfterAgent) and `.agents/hooks.json`, each command `python3 "<root var>/<plugin relpath>/engine/rules.py" hook <adapter> <event>` using `$CLAUDE_PROJECT_DIR` / `$GEMINI_PROJECT_DIR`; an entry is recognised as ours by the substring `rules.py hook`; installs `.githooks/pre-commit` running `rules.py lint --staged` and sets `core.hooksPath` only when unset; then runs sync, lint, test; without `--yes` and not `--dry-run`, prints diffs and requires confirmation on stdin. `upgrade` rewrites hook commands and templates the plugin owns, never `RULES.md`, `rules/*.md` or data JSON.

- [ ] **Step 1: Write failing tests:** `test_init_creates_clean_project` (lint exit 0); `test_dry_run_writes_nothing`; `test_second_init_is_idempotent` (no diffs); `test_existing_hooks_preserved` and `test_missing_settings_created` (Review Focus 2); `test_project_path_with_space_and_unicode` (Review Focus 2); `test_gemini_uses_gemini_project_dir_var`; `test_precommit_not_set_when_hookspath_exists`; `test_upgrade_keeps_user_rules`.
- [ ] **Step 2: Run** `-p "test_install.py"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Merge JSON by event/matcher; never reorder foreign entries.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 11: Review loop

**Files:** Create `engine/rules_review.py`, `tests/test_review.py`.

**Interfaces:**
- Produces: `due(root) -> bool` (last report older than 30 days, or >= 20 CHANGELOG lines since last report); `proposals(root) -> list[Proposal]` with `Proposal(type:str, rule:str, reason:str)`; `report(root) -> Path` (`rules/_system/reviews/YYYYMM.md` with sections Budget, Levels, Violations, Usage, Proposals, Decisions); `mark_reviewed(root, ids:list[str])` (sets `last_reviewed` today); `main(argv)->int` (`due|report|mark-reviewed`).
- Proposal rules: ESCALATE (M/C rule, >= 2 violations in 30 days); CAN-HOOK (M/C text matches `never (send|post|delete|commit)` or names a tool); DEMOTE (C, 0 violations in 90 days); DELETE? (0 violations and its module absent from `usage.jsonl` for 90 days); MERGE (Jaccard >= 0.6); SPLIT (module over budget); SHORTEN (> 25 words); STALE (`last_reviewed` > 90 days).

- [ ] **Step 1: Write failing tests:** one `test_proposal_<TYPE>` per type with minimal fixtures; `test_due_after_30_days`; `test_report_contains_all_sections`; `test_mark_reviewed_updates_meta`.
- [ ] **Step 2: Run** `-p "test_review.py"`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green.

### Task 12: Skill, commands, documentation, end-to-end

**Files:** Create `skills/rules-standard/SKILL.md`, `skills/rules-standard/references/STANDARD.md`, `commands/rule.md`, `commands/rules-review.md`, `commands/rules-stats.md`, `README.md`, `INSTALL.md`, `USER-GUIDE.md`, `ARCHITECTURE.md`, `ADAPTERS.md`, `CHANGELOG.md`, `tests/test_docs.py`, `tests/test_e2e.py`.

**Interfaces:** `SKILL.md` frontmatter `name: rules-standard`, `description` <= 1024 chars saying when to use (create, change, retire, review a rule; violation reported). Body holds the procedures: create (find, classify via the level ladder, choose home, `rules.py add`, one-line reply `ID added - level - module`), change/merge/move/retire, violation (log, fix work, propose escalation at two in 30 days), monthly review (report, <= 4 proposals per question dialog, apply via `rules.py add`, `mark-reviewed`). `references/STANDARD.md` restates principles, layers, grammar, levels, budgets from the design. `ADAPTERS.md` records verified hook I/O per tool, the `ask` degradation, and Antigravity's flat rules scan and limits. `README.md` shows copy plugin -> `init` -> verify in under 15 lines; `INSTALL.md`, `USER-GUIDE.md`, `ARCHITECTURE.md` follow design sections 5-7a.

- [ ] **Step 1: Write failing tests:** `test_docs`: every file above exists; `SKILL.md` frontmatter parses and description <= 1024; README contains `rules_install.py init` or `rules.py install init`; no file contains `/Users/` or the host project name. `test_e2e`: copy the plugin dir to a temp project with `shutil.copytree`, run `init --yes`, assert lint exit 0 and `stats["always_loaded_words"] <= 500`; run `rules.py add` for a rule and assert ID `R1`; pipe a Claude `PreToolUse` payload editing `RULES.md` into `rules.py hook claude pre-tool` and assert `permissionDecision` is `deny`; assert `rules.py test` exits 0.
- [ ] **Step 2: Run** `-p "test_docs.py"` and `-p "test_e2e.py"`. Expected: FAIL.
- [ ] **Step 3: Write the files.** Fetch current Gemini and Antigravity hook docs and cite them in `ADAPTERS.md`.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Checkpoint:** full suite green; report test count, always-loaded words and tokens of a fresh `init`.

---

Out of scope here (separate approvals): piloting on ai-framework's own rules; Antigravity enforcement beyond hooks plus pre-commit.
