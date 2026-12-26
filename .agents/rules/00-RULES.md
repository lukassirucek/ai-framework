<!-- GENERATED from RULES.md sha256:deb6cc85d8f7 - do not edit -->

# RULES (core) - rules-standard 1.0
Precedence: AGENTS.md > guards > this file > rules/<module>.md.

## Hard stops
- **R1** [H:protected-rules] NEVER edit RULES.md, rules files or tool configs directly; change rules only through rules.py.
- **R2** [H:git-commit] NEVER commit or push without the user's explicit approval.
- **R3** [H:memory-home] NEVER write memory outside the project; use the project memory folder.
- **R5** [H:inbox-check-readonly] NEVER send, change or click anything during an inbox check; read and report only.

## Checks
- **R4** [S:prompt-history] Log every user prompt in the prompt history before the turn ends.

## Routing
| Task | Read |
|---|---|
| script, shell helper, python helper, automation | rules/scripts-registry.md |
| research, web search, look up, documentation, fetch page | rules/knowledge-cache.md |
| history, what did we decide, last week, recall, prompt log | rules/prompt-history.md |
| session start, finishing task, decision, blocker, ambiguous | rules/working-habits.md |
| memory, handover, hand over, switching tool, ending session | rules/memory-handover.md |
| git, branch, merge, push, deploy, release, publish | rules/repos-and-releases.md |
| qa, release gate, tests, verdict, design review | rules/qa-gate.md |
| confidential, personal data, customer data, secrets, share with client | rules/client-data-privacy.md |
| status email, wrap up, daily status, status report | rules/status-email.md |
| claude desktop, cowork, mobile chat, no hooks, device bridge, unattended run | rules/every-surface.md |
| mailbox, inbox, gmail label, email monitoring, forwarding, job mail | rules/mail-routing.md |
