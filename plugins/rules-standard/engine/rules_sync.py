"""Generate mirrors of the core rules for each tool. Usage: rules.py sync [--root P] [--check]"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import rules_lib as lib

AG = ".agents/rules/00-RULES.md"
REGISTRY = "rules/_system/REGISTRY.md"
BEGIN, END = "<!-- rules:begin -->", "<!-- rules:end -->"
MAX_MIRROR_CHARS = 12000
ALL_MIRRORS = ["claude", "gemini", "antigravity"]          # codex is opt-in: AGENTS.md may hold other tools' text
AGENTS = "AGENTS.md"
AGENTS_MAX_BYTES = 32768                                   # Codex stops reading project docs here, without a warning


def _strip_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5:]
    return text


def _claude_md(existing: str | None) -> str | None:
    block = f"{BEGIN}\n@RULES.md\n{END}\n"
    if existing is None:
        return block
    if BEGIN in existing and END in existing:
        a, b = existing.index(BEGIN), existing.index(END) + len(END)
        return existing[:a] + block.rstrip("\n") + existing[b:]
    if "@RULES.md" in existing.split():
        return None
    return block + "\n" + existing


def _agents_md(root: Path) -> str | None:
    """AGENTS.md with the generated core block (Codex has no import syntax, so the core is inlined). None: no codex mirror."""
    if "codex" not in lib.read_json(root / lib.SYSTEM / "config.json", {}).get("mirrors", ALL_MIRRORS):
        return None
    core_p = root / "RULES.md"
    core = core_p.read_text(encoding="utf-8").rstrip("\n") if core_p.exists() else ""
    block = f"{BEGIN}\n<!-- GENERATED from RULES.md - do not edit -->\n{core}\n{END}\n"
    p = root / AGENTS
    existing = p.read_text(encoding="utf-8") if p.exists() else None
    if existing is None:
        text = block
    elif BEGIN in existing and END in existing:
        a, b = existing.index(BEGIN), existing.index(END) + len(END)
        text = existing[:a] + block.rstrip("\n") + existing[b:]
    else:
        text = block + "\n" + existing
    if len(text.encode("utf-8")) > AGENTS_MAX_BYTES:
        raise lib.RulesError(f"{AGENTS} would be {len(text.encode('utf-8'))} bytes; Codex ignores everything past "
                             f"{AGENTS_MAX_BYTES // 1024} KiB. Shrink the core or move other text out of {AGENTS}")
    return text


def _gemini(existing: str | None) -> dict | None:
    try:
        data = json.loads(existing) if existing else {}
    except json.JSONDecodeError as e:
        raise lib.RulesError(f".gemini/settings.json is not valid JSON ({e}); fix it by hand") from e
    if not isinstance(data, dict):
        raise lib.RulesError(".gemini/settings.json must hold a JSON object; fix it by hand")
    ctx = data.setdefault("context", {})
    if not isinstance(ctx, dict):
        raise lib.RulesError(".gemini/settings.json: 'context' must be an object; fix it by hand")
    names = ctx.get("fileName", ["GEMINI.md"])      # Gemini's own default stays loaded
    if isinstance(names, str):
        names = [names]
    if not isinstance(names, list):
        raise lib.RulesError(".gemini/settings.json: context.fileName must be a list; fix it by hand")
    if "RULES.md" in names:
        return None
    ctx["fileName"] = names + ["RULES.md"]
    return data


def _registry(root: Path) -> str:
    meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"rules": {}})["rules"]
    rows = ["# Rule registry (generated, do not edit)", "", "| ID | Level | Home | Enforcer | Text |", "|---|---|---|---|---|"]
    for r in sorted(lib.load_rules(root), key=lambda r: (r.id[0], int(r.id[1:]))):
        home = meta.get(r.id, {}).get("home", "-")
        rows.append(f"| {r.id} | {r.level} | {home} | {r.enforcer or '-'} | {r.text.replace('|', '/')} |")
    return "\n".join(rows) + "\n"


def _generated(root: Path) -> dict[str, str]:
    """Mirrors whose content is fully generated: path -> content."""
    cfg = lib.read_json(root / lib.SYSTEM / "config.json", {})
    mirrors = cfg.get("mirrors", ALL_MIRRORS)
    out: dict[str, str] = {REGISTRY: _registry(root)}
    core_p = root / "RULES.md"
    core = core_p.read_text(encoding="utf-8") if core_p.exists() else ""
    if "antigravity" in mirrors:
        sha = hashlib.sha256(core.encode("utf-8")).hexdigest()[:12]
        text = f"<!-- GENERATED from RULES.md sha256:{sha} - do not edit -->\n\n{core}"
        if len(text) > MAX_MIRROR_CHARS:
            raise lib.RulesError(f"{AG} would be {len(text)} chars (max {MAX_MIRROR_CHARS}); shrink the core")
        out[AG] = text
    if "claude" in mirrors:
        meta = lib.read_json(root / lib.SYSTEM / "meta.json", {"modules": {}})
        for name, m in meta.get("modules", {}).items():
            load = m.get("load", "")
            f = root / m.get("file", "")
            if load.startswith("path:") and f.is_file():
                body = _strip_frontmatter(f.read_text(encoding="utf-8"))
                text = f'---\npaths:\n  - "{load[5:]}"\n---\n{body}'
                if len(text) > MAX_MIRROR_CHARS:
                    raise lib.RulesError(f"module {name} as a path-loaded mirror would be {len(text)} chars (max {MAX_MIRROR_CHARS})")
                out[f".claude/rules/{name}.md"] = text
    return out


def check(root: Path) -> list[str]:
    root = Path(root)
    drift = []
    for rel, content in _generated(root).items():
        p = root / rel
        if p.exists() and p.read_text(encoding="utf-8") != content:
            drift.append(rel)
    mirrors = lib.read_json(root / lib.SYSTEM / "config.json", {}).get("mirrors", ALL_MIRRORS)
    if "antigravity" in mirrors and (root / ".agents").is_dir() and not (root / AG).exists():
        drift.append(AG)
    ag = _agents_md(root)
    if ag is not None and (root / AGENTS).exists() and (root / AGENTS).read_text(encoding="utf-8") != ag:
        drift.append(AGENTS)
    return sorted(drift)


def sync(root: Path, write: bool = True) -> list[str]:
    root = Path(root)
    changed: list[str] = []

    def put(rel: str, content: str) -> None:
        p = root / rel
        if p.exists() and p.read_text(encoding="utf-8") == content:
            return
        changed.append(rel)
        if write:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")

    for rel, content in _generated(root).items():
        put(rel, content)
    mirrors = lib.read_json(root / lib.SYSTEM / "config.json", {}).get("mirrors", ALL_MIRRORS)
    if "claude" in mirrors:
        cm = root / "CLAUDE.md"
        new = _claude_md(cm.read_text(encoding="utf-8") if cm.exists() else None)
        if new is not None:
            put("CLAUDE.md", new)
    ag = _agents_md(root)
    if ag is not None:
        put(AGENTS, ag)
    if "gemini" in mirrors:
        gp = root / ".gemini/settings.json"
        merged = _gemini(gp.read_text(encoding="utf-8") if gp.exists() else None)
        if merged is not None:
            put(".gemini/settings.json", json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
    return sorted(changed)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py sync")
    ap.add_argument("--root")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        root = Path(a.root) if a.root else lib.find_root(Path.cwd())
        if a.check:
            drift = check(root)
            for p in drift:
                print(f"drift: {p}")
            return 1 if drift else 0
        for p in sync(root):
            print(f"wrote {p}")
        return 0
    except lib.RulesError as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
