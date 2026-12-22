---
module: scripts-registry
letter: S
load: on-demand
trigger: script, shell helper, python helper, automation
budget: 80
---
- **S1** [M] Before writing any script, read the script index and list the scripts folder; run a matching script or extend a close one with a parameter.
- **S2** [M] Save every script, even a temporary one, in the project scripts folder with a purpose-and-usage header and an index entry in the same change.
- **S3** [M] When a listed script changes, update its index entry in the same change.
- **S4** [M] Scripts that write outside the project or delete anything default to dry run; keep secrets out of scripts and output.
