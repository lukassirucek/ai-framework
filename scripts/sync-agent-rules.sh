#!/usr/bin/env bash
# Regenerate the rule mirrors (.agents/rules/00-RULES.md and the other tools' copies) and rules/_system/REGISTRY.md.
# usage: scripts/sync-agent-rules.sh   (rules.py add/edit/retire... already sync on every change; this is for manual repair)
# Thin wrapper around the rules engine: python3 plugins/rules-standard/engine/rules.py sync
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2
exec python3 plugins/rules-standard/engine/rules.py sync "$@"
