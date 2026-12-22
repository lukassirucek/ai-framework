#!/usr/bin/env bash
# Send a message to a role agent's cmux tab and log it in history/ first (`rules/prompt-history.md`).
# Targets: a tab title or slug from scripts/data/team-roster.txt, or "coordinator" (replies go to the Coordinator tab).
#   Coordinator → agent:  logged with prompt-log.py exchange --to <slug> --from claude; a reply instruction is appended.
#   Agent → agent:        run by the agent with --from <its slug>; logged in the receiver's file.
#   Agent → coordinator:  the reply is logged as the full response in the sending agent's file.
# usage: scripts/dispatch.sh [--from SENDER] [--model ID] [--no-footer] [--dry-run] <target> <message|->
#   --from   sender: "claude" (coordinator, default) or an agent slug   --model  sender's model id (logged)
#   -        read the message from stdin                                 --dry-run  log nothing, send nothing
# Needs the cmux socket: run outside the Claude Code sandbox.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROSTER="$REPO/scripts/data/team-roster.txt"; LOG="python3 $REPO/scripts/prompt-log.py"
FROM="claude"; MODEL="${PROMPT_LOG_MODEL:-}"; FOOTER=1; DRY=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --from) FROM="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --no-footer) FOOTER=""; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n 2,10p "$0"; exit 0 ;;
    --) shift; break ;;
    -?*) echo "unknown option: $1"; exit 2 ;;
    *) break ;;
  esac
done
[[ $# -eq 2 ]] || { echo "usage: dispatch.sh [--from SENDER] [--model ID] [--no-footer] [--dry-run] <target> <message|->"; exit 2; }
TARGET="$1"; MSG="$2"; [[ "$MSG" == "-" ]] && MSG="$(cat)"
[[ -n "$MSG" ]] || { echo "empty message"; exit 2; }

# Resolve target → tab title + slug ("coordinator" = the Coordinator tab, logged as claude).
if [[ "$(tr '[:upper:]' '[:lower:]' <<<"$TARGET")" == "coordinator" ]]; then TITLE="Coordinator"; SLUG="claude"
else
  read -r TITLE SLUG < <(grep -v '^\s*#' "$ROSTER" | awk -v t="$TARGET" 'tolower($1)==tolower(t) || $2==t { print $1, $2; exit }') || true
  # Not in the roster: an agent slug opened with team-up.sh --only gets a tab titled with the slug itself.
  if [[ -z "${SLUG:-}" ]] && ls -d "$REPO"/agents/*/"$TARGET" >/dev/null 2>&1; then TITLE="$TARGET"; SLUG="$TARGET"; fi
  [[ -n "${SLUG:-}" ]] || { echo "unknown target: $TARGET (see $ROSTER or agents/)"; exit 1; }
fi
[[ "$SLUG" != "$FROM" ]] || { echo "sender and target are the same ($FROM)"; exit 2; }

if [[ "$SLUG" == "claude" && "$FROM" == "claude" ]]; then echo "coordinator cannot message itself"; exit 2; fi
if [[ -n "$FOOTER" && "$SLUG" != "claude" ]]; then
  MSG="$MSG

---
From: $FROM via cmux. Stay in your owned paths. When done, or if blocked, reply with:
scripts/dispatch.sh --from $SLUG --model <your model id> coordinator - <<'MSG'
<result: files changed, decisions, open questions>
MSG"
fi

mkdir -p "$REPO/.tmp"; TMP="$(mktemp "$REPO/.tmp/dispatch.XXXXXX")"; trap 'rm -f "$TMP"' EXIT
printf '%s\n' "$MSG" >"$TMP"
MARGS=(); [[ -n "$MODEL" ]] && MARGS=(--from-model "$MODEL")
if [[ "$SLUG" == "claude" ]]; then
  # Reply from an agent: full response goes into the agent's own file (sender model = response model).
  CMD=($LOG exchange --to "$FROM" --from claude --prompt "(reply sent to the coordinator via scripts/dispatch.sh)" --response "@$TMP")
  [[ -n "$MODEL" ]] && CMD+=(--model "$MODEL")
else
  CMD=($LOG exchange --to "$SLUG" --from "$FROM" --prompt "@$TMP" ${MARGS[@]+"${MARGS[@]}"})
fi

SURF="$(cmux list-pane-surfaces 2>/dev/null | awk -v t="$TITLE" '{ sub(/^\*/, ""); if (tolower($2) == tolower(t)) { print $1; exit } }')" \
  || { echo "cannot reach cmux socket (sandboxed? run outside Claude Code)"; exit 1; }
[[ -n "$SURF" ]] || { echo "no tab titled '$TITLE' in this workspace (run scripts/team-up.sh)"; exit 1; }

if [[ -n "$DRY" ]]; then echo "[dry-run] log: ${CMD[*]}"; echo "[dry-run] send to $SURF ($TITLE):"; cat "$TMP"; exit 0; fi
"${CMD[@]}" >/dev/null                                   # log before sending (C5/C8)
cmux agent message "$SURF" --from "$FROM" - <"$TMP"
echo "sent to $TITLE ($SURF), logged in history/ for $( [[ $SLUG == claude ]] && echo "$FROM" || echo "$SLUG" )"
