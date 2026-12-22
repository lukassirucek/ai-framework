# Rules standard 1.0: reference

## Principles
1. A rule that a tool can enforce is enforced by the tool, not remembered by the agent.
2. Always-loaded text is the scarcest resource: the core stays small and everything else loads on trigger.
3. One writer: rules change only through `rules.py`, on the user's explicit instruction.
4. Every rule has an owner level and a reason; unused or repeated-violation rules are surfaced by review.
5. Rules never name other rules by number. An exception is written in words inside the restrictive rule; a procedure or definition is named by concept or file. Numeric links live in `meta.json` `related`.

## Layers
L0 `AGENTS.md` (by hand) > L1 guards and checks > L2 core `RULES.md` > L3 `rules/<module>.md` > L4 reference.

## Levels
H > S > C > M. H: blocked by a hook or permission. S: verified by an end-of-turn check. C: core prose for every task. M: module prose.

## Rule line
`- **<ID>** [H:guard|S:check|C|M] text`. ID `^[A-Z]\d+$`: core uses R, each module its own letter; IDs are permanent and never reused. Text: imperative, at most 25 words, no rule numbers, dates, person names, or the words because, should, try, ideally. NEVER only in H and C rules. Guard and check messages start with the rule ID.

## Budgets
- Core: 500 words and 40 lines.
- Module: 80 lines unless its metadata says otherwise.
- Every generated mirror file: 12,000 characters or fewer.
- Session start prints at most 5 lines.

## Loading
Core always. Module by `load`: `on-demand` (trigger words), `path:<glob>`, `skill:<name>`, or `always`. A routing table in the core lists every on-demand module.

## Gates on change
Add: no near-duplicate, origin quote of five or more words found in the prompt history, core has room. Weaken H: two distinct confirmation quotes from two prompts. Every change: sync mirrors, lint with no new errors, otherwise roll back all files.

## Review proposals
ESCALATE, CAN-HOOK, DEMOTE, DELETE?, MERGE, SPLIT, SHORTEN, STALE. Due after 30 days or 20 changes.
