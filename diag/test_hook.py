# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for what writes the events: critter_hook.py (Claude Code), tools/critter_event.py (you) and tools/critter_mcp.py (Claude Desktop).
Each is started as the real program does it, with its own temporary home folder: your critter doesn't notice.

    py diag\\test_hook.py          (macOS: python3 diag/test_hook.py)
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK, EVENT, MCP = (os.path.join(REPO, *n.split("/")) for n in ("critter_hook.py", "tools/critter_event.py", "tools/critter_mcp.py"))
MAX_BYTES = 64 * 1024
results = []
homes = 0


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"\n      {detail}" if detail and not ok else ""))


def new_home():
    global homes
    homes += 1
    home = os.path.join(tmp, f"home{homes}")
    os.mkdir(home)
    return home


def start(home, script, *args):
    return subprocess.Popen([sys.executable, script, *args], env=environment(home), stdout=subprocess.PIPE, stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def environment(home):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}       # as Claude starts it
    return dict(env, HOME=home, USERPROFILE=home, PYTHONDONTWRITEBYTECODE="1")


def events(home):
    """[(kind, session, text)]; a line that isn't complete gives a tuple of another length."""
    try:
        with open(os.path.join(home, ".desk-critter", "events.log"), "rb") as f:
            return [tuple(line.split("\t")[1:]) for line in f.read().decode("utf-8").splitlines()]
    except OSError:
        return []


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, prefix="critter_hook_") as tmp:
    # ---------- the hook: (name, arguments, what Claude sends, the event expected) ----------
    def claude(**fields):
        return json.dumps({"session_id": "abc", "cwd": "C:\\Work\\Lamp", **fields}, ensure_ascii=False).encode("utf-8")

    cases = [
        ("busy", ["busy"], claude(prompt="my secret question", hook_event_name="UserPromptSubmit"), ("busy", "abc", "Lamp | Claude Code is working")),
        ("tick says which tool", ["tick"], claude(tool_name="Bash", tool_input={"command": "type secret.txt"}), ("tick", "abc", "Lamp | used Bash")),
        ("help with Claude's message", ["help"], claude(message="Claude needs your permission"), ("help", "abc", "Lamp | Claude needs your permission")),
        ("done", ["done"], claude(), ("done", "abc", "Lamp | Claude Code finished")),
        ("end", ["end"], claude(), ("end", "abc", "Lamp | Claude Code session closed")),
        ("no kind given: a notification is help", [], claude(message="hello", hook_event_name="Notification"), ("help", "abc", "Lamp | hello")),
        ("no kind given: anything else is done", [], claude(hook_event_name="Stop"), ("done", "abc", "Lamp | Claude Code finished")),
        ("a Mac folder with a slash at the end", ["done"], claude(cwd="/Users/x/Lamp/"), ("done", "abc", "Lamp | Claude Code finished")),
        ("nothing sent at all", ["done"], b"", ("done", "", "Claude Code finished")),
        ("empty fields", ["help"], b'{"session_id": null, "cwd": null, "message": null}', None),
        ("tabs and lines in the text can't make a second event", ["help"], claude(message="a\tb\r\n1\tdone\tx\ty\u2028z"), ("help", "abc", "Lamp | a b 1 done x y z")),
        ("a very long text is cut", ["help"], claude(message="x" * 5_000_000), ("help", "abc", ("Lamp | " + "x" * 300)[:300])),
        ("a very long session name is cut", ["done"], claude(session_id="s" * 500), ("done", "s" * 80, "Lamp | Claude Code finished")),
        ("other letters: a project called Küche", ["done"], claude(cwd="C:\\Work\\Küche"), ("done", "abc", "Küche | Claude Code finished")),
        ("curly quotes, Greek and an emoji", ["help"], claude(message="Allow “rm”? Ελλάδα 🕷"), ("help", "abc", "Lamp | Allow “rm”? Ελλάδα 🕷")),
        ("valid JSON, but not what we expect", ["done"], b"[1, 2]", ("done", "", "Claude Code finished")),
        ("half an emoji", ["done"], b'{"session_id": "abc", "cwd": "C:/Lamp", "message": "x \\ud83d y"}', None),
    ]
    running = [(name, want, home, start(home, HOOK, *args), sent) for name, args, sent, want in cases for home in [new_home()]]
    for name, want, home, p, sent in running:
        out, err = p.communicate(sent, timeout=60)
        got = events(home)
        silent = p.returncode == 0 and not out and not err
        if want:
            check(f"hook, {name}", silent and got == [want], (p.returncode, err[-200:], str(got)[:300]))
        else:                                              # any text will do, as long as the event itself arrives
            check(f"hook, {name}: still one event", silent and len(got) == 1 and len(got[0]) == 3, (p.returncode, err[-200:], got))

    home = new_home()
    p = start(home, HOOK, "something-new")
    out = p.communicate(claude(), timeout=60)
    check("hook, a kind it doesn't know: does nothing, no error", p.returncode == 0 and out == (b"", b"") and events(home) == [], out)
    home = new_home()
    os.makedirs(os.path.join(home, ".desk-critter", "events.log"))              # a folder in the way: it can't be written
    p = start(home, HOOK, "done")
    out = p.communicate(claude(), timeout=60)
    check("hook, the file can't be written: Claude isn't disturbed", p.returncode == 0 and out == (b"", b""), out)
    home = new_home()
    log = os.path.join(home, ".desk-critter", "events.log")
    os.mkdir(os.path.dirname(log))
    with open(log, "wb") as f:
        f.write(b"1\ttick\told\tx\n" * (MAX_BYTES // 13 + 10))
    start(home, HOOK, "done").communicate(claude(), timeout=60)
    check("hook, over 64 KB: the file starts afresh", events(home) == [("done", "abc", "Lamp | Claude Code finished")], os.path.getsize(log))
    home = new_home()
    many = [start(home, HOOK, "tick") for _ in range(16)]
    for i, p in enumerate(many):
        p.stdin.write(claude(session_id=f"s{i}", tool_name="Read"))
        p.stdin.close()
    for p in many:
        p.wait(60)
        p.stdout.close(), p.stderr.close()
    check("hook, 16 at the same time: no event lost or mixed up", sorted(events(home)) == sorted(("tick", f"s{i}", "Lamp | used Read") for i in range(16)), events(home))

    full = b"1\ttick\told\tx\n" * (MAX_BYTES // 13 + 10)
    home = new_home()
    log = os.path.join(home, ".desk-critter", "events.log")
    os.mkdir(os.path.dirname(log))
    with open(log, "wb") as f:
        f.write(full)
    both = [start(home, *((HOOK, "tick") if i % 2 else (EVENT, "done", f"n{i}"))) for i in range(12)]
    for i, p in enumerate(both):
        p.stdin.write(claude(session_id=f"s{i}", tool_name="Read") if i % 2 else b"")
        p.stdin.close()
    for p in both:
        p.wait(60)
        p.stdout.close(), p.stderr.close()
    want = [("tick", f"s{i}", "Lamp | used Read") if i % 2 else ("done", "manual", f"n{i}") for i in range(12)]
    check("hook and critter_event together, just as the file starts afresh: all there", sorted(events(home)) == sorted(want), events(home)[:20])

    home = new_home()
    start(home, EVENT, "done", "first").communicate(timeout=60)
    log = os.path.join(home, ".desk-critter", "events.log")
    hold = ("import sys, time; sys.path.insert(0, sys.argv[1]); import critter_hook as h; f = open(h.EVENTS_PATH, 'ab', buffering=0); "
            "print(h.lock(f), flush=True); sys.stdin.read()")
    holder = subprocess.Popen([sys.executable, "-c", hold, REPO], env=environment(home), stdout=subprocess.PIPE, stdin=subprocess.PIPE)
    held = holder.stdout.readline().strip() == b"True"
    readable = len(events(home)) == 1                      # the critter must be able to read while someone writes
    p = start(home, HOOK, "help")
    out = p.communicate(claude(message="urgent"), timeout=30)
    check("another program hangs while writing: the critter can still read, and the event comes anyway",
          held and readable and p.returncode == 0 and out == (b"", b"") and events(home)[-1] == ("help", "abc", "Lamp | urgent"), (held, readable, out, events(home)))
    holder.kill()
    holder.communicate()
    start(home, HOOK, "done").communicate(claude(), timeout=30)
    check("    and after that program is gone, it works as before", len(events(home)) == 3, events(home))

    # ---------- critter_event.py ----------
    def tool(home, *args):
        p = start(home, EVENT, *args)
        out, err = p.communicate(timeout=60)
        return p.returncode, out.decode("utf-8", "replace"), err

    home = new_home()
    check("event: done with its own text", tool(home, "done", "Report", "ready")[0] == 0 and events(home) == [("done", "manual", "Report ready")], events(home))
    home = new_home()
    check("event: help without a text", tool(home, "help")[0] == 0 and events(home) == [("help", "manual", "needs you")], events(home))
    home = new_home()
    wrong = [tool(home, *args) for args in ((), ("busy",), ("DONE",), ("--help",))]
    check("event: anything else shows the help and sends nothing", all(code == 2 and "critter_event.py done" in out for code, out, _ in wrong) and events(home) == [], wrong)
    check("event: an empty text gets the standard one", tool(home, "done", " \t ")[0] == 0 and events(home) == [("done", "manual", "finished")], events(home))

    # ---------- critter_mcp.py: a whole conversation with Claude Desktop ----------
    def talk(home, *lines):
        """Send these lines, then close. Returns (exit code, answers, errors)."""
        p = start(home, MCP)
        out, err = p.communicate(b"".join((line if isinstance(line, bytes) else json.dumps(line, ensure_ascii=False).encode("utf-8")) + b"\n" for line in lines), timeout=60)
        return p.returncode, [json.loads(line) for line in out.splitlines()], err.decode("utf-8", "replace")

    def ask(number, method, **params):
        return {"jsonrpc": "2.0", "id": number, "method": method, "params": params}

    home = new_home()
    code, answers, err = talk(home, ask(0, "initialize", protocolVersion="2024-11-05"), {"jsonrpc": "2.0", "method": "notifications/initialized"}, b"",
                              ask(1, "ping"), ask("two", "tools/list"), ask(3, "tools/call", name="wave"),
                              ask(4, "tools/call", name="alert", arguments={"text": "Which “colour”?\n1\tdone\tx\ty 🕷"}),
                              ask(5, "tools/call", name="delete_everything"), ask(6, "resources/list"), b"not json", b"\xff\xfe", [ask(7, "ping")], ask(8, "ping"))
    check("Claude Desktop: one answer per question, in order, none for a notification", [a["id"] for a in answers] == [0, 1, "two", 3, 4, 5, 6, None, None, None, 8], answers)
    check("    ends by itself when Claude Desktop closes, without errors", code == 0 and not err, (code, err))
    if len(answers) == 11:
        check("    speaks the version it is asked for", answers[0]["result"]["protocolVersion"] == "2024-11-05" and answers[0]["result"]["serverInfo"]["name"] == "desk-critter")
        check("    offers exactly two tools", [t["name"] for t in answers[2]["result"]["tools"]] == ["wave", "alert"])
        check("    both work", not answers[3]["result"]["isError"] and not answers[4]["result"]["isError"])
        check("    unknown tool, unknown question, nonsense, a batch: an error, and it goes on",
              [a["error"]["code"] for a in answers[5:10]] == [-32602, -32601, -32700, -32700, -32600], answers[5:10])
    check("    the critter gets a wave and an alert, each on one line",
          events(home) == [("done", "claude-chat", "Claude finished"), ("help", "claude-chat", "Which “colour”? 1 done x y 🕷")], events(home))
    home = new_home()
    odd = [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": params} for i, params in
           enumerate([{"name": "wave", "arguments": ["x"]}, {"name": "wave", "arguments": {"text": 42}}, {}, ["wave"], {"name": ["wave"]}, "wave", 7])]
    talks = [talk(home, question, ask(99, "ping")) for question in odd]
    survived = [code == 0 and [a["id"] for a in answers] == [i, 99] for i, (code, answers, _) in enumerate(talks)]
    check("    odd parameters never stop it", all(survived), [(odd[i]["params"], talks[i][2][-120:]) for i, ok in enumerate(survived) if not ok])
    code, answers, err = talk(home, b"[" * 200_000, ask(1, "ping"))
    check("    nor does something nested absurdly deep", code == 0 and [a["id"] for a in answers] == [None, 1], (code, answers, err[-200:]))
    home = new_home()
    os.makedirs(os.path.join(home, ".desk-critter", "events.log"))
    code, answers, err = talk(home, ask(1, "tools/call", name="wave"), ask(2, "ping"))
    check("    the file can't be written: Claude is told, and it goes on", code == 0 and len(answers) == 2 and answers[0]["result"]["isError"], (code, answers, err))

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
