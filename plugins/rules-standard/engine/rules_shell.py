"""Decide whether a shell command line is provably unable to write a protected file.
Used by guards through `allow_if: {"harmless": "<regex of protected names>"}`. The answer is True only when every command
of the line is understood; anything unknown (substitution, subshell, loop, assignment, odd redirect) is not harmless.
Text inside quotes and quoted heredocs is data, so a prompt or commit message may say anything."""
from __future__ import annotations

import re
from pathlib import Path


class _Unclear(Exception):
    """The line holds something this reader does not model; the guard then keeps its own verdict."""


class _Word:
    def __init__(self):
        self.text = ""
        self.literal = True          # False: holds a variable, glob, brace or ~, so the shell may turn it into something else


class _Cmd:
    def __init__(self):
        self.words: list[_Word] = []
        self.targets: list[_Word] = []           # files opened for writing
        self.fed = False                         # reads a file or heredoc on stdin


READERS = {"cat", "head", "tail", "grep", "egrep", "fgrep", "ls", "wc", "diff", "cmp", "echo", "pwd", "true", "false", "stat",
           "which", "basename", "dirname", "realpath", "cut", "tr", "nl", "jq", "sleep", "date", "du", "df", "shasum", "md5",
           "comm", "paste", "cd"}
RUNNERS = {"xargs", "eval", "source", ".", "sh", "bash", "zsh", "exec", "env", "command", "builtin", "read"}
GIT_READ = {"status", "log", "diff", "show", "ls-files", "grep", "blame", "rev-parse", "describe", "shortlog", "ls-tree",
            "merge-base", "check-ignore"}
GIT_NOTES = ("/.git/info/attributes", "/.git/info/exclude")     # local notes about files; the rest of .git can run things
RULES_CMDS = {"add", "edit", "merge", "move", "retire", "promote", "demote", "violation", "review", "sync", "install", "lint",
              "find", "test", "settings", "block"}
SCRIPTS = {"prompt-log.py": {"add", "summarize", "exchange", "show", "path"},          # scripts that write only their own files
           "memory-handover.py": {"write", "status", "read", "ack"},
           "status-email.py": {"show", "check", "subject", "to", "due", "mark-sent"},
           "framework-public.py": {"build", "scan", "status"},      # git objects and its own refs, never the working files
           "knowledge-add.py": None, "knowledge-find.py": None, "rules.py": RULES_CMDS}
TASKS = {"npm", "pnpm", "yarn", "firebase"}               # x:rules in their arguments is a task or deploy target, not a file
SED_SUBST = re.compile(r"s([/|,#])(?:(?!\1)[^\\\n]|\\.)*\1(?:(?!\1)[^\\\n]|\\.)*\1[gIp\d]*")
SED_PRINT = re.compile(r"(\d+|\$)(,(\d+|\$))?p(;(\d+|\$)(,(\d+|\$))?p)*")
PLAIN = re.compile(r"[^\s'\"\\$`;&|<>(){}\[\]*?~#^!]+")


def _heredoc_end(s: str, i: int, delim: str) -> int:
    """Index just after the line that closes the heredoc whose body starts at i."""
    while i < len(s):
        j = s.find("\n", i)
        j = len(s) if j < 0 else j
        if s[i:j] == delim:
            return j
        i = j + 1
    raise _Unclear


def _double_quoted(s: str, i: int, w: _Word) -> int:
    """Read from just after the opening quote to just after the closing one."""
    out = []
    while i < len(s):
        c = s[i]
        if c == '"':
            w.text += "".join(out)
            return i + 1
        if c == "`":
            raise _Unclear
        if c == "\\" and i + 1 < len(s):
            out.append(s[i + 1] if s[i + 1] in '\\"$`' else "" if s[i + 1] == "\n" else s[i:i + 2])
            i += 2
            continue
        if c == "$":
            m = re.compile(r"\$\(cat <<(['\"])(\w+)\1\n").match(s, i)        # "$(cat <<'EOF' ... )": plain text
            if m:
                end = _heredoc_end(s, m.end(), m.group(2))
                out.append(s[m.end():end])
                m = re.compile(r"\s*\)").match(s, end)
                if not m:
                    raise _Unclear
                i = m.end()
                continue
            if s[i + 1:i + 2] in ("(", "{", "["):
                raise _Unclear
            w.literal = False
        out.append(c)
        i += 1
    raise _Unclear


def _redirect(s: str, i: int, cmd: _Cmd, pending: list) -> tuple[int, bool]:
    """Read an operator at i. Returns (index after it, True when the next word is a file to write)."""
    m = re.compile(r"<<(['\"])(\w+)\1(?=[\s;|&>]|$)").match(s, i)
    if m:
        pending.append(m.group(2))
        cmd.fed = True
        return m.end(), False
    m = re.compile(r">&(\d|-)(?=[\s;|&]|$)").match(s, i)
    if m:
        return m.end(), False
    m = re.compile(r"(>>|>|<)[ \t]*(?=[^\s<>&|!;(])").match(s, i)
    if not m:
        raise _Unclear
    if m.group(1) == "<":
        cmd.fed = True
    return m.end(), m.group(1) != "<"


def _parse(s: str) -> list[tuple[str, list[_Cmd]]]:
    """[(source text, commands of one pipeline)]"""
    out: list[tuple[str, list[_Cmd]]] = []
    cmds, cmd, word = [], _Cmd(), None
    to_file = False
    pending: list[str] = []
    start = i = 0

    def end_word():
        nonlocal word, to_file
        if word is not None:
            (cmd.targets if to_file else cmd.words).append(word)
            word, to_file = None, False

    def end_cmd(at: int, pipe: bool):
        nonlocal cmd, cmds, start
        end_word()
        if to_file or (pipe and not cmd.words):
            raise _Unclear
        if cmd.words or cmd.targets or cmd.fed:
            cmds.append(cmd)
        elif cmds:                                    # nothing after a pipe
            raise _Unclear
        cmd = _Cmd()
        if not pipe:
            if cmds:
                out.append((s[start:at], cmds))
            cmds, start = [], at

    while i < len(s):
        c = s[i]
        if c in " \t":
            end_word()
            i += 1
        elif c == "\n":
            end_cmd(i, False)
            i += 1
            while pending:
                i = min(_heredoc_end(s, i, pending.pop(0)) + 1, len(s))
        elif s.startswith("&>", i) or c in "`(){}" and not (c in "{}" and word is not None):
            raise _Unclear
        elif c in ";&|":
            two = s[i:i + 2]
            if two in (";;", ";&", ";|", "|&"):
                raise _Unclear
            end_cmd(i, c == "|" and two != "||")
            i += 2 if two in ("&&", "||") else 1
        elif c in "<>":
            if word is not None and not re.fullmatch(r"\d", word.text):
                end_word()
            word = None                               # a file descriptor number belongs to the operator
            if to_file:
                raise _Unclear
            i, to_file = _redirect(s, i, cmd, pending)
        else:
            if word is None:
                if c == "#":
                    raise _Unclear
                word = _Word()
            if c == "'":
                j = s.find("'", i + 1)
                if j < 0:
                    raise _Unclear
                word.text += s[i + 1:j]
                i = j + 1
            elif c == '"':
                i = _double_quoted(s, i + 1, word)
            elif c == "\\":
                if i + 1 >= len(s):
                    raise _Unclear
                word.text += "" if s[i + 1] == "\n" else s[i + 1]
                i += 2
                if not word.text and s[i - 1] == "\n":
                    word = None                       # a continued line, not an empty argument
            else:
                if c == "$" and s[i + 1:i + 2] in ("(", "{", "[", "'", '"'):
                    raise _Unclear
                m = PLAIN.match(s, i)
                if not m:                             # $ * ? [ ] { } ~ ^ ! #
                    word.literal = False
                word.text += m.group() if m else c
                i = m.end() if m else i + 1
    if pending:
        raise _Unclear
    end_cmd(len(s), False)
    return out


def _script_ok(args: list[_Word]) -> bool:
    """python3 <known script> <known subcommand> ...: such a script writes only its own files, whatever its text arguments say."""
    if not args or not args[0].literal or args[0].text.startswith("-"):
        return False
    name = args[0].text.rsplit("/", 1)[-1]
    if name not in SCRIPTS:
        return False
    if SCRIPTS[name] is not None:
        return len(args) > 1 and args[1].text in SCRIPTS[name]
    for n, w in enumerate(args):                      # knowledge-add.py --slug names the file it writes
        if w.text.startswith("--sl"):
            value = w.text.partition("=")[2] if "=" in w.text else args[n + 1].text if n + 1 < len(args) else ""
            if not re.fullmatch(r"[\w-]+", value):
                return False
    return True


def _config_read(rest: list[str]) -> bool:
    """git config that only prints: a list, --get KEY, get KEY, or one key without a value."""
    rest = [a for a in rest if a not in ("--local", "--global", "--system", "--worktree", "--show-origin", "--show-scope")]
    if rest in (["--list"], ["-l"], ["list"]):
        return True
    if len(rest) == 2 and rest[0] in ("--get", "--get-all", "--get-regexp", "get"):
        rest = rest[1:]
    return len(rest) == 1 and re.fullmatch(r"\w[\w-]*\.[\w.-]+", rest[0]) is not None


def _git_ok(args: list[_Word]) -> bool:
    if len(args) > 2 and args[0].text == "-C" and args[1].literal:
        args = args[2:]
    if not args or not all(w.literal for w in args):
        return False
    sub, rest = args[0].text, [w.text for w in args[1:]]
    if sub in ("commit", "add"):
        return True
    if sub == "config":
        return _config_read(rest)
    if sub == "push":
        return all(re.fullmatch(r"[\w./-]+", a) and not a.startswith(("--re", "--e")) for a in rest)
    return sub in GIT_READ and not any(a.startswith(("--ou", "--op", "--ext", "--textconv")) or
                                       (sub == "grep" and re.match(r"-[^-]*O", a)) for a in rest)


def _command_ok(cmd: _Cmd, safe_target, is_dir, named) -> bool:
    """True when this command cannot write a protected file; redirect targets are checked separately."""
    if not cmd.words:
        return False
    name, args = cmd.words[0], cmd.words[1:]
    if not name.literal:
        return False
    text = [w.text for w in args]
    plain = all(w.literal for w in args)
    n = name.text
    if n in READERS:
        return True
    if n == "printf":
        return not any("$(" in t or "`" in t for t in text)
    if n == "rg":
        return plain and not any(t.startswith(("--pre", "--hostname-bin")) for t in text)
    if n == "sort":
        return plain and not any(t.startswith("--") or re.match(r"-.*o", t) for t in text)
    if n in TASKS:
        return plain and not any(named(re.sub(r"(?<=\w):rules(?![\w.:/-])", "", t)) for t in text)
    if n in ("rm", "touch", "mkdir", "mv"):
        files = [w for w in args if not re.fullmatch(r"-[rfvp]+", w.text)]
        if not files or not plain or any(w.text.startswith("-") for w in files) or not all(safe_target(w) for w in files):
            return False
        dest = files[-1].text
        return n != "mv" or not is_dir(dest) or all(safe_target(files[-1], f"{dest}/{Path(w.text).name}") for w in files[:-1])
    if n == "sed" and text[:1] == ["-i"]:             # one plain substitution, in files that are not protected
        rest = args[2:] if text[1:2] == [""] else args[1:]
        return (plain and len(rest) > 1 and SED_SUBST.fullmatch(rest[0].text) is not None
                and all(not w.text.startswith("-") and safe_target(w) for w in rest[1:]))
    if n == "sed":
        return (plain and len(text) > 1 and text[0] == "-n" and SED_PRINT.fullmatch(text[1]) is not None
                and not any(t.startswith("-") for t in text[2:]))
    if n == "find":
        return plain and not any(t.startswith(("-exec", "-ok", "-delete", "-fprint", "-fls")) for t in text)
    if n == "tee":
        files = [w for w in args if w.text != "-a"]
        return not any(w.text.startswith("-") for w in files) and all(safe_target(w) for w in files)
    if n == "cp":
        files = [w for w in args if not re.fullmatch(r"-[pvfn]+", w.text)]
        if len(files) < 2 or not plain or any(t.text.startswith("-") for t in files):
            return False
        dest = files[-1].text
        return safe_target(files[-1]) and (not is_dir(dest) or all(
            safe_target(files[-1], f"{dest}/{Path(w.text).name}") for w in files[:-1]))
    if n == "git":
        return _git_ok(args)
    if n in ("python3", "python"):
        return text == ["-m", "json.tool"] or _script_ok(args)
    return False


def harmless(command: str, protected: str, cwd: Path, root: Path | None = None) -> bool:
    """protected: regex of names that must not be written; when it names the folder `rules`, that is the one directly in root. Each pipeline must either be made of commands known not to write
    them, or not mention them at all (then it is judged as if it had been sent on its own)."""
    names = re.compile(protected, re.I)
    try:
        lines = _parse(command)
    except _Unclear:
        return False
    if not lines:
        return False
    bases = [Path(cwd)]
    for _, cmds in lines:
        for c in cmds:
            if c.words and c.words[0].text == "cd":
                if len(c.words) != 2 or not c.words[1].literal or c.words[1].text.startswith("-") or len(bases) > 32:
                    return False
                bases += [b / c.words[1].text for b in bases]
    in_protected = any(names.search(str(b.resolve())) for b in bases)

    top = Path(root or cwd).resolve()
    folder = re.compile(r"(?<![^/])rules(?![^/])", re.I) if names.search("rules") else None

    def named(text: str) -> bool:
        return in_protected or names.search(text) is not None

    def protects(real: Path) -> bool:
        if real == top or real in top.parents:
            return True
        r = str(real)
        if "/.git/" in r and not r.endswith(GIT_NOTES):
            return True
        if folder and top in real.parents:
            rel = real.relative_to(top)
            if rel.parts[0].lower() != "rules":       # code/app/rules/x is not one of our rules files
                r = folder.sub("x", rel.as_posix())
        return names.search(r) is not None

    def safe_target(w: _Word, path: str | None = None) -> bool:
        path = path or w.text
        if not w.literal or not path or names.search(folder.sub("x", path) if folder else path):
            return False
        return path == "/dev/null" or not any(protects((b / path).resolve()) for b in bases)

    def is_dir(path: str) -> bool:
        return path.endswith("/") or any((b / path).is_dir() for b in bases)

    for source, cmds in lines:
        if not all(safe_target(t) for c in cmds for t in c.targets):
            return False
        if all(_command_ok(c, safe_target, is_dir, named) for c in cmds):
            continue
        words = [w for c in cmds for w in c.words]
        if (in_protected or names.search(source) or any(names.search(w.text) or "$" in w.text for w in words)
                or any(c.fed or not c.words or c.words[0].text in RUNNERS or not c.words[0].literal for c in cmds)):
            return False
    return True
