---
title: "Gmail connector draft attachment limit"
retrieved: 2026-11-09
fresh_until: 2026-12-09
query: "gmail create_draft attachment size"
sources:
  - tool error from the Gmail connector, 2026-11-09
tags: [gmail, tools, attachments]
---

# Gmail connector draft attachment limit

Observed 2026-11-09: create_draft with a 3.5 MB PDF attachment failed: "over the 4.2 MB limit for connector calls from this session ... room for about 3.1 MB of files". Retrying does not help. Fix: a compact 137 KB version of the PDF was made; staged it with device_stage_files, hashed it with sha256sum in the container, passed sha256:<hash>:/mnt/user-data/uploads/<file> as the attachment content. replyToMessageId cannot be combined with attachments by file reference.
