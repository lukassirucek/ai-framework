#!/usr/bin/env bash
# Regenerate .agents/rules/00-RULES.md (Antigravity always-on rule) from RULES.md.
# usage: scripts/sync-agent-rules.sh        (run after every change to RULES.md)
# output: .agents/rules/00-RULES.md = 2 header lines + RULES.md verbatim; scripts/check-rules.sh verifies it.
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2
mkdir -p .agents/rules
{ echo "<!-- Generated from RULES.md by scripts/sync-agent-rules.sh. Do not edit. -->"; echo; cat RULES.md; } > .agents/rules/00-RULES.md
echo "wrote .agents/rules/00-RULES.md"
