#!/usr/bin/env bash
# Launch a project agent as the main session in the current terminal (e.g. one cmux workspace per role).
# usage: scripts/agent.sh <slug> [claude|gemini|agy] [--model M] [--dry-run]
# Tool and model default from the active profile (scripts/team-mode.sh; table scripts/data/agent-models*.txt): home=claude -> claude --model <alias>, home=agy -> Antigravity CLI with --model. Explicit tool overrides home.
# --model M: override the model (agy: model id; claude: alias or id). --dry-run: print the command, do not run it.
# Flags (claude --agent, agy --model/-i, gemini -i) depend on installed versions — check if launch fails.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SLUG=""; TOOL=""; MODEL=""; DRY=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --model) MODEL="${2:?--model needs a value}"; shift 2 ;;
    claude|gemini|agy) TOOL="$1"; shift ;;
    *) [[ -z "$SLUG" ]] && SLUG="$1" || { echo "unexpected argument: $1"; exit 2; }; shift ;;
  esac
done
[[ -n "$SLUG" ]] || { echo "usage: agent.sh <slug> [claude|gemini|agy] [--model M] [--dry-run]"; exit 2; }
DIR="$(ls -d "$REPO"/agents/*/"$SLUG" 2>/dev/null | head -1 || true)"
[[ -n "$DIR" ]] || { echo "unknown agent: $SLUG"; ls "$REPO"/agents/team; exit 1; }
REL="${DIR#"$REPO"/}"
PROFILE="$("$REPO/scripts/team-mode.sh" profile)"; HOME_TOOL=""; HOME_MODEL=""
for F in "$REPO/scripts/data/agent-models.$PROFILE.txt" "$REPO/scripts/data/agent-models.txt"; do   # profile overrides first, then the base table
  [[ -f "$F" ]] || continue
  read -r HOME_TOOL HOME_MODEL < <(awk -v s="$SLUG" '$1==s {print $2, $3; exit}' "$F") || true
  [[ -n "$HOME_TOOL" ]] && break
done
HOME_TOOL="${HOME_TOOL:-claude}"
[[ -n "$TOOL" ]] || TOOL="$HOME_TOOL"
if [[ -z "$MODEL" && "$TOOL" == "$HOME_TOOL" && ( "$TOOL" == "agy" || "$TOOL" == "claude" ) ]]; then MODEL="${HOME_MODEL:-}"; fi
PROMPT="Adopt the agent defined in $REL/. Read SOUL.md, STYLE.md, SKILL.md and MEMORY.md in full, then RULES.md, AGENTS.md, memory/HANDOVER.md and status/BOARD.md. Stay in role."
cd "$REPO"
run() { if [[ -n "$DRY" ]]; then printf '%q ' "$@"; echo; else exec "$@"; fi; }
case "$TOOL" in
  claude) CMD=(claude --agent "$SLUG"); [[ -n "$MODEL" ]] && CMD+=(--model "$MODEL"); run "${CMD[@]}" ;;
  agy)    CMD=(agy); [[ -n "$MODEL" ]] && CMD+=(--model "$MODEL"); run "${CMD[@]}" -i "$PROMPT" ;;
  gemini) run gemini -i "$PROMPT" ;;
  *) echo "tool must be claude, agy or gemini"; exit 2 ;;
esac
