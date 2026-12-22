---
description: Run the release gate for a site (qa-tester)
---
Component: `$ARGUMENTS` (a key of `scripts/data/release-components.json`, e.g. www | app; ask if empty). Follow `releases/README.md` as the `qa-tester` agent: `python3 scripts/release-gate.py status`, then `run`, manual tests, report in `releases/qa/`, then `record`. Report verdict, findings and what was not tested. Do not deploy, push or upload anything (`rules/repos-and-releases.md`).
