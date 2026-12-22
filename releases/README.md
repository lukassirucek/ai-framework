# Releases

Components (one per site repo, defined in `scripts/data/release-components.json`): examples `www` (code/www.example.com) and `app` (code/app.example.com), replaced at init. Add sites there and in `scripts/data/release-checks.json`. Hosting per site: `docs/websites.md` (TODO: confirm).

## Gate (`rules/qa-gate.md`)
1. Code is committed in its repo and the working tree is clean.
2. `python3 scripts/release-gate.py run <component>`: automated checks on that commit (`scripts/data/release-checks.json`).
3. `qa-tester` tests by hand (checklist below) and writes `releases/qa/QA-YYYYMMDD-HHMM-<component>.md`: first line `Verdict: PASS` or `Verdict: FAIL`, then scope (commit), automated run, manual tests, findings, not tested.
4. `python3 scripts/release-gate.py record <component> --verdict pass|fail --report releases/qa/<file>.md --by qa-tester`.
5. Lukas confirms the release (`rules/repos-and-releases.md`). Deploy, then add a line to `RELEASE-LOG.md`.

Test files live in `.tmp/qa/<run>/`; QA deletes nothing outside `.tmp/qa/` (`rules/qa-gate.md`).

A new commit voids the PASS. Blocked without a PASS (Claude Code hook and pre-push hook): the deploy commands of each component, pushes to its `production` branch, and uploads (`lftp`, `sftp`, `scp`, `rsync`, `rclone`, `ncftpput`, `wput`) from or naming its repo. Not blockable: hosting consoles and desktop FTP clients, so run `release-gate.py verify <component>` first.

## Manual checklist
- **All:** every launch language (`rules/working-habits.md`), 360 / 768 / 1280 px, keyboard and focus, console and network errors, no secrets or personal data in the build.
- **Sites:** links and old-URL redirects, consent banner and that nothing loads before consent (`node scripts/check-site-consent.mjs <url>` on the preview), metadata, sitemap, robots, forms (test data only, no real submission), privacy and cookie texts, customer logos only with recorded consent (`rules/client-data-privacy.md`).
