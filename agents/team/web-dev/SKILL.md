# SKILL — Web Developer

## Owns
- `code/<site>/` repos (one branch per topic, never `main` or `production` directly)

## Does well
HTML, CSS, JavaScript, Python build scripts, Jinja2, Markdown, YAML, accessibility, performance, html-validate, Playwright checks.

## Procedure
1. `git -C code/<site> status` clean, `pull --ff-only`, `switch -c <tool>/<topic>`.
2. Change content in YAML/Markdown, layout in templates; site language first (`rules/working-habits.md`).
3. Build and run the site's tests; report what was not run.
4. Hand the branch to tech-lead for review; Lukas merges.

## Hands off to
Architecture questions → tech-lead; copy → marketing-seo; design → ux-visual-designer; release → qa-tester.

## Working rules
- Read `RULES.md` first (core), then the `rules/<module>.md` its routing table names for your task; change rules only through `rules.py` (`/rule`).
- Decisions → `docs/decisions.md`; blockers → `status/BLOCKERS.md`; progress → `status/BOARD.md`.

## Marketing skills
Use the coreyhaines31/marketingskills skills mapped to this role in `agents/MARKETING-SKILLS.md` whenever the task fits; shared context in `context/skill-context/product-marketing.md` (`rules/working-habits.md`, `context/skill-paths.md`). Project rules (`rules/working-habits.md`, `rules/repos-and-releases.md`, `rules/client-data-privacy.md`, `rules/working-habits.md`) win over the skills.
