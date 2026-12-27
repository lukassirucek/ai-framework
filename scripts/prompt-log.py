#!/usr/bin/env python3
"""Prompt history logger (rules/prompt-history.md). 

Files: history/prompts-<who>-YYYYMMWW.md  (YYYYMM = year+month of the week's Monday, WW = ISO week).

Subcommands:
  add        --who WHO --prompt TEXT|-  [--from NAME] [--summary TEXT] [--time "YYYY-MM-DD HH:MM"] [--model ID]
  summarize  --who WHO --summary TEXT   [--prompt TEXT] [--date YYYY-MM-DD] [--model ID]   fill the last '_pending_' summary;
             with --prompt it first adds the entry when no hook logged this prompt (use this on every surface)
             (and correct its **Model:** line)
  show       [--date D | --since D] [--until D] [--who WHO|all]  print entries (prompt shortened)
  path       [--who WHO] [--date D]                              print the history file path
  exchange   --to AGENT --from SENDER --prompt TEXT|@file [--response TEXT|@file] [--time ...]
             [--model ID (model that produced the response)] [--from-model ID (sender's model)]
             log an agent communication in full: the recipient's file gets prompt + full response,
             the sender's file gets the prompt and a pointer (`rules/prompt-history.md`). Senders: user, claude, gemini, codex, <agent-slug>.
  show       ... [--full]   print complete entries instead of shortened ones
  hook       Claude Code UserPromptSubmit hook: reads JSON on stdin, logs the prompt as user,
             prints a short rules reminder (added to the model context). Never fails the prompt.
  hook-agent Claude Code PostToolUse (Task|Agent|SendMessage) and SubagentStop hook: logs subagent
             prompts, full responses and agent-to-agent messages automatically. Never fails.
  backfill-model  insert '**Model:** not recorded' into entries written before the model rule.

Every entry carries a **Model:** line (`rules/prompt-history.md`): the LLM name and version that produced the response
(for user prompts: the model that answered). Resolution order: --model, env PROMPT_LOG_MODEL, hook data,
Claude Code transcript, .claude/settings.json, else 'unknown'.
"""
import argparse, datetime as dt, glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIST = os.path.join(ROOT, "history")


def _owner():
    """User name for file headers: env PROMPT_LOG_USER, else "owner" in project.json, else 'user'."""
    if os.environ.get("PROMPT_LOG_USER"):
        return os.environ["PROMPT_LOG_USER"]
    try:
        return json.load(open(os.path.join(ROOT, "project.json"), encoding="utf-8")).get("owner") or "user"
    except Exception:
        return "user"


USER_NAME = _owner()
SECRET = re.compile(r"(sk-[A-Za-z0-9_\-]{16,}|AIza[0-9A-Za-z_\-]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|xox[baprs]-[A-Za-z0-9\-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
                    r"|\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?\b"      # IBAN
                    r"|\b(?:\d[ -]?){13,19}\b)")                                         # card-like digit runs
ENTRY = re.compile(r"(?m)^### (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) ([+-]\d{2}:\d{2})$")
REMINDER = ("RULES.md applies: check SCRIPTS.md before writing any script; check KNOWLEDGE.md before any web search "
            "and persist new findings in knowledge/; nothing leaves the machine without the owner's OK (rules/repos-and-releases.md); when the turn ends run: "
            "python3 scripts/prompt-log.py summarize --who user --prompt '<the user prompt>' --summary '<max 2 lines>' --model '<your exact model id>' "
            "(every history entry must name the LLM and version, `rules/prompt-history.md`)")
UNKNOWN_MODEL = "unknown"
NOT_RECORDED = "not recorded"

def _model_str(v):
    if isinstance(v, dict):
        v = v.get("id") or v.get("model") or v.get("display_name") or v.get("name")
    v = " ".join(str(v or "").split())
    return v if v and v != "<synthetic>" else ""

def model_from_transcript(path):
    """Model id of the last assistant message in a Claude Code transcript (JSONL). Best effort."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 400000))
            lines = fh.read().decode("utf-8", "replace").splitlines()
        for line in reversed(lines):
            try:
                o = json.loads(line)
            except Exception:
                continue
            m = _model_str((o.get("message") or {}).get("model")) if isinstance(o, dict) else ""
            if m:
                return m
    except Exception:
        pass
    return ""

def settings_model():
    for p in (os.path.join(ROOT, ".claude", "settings.json"), os.path.expanduser("~/.claude/settings.json")):
        try:
            m = _model_str(json.load(open(p, encoding="utf-8")).get("model"))
            if m:
                return m
        except Exception:
            pass
    return ""

def session_model(explicit=None, data=None):
    data = data or {}
    for cand in (explicit, os.environ.get("PROMPT_LOG_MODEL"), data.get("model"), data.get("model_id")):
        m = _model_str(cand)
        if m:
            return m
    for key in ("transcript_path", "agent_transcript_path"):
        if data.get(key):
            m = model_from_transcript(data[key])
            if m:
                return m
    return settings_model() or os.environ.get("ANTHROPIC_MODEL", "").strip() or UNKNOWN_MODEL

def agent_model(slug, data=None):
    """Model a Claude Code subagent runs on: its wrapper's frontmatter, else the session model."""
    try:
        txt = open(os.path.join(ROOT, ".claude", "agents", slug + ".md"), encoding="utf-8").read()
        m = re.search(r"(?m)^model:\s*(\S+)", txt.split("---")[1] if txt.startswith("---") else "")
        if m and m.group(1) not in ("inherit", "default"):
            return m.group(1)
    except Exception:
        pass
    if data and data.get("agent_transcript_path"):
        m = model_from_transcript(data["agent_transcript_path"])
        if m:
            return m
    return session_model(None, data)

def parse_time(s):
    if not s:
        return dt.datetime.now().astimezone()
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").astimezone()

def week_code(d):
    monday = (d - dt.timedelta(days=d.weekday())).date()
    return monday, d.isocalendar()[1], "%s%02d" % (monday.strftime("%Y%m"), d.isocalendar()[1])

def hist_path(who, d):
    monday, wk, code = week_code(d)
    return os.path.join(HIST, "prompts-%s-%s.md" % (who, code)), monday, wk

def tz(d):
    s = d.strftime("%z")
    return s[:3] + ":" + s[3:]

def ensure_header(path, who, d, monday, wk):
    if os.path.exists(path):
        return
    os.makedirs(HIST, exist_ok=True)
    who_line = "User: %s" % USER_NAME if who == "user" else "Agent: %s" % who
    open(path, "w", encoding="utf-8").write(
        "# %s\n\n- File: %s\n- Week: %02d (ISO), %s to %s\n- Created: %s %s\n- %s\n"
        % (os.path.basename(path), os.path.basename(path), wk, monday, monday + dt.timedelta(days=6),
           d.strftime("%Y-%m-%d %H:%M"), tz(d), who_line))

def fence_for(text):
    longest = max([len(m) for m in re.findall(r"`+", text)] + [2])
    return "`" * max(3, longest + 1)

def add(who, prompt, frm=None, summary=None, when=None, response=None, to=None, model=None, agent=None):
    d = parse_time(when)
    path, monday, wk = hist_path(who, d)
    ensure_header(path, who, d, monday, wk)
    prompt = SECRET.sub("[REDACTED]", prompt.rstrip("\n"))
    f = fence_for(prompt)
    if response is not None:
        response = SECRET.sub("[REDACTED]", response.rstrip("\n"))
        if not summary:
            one = " ".join(response.split())
            summary = "Full response above. " + (one[:160] + ("…" if len(one) > 160 else ""))
    summary = " ".join((summary or "_pending_").split())
    entry = "\n### %s %s\n" % (d.strftime("%Y-%m-%d %H:%M"), tz(d))
    if frm:
        entry += "**From:** %s\n" % frm
    if to:
        entry += "**To:** %s\n" % to
    if agent:                                # id of the agent run: tells a repeated report from a new, identical answer
        entry += "**Agent:** %s\n" % slug(agent)
    entry += "**Model:** %s\n" % (_model_str(model) or session_model())
    entry += "**Prompt:**\n%s\n%s\n%s\n" % (f, prompt, f)
    if response is not None:
        rf = fence_for(response)
        entry += "**Response:**\n%s\n%s\n%s\n" % (rf, response, rf)
    entry += "**Summary:** %s\n" % summary
    open(path, "a", encoding="utf-8").write(entry)
    return path

def summarize(who, summary, date=None, model=None, prompt=None):
    d = dt.datetime.strptime(date, "%Y-%m-%d").astimezone() if date else dt.datetime.now().astimezone()
    path, _, _ = hist_path(who, d)
    if prompt is not None:
        # Surface-independent close: if no hook logged THIS prompt (Claude desktop/cloud, Codex, ChatGPT), add the entry now.
        red = SECRET.sub("[REDACTED]", prompt.rstrip("\n"))
        text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        i = text.rfind("**Summary:** _pending_")
        if i < 0 or red not in text[text.rfind("**Prompt:**", 0, i):i]:
            print(add(who, prompt, summary=summary, model=model))
            return
    if not os.path.exists(path):
        sys.exit("no history file: %s" % path)
    text = open(path, encoding="utf-8").read()
    i = text.rfind("**Summary:** _pending_")
    if i < 0:
        sys.exit("no pending summary in %s (pass --prompt \"<the user's prompt>\" to create the entry)" % os.path.basename(path))
    summary = " ".join(summary.split())
    if _model_str(model):
        j = text.rfind("**Model:** ", 0, i)
        k = text.find("\n", j) if j >= 0 else -1
        if j >= 0 and k >= 0:
            text = text[:j] + "**Model:** " + _model_str(model) + text[k:]
            i = text.rfind("**Summary:** _pending_")
    text = text[:i] + "**Summary:** " + summary + text[i + len("**Summary:** _pending_"):]
    open(path, "w", encoding="utf-8").write(text)
    print("updated", os.path.basename(path))

def slug(x, default="unknown"):
    x = re.sub(r"[^a-z0-9]+", "-", str(x or "").lower()).strip("-")
    return x or default

def read_arg(v):
    if v is None:
        return None
    if v.startswith("@") and os.path.isfile(v[1:]):
        return open(v[1:], encoding="utf-8").read()
    return v

def exchange(to, frm, prompt, response=None, when=None, model=None, from_model=None, agent=None):
    to, frm = slug(to), slug(frm, "claude")
    p_to = add(to, prompt, frm=frm, response=response, when=when, model=model, agent=agent)
    p_from = None
    if frm != "user" and frm != to:
        one = " ".join((response or "(no response yet)").split())
        note = "Sent to %s; full response in %s. %s" % (to, os.path.basename(p_to), one[:160] + ("…" if len(one) > 160 else ""))
        p_from = add(frm, prompt, to=to, summary=note, when=when, model=from_model or model)
    return p_to, p_from

def text_of(x):
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "\n".join(t for t in (text_of(i) for i in x) if t)
    if isinstance(x, dict):
        for k in ("text", "result", "content", "output", "message"):
            if k in x and x[k]:
                return text_of(x[k])
        return json.dumps(x, ensure_ascii=False)
    return str(x)

def flat(x):
    return " ".join(SECRET.sub("[REDACTED]", str(x or "")).split())

def this_week(who):
    try:
        return open(hist_path(who, dt.datetime.now().astimezone())[0], encoding="utf-8").read()
    except OSError:
        return ""

def entries(who, agent):
    """This week's entries of one agent run in the agent's file: [(time, prompt, response)]. An entry without an id may be anyone's."""
    parts, out = ENTRY.split(this_week(who)), []
    for k in range(1, len(parts), 4):
        head, _, body = parts[k + 3].partition("**Prompt:**\n")
        m = re.search(r"(?m)^\*\*Agent:\*\* (.*)$", head)
        if agent and m and m.group(1) != slug(agent):
            continue
        p = re.match(r"(`{3,})\n(.*?)\n\1\n", body, re.S)
        r = re.match(r"\*\*Response:\*\*\n(`{3,})\n(.*?)\n\1\n", body[p.end():], re.S) if p else None
        out.append(("%s %s" % (parts[k], parts[k + 1]), flat(p.group(2)) if p else "", flat(r.group(2)) if r else ""))
    return out

def logged_at(who, agent, prompt):
    """Date and time of the last entry of this agent run that holds this prompt, or ''."""
    return next((t for t, p, _ in reversed(entries(who, agent)) if p == flat(prompt)), "")

def already_logged(who, agent, prompt, response, trailer=False):
    """True if this answer to this prompt has its entry (PostToolUse and SubagentStop report the same answer).
    An equal answer to another prompt, or to the same prompt sent again, is a new one. trailer: the tool adds text after the answer."""
    prompt, response = flat(prompt), flat(response)
    for _, p, r in reversed(entries(who, agent)):
        if p == prompt and r in ("", STILL_RUNNING, FOLLOW_UP):          # the prompt itself: no answer was logged since
            return False
        if (p == prompt or points_to(p, prompt)) and r and (r.startswith(response) or trailer and response.startswith(r)):
            return True
    return False

RELAYED = re.compile(r"\AThe coordinator sent a message while you were working:\n(.*?)(?:\n+Address this before completing your current task\.)?\s*\Z", re.S)
ANSWER_TO = "(answer to the prompt logged in this file at "
POINTER = re.compile(re.escape(ANSWER_TO) + r'[\d-]* ?[\d:]*(?:, "(.*)")?\)', re.S)
HANDED_BACK = "report was delivered to you as a message from"
STILL_RUNNING = "(started in the background; the answer is logged in its own entry when the agent stops)"
FOLLOW_UP = "(sent to the agent; the answer is logged in its own entry when the agent stops)"

def agent_file(data, agent_id, ext):
    """Claude Code keeps a subagent's transcript and its description next to the session's transcript."""
    if ext == ".jsonl" and data.get("agent_transcript_path"):
        return data["agent_transcript_path"]
    base = re.sub(r"\.jsonl$", "", data.get("transcript_path") or "")
    if not base or not re.fullmatch(r"[\w-]+", str(agent_id or "")):
        return ""
    return os.path.join(base, "subagents", "agent-%s%s" % (agent_id, ext))

def pointer(at, prompt):
    """Stands in for the prompt in an answer's own entry: when the prompt was logged and how it starts."""
    return '%s%s, "%s")' % (ANSWER_TO, at, start_of(prompt))

def start_of(prompt):
    prompt = flat(prompt)
    return prompt[:80] + ("…" if len(prompt) > 80 else "")

def points_to(text, prompt):
    m = POINTER.fullmatch(text)
    return bool(m) and m.group(1) in (None, flat(start_of(prompt)))      # None: written before 1.1.5, without the prompt's start

def conversation(path):
    """[(prompt the agent received, [its answers])] from its transcript: reports through SubagentHandback, else the text it ended with.
    Answers of an earlier week are left out, because their entries are in another file. Best effort."""
    out = []
    try:
        for line in open(path, encoding="utf-8", errors="replace"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict):
                continue
            message = o.get("message") or {}
            content = message.get("content")
            if o.get("type") == "assistant" and isinstance(content, list) and out:
                for c in content:
                    if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "SubagentHandback":
                        out[-1][1].append((text_of((c.get("input") or {}).get("message")), o.get("timestamp")))
                    elif isinstance(c, dict) and c.get("type") == "text" and message.get("stop_reason") == "end_turn":
                        out[-1][2][:] = [(c.get("text") or "", o.get("timestamp"))]
            if o.get("type") != "user" or o.get("isCompactSummary"):
                continue
            if o.get("isMeta") and (o.get("origin") or {}).get("kind") != "coordinator":      # reminders, notifications
                continue
            text = content if isinstance(content, str) else "\n".join(
                c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text")
            if text.strip() and not text.startswith("[Request interrupted by user"):
                m = RELAYED.match(text)      # Claude Code wraps a relayed message in two lines of its own
                out.append((m.group(1) if m else text, [], []))
    except OSError:
        pass
    return [(prompt, [a for a, when in reports or ended if a and is_this_week(when)]) for prompt, reports, ended in out]

def is_this_week(when):
    try:
        d = dt.datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone()
    except (AttributeError, ValueError):
        return True
    return week_code(d) == week_code(dt.datetime.now().astimezone())

def log_answers(who, agent, turns, last, model):
    """Give every answer of this agent run that has none its own entry. A follow-up can reach the agent before it stops or before this
    hook runs, so the newest prompt is not always the one that was answered. last: the text the hook itself reports."""
    logged = [(p, r) for _, p, r in entries(who, agent) if r not in ("", STILL_RUNNING, FOLLOW_UP)]

    def log(prompt, answer):
        for k, (p, r) in enumerate(logged):
            if r == flat(answer) and (p == flat(prompt) or points_to(p, prompt)):
                del logged[k]                # one entry stands for one answer, so an equal later answer is a new one
                return False
        at = logged_at(who, agent, prompt)
        add(who, pointer(at, prompt) if at else prompt, frm="orchestrator", response=answer, model=model, agent=agent)
        return True

    new = [flat(a) for prompt, answers in turns for a in answers if log(prompt, a)]
    prompt, answers = turns[-1]
    if last and not answers and flat(last) not in new:       # else it belongs to an earlier prompt, logged just now
        log(prompt, last)

def hook_agent(data):
    ev = data.get("hook_event_name", "")
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    sender = data.get("agent_type") or "claude"
    if ev == "SubagentStop":
        if not data.get("agent_type"):       # Claude Code's own helpers (context summary, recap, suggested prompt): nobody delegated these
            return
        who = slug(data.get("agent_type"))
        agent = data.get("agent_id")
        turns = conversation(agent_file(data, agent, ".jsonl")) or [("(prompt not found in the agent's transcript)", [])]
        log_answers(who, agent, turns, text_of(data.get("last_assistant_message")), agent_model(who, data))
        return
    if tool in ("Task", "Agent"):
        who = slug(ti.get("subagent_type") or ti.get("agent") or "general-purpose")
        prompt = text_of(ti.get("prompt")) or text_of(ti.get("description"))
        tr = data.get("tool_response")
        info = tr if isinstance(tr, dict) else {}
        resp = STILL_RUNNING if info.get("status") == "async_launched" else text_of(tr)
        m = re.search(r'message from "([\w-]+)"', resp[:300]) or re.search(r"(?m)^agentId: ([\w-]+)", resp)
        agent = info.get("agentId") or (m and m.group(1))
        if HANDED_BACK in resp[:300]:        # the tool only says where the report went; the report is in the transcript
            resp = next((a[-1] for q, a in conversation(agent_file(data, agent, ".jsonl")) if a and flat(q) == flat(prompt)), resp)
        model = _model_str(info.get("resolvedModel")) or _model_str(ti.get("model")) or agent_model(who, data)
        if resp != STILL_RUNNING and already_logged(who, agent, prompt, resp, trailer=True):    # SubagentStop logged it already
            add(slug(sender), prompt, to=who, model=session_model(None, data),
                summary="Sent to %s; full response in %s." % (who, os.path.basename(hist_path(who, dt.datetime.now().astimezone())[0])))
            return
        exchange(who, sender, prompt, resp or "(response not captured)", model=model, from_model=session_model(None, data), agent=agent)
    elif tool == "SendMessage":
        to, agent = slug(ti.get("to")), None
        try:                                 # a message to a running agent by its id belongs in that agent's file
            to = slug(json.load(open(agent_file(data, ti.get("to"), ".meta.json"), encoding="utf-8")).get("agentType"), to)
            agent = ti.get("to")
        except (OSError, ValueError):
            pass
        exchange(to, sender, text_of(ti.get("message") or ti.get("content") or ti.get("text")), FOLLOW_UP if agent else None,
                 model=agent and model_from_transcript(agent_file(data, agent, ".jsonl")) or agent_model(to, data), from_model=session_model(None, data), agent=agent)

def show(who, date, since, until, full=False):
    lo = date or since
    hi = date or until
    pat = "prompts-*-*.md" if who == "all" else "prompts-%s-*.md" % who
    shown = 0
    for p in sorted(glob.glob(os.path.join(HIST, pat))):
        text = open(p, encoding="utf-8").read()
        parts = ENTRY.split(text)
        # parts: [header, date, time, tz, body, date, time, tz, body, ...]
        for k in range(1, len(parts), 4):
            day, hm, body = parts[k], parts[k + 1], parts[k + 3]
            if lo and day < lo:
                continue
            if hi and day > hi:
                continue
            if full:
                print("[%s] %s %s\n%s" % (os.path.basename(p)[8:-3].rsplit("-", 1)[0], day, hm, body.rstrip()))
                shown += 1
                continue
            m = re.search(r"\*\*Prompt:\*\*\n(`{3,})\n(.*?)\n\1\n", body, re.S)
            prompt = (m.group(2) if m else "").replace("\n", " ")
            s = re.search(r"\*\*Summary:\*\* (.*)", body)
            frm = re.search(r"\*\*From:\*\* (.*)", body)
            mdl = re.search(r"\*\*Model:\*\* (.*)", body)
            print("[%s] %s %s%s [%s]\n  prompt : %s\n  summary: %s" % (
                os.path.basename(p)[8:-3].rsplit("-", 1)[0], day, hm,
                " (from %s)" % frm.group(1) if frm else "",
                mdl.group(1) if mdl else NOT_RECORDED,
                prompt[:300] + ("…" if len(prompt) > 300 else ""), s.group(1) if s else ""))
            shown += 1
    if not shown:
        print("no entries")

def backfill_model():
    """Insert '**Model:** not recorded' before **Prompt:** in entries that lack a Model line."""
    changed = 0
    for p in sorted(glob.glob(os.path.join(HIST, "prompts-*-*.md"))):
        out, has_model, n = [], True, 0
        for line in open(p, encoding="utf-8").read().split("\n"):
            if line.startswith("### "):
                has_model = False
            elif line.startswith("**Model:**"):
                has_model = True
            elif line == "**Prompt:**" and not has_model:
                out.append("**Model:** " + NOT_RECORDED)
                has_model, n = True, n + 1
            out.append(line)
        if n:
            open(p, "w", encoding="utf-8").write("\n".join(out))
            changed += n
            print("%s: %d entries" % (os.path.basename(p), n))
    print("backfilled %d entries" % changed)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("--who", default="user"); a.add_argument("--prompt", required=True, help="text or - for stdin")
    a.add_argument("--from", dest="frm"); a.add_argument("--summary"); a.add_argument("--time"); a.add_argument("--model")
    s = sub.add_parser("summarize"); s.add_argument("--who", default="user"); s.add_argument("--summary", required=True); s.add_argument("--date"); s.add_argument("--model"); s.add_argument("--prompt", help="verbatim user prompt: creates the entry if no hook logged it")
    x = sub.add_parser("exchange"); x.add_argument("--to", required=True); x.add_argument("--from", dest="frm", required=True)
    x.add_argument("--prompt", required=True, help="text or @file"); x.add_argument("--response", help="text or @file"); x.add_argument("--time")
    x.add_argument("--model", help="model that produced the response"); x.add_argument("--from-model", dest="from_model", help="sender's model")
    w = sub.add_parser("show"); w.add_argument("--who", default="all"); w.add_argument("--date"); w.add_argument("--since"); w.add_argument("--until"); w.add_argument("--full", action="store_true")
    p = sub.add_parser("path"); p.add_argument("--who", default="user"); p.add_argument("--date")
    sub.add_parser("hook")
    sub.add_parser("hook-agent")
    sub.add_parser("backfill-model")
    args = ap.parse_args()
    if args.cmd == "add":
        text = sys.stdin.read() if args.prompt == "-" else args.prompt
        print(add(args.who, text, args.frm, args.summary, args.time, model=args.model))
    elif args.cmd == "summarize":
        summarize(args.who, args.summary, args.date, args.model, read_arg(args.prompt) if args.prompt else None)
    elif args.cmd == "show":
        show(args.who, args.date, args.since, args.until, args.full)
    elif args.cmd == "exchange":
        a, b = exchange(args.to, args.frm, read_arg(args.prompt), read_arg(args.response), args.time,
                     args.model, args.from_model)
        print(a)
        if b:
            print(b)
    elif args.cmd == "backfill-model":
        backfill_model()
    elif args.cmd == "path":
        d = dt.datetime.strptime(args.date, "%Y-%m-%d").astimezone() if args.date else dt.datetime.now().astimezone()
        print(hist_path(args.who, d)[0])
    elif args.cmd == "hook":
        try:
            data = json.load(sys.stdin)
            prompt = data.get("prompt") or ""
            if prompt.strip():
                add("user", prompt, model=session_model(None, data))
            print(REMINDER)
        except Exception:
            pass
        sys.exit(0)
    elif args.cmd == "hook-agent":
        try:
            hook_agent(json.load(sys.stdin))
        except Exception:
            pass
        sys.exit(0)

if __name__ == "__main__":
    main()
