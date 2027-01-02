"""Instantiate and upgrade the rules system in a project.
Usage: rules.py install init|upgrade [--root P] [--tools claude,gemini,antigravity,codex] [--guards a,b]
                                       [--chrome-sites a.com,b.org] [--dry-run] [--yes]
       rules.py install module <name> --letter F --trigger "a, b" [--root P]
Every change is built in a staging copy first, shown as a diff, and only then copied into the project."""
from __future__ import annotations

import argparse
import datetime
import difflib
import json
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
from pathlib import Path

import rules_lib as lib
from adapters import NAMES, get_adapter

PLUGIN = Path(__file__).resolve().parent.parent
TEMPLATES = "templates"
PROJECT_VAR = {"claude": "$CLAUDE_PROJECT_DIR/", "gemini": "$GEMINI_PROJECT_DIR/", "antigravity": "",
               "codex": "$(git rev-parse --show-toplevel)/"}        # Codex runs hooks from the session cwd
HOOK_FILE = {"claude": ".claude/settings.json", "gemini": ".gemini/settings.json", "antigravity": ".agents/hooks.json",
             "codex": ".codex/hooks.json"}
TOOL_DIR = {"claude": ".claude", "gemini": ".gemini", "antigravity": ".agents", "codex": ".codex"}
TOOL_EVENTS = ("pre-tool", "post-tool")
MANAGED = ["RULES.md", "CLAUDE.md", "rules", ".claude/settings.json", ".claude/rules", ".claude/skills/rules-standard",
           ".claude/commands", ".gemini/settings.json", ".agents", ".githooks", ".codex/hooks.json", "AGENTS.md"]
CLAUDE_COMMANDS = ("rule.md", "rules-review.md", "rules-stats.md", "inbox-check.md")
OURS = re.compile(r'rules\.py"? hook ')
DEFAULT_GUARDS = ["protected-rules"]
CHROME_GUARD = "browser-chrome-only"
STANDARD = "1.0"
HOOK_NAME = "rules-standard"


# ---------------------------------------------------------------- helpers
def _tpl(plugin: Path, *parts: str) -> str:
    return (plugin / TEMPLATES / Path(*parts)).read_text(encoding="utf-8")


def _json_in(root: Path, rel: str) -> tuple[dict, str]:
    p = root / rel
    if not p.exists():
        return {}, ""
    text = p.read_text(encoding="utf-8")
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError as e:
        raise lib.RulesError(f"{rel} is not valid JSON ({e}); fix it by hand, nothing was written") from e
    if not isinstance(data, dict):
        raise lib.RulesError(f"{rel} must hold a JSON object; nothing was written")
    return data, text


def _indent_of(text: str) -> int | str:
    m = re.search(r"(?m)^([ \t]+)\S", text)
    if not m:
        return 2
    return "\t" if "\t" in m.group(1) else len(m.group(1))


def _dump(data: dict, text: str) -> str:
    return json.dumps(data, indent=_indent_of(text), ensure_ascii=False) + "\n"


def _bad_path_char(path: str, windows: bool | None = None) -> str | None:
    """First character that cannot be put safely inside a quoted hook command (backslash is a separator on Windows)."""
    if windows is None:
        windows = os.name == "nt"
    bad = '"$`\n' + ("" if windows else "\\")
    return next((c for c in path if c in bad), None)


def _plugin_path(root: Path, plugin: Path) -> tuple[str, str]:
    """(variable prefix kind, path): relative to the project when the plugin lives inside it."""
    for p in (plugin.resolve().as_posix(), root.resolve().as_posix()):
        bad = _bad_path_char(p)
        if bad:
            raise lib.RulesError(f"path contains an unsupported character ({bad!r}); move the project")
    try:
        return "rel", plugin.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return "abs", plugin.resolve().as_posix()


def _command(root: Path, plugin: Path, adapter: str, kind: str) -> str:
    how, path = _plugin_path(root, plugin)
    prefix = PROJECT_VAR[adapter] if how == "rel" else ""
    cmd = f'python3 "{prefix}{path}/engine/rules.py" hook {adapter} {kind}'
    if adapter == "antigravity" and how == "rel":
        # Antigravity starts hooks in .agents/ and documents no project path variable; this works from the root too
        if "'" in path:
            raise lib.RulesError("the plugin folder's path contains an apostrophe; rename that folder")
        return f"sh -c '[ -d .agents ] || cd ..; exec {cmd}'"
    return cmd


def _handler(cmd: str, adapter: str) -> dict:
    h = {"type": "command", "command": cmd}
    if adapter == "gemini":
        h = {"name": HOOK_NAME, **h}
    return h


def _refresh(handlers: list, cmd: str, adapter: str) -> bool:
    """Rewrite our handlers' command in place; True when at least one of ours exists."""
    found = False
    for h in handlers:
        if isinstance(h, dict) and OURS.search(str(h.get("command", ""))):
            found = True
            h["command"] = cmd
    return found


def _merge_hooks(data: dict, root: Path, plugin: Path, adapter: str) -> bool:
    """Add or refresh our entries; foreign entries are never touched or reordered.
    claude/gemini: {"hooks": {Event: [{matcher?, hooks: [handler]}]}}.
    antigravity: {"<hook-name>": {enabled, PreToolUse/PostToolUse: [{matcher, hooks: [handler]}], other events: [handler]}}."""
    before = json.dumps(data, sort_keys=False)
    where = HOOK_FILE[adapter]
    events = get_adapter(adapter).NATIVE_EVENTS
    if adapter == "antigravity":
        block = data.setdefault(HOOK_NAME, {})
        if not isinstance(block, dict):
            raise lib.RulesError(f".agents/hooks.json: '{HOOK_NAME}' must be an object; fix it by hand")
        block.setdefault("enabled", True)
        container = block
    else:
        container = data.setdefault("hooks", {})
        if not isinstance(container, dict):
            raise lib.RulesError(f"{where}: 'hooks' must be an object; fix it by hand, nothing was written")
    for kind, native in events.items():
        cmd = _command(root, plugin, adapter, kind)
        entries = container.setdefault(native, [])
        if not isinstance(entries, list) or any(
                not isinstance(e, dict) or ("hooks" in e and not isinstance(e["hooks"], list)) for e in entries
                if adapter != "antigravity" or kind in TOOL_EVENTS):
            raise lib.RulesError(f"{where}: '{native}' has an unexpected structure; fix it by hand, nothing was written")
        tool_event = kind in TOOL_EVENTS
        if adapter == "antigravity" and not tool_event:
            if not _refresh(entries, cmd, adapter):
                entries.append(_handler(cmd, adapter))
            continue
        handlers = [h for e in entries if isinstance(e, dict) for h in e.get("hooks", [])]
        if not _refresh(handlers, cmd, adapter):
            entry = {"hooks": [_handler(cmd, adapter)]}
            if adapter == "gemini" or tool_event:
                entry = {"matcher": "*", **entry}
            entries.append(entry)
    return json.dumps(data, sort_keys=False) != before


def _commands(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "command" and isinstance(v, str):
                yield v
            else:
                yield from _commands(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _commands(v)


def _has_our_hooks(root: Path, tool: str) -> bool:
    data, _ = _json_in(root, HOOK_FILE[tool])
    return any(OURS.search(c) for c in _commands(data))


def _next_rule_id(core: str, meta: dict) -> str:
    nums = [int(i[1:]) for i in meta.get("rules", {}) if i[:1] == "R"]
    for line in core.splitlines():
        r = lib.parse_rule_line(line)
        if r and r.id[0] == "R":
            nums.append(int(r.id[1:]))
    return f"R{max(nums, default=0) + 1}"


def _insert_hard_stop(core: str, line: str, section: str = "## Hard stops") -> str:
    lines = core.splitlines()
    if section in lines:
        i = lines.index(section)
        j = i + 1
        while j < len(lines) and not lines[j].startswith("## "):
            j += 1
        k = j
        while k - 1 > i and not lines[k - 1].strip():
            k -= 1
        lines.insert(k, line)
        if k == i + 1 and (k + 1 >= len(lines) or lines[k + 1].strip()):
            lines.insert(k + 1, "")
    else:
        at = lines.index("## Routing") if "## Routing" in lines else len(lines)
        lines[at:at] = [section, line, ""]
    return "\n".join(lines) + "\n"


def _changelog(stg: Path, op: str, rid: str, home: str, level: str, note: str) -> None:
    p = stg / lib.SYSTEM / "CHANGELOG.md"
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    p.write_text(old + f"{datetime.date.today().isoformat()} | {op} | {rid} | {home} | {level} | {note}\n",
                 encoding="utf-8")


def _errors(root: Path, project: Path | None = None) -> set[tuple]:
    import rules_lint
    if not (root / lib.SYSTEM).is_dir():
        return set()
    return {(f.code, f.rule, f.message) for f in rules_lint.lint(root, project) if f.severity == "error"}


# ---------------------------------------------------------------- staging
def _stage(root: Path) -> Path:
    stg = Path(tempfile.mkdtemp(prefix="rules-stage-"))
    for rel in MANAGED:
        src = root / rel
        if src.is_dir():
            shutil.copytree(src, stg / rel, dirs_exist_ok=True, symlinks=True)
        elif src.is_file():
            (stg / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, stg / rel)
    return stg


def _init_data(stg: Path, plugin: Path, tools: list[str]) -> None:
    sysdir = stg / lib.SYSTEM
    (sysdir / "tests").mkdir(parents=True, exist_ok=True)
    if not (stg / "RULES.md").exists():
        (stg / "RULES.md").write_text(_tpl(plugin, "RULES.core.md"), encoding="utf-8")
    cfg_p = sysdir / "config.json"
    if cfg_p.exists():
        cfg = lib.read_json(cfg_p, {})
        mirrors = sorted(set(cfg.get("mirrors", [])) | set(tools)) if "mirrors" in cfg else None
        if mirrors is not None and mirrors != cfg.get("mirrors"):
            cfg["mirrors"] = mirrors
            lib.write_json(cfg_p, cfg)
    else:
        cfg = json.loads(_tpl(plugin, "config.json"))
        cfg["mirrors"] = sorted(tools)
        lib.write_json(cfg_p, cfg)
    if not (sysdir / "meta.json").exists():
        lib.write_json(sysdir / "meta.json", {
            "standard": STANDARD, "rules": {},
            "modules": {"core": {"letter": "R", "file": "RULES.md", "load": "always", "trigger": "", "budget": 40}}})
    if not (sysdir / "guards.json").exists():
        lib.write_json(sysdir / "guards.json", {"version": 1, "guards": []})
    if not (sysdir / "checks.json").exists():
        lib.write_json(sysdir / "checks.json", {"version": 1, "checks": []})
    for name in ("CHANGELOG.md", "tests/guards.jsonl", "tests/checks.jsonl"):
        if not (sysdir / name).exists():
            (sysdir / name).write_text("", encoding="utf-8")


def _merge_permissions(stg: Path, entry: dict) -> None:
    """A guard of type 'permission' becomes entries in .claude/settings.json permissions (existing ones are kept)."""
    rel = ".claude/settings.json"
    data, text = _json_in(stg, rel)
    perms = data.setdefault("permissions", {})
    if not isinstance(perms, dict):
        raise lib.RulesError(f"{rel}: 'permissions' must be an object; fix it by hand, nothing was written")
    changed = not text
    for key in ("ask", "deny"):
        want = entry.get(key) or []
        have = perms.setdefault(key, []) if want else perms.get(key, [])
        if not isinstance(have, list):
            raise lib.RulesError(f"{rel}: permissions.{key} must be a list; fix it by hand, nothing was written")
        for item in want:
            if item not in have:
                have.append(item)
                changed = True
    if changed:
        p = stg / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_dump(data, text), encoding="utf-8")


def _install_check(stg: Path, plugin: Path, name: str, path: Path) -> None:
    """An end-of-turn check template: one S rule in the core plus its entry in checks.json and its test cases."""
    import rules_lint
    sysdir = stg / lib.SYSTEM
    data = lib.read_json(sysdir / "checks.json", {"version": 1, "checks": []})
    raw = json.loads(path.read_text(encoding="utf-8"))
    if all(c["id"] in {x.get("id") for x in data["checks"]} for c in raw["checks"]):
        return
    meta = lib.read_json(sysdir / "meta.json")
    core_p = stg / "RULES.md"
    core = core_p.read_text(encoding="utf-8")
    rid = _next_rule_id(core, meta)
    sub = lambda s: s.replace("{{rule}}", rid)                      # noqa: E731
    tpl = json.loads(sub(path.read_text(encoding="utf-8")))
    level = tpl.get("level", "S")
    new_core = _insert_hard_stop(core, f"- **{rid}** [{level}:{tpl['id']}] {tpl['rule_text']}", "## Checks")
    if (lib.count_words(new_core) > rules_lint.CORE_MAX_WORDS
            or len(new_core.splitlines()) > rules_lint.CORE_MAX_LINES):
        raise lib.RulesError(f"core has no room for the {name} rule; demote a rule first")
    core_p.write_text(new_core, encoding="utf-8")
    data["checks"] += tpl["checks"]
    lib.write_json(sysdir / "checks.json", data)
    today = datetime.date.today().isoformat()
    meta["rules"][rid] = {"home": "core", "module": "core", "level": level, "enforcer": tpl["id"],
                          "status": "active", "added": today, "origin": "rules-standard install",
                          "quote": f"installed check template {name}", "why": tpl.get("description", ""),
                          "last_reviewed": today, "replaced_by": None, "related": []}
    lib.write_json(sysdir / "meta.json", meta)
    _changelog(stg, "add", rid, "core", level, f"installed check template {name}")
    cases = plugin / TEMPLATES / "tests" / f"{name}.jsonl"
    if cases.exists():
        tp = sysdir / "tests" / "checks.jsonl"
        old = tp.read_text(encoding="utf-8") if tp.exists() else ""
        tp.write_text(old + sub(cases.read_text(encoding="utf-8")), encoding="utf-8")


def parse_sites(text: str) -> list[str]:
    """Domains from a comma- or space-separated answer; full URLs are cut down to their domain. Empty: all browsing."""
    out: list[str] = []
    for raw in re.split(r"[,\s]+", text.strip()):
        if not raw:
            continue
        host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", raw.lower())
        host = re.sub(r"^(\*\.|www\.)", "", re.split(r"[/?#:]", host)[0]).rstrip(".")
        if not re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]([a-z0-9-]*[a-z0-9])?", host):
            raise lib.RulesError(f"'{raw}' is not a website domain (expected something like example.com)")
        if host not in out:
            out.append(host)
    return out


def _render(text: str, rid: str, sites: list[str]) -> str:
    """Fill the placeholders of a JSON template (the regex is escaped for use inside a JSON string)."""
    text = text.replace("{{rule}}", rid)
    if sites:
        pattern = json.dumps("|".join(re.escape(s) for s in sites))[1:-1]
        text = (text.replace("{{sites_regex}}", pattern).replace("{{sites}}", ", ".join(sites))
                .replace("{{site}}", sites[0]))
    return text


def fill_guard(plugin: Path, name: str, rid: str, sites: list[str]) -> dict:
    """A guard template with its placeholders filled; with sites, its `with_sites` variant."""
    t = json.loads(_render(_tpl(plugin, "guards", f"{name}.json"), rid, sites))
    return {**t, **t["with_sites"]} if sites else t


def guard_cases(plugin: Path, name: str, rid: str, sites: list[str]) -> str:
    p = plugin / TEMPLATES / "tests" / (f"{name}.sites.jsonl" if sites else f"{name}.jsonl")
    return _render(p.read_text(encoding="utf-8"), rid, sites) if p.exists() else ""


def _install_guard(stg: Path, plugin: Path, name: str, tools: list[str] | None = None,
                   sites: list[str] | None = None) -> None:
    """sites (only for templates with a `with_sites` variant): None = not given, [] = everywhere, else these domains."""
    import rules_lint
    path = plugin / TEMPLATES / "guards" / f"{name}.json"
    if not path.exists():
        check = plugin / TEMPLATES / "checks" / f"{name}.json"
        if check.exists():
            return _install_check(stg, plugin, name, check)
        raise lib.RulesError(f"unknown guard or check template '{name}'")
    sysdir = stg / lib.SYSTEM
    guards_data = lib.read_json(sysdir / "guards.json")
    have = {g.get("id") for g in guards_data["guards"]}
    raw = json.loads(path.read_text(encoding="utf-8"))
    listed = sites if sites and "with_sites" in raw else []
    if all(g["id"] in have for g in raw["guards"]):
        if sites is not None and "with_sites" in raw:
            old = {g.get("id"): g.get("match") for g in guards_data["guards"]}
            if any(old[g["id"]] != g["match"] for g in fill_guard(plugin, name, "-", listed)["guards"]):
                raise lib.RulesError(f"{name} is already installed with other websites; "
                                     "change them with: rules.py sites add|remove|all")
        return
    meta = lib.read_json(sysdir / "meta.json")
    core_p = stg / "RULES.md"
    core = core_p.read_text(encoding="utf-8")
    rid = _next_rule_id(core, meta)
    tpl = fill_guard(plugin, name, rid, listed)
    enforcer = tpl["id"]
    if enforcer not in {g["id"] for g in tpl["guards"]}:
        raise lib.RulesError(f"guard template {name}: no entry has the template id {enforcer}")
    line = f"- **{rid}** [{tpl.get('level', 'H')}:{enforcer}] {tpl['rule_text']}"
    new_core = _insert_hard_stop(core, line)
    if (lib.count_words(new_core) > rules_lint.CORE_MAX_WORDS
            or len(new_core.splitlines()) > rules_lint.CORE_MAX_LINES):
        raise lib.RulesError(f"core has no room for the {name} rule; demote a rule first")
    core_p.write_text(new_core, encoding="utf-8")
    guards_data["guards"] += tpl["guards"]
    lib.write_json(sysdir / "guards.json", guards_data)
    if "claude" in (tools if tools is not None else ["claude"]):
        for g in tpl["guards"]:
            if g.get("type") == "permission":
                _merge_permissions(stg, g)
    today = datetime.date.today().isoformat()
    meta["rules"][rid] = {"home": "core", "module": "core", "level": tpl.get("level", "H"), "enforcer": enforcer,
                          "status": "active", "added": today, "origin": "rules-standard install",
                          "quote": f"installed guard template {name}", "why": tpl.get("description", ""),
                          "last_reviewed": today, "replaced_by": None, "related": []}
    lib.write_json(sysdir / "meta.json", meta)
    _changelog(stg, "add", rid, "core", tpl.get("level", "H"), f"installed guard template {name}")
    cases = guard_cases(plugin, name, rid, listed)
    if cases:
        tp = sysdir / "tests" / "guards.jsonl"
        old = tp.read_text(encoding="utf-8") if tp.exists() else ""
        tp.write_text(old + cases, encoding="utf-8")


def _refresh_guard(stg: Path, plugin: Path, name: str) -> None:
    """Replace an installed guard and its test cases by the plugin's current template; rule ID and rule text stay."""
    if not (plugin / TEMPLATES / "guards" / f"{name}.json").exists():
        raise lib.RulesError(f"unknown guard template '{name}'")
    sysdir = stg / lib.SYSTEM
    data = lib.read_json(sysdir / "guards.json")
    rid = next((g.get("rule") for g in data["guards"] if g.get("id") == name), None)
    if not rid:
        raise lib.RulesError(f"{name} is not installed; run: rules.py install init --guards {name}")
    tpl = fill_guard(plugin, name, rid, [])
    if "with_sites" in tpl:
        raise lib.RulesError(f"{name} holds project settings and cannot be replaced by the template")
    ids = {g["id"] for g in tpl["guards"]}
    at = next(i for i, g in enumerate(data["guards"]) if g.get("id") in ids)
    rest = [g for g in data["guards"] if g.get("id") not in ids]
    new = rest[:at] + tpl["guards"] + rest[at:]
    cases = [json.loads(x) for x in guard_cases(plugin, name, rid, []).splitlines() if x.strip()]
    names = {c["name"] for c in cases}
    tp = sysdir / "tests" / "guards.jsonl"
    old = [json.loads(x) for x in tp.read_text(encoding="utf-8").splitlines() if x.strip()] if tp.exists() else []
    kept = [c for c in old if not (c.get("rule") == rid and c.get("name") in names)]
    if new == data["guards"] and all(c in old for c in cases):
        return
    lib.write_json(sysdir / "guards.json", {**data, "guards": new})
    if (stg / ".claude" / "settings.json").exists():
        for g in tpl["guards"]:
            if g.get("type") == "permission":          # only adds entries; what the user has stays
                _merge_permissions(stg, g)
    tp.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in kept + cases), encoding="utf-8")
    _changelog(stg, "guard", rid, "core", "H", f"guard {name} updated from its template")


def _claude_assets(stg: Path, root: Path, plugin: Path) -> None:
    """Make the skill and slash commands visible to Claude Code: copies with <plugin> replaced by the real path."""
    how, path = _plugin_path(root, plugin)
    real = path if how == "rel" else path
    skill_src = plugin / "skills" / "rules-standard"
    files = [(f, Path(".claude/skills/rules-standard") / f.relative_to(skill_src))
             for f in sorted(skill_src.rglob("*")) if f.is_file() and "__pycache__" not in f.parts]
    files += [(plugin / "commands" / c, Path(".claude/commands") / c) for c in CLAUDE_COMMANDS
              if (plugin / "commands" / c).is_file()]
    for src, rel in files:
        dest = stg / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(src.read_text(encoding="utf-8").replace("<plugin>", real), encoding="utf-8")


def _wire_hooks(stg: Path, root: Path, plugin: Path, tools: list[str]) -> None:
    for t in tools:
        data, text = _json_in(stg, HOOK_FILE[t])
        if _merge_hooks(data, root, plugin, t) or not text:
            p = stg / HOOK_FILE[t]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(_dump(data, text), encoding="utf-8")


def _precommit(stg: Path, root: Path, plugin: Path) -> None:
    how, path = _plugin_path(root, plugin)
    full = f"$root/{path}" if how == "rel" else path
    body = _tpl(plugin, "pre-commit").replace("{{plugin_path}}", full)
    p = stg / ".githooks" / "pre-commit"
    if p.exists() and not re.search(r'rules\.py"? lint', p.read_text(encoding="utf-8")):
        print("rules install: .githooks/pre-commit exists and is not ours; left as is", file=sys.stderr)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")


def _diffs(stg: Path, root: Path) -> list[tuple[str, str]]:
    out = []
    for f in sorted(p for p in stg.rglob("*") if p.is_file()):
        rel = f.relative_to(stg).as_posix()
        new_b = f.read_bytes()
        cur = root / rel
        old_b = cur.read_bytes() if cur.exists() else None
        if old_b == new_b:
            continue
        try:
            new = new_b.decode("utf-8")
            old = old_b.decode("utf-8") if old_b is not None else None
        except UnicodeDecodeError:
            out.append((rel, f"Binary file {rel} differs\n"))
            continue
        d = "".join(difflib.unified_diff((old or "").splitlines(True), new.splitlines(True),
                                         fromfile=f"a/{rel}" if old is not None else "/dev/null", tofile=f"b/{rel}"))
        out.append((rel, d))
    return out


def _commit(stg: Path, root: Path, rels: list[str]) -> None:
    for rel in rels:
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stg / rel, dest)
    pc = root / ".githooks/pre-commit"
    if pc.exists():
        pc.chmod(0o755)


def _enable_precommit(root: Path, dry_run: bool) -> bool:
    """Point git at .githooks when our pre-commit is there and no hooks path is set. True when it was (or would be) set."""
    pc = root / ".githooks/pre-commit"
    ours = pc.exists() and re.search(r'rules\.py"? lint', pc.read_text(encoding="utf-8")) is not None
    if not ((root / ".git").exists() and ours):
        return False
    cur = subprocess.run(["git", "-C", str(root), "config", "--local", "--get", "core.hooksPath"],
                         capture_output=True, text=True).stdout.strip()
    if cur:
        if cur.rstrip("/") != ".githooks":
            print(f"rules install: core.hooksPath is '{cur}'; add .githooks/pre-commit there yourself",
                  file=sys.stderr)
        return False
    if dry_run:
        return True
    return subprocess.run(["git", "-C", str(root), "config", "--local", "core.hooksPath", ".githooks"],
                          capture_output=True).returncode == 0


def _run(root: Path, tools: list[str], guards: list[str], plugin: Path, create_data: bool, dry_run: bool,
         assume_yes: bool, sites: list[str] | None = None, refresh: str | None = None) -> list[str]:
    root = Path(root)
    bad = [t for t in tools if t not in NAMES]
    if bad:
        raise lib.RulesError(f"unknown tool(s): {', '.join(bad)} (choose from {', '.join(NAMES)})")
    if not (plugin / TEMPLATES).is_dir():
        raise lib.RulesError(f"plugin templates not found in {plugin}")
    before = _errors(root)
    stg = _stage(root)
    try:
        if create_data:
            _init_data(stg, plugin, tools)
            for g in guards:
                _install_guard(stg, plugin, g, tools, sites)
            if refresh:
                _refresh_guard(stg, plugin, refresh)
        _wire_hooks(stg, root, plugin, tools)
        if "claude" in tools:
            _claude_assets(stg, root, plugin)
        _precommit(stg, root, plugin)
        import rules_sync
        rules_sync.sync(stg, write=True)
        if create_data:
            import rules_test
            new = _errors(stg, root) - before
            if new:
                raise lib.RulesError("install would introduce lint errors: " + "; ".join(sorted(m for _, _, m in new)))
            failed = [r["name"] for r in rules_test.run_tests(stg) if not r["ok"]]
            if failed:
                raise lib.RulesError("installed guard tests fail: " + ", ".join(failed))
        changes = _diffs(stg, root)
        if changes and not dry_run:
            if not assume_yes:
                for _, d in changes:
                    print(d)
                print("Apply these changes? [y/N] ", end="", flush=True)
                if not sys.stdin.readline().strip().lower().startswith("y"):
                    raise lib.RulesError("aborted; nothing written")
            _commit(stg, root, [r for r, _ in changes])
        # also without file changes: a fresh clone has the hook file, but git config is never cloned
        if _enable_precommit(root, dry_run):
            print("core.hooksPath %s .githooks" % ("would be set to" if dry_run else "set to"))
        return [d for _, d in changes]
    finally:
        shutil.rmtree(stg, ignore_errors=True)


# ---------------------------------------------------------------- public API
def detect_tools(root: Path) -> list[str]:
    found = [t for t in NAMES if (Path(root) / TOOL_DIR[t]).is_dir()]
    return found or ["claude"]


def init(root: Path, tools: list[str] | None = None, guards: list[str] | None = None, dry_run: bool = False,
         assume_yes: bool = False, plugin_dir: Path | None = None, chrome_sites: list[str] | None = None) -> list[str]:
    root = Path(root)
    guards = DEFAULT_GUARDS if guards is None else guards
    if chrome_sites is not None and CHROME_GUARD not in guards:
        raise lib.RulesError(f"--chrome-sites needs {CHROME_GUARD} in --guards")
    return _run(root, tools or detect_tools(root), guards,
                Path(plugin_dir or PLUGIN), True, dry_run, assume_yes, chrome_sites)


def upgrade(root: Path, dry_run: bool = False, assume_yes: bool = False, plugin_dir: Path | None = None) -> list[str]:
    root = Path(root)
    tools = [t for t in NAMES if _has_our_hooks(root, t)]
    if not tools:
        raise lib.RulesError("no installed hooks found; run: rules.py install init")
    return _run(root, tools, [], Path(plugin_dir or PLUGIN), False, dry_run, assume_yes)


def refresh_guard(root: Path, name: str, dry_run: bool = False, assume_yes: bool = False,
                  plugin_dir: Path | None = None) -> list[str]:
    root = Path(root)
    tools = [t for t in NAMES if _has_our_hooks(root, t)]
    if not tools:
        raise lib.RulesError("no installed hooks found; run: rules.py install init")
    return _run(root, tools, [], Path(plugin_dir or PLUGIN), True, dry_run, assume_yes, refresh=name)


def new_module(root: Path, name: str, letter: str, trigger: str, load: str = "on-demand", budget: int = 80,
               plugin_dir: Path | None = None, rules: list[dict] | None = None, origin: str = "",
               guards: list[str] | None = None) -> None:
    """Built in a staging copy, lint-gated, and only then copied into the project (all or nothing)."""
    import rules_lint
    import rules_sync
    root = Path(root)
    plugin = Path(plugin_dir or PLUGIN)
    if lib.read_json(root / lib.SYSTEM / "meta.json") is None:
        raise lib.RulesError("no rules/_system/meta.json; run: rules.py install init")
    before = _errors(root)
    stg = _stage(root)
    try:
        sysdir = stg / lib.SYSTEM
        meta = lib.read_json(sysdir / "meta.json")
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name) or name in ("core", "_system"):
            raise lib.RulesError(f"module name '{name}' must be lowercase letters, digits and hyphens")
        if not re.fullmatch(r"[A-Z]", letter) or letter == "R":
            raise lib.RulesError("module letter must be one capital letter other than R")
        if name in meta["modules"]:
            raise lib.RulesError(f"module '{name}' already exists")
        if letter in {m.get("letter") for m in meta["modules"].values()}:
            raise lib.RulesError(f"letter {letter} is already used")
        if not trigger.strip() and load == "on-demand":
            raise lib.RulesError("an on-demand module needs trigger keywords")
        rel = f"rules/{name}.md"
        for g in guards or []:                    # a pack may bring its enforced check or guard
            _install_guard(stg, plugin, g, detect_tools(root) or ["claude"])
        meta = lib.read_json(sysdir / "meta.json")
        core_p = stg / "RULES.md"
        lines = core_p.read_text(encoding="utf-8").splitlines()
        if trigger.strip():                       # path- and always-loaded modules are not routed by keyword
            rows = [i for i, l in enumerate(lines) if l.startswith("|")]
            if not rows:
                raise lib.RulesError("core has no routing table")
            lines.insert(rows[-1] + 1, f"| {trigger.strip()} | {rel} |")
        new_core = "\n".join(lines) + "\n"
        if lib.count_words(new_core) > rules_lint.CORE_MAX_WORDS or len(lines) > rules_lint.CORE_MAX_LINES:
            raise lib.RulesError("core has no room for another routing row")
        body = _tpl(plugin, "module.md")
        for k, v in (("name", name), ("letter", letter), ("load", load), ("trigger", trigger.strip()), ("budget", budget)):
            body = body.replace("{{" + k + "}}", str(v))
        today = datetime.date.today().isoformat()
        for n, r in enumerate(rules or [], 1):
            rid = f"{letter}{n}"
            body = body.rstrip("\n") + f"\n- **{rid}** [{r['level']}] {r['text']}\n"
            meta["rules"][rid] = {"home": name, "module": name, "level": r["level"], "enforcer": None,
                                  "status": "active", "added": today, "origin": origin or "rules-standard install",
                                  "quote": origin or "module created", "why": r.get("why", ""),
                                  "last_reviewed": today, "replaced_by": None, "related": []}
        (stg / "rules").mkdir(exist_ok=True)
        (stg / rel).write_text(body, encoding="utf-8")
        core_p.write_text(new_core, encoding="utf-8")
        meta["modules"][name] = {"letter": letter, "file": rel, "load": load, "trigger": trigger.strip(), "budget": budget}
        lib.write_json(sysdir / "meta.json", meta)
        _changelog(stg, "module", "-", name, "-", trigger.strip())
        rules_sync.sync(stg, write=True)
        new = _errors(stg, root) - before
        if new:
            raise lib.RulesError("module would introduce lint errors: " + "; ".join(sorted(m for _, _, m in new)))
        for rel_changed, _ in _diffs(stg, root):
            dest = root / rel_changed
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(stg / rel_changed, dest)
    finally:
        shutil.rmtree(stg, ignore_errors=True)


# ---------------------------------------------------------------- template packs
def list_packs(plugin_dir: Path | None = None, packs_dir: Path | None = None) -> list[dict]:
    """Rule packs: ready-made modules (rules grouped by theme). A user directory wins over the plugin's own."""
    plugin = Path(plugin_dir or PLUGIN)
    found: dict[str, dict] = {}
    for d in (plugin / TEMPLATES / "packs", Path(packs_dir) if packs_dir else None):
        if d is not None and d.is_dir():
            for f in sorted(d.glob("*.json")):
                try:
                    pack = json.loads(f.read_text(encoding="utf-8"))
                except json.JSONDecodeError as e:
                    raise lib.RulesError(f"{f}: not valid JSON ({e})") from e
                found[f.stem] = {**pack, "name": f.stem}
    return [found[k] for k in sorted(found)]


def install_pack(root: Path, name: str, letter: str | None = None, plugin_dir: Path | None = None,
                 packs_dir: Path | None = None) -> str:
    """Install a pack as a module with its rules; returns the module letter. Lint-gated and all-or-nothing."""
    root = Path(root)
    packs = {p["name"]: p for p in list_packs(plugin_dir, packs_dir)}
    if name not in packs:
        raise lib.RulesError(f"unknown pack '{name}' (available: {', '.join(packs) or 'none'})")
    pack = packs[name]
    for r in pack["rules"]:
        if r.get("level") not in ("C", "M"):
            raise lib.RulesError(f"pack {name}: only C and M rules can come from a pack")
    meta = lib.read_json(root / lib.SYSTEM / "meta.json")
    if meta is None:
        raise lib.RulesError("no rules/_system/meta.json; run: rules.py install init")
    if not letter:
        used = {m.get("letter") for m in meta["modules"].values()}
        pool = [c for c in string.ascii_uppercase if c != "R"]
        start = pool.index(pack["letter"]) if pack["letter"] in pool else 0
        free = [c for c in pool[start:] + pool[:start] if c not in used]
        if not free:
            raise lib.RulesError("no free module letter left")
        letter = free[0]
    new_module(root, name, letter, pack["trigger"], pack.get("load", "on-demand"), pack.get("budget", 80),
               plugin_dir, pack["rules"], f"template pack {name}", pack.get("guards"))
    return letter


# ---------------------------------------------------------------- CLI
def _ask_sites(root: Path, assume_yes: bool) -> list[str] | None:
    """Setup question for the Chrome guard; without a terminal (or with --yes) say which default applies."""
    have = lib.read_json(root / lib.SYSTEM / "guards.json", {"guards": []})["guards"]
    if any(g.get("id") == CHROME_GUARD for g in have):
        return None
    if assume_yes or not sys.stdin.isatty():
        print(f"rules install: {CHROME_GUARD} applies to all browsing; to limit it pass --chrome-sites a.com,b.org",
              file=sys.stderr)
        return None
    tpl = json.loads(_tpl(PLUGIN, "guards", f"{CHROME_GUARD}.json"))
    print(tpl["with_sites"]["ask"] + "\n> ", end="", flush=True)
    return parse_sites(sys.stdin.readline())


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="rules.py install")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("init", "upgrade", "guard"):
        p = sub.add_parser(name)
        if name == "guard":
            p.add_argument("name", help="installed guard to replace by the plugin's current template")
        p.add_argument("--root")
        p.add_argument("--dry-run", action="store_true")
        p.add_argument("--yes", action="store_true")
        if name == "init":
            p.add_argument("--tools")
            p.add_argument("--guards")
            p.add_argument("--chrome-sites", help="websites for browser-chrome-only; empty or omitted: all browsing")
    k = sub.add_parser("pack")
    k.add_argument("name", nargs="?")
    k.add_argument("--list", action="store_true")
    k.add_argument("--letter")
    k.add_argument("--from", dest="packs_dir")
    k.add_argument("--root")
    m = sub.add_parser("module")
    m.add_argument("name")
    m.add_argument("--letter", required=True)
    m.add_argument("--trigger", default="")
    m.add_argument("--load", default="on-demand")
    m.add_argument("--budget", type=int, default=80)
    m.add_argument("--root")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    if not a.cmd:
        ap.print_usage(sys.stderr)
        return 2
    root = Path(a.root or Path.cwd())
    try:
        if a.cmd == "pack":
            if a.list or not a.name:
                for p in list_packs(None, a.packs_dir):
                    print(f"{p['name']}: {p['description']} ({len(p['rules'])} rules)")
                return 0
            letter = install_pack(root, a.name, a.letter, None, a.packs_dir)
            print(f"pack {a.name} installed as module {a.name} (letter {letter}, rules/{a.name}.md)")
            return 0
        if a.cmd == "module":
            new_module(root, a.name, a.letter, a.trigger, a.load, a.budget)
            print(f"module {a.name} added (rules/{a.name}.md)")
            return 0
        if a.cmd == "init":
            tools = [t for t in (a.tools or "").split(",") if t] or None
            guards = None if a.guards is None else [g for g in a.guards.split(",") if g]
            if tools and any(t not in NAMES for t in tools):
                print(f"rules install: unknown tool in {a.tools} (choose from {', '.join(NAMES)})", file=sys.stderr)
                return 2
            sites = None if a.chrome_sites is None else parse_sites(a.chrome_sites)
            if sites is None and CHROME_GUARD in (guards or []):
                sites = _ask_sites(root, a.yes)
            diffs = init(root, tools, guards, a.dry_run, a.yes, chrome_sites=sites)
        elif a.cmd == "guard":
            diffs = refresh_guard(root, a.name, a.dry_run, a.yes)
        else:
            diffs = upgrade(root, a.dry_run, a.yes)
    except lib.RulesError as e:
        print(f"rules install: {e}", file=sys.stderr)
        return 1
    if a.dry_run:
        print("".join(diffs) or "nothing to change")
    else:
        print(f"{len(diffs)} file(s) changed" if diffs else "already up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
