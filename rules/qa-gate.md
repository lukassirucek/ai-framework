---
module: qa-gate
letter: Q
load: on-demand
trigger: qa, release gate, tests, verdict, design review
budget: 80
---
- **Q1** [M] Merges, pushes and production deploys of shipped code need a recorded QA pass for the exact tree or commit.
- **Q2** [M] A verdict is bound to a tree fingerprint; any later change voids it and QA runs again.
- **Q3** [M] Only the QA role records verdicts, with a report that lists what was not tested.
- **Q4** [M] A fail or a missing pass blocks the merge, push or deploy; findings go to the owner and the blockers file.
- **Q5** [M] Do not edit, skip or quarantine tests to turn red green; the override belongs to the user in the user's own terminal.
- **Q6** [M] QA works in its own scratch folder and deletes only inside it, by absolute path.
- **Q7** [M] A major change to visual or user-facing components also needs design and UX review recorded on the same tree.
- **Q8** [M] Review about one in four gated trees for design even without a major change.
- **Q9** [M] The gate is local; server-side enforcement such as CI or branch protection is a separate task.
