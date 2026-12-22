#!/usr/bin/env bash
# Open one cmux tab per role agent in the current cmux workspace, next to the coordinator session.
# Tabs come from scripts/data/team-roster.txt ("<tab title> <agent slug>"); each runs scripts/agent.sh <slug>.
# An existing tab with the same title is left alone unless --replace (closes it, losing that session, then relaunches).
# usage: scripts/team-up.sh [--roster FILE] [--tool claude|gemini|agy] [--replace] [--probe] [--dry-run]
# --squad NAME[,NAME]: open a squad (scripts/data/squads.txt; --all adds its on-demand members); --squads lists them.
# --only a,b: open just these tabs (tab title or agent slug), e.g. --only QA,fullstack-dev.
# --probe: first test whether Argon answers (team-mode.sh probe); if not, the team starts in the no-argon profile with its lean roster.
# Without --tool each agent starts in its home tool with its model from scripts/data/agent-models.txt.
# Needs the cmux socket: run outside the Claude Code sandbox (e.g. `! scripts/team-up.sh` or from a plain cmux tab).
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROSTER=""; ONLY=""; SQUAD=""; ALL=""; LIST=""; PROBE=""; TOOL=""; REPLACE=""; DRY=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --roster) ROSTER="$2"; shift 2 ;;
    --tool) TOOL="$2"; shift 2 ;;
    --replace) REPLACE=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --probe) PROBE=1; shift ;;
    --squad) SQUAD="${2:?--squad needs a name (see --squads)}"; shift 2 ;;
    --all) ALL=1; shift ;;
    --squads) LIST=1; shift ;;
    --only) ONLY="${2:?--only needs tab titles or slugs, comma-separated}"; shift 2 ;;
    -h|--help) sed -n 2,6p "$0"; exit 0 ;;
    *) echo "unexpected argument: $1"; exit 2 ;;
  esac
done
SQ="$REPO/scripts/data/squads.txt"
if [[ -n "$LIST" ]]; then grep -v '^\s*#' "$SQ" | sed 's/^/  /'; exit 0; fi
if [[ -n "$SQUAD" ]]; then   # squads.txt: "<name>: lead core... | on-demand..."; core opens by default, --all adds on-demand
  IFS=',' read -ra SQS <<<"$SQUAD"
  for n in "${SQS[@]}"; do
    L="$(grep -E "^$n:" "$SQ" | head -1 | sed 's/#.*//; s/^[^:]*://')" || true
    [[ -n "$L" ]] || { echo "unknown squad: $n. Squads:"; grep -v '^\s*#' "$SQ" | cut -d: -f1 | sed 's/^/  /'; exit 1; }
    M="${L%%|*}"; [[ -n "$ALL" && "$L" == *"|"* ]] && M="$M ${L#*|}"
    for s in $M; do case ",$ONLY," in *",$s,"*) ;; *) ONLY="${ONLY:+$ONLY,}$s" ;; esac; done
  done
fi
[[ -z "$PROBE" ]] || "$REPO/scripts/team-mode.sh" probe || true   # Argon reachable? else switch to the no-argon profile
PROFILE="$("$REPO/scripts/team-mode.sh" profile)"; echo "model profile: $PROFILE"
if [[ -z "$ROSTER" ]]; then ROSTER="$REPO/scripts/data/team-roster.$PROFILE.txt"; [[ -f "$ROSTER" ]] || ROSTER="$REPO/scripts/data/team-roster.txt"; fi
[[ -f "$ROSTER" ]] || { echo "roster not found: $ROSTER"; exit 1; }
if [[ -n "$ONLY" ]]; then   # open just these tabs (title or slug), regardless of the active roster
  mkdir -p "$REPO/.tmp"; SEL="$(mktemp "$REPO/.tmp/roster.XXXXXX")"; FULLR="$REPO/scripts/data/team-roster.txt"
  IFS=',' read -ra ITEMS <<<"$ONLY"
  for i in "${ITEMS[@]}"; do
    l="$(grep -v '^\s*#' "$FULLR" | awk -v k="$i" 'tolower($1)==tolower(k) || $2==k {print; exit}')"
    echo "${l:-$i $i}" >> "$SEL"
  done
  ROSTER="$SEL"
  NC=0; for i in "${ITEMS[@]}"; do case "$("$REPO/scripts/team-mode.sh" model "$(awk '{print $2}' <<<"$(grep -iE "^($i|[^ ]+ $i)( |$)" "$SEL" | head -1)")" 2>/dev/null)" in claude*) NC=$((NC+1)) ;; esac; done
  [[ $NC -le 3 ]] || echo "WARN: $NC Claude tabs share one Claude Pro pool; consider starting only the squad core or fewer squads."
fi
[[ -n "${CMUX_WORKSPACE_ID:-}" ]] || { echo "not inside a cmux workspace (CMUX_WORKSPACE_ID unset)"; exit 1; }
run() { if [[ -n "$DRY" ]]; then echo "  [dry-run] $*"; else "$@"; fi; }

SURFACES="$(cmux list-pane-surfaces)" || { echo "cannot reach cmux socket (sandboxed? run with ! or outside Claude Code)"; exit 1; }
surface_for() { awk -v t="$1" '{ sub(/^\*/, ""); if (tolower($2) == tolower(t)) { print $1; exit } }' <<<"$SURFACES"; }

grep -v '^\s*#' "$ROSTER" | while read -r TITLE SLUG; do
  [[ -n "${TITLE:-}" && -n "${SLUG:-}" ]] || continue
  ls -d "$REPO"/agents/*/"$SLUG" >/dev/null 2>&1 || { echo "$TITLE: unknown agent $SLUG, skipped"; continue; }
  EXISTING="$(surface_for "$TITLE")"
  if [[ -n "$EXISTING" ]]; then
    if [[ -z "$REPLACE" ]]; then echo "$TITLE: tab exists ($EXISTING), left alone (use --replace to relaunch as $SLUG)"; continue; fi
    echo "$TITLE: closing $EXISTING"; run cmux close-surface --force --surface "$EXISTING"
  fi
  echo "$TITLE: opening $SLUG (${TOOL:-home tool})"
  if [[ -n "$DRY" ]]; then run cmux new-surface --working-directory "$REPO" --command "scripts/agent.sh $SLUG $TOOL"; continue; fi
  OUT="$(cmux new-surface --working-directory "$REPO" --command "scripts/agent.sh $SLUG $TOOL")"
  REF="$(grep -oE 'surface:[0-9]+' <<<"$OUT" | head -1 || true)"
  if [[ -n "$REF" ]]; then cmux rename-tab --surface "$REF" "$TITLE" >/dev/null; echo "$TITLE: $REF"
  else echo "$TITLE: opened, but no surface ref in output ($OUT); rename the tab to '$TITLE' by hand"; fi
done
echo "Message a role with: scripts/dispatch.sh <tab title|slug> \"<task>\""
