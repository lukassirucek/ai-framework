# Operating guide — how to run a project on the AI Framework (for Lukas)

Cheat sheet. Rules are in `RULES.md`; nothing leaves the machine without your OK (`rules/repos-and-releases.md`).

## 1. Say this → this happens
| You say | What happens |
| :-- | :-- |
| "Refresh the research" | The Drive research docs are exported again into `context/research/<name>.md` (summary on top, full text verbatim), changed claims listed as leads to verify |
| "Review <topic>" (business, products, customers, competition, market, brand, marketing, websites) | Findings in the matching `docs/` file, every fact with its source, gaps marked `TODO: confirm` |
| "Review site <url>" | Pages captured to `context/research/sites/`, findings (content, structure, SEO, speed, consent, accessibility) in `docs/websites.md` |
| "Competitor <name or url>" | Captured to `context/research/competitors/`, compared in `docs/competition.md` |
| "Propose …" | Proposal in `docs/strategy.md` (or the topic file), marked as proposal, with options and a recommendation |
| "Decide …" / "we decided …" | Entry in `docs/decisions.md` (date, decision, why, rollback) |
| "Build/new site <name>" | Repo in `code/<site>/` after you confirm name and remote, branch per topic, build and checks; you merge and push |
| `/release-check <site>` | qa-tester runs the gate on the exact commit and records PASS or FAIL |
| "Go live <site>" | Gate PASS (`rules/qa-gate.md`), then the exact deploy step shown for your OK, then `releases/RELEASE-LOG.md` |
| "Share <doc> with the client" | Version in the client's language written in `docs/<lang>/` (natively, not word for word) and `drive-share.py stamp`, then `scripts/drive-share.py publish <doc>` dry run (refuses TODOs, strips `<!-- internal -->` blocks), shown to you; on your OK `--go` writes a .docx to Drive `share/` and logs it in `status/SHARED.md` (`rules/client-data-privacy.md`) |
| `/standup` | Status from board, blockers and recent commits of all repos |
| "start the team", `/start-team [squad]`, `/team-mode …` | cmux tabs per role (`agents/TEAM-STARTUP.md`); squads: review, website, build, brand, release |
| "tell <role> to …" | `scripts/dispatch.sh` sends and logs it |
| "Status" / `/status` / "wrap up" | Board and blockers summary; today's status email (after `/setup`) |
| "Hand over to Gemini" | `scripts/memory-handover.py write …`; Gemini picks it up at session start |
| "What did we decide about …?" | `docs/decisions.md`, then `history/` |
| `/setup` | Status email address, confirmed twice |
| `/init-project` | Initialise a new project from a copy of this framework (`INIT.md`) |
| "Add / change a rule …" / "from now on always …" | `/rule <the rule>` or `python3 plugins/rules-standard/engine/rules.py add --module <m> --level <H|S|C|M> --text … --origin "<your words, verbatim>" --why …` (also `edit`, `retire`, `move`); it updates `RULES.md`, the module, the mirrors and the registry, and lints. Never edit rule files by hand (guard R1). Guide: `plugins/rules-standard/USER-GUIDE.md` |
| "Check the inboxes" | `/inbox-check` in a session of its own (it locks that session to reading), also run by the scheduled task; lists: `rules.py mailboxes`, `rules.py watch` |
| "Rules review" / "rule stats" | `/rules-review` (proposals, at most 4 per dialog) · `/rules-stats` (budgets, violations) |
| "Publish the framework" (framework folder only) | `python3 scripts/framework-public.py build -m "…"` dry run (refuses private words), shown to you; on your OK `--go`, then you push: `git push framework` |
| "Push the working copy" (framework folder only) | `git push private <branch>` on your OK (runs outside the sandbox) |

## 2. Claude and Gemini side by side
Same rules, memory and knowledge for both. Claude: `CLAUDE.md` + hooks. Antigravity / Gemini: `GEMINI.md`, no hooks, logs by hand. Different site or branch per tool; to continue each other's work, write a handover.

## 3. Sites
Each site is its own repo in `code/`, built with Lukas's Python + YAML template (`code/README.md`). Work on short branches from fresh `main`; you merge. Going live needs a QA PASS (`releases/README.md`). Override, your own terminal only: `RELEASE_GATE_OVERRIDE="reason" git push …`.

## 3b. Models
Opus: strategist, tech-lead, qa-tester. Gemini 4 Argon: web-dev, devops-coordinator. Sonnet: researcher, ux-visual-designer, marketing-seo. Fallback `no-argon`. Change in `scripts/data/agent-models*.txt`, then `python3 scripts/build-agent-adapters.py`.

## 4. Where things are
| What | Where |
| :-- | :-- |
| Tasks, blockers | `status/` |
| Findings, proposals, decisions | `docs/` |
| Source material | `context/research/`, Drive folder (`context/SOURCES.md`) |
| Site code | `code/` (own repos) |
| Prompt history | `history/` |
| Scripts, knowledge | `SCRIPTS.md`, `KNOWLEDGE.md` |
