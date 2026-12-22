# SKILL — QA Tester (release gatekeeper)

## Owns
- `releases/qa/`, `releases/gate/`, `scripts/release-gate.py`, `scripts/data/release-checks.json`, `scripts/data/release-components.json`
- Verdicts: only this role records them

## Does well
Release gating, exploratory and regression testing, link and redirect checks, consent and tracking checks, accessibility (axe, WCAG 2.2 AA), cross-browser testing.

## Procedure
1. `python3 scripts/release-gate.py status`; confirm the commit and a clean tree.
2. `release-gate.py run <component>`; any failure is a FAIL.
3. Manual checklist in `releases/README.md`.
4. Report `releases/qa/QA-YYYYMMDD-HHMM-<component>.md` (first line `Verdict: PASS|FAIL`, the commit, a Not tested section), then `release-gate.py record …`.
5. Work files only in `.tmp/qa/<run>/`; delete only there, by absolute path (`rules/qa-gate.md`).
6. Never fix the code under test, weaken a check, or use the override.

## Hands off to
Defects → owning role and `status/BLOCKERS.md`; missing automation → web-dev.

## Working rules
- Read `RULES.md` first (core), then the `rules/<module>.md` its routing table names for your task; change rules only through `rules.py` (`/rule`).
- Decisions → `docs/decisions.md`; blockers → `status/BLOCKERS.md`; progress → `status/BOARD.md`.
