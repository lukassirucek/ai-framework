# Install

## Requirements
- Python 3.9 or newer on `PATH` as `python3`. No packages.
- git is optional; with it, a pre-commit lint hook is installed.

## Steps
1. Copy this folder to `<project>/plugins/rules-standard/` (any path inside the project works; hook commands are relative to it).
2. From the project root:
   ```bash
   python3 plugins/rules-standard/engine/rules.py install init --dry-run
   python3 plugins/rules-standard/engine/rules.py install init
   ```
   `init` builds every change in a scratch copy, prints the diff, and writes only after you answer `y` (`--yes` skips the question).
3. Verify: `rules.py lint` exits 0, `rules.py test` exits 0, and a new agent session prints no `REVIEW DUE` or lint line at start.

## What init does
- Tools: wires every tool whose folder exists (`.claude/`, `.gemini/`, `.agents/`); with none present it wires Claude Code. Override with `--tools claude,gemini,antigravity,codex` (Codex is wired when `.codex/` exists). Codex hooks need a one-time `/hooks` review in the Codex CLI; see ADAPTERS.md.
- Creates `RULES.md` (core skeleton) and `rules/_system/` data files if they are missing; existing files are never overwritten.
- Installs the `protected-rules` guard and its rule. Add more guards with `--guards protected-rules,outbound,git-commit,mail-readonly,memory-home,browser-chrome-only`; each adds its own core rule. `--guards protected-rules,prompt-history` also installs the end-of-turn prompt-history check (see USER-GUIDE.md).
- With the `browser-chrome-only` guard, `init` asks which websites need the Chrome extension. Given a list, the rule and its guard cover only those domains and their subdomains; other sites may use any browser. Left empty, the Chrome extension is used for all browsing. Without a terminal, or with `--yes`, nothing is asked: pass `--chrome-sites example.com,example.org`, or omit it for all browsing. An agent running the setup asks the user first. Change the list later with `rules.py sites` (USER-GUIDE.md).
- Merges hook entries into `.claude/settings.json`, `.gemini/settings.json`, `.agents/hooks.json` and `.codex/hooks.json`. Foreign hooks are preserved and never reordered; a file that is not valid JSON stops the install before anything is written.
- Generates the mirrors for each tool (`CLAUDE.md` import block, `.gemini/settings.json` context file name, `.agents/rules/00-RULES.md`, and for Codex a marked core block in `AGENTS.md`).
- Installs `.githooks/pre-commit` and sets `core.hooksPath` to `.githooks` only when it is unset, also when no file needs a change: git config is not cloned, so run `init` once in every fresh clone or after `git init`. An existing foreign pre-commit or hooks path is left alone and reported.
- For Claude Code, copies the skill and the commands `/rule`, `/rules-review`, `/rules-stats` into `.claude/skills/rules-standard/` and `.claude/commands/` with the real plugin path filled in, so Claude finds them. `upgrade` refreshes these copies. Gemini CLI and Antigravity get rules, hooks and mirrors; the skill file is read from the plugin folder (the new-rule hint in the prompt hook names its path).
- With the `git-commit` guard, merges entries for `git commit` and `git push`, also with options in front such as `git -C <path> push`, into `permissions.ask` of `.claude/settings.json`; existing entries are kept.
- Running `init` again changes nothing.

## Rule packs (ready-made modules)
`rules.py install pack --list` shows the packs that ship with the plugin: scripts-registry, knowledge-cache, prompt-history (with its enforced check), memory-handover, working-habits, repos-and-releases, qa-gate, client-data-privacy, status-email, job-search, finance-data, bilingual-static-site, shared-app-repo, drive-publish, drop-folder-ingest, mail-routing and every-surface (rules that must also hold on chat and other surfaces without hooks). They were distilled from rules used across earlier projects, with project names, paths and people removed.

`rules.py install pack NAME` creates the module with its rules, adds its routing row to the core and lints; it takes the next free module letter when the pack's own is taken (`--letter X` to choose), and refuses a pack that is already installed. Only the packs you install cost anything: a pack is loaded on its trigger words, not always.

Your own packs: put `NAME.json` files in any folder and pass `--from DIR` (`--list` shows them too). Shape: `{"name", "description", "letter", "trigger", "rules": [{"level": "M", "text": "..."}], "guards": ["prompt-history"]}`; only C and M rules are allowed (H and S rules need a guard or check, which `guards` can bring from the plugin's templates).

## Add a module
```bash
python3 plugins/rules-standard/engine/rules.py install module jobs --letter F --trigger "job posting, application, CV"
```
Creates `rules/jobs.md`, registers it, and adds its row to the routing table in the core. The hook then tells the agent to read the module when a trigger word appears.

## Upgrade
Replace the plugin folder with the new version, then run `rules.py install upgrade` (`--dry-run` first). It rewrites hook commands, the pre-commit hook and the generated mirrors. It never touches `RULES.md`, `rules/*.md` or the data JSON. When the CHANGELOG names a changed guard, update the installed one with `rules.py install guard NAME`: it shows the diff, asks, and replaces that guard and its tests by the current template (your own edits to them are lost; the rule text and other guards stay).

## Remove
Delete the entries whose command contains `rules.py hook` from the three settings files (Antigravity: the `rules-standard` block in `.agents/hooks.json`), delete `.githooks/pre-commit` if it is ours, and delete the plugin folder. Your rules stay as plain Markdown.

## Claude desktop and cloud chat
No hooks run there. Coverage is the core file (imported through `CLAUDE.md` or pasted into project instructions) plus the skill in `skills/rules-standard/`. If a shell is available the same `rules.py` commands work; otherwise the skill proposes the exact command lines for you to run.

## ChatGPT desktop and web
No hooks run there. Run `python3 plugins/rules-standard/engine/rules.py export --plan paid --write` and paste `rules/_system/export/chatgpt-custom-instructions.txt` into Custom Instructions; upload `chatgpt-project-rules.md` to a ChatGPT project. Re-run after rule changes.

## Troubleshooting
- A hook misbehaves: read `rules/_system/state/hook-errors.log`. Hooks never break the tool; they log and exit 0 (a failing critical guard blocks instead).
- Test a hook by hand: `echo '{"tool_name":"Write","tool_input":{"file_path":"RULES.md"}}' | python3 plugins/rules-standard/engine/rules.py hook claude pre-tool --dry-run`.
- `lint` reports mirror drift: run `rules.py sync`.
