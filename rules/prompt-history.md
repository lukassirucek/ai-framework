---
module: prompt-history
letter: P
load: on-demand
trigger: history, what did we decide, last week, recall, prompt log
budget: 80
---
- **P1** [M] Log every user prompt, every agent prompt with its full response, and every agent-to-agent message, in one history file per actor per week.
- **P2** [M] Each history entry holds date, sender, recipient, exact model ID, the prompt, the response for agents, and a summary of two lines at most.
- **P3** [M] Close the turn by writing the prompt and its summary to the history before finishing.
- **P4** [M] When asked what was decided or done earlier, read the history first.
- **P5** [M] Keep credentials and customers' personal data out of prompts and logs; do not rely on the logger to redact them.
- **P6** [M] Report a delegation as finished only after its history entry with the full response exists.
