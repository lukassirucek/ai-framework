#!/usr/bin/env bash
# Verify RULES.md compliance: scripts documented, knowledge indexed, autoload wired, memory configured,
# project.json present, no leftovers of the project this folder was copied from, history complete.
# Optional parts (agent team, release gate) are checked only when their folders/scripts exist.
# usage: scripts/check-rules.sh        exit 0 = ok, 1 = findings (printed)
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2
fail=0; bad(){ echo "FAIL: $*"; fail=1; }
# A: scripts documented and valid
for f in scripts/*; do
  [[ -f $f ]] || continue; b=$(basename "$f"); [[ $b == README.md ]] && continue
  grep -q "\`$b\`" SCRIPTS.md || bad "scripts/$b not documented in SCRIPTS.md"
  case "$b" in *.py) python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$f" 2>/dev/null || bad "scripts/$b does not compile" ;; *.sh) bash -n "$f" || bad "scripts/$b syntax" ;; esac
done
# B: knowledge and index agree
for f in knowledge/*.md; do
  [[ -e $f ]] || continue; b=$(basename "$f"); [[ $b == README.md ]] && continue
  grep -q "(knowledge/$b)" KNOWLEDGE.md || bad "knowledge/$b not in KNOWLEDGE.md"
done
while read -r p; do [[ -f $p ]] || bad "KNOWLEDGE.md links missing file $p"; done < <(grep -o '(knowledge/[^)]*\.md)' KNOWLEDGE.md | tr -d '()')
# project config
python3 -c "import json; d=json.load(open('project.json')); assert d.get('name') and d.get('slug')" 2>/dev/null || bad "project.json missing or without name/slug (scripts/init-project.py configure)"
# autoload wiring
grep -q '^@RULES.md' CLAUDE.md || bad "CLAUDE.md does not import RULES.md"
grep -q '@memory/HANDOVER.md' CLAUDE.md || bad "CLAUDE.md does not import memory/HANDOVER.md"
grep -q '@memory/HANDOVER.md' GEMINI.md || bad "GEMINI.md does not import memory/HANDOVER.md"
grep -q 'RULES.md' .gemini/settings.json || bad ".gemini/settings.json does not load RULES.md"
grep -q 'prompt-log.py.* hook"' .claude/settings.json || bad ".claude/settings.json missing prompt-log hook"
grep -q 'hook-agent' .claude/settings.json || bad ".claude/settings.json missing the agent logging hook (\`rules/prompt-history.md\`)"
[[ -f rules/knowledge-cache.md ]] || bad "rules/knowledge-cache.md missing (rules.py install pack knowledge-cache)"
grep -q 'webfetch-save.py' .claude/settings.json || bad ".claude/settings.json missing WebFetch save hook"
grep -q 'autoMemoryDirectory' .claude/settings.json || bad ".claude/settings.json missing autoMemoryDirectory"
[[ -f rules/status-email.md ]] || bad "rules/status-email.md missing (rules.py install pack status-email)"
grep -q 'status-email.py' .claude/settings.json || bad ".claude/settings.json missing status-email SessionStart check"
[[ -f context/status-email.md ]] || echo "WARN: context/status-email.md missing: run SETUP.md"
# rules engine (plugins/rules-standard): grammar, budgets, guards, mirrors incl. .agents/rules/00-RULES.md
python3 plugins/rules-standard/engine/rules.py lint >/dev/null 2>&1 || bad "rules.py lint fails (run: python3 plugins/rules-standard/engine/rules.py lint)"
python3 plugins/rules-standard/engine/rules.py test >/dev/null 2>&1 || bad "rules.py test fails (guard or check tests)"
[[ $(wc -c < AGENTS.md) -le 12000 ]] || bad "AGENTS.md over 12,000 chars"
# memory
for f in memory/HANDOVER.md memory/claude/MEMORY.md memory/gemini/MEMORY.md memory/shared/MEMORY.md; do [[ -f $f ]] || bad "missing $f"; done
for d in memory/claude memory/gemini memory/shared; do
  while read -r p; do [[ -f $d/$p ]] || bad "$d/MEMORY.md links missing file $p"; done < <(grep '^- \[' $d/MEMORY.md | grep -o '](\([^)]*\.md\))' | sed 's/^](//; s/)$//')
done
python3 scripts/memory-audit.py >/dev/null 2>&1 || echo "WARN: memory-audit reports findings (run: python3 scripts/memory-audit.py)"
# site repos and project layout
grep -q '^/code/\*' .gitignore || bad ".gitignore does not ignore code/* (\`rules/repos-and-releases.md\`)"
grep -q '^_to_delete/' .gitignore || bad ".gitignore does not ignore _to_delete/"
[[ -z $(git ls-files code 2>/dev/null | grep -v '^code/README.md$') ]] || bad "code files are tracked in the root repo (\`rules/repos-and-releases.md\`)"
for f in docs/decisions.md status/BOARD.md status/BLOCKERS.md code/README.md context/SOURCES.md context/research/README.md INIT.md; do [[ -f $f ]] || bad "missing $f"; done
# optional: agent team and release gate (projects with an agent team)
if [[ -d agents/team ]]; then
  for d in agents/team/*/ agents/business/*/; do [[ -d $d ]] || continue; s=$(basename "$d")
    for f in SOUL STYLE SKILL MEMORY; do [[ -f $d$f.md ]] || bad "agent $s: $f.md missing"; done
    grep -q "^$s[[:space:]]" scripts/data/agent-models.txt || bad "agent $s missing in scripts/data/agent-models.txt"
    for w in .claude/agents/$s.md .gemini/agents/$s.md .agents/skills/$s/SKILL.md; do [[ -f $w ]] || { bad "wrapper $w missing (run scripts/build-agent-adapters.py)"; continue; }; done
  done
  # by content, not file dates: a fresh clone gives every file a new date
  while read -r l; do echo "WARN: $l (run scripts/build-agent-adapters.py)"; done < <(python3 scripts/build-agent-adapters.py --check | grep '^outdated')
  for f in scripts/data/team-roster*.txt; do while read -r _ s; do [[ -d agents/team/$s ]] || bad "$f: unknown agent $s"; done < <(grep -v '^#' "$f"); done
  for s in $(grep -v '^#' scripts/data/squads.txt | sed 's/^[^:]*://; s/|/ /'); do [[ -d agents/team/$s ]] || bad "squads.txt: unknown agent $s"; done
  grep -q 'TEAM-STARTUP.md' CLAUDE.md || bad "CLAUDE.md does not point to agents/TEAM-STARTUP.md"
fi
if [[ -f scripts/release-gate.py ]]; then
  python3 -c "import json,sys; d=json.load(open('.claude/settings.json')); h=d['hooks'].get('PreToolUse',[]); sys.exit(0 if any('release-gate.py' in x.get('command','') for e in h for x in e.get('hooks',[])) else 1)" || bad ".claude/settings.json missing the PreToolUse release gate hook (\`rules/qa-gate.md\`)"
  for f in releases/README.md releases/RELEASE-LOG.md scripts/data/release-components.json scripts/data/release-checks.json; do [[ -f $f ]] || bad "missing $f"; done
  python3 scripts/test-release-gate.py >/dev/null 2>&1 || bad "scripts/test-release-gate.py fails"
  python3 scripts/test-qa-guard.py >/dev/null 2>&1 || bad "scripts/test-qa-guard.py fails"
fi
# leftovers of the project this folder was copied from (patterns in project.json)
left=$(python3 scripts/init-project.py leftovers 2>&1) || { bad "leftovers of the previous project:"; grep -v '^leftovers:' <<<"$left" | head -20; }
# history
for h in history/prompts-*.md; do [[ -f $h ]] || continue; n=$(grep -c '^### 20' "$h"); m=$(grep -c '^\*\*Model:\*\* ' "$h"); [[ $n -eq $m ]] || bad "$h: $((n-m)) entries without a **Model:** line"; done
[[ $fail -eq 0 ]] && echo "check-rules: OK"
exit $fail
