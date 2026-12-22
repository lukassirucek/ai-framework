---
title: "Models and plan access: Gemini 4 Argon, Claude 5.5 family, Antigravity vs Claude Pro"
retrieved: 2026-10-28
fresh_until: 2026-11-27
query: "Google Antigravity Argon model; Claude Pro Claude Code models usage limits"
sources:
  - https://antigravity.google/blog/gemini-4-argon-in-google-antigravity/
  - https://discuss.ai.google.dev/t/finally-available-first-impressions-of-gemini-4-argon-in-antigravity-app/191814
  - https://9to5google.com/2026/10/15/gemini-4-argon-is-now-rolling-out-to-googles-antigravity-for-ai-pro-subscribers/
  - https://aiidelist.com/blog/gemini-4-argon-google-antigravity-launch
  - https://www.gradually.ai/en/antigravity-cli-commands/
  - https://claude-world.com/articles/claude-fable-5-1-and-claude-5-5-family/
  - https://www.ssdnodes.com/learn/claude-opus-5-5-price-and-plans
  - https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan
tags: [models, antigravity, claude, quota]
---

# Models and plan access: Gemini 4 Argon, Claude 5.5 family, Antigravity vs Claude Pro

Retrieved 2026-10-28 (secondary sources conflict on Argon plan access at launch; verify with `agy models` and `/usage`).

Gemini 4 Argon (Google, announced 2026-10-13): frontier model for complex software-engineering workflows; also enterprise knowledge work, cyber defence. Available to Google AI Pro and Ultra subscribers in the Antigravity desktop app and Antigravity CLI (launch coverage differs: aiidelist says Ultra/Enterprise first, 9to5google 2026-10-15 says rolling out to AI Pro; forum 2026-10-23 shows it in the model selector). Argon has a SEPARATE, WEEKLY-ONLY quota in addition to the quota of the other model (Gemini 3.8 Flash, own quota). Context: shared budget up to 1,048,576 tokens, standard output 65,536. API intro price $2 in / $10 out per M tokens until 2026-11-30, then $4 / $20. Google-reported benchmarks: leads DeepSWE v1.1 (77.9%), AutomationBench, GraphWalks 256K-1M; trails GPT-6 Astra on FrontierSWE v2 and Claude Opus 5.5 on Terminal-bench 4.0. Community model ids: gemini-4-argon-low/-medium/-high (not guaranteed). Google notes occasional slowness/timeouts. Source: antigravity.google blog, 9to5google, aiidelist.

Antigravity model availability (gradually.ai, secondary): Gemini 4 Argon (paid AI Pro/Ultra/Enterprise; CLI/app); Gemini 3.8 Flash (Free, Plus, Pro, Ultra, Enterprise); Claude Sonnet 5.5 and Opus 5.5 (Google AI Pro without trial, Ultra, Enterprise); Claude Sonnet/Opus 4.6 and GPT-OSS 120B listed until 2026-11-02. No per-model quota numbers; /usage (alias /quota) shows quota; /credits shows credits.

Claude (claude-world.com, ssdnodes, Anthropic support): Opus 5.5 ($4/$20 per M) is the default on Pro/Max/Team/Enterprise and recommended starting point; Sonnet 5.5 ($2/$10) for everyday speed/cost; Haiku 5.5 ($0.10/$0.50) for high-volume subagent work; Fable 5.1 ($10/$50) is opt-in, never default, may bill usage credits (claude -p bills without asking). Default effort medium (Opus/Sonnet/Haiku), high (Fable). Fast mode is not covered by plan limits (usage credits). Pro and Max have a five-hour session limit and a weekly limit, shared across Claude web/desktop/mobile and Claude Code. No official per-model consumption figures published.

Forum first impressions (discuss.ai.google.dev, 2026-10-23, https://discuss.ai.google.dev/t/finally-available-first-impressions-of-gemini-4-argon-in-antigravity-app/191814): Argon selectable in the Antigravity app model selector; 'Gemini 4 Argon Medium' variant shown with a New badge; author found refactoring/new-module reasoning well structured and multi-file TypeScript analysis held context. Anecdotal, one user; no quota or speed data.

Checked, nothing usable: https://aistudio.google.com/learn/gemini-4-argon-developer-guide (page returned only metadata); https://www.antigravity.google/docs/cli/modes (only --mode=accept-edits|auto|plan; subagents inherit accept-edits).
