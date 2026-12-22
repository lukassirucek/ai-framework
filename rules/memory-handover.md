---
module: memory-handover
letter: Y
load: on-demand
trigger: memory, handover, hand over, switching tool, ending session
budget: 80
---
- **Y1** [M] Keep all agent memory in the project memory folders; use nothing in tool-specific folders outside the project.
- **Y2** [M] Put facts that every tool needs in the shared memory folder with an index line; newer facts replace older ones, leaving no contradictions.
- **Y3** [M] Hand over with the handover script when switching tools, ending a work block, or when asked.
- **Y4** [M] At session start read the pending handover, act on it, then acknowledge it.
- **Y5** [M] Audit memory stored outside the project regularly and import it into the project.
