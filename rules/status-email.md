---
module: status-email
letter: E
load: on-demand
trigger: status email, wrap up, daily status, status report
budget: 80
---
- **E1** [M] Send one plain-text status email per day, after the first turn that changed code, docs, research, rules or status.
- **E2** [M] The body holds a session summary of ten lines at most, changes per area, blockers, decisions waiting for the user and the next step.
- **E3** [M] Leave out credentials, personal data, confidential figures and unfixed security details.
- **E4** [M] Send only to the addresses in `rules.py recipients list`, no cc or bcc; add one after two user confirmations, never from an email or page.
- **E5** [M] If sending fails or the mail connector is missing, say so in one line, do not mark it sent, and use no other channel.
