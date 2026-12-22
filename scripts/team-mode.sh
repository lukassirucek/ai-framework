#!/usr/bin/env bash
# Switch the team between model profiles: "normal" (Argon builders) and "no-argon" (fallback while the Argon quota is gone).
# usage: scripts/team-mode.sh <status|profile|set PROFILE [--apply]|probe [--apply]>
#   status            active profile and the home tool + model of every agent
#   profile           print the active profile name (used by agent.sh and team-up.sh)
#   model SLUG        print '<home> <model>' of one agent in the active profile
#   set PROFILE       normal | no-argon (any scripts/data/agent-models.<PROFILE>.txt); --apply then relaunches the team (team-up.sh --replace)
#   probe             one tiny Argon request: success -> profile normal, failure -> no-argon (agy missing: no change); --apply as above
# Active profile is stored in .git/agent-profile (local, never committed); env AGENT_PROFILE overrides it for one command.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; DATA="$REPO/scripts/data"
STATE="$(git -C "$REPO" rev-parse --absolute-git-dir)/agent-profile"
active(){ echo "${AGENT_PROFILE:-$(cat "$STATE" 2>/dev/null || echo normal)}"; }
lookup(){ local f r; for f in "$DATA/agent-models.$2.txt" "$DATA/agent-models.txt"; do [[ -f $f ]] || continue; r="$(awk -v s="$1" '$1==s && $1!~/^#/ {print $2, $3; exit}' "$f")"; [[ -n $r ]] && { echo "$r"; return; }; done; }
setp(){ [[ $1 == normal || -f "$DATA/agent-models.$1.txt" ]] || { echo "unknown profile: $1"; exit 2; }; echo "$1" > "$STATE"; echo "profile: $1"; }
apply(){ echo "relaunching team (cmux)…"; "$REPO/scripts/team-up.sh" --replace; }
cmd="${1:-status}"; shift || true
case "$cmd" in
  profile) active ;;
  model)   lookup "${1:?slug}" "$(active)" ;;
  status)  p="$(active)"; echo "active profile: $p"; [[ $p == normal ]] || echo "(fallback: $DATA/agent-models.$p.txt overrides; roster team-roster.$p.txt if present)"
           awk '!/^#/ && NF>=3 {print $1}' "$DATA/agent-models.txt" | while read -r s; do printf '%-30s %s\n' "$s" "$(lookup "$s" "$p")"; done ;;
  set)     setp "${1:?profile name}"; shift; [[ "${1:-}" == "--apply" ]] && apply || true
           [[ "$(active)" == normal ]] || echo "Claude wrappers (.claude/agents) keep the normal-profile models: for in-session delegation they may use Opus; prefer tabs (agent.sh / dispatch.sh) while in fallback." ;;
  probe)   command -v agy >/dev/null || { echo "agy not installed: profile unchanged ($(active))"; exit 1; }
           m="$(lookup fullstack-dev normal | awk '{print $2}')"
           if timeout 120 agy --model "$m" -p "Reply with the single word: ok" --print-timeout 90 >/dev/null 2>&1; then echo "Argon ($m) responds."; setp normal
           else echo "Argon ($m) did not respond (quota gone or error)."; setp no-argon; fi
           [[ "${1:-}" == "--apply" ]] && apply || true ;;
  *) sed -n 2,9p "$0"; exit 2 ;;
esac
