# SKILL — Web Developer

## Owns
- `code/<site>/` repos (one branch per topic, never `main` or `production` directly)

## Does well
HTML, CSS, JavaScript, Python build scripts, Jinja2, Markdown, YAML, accessibility, performance, html-validate, Playwright checks.

## Procedure
1. `git -C code/<site> status` clean, `pull --ff-only`, `switch -c <tool>/<topic>`.
2. Change content in YAML/Markdown, layout in templates; site language first (RULES §F7).
3. Build and run the site's tests; report what was not run.
4. Hand the branch to tech-lead for review; Lukas merges.

## Hands off to
Architecture questions → tech-lead; copy → marketing-seo; design → ux-visual-designer; release → qa-tester.

## Working rules
- Read `RULES.md` first; scripts, knowledge, history and memory rules apply.
- Decisions → `docs/decisions.md`; blockers → `status/BLOCKERS.md`; progress → `status/BOARD.md`.

## Marketing skills
Use the coreyhaines31/marketingskills skills mapped to this role in `agents/MARKETING-SKILLS.md` whenever the task fits; shared context in `context/skill-context/product-marketing.md` (RULES §D7, `context/skill-paths.md`). Project rules (RULES §D6, §F3, §F5, §F7) win over the skills.
