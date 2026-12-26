# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for critter_sources.py: the critter's own watchers start, stop, and never stay behind.
First with stand-in programs and a made-up clock, then with the real watchers in a temporary home folder: your
critter, your events and your printer aren't touched.

    py diag\\test_sources.py          (macOS: python3 diag/test_sources.py)
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, REPO)
import critter_sources as cs                                            # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   ({detail})" if detail and not ok else ""))


# ---------- the rules, with stand-in programs ----------
class Program:
    def __init__(self):
        self.code, self.killed, self.stdin = None, False, self
        self.let_go = False

    def close(self):
        self.let_go = True

    def poll(self):
        return self.code

    def kill(self):
        self.killed, self.code = True, 1


started = []


def fake_launch(arguments):
    started.append(Program())
    return started[-1]


def new():
    started.clear()
    w = cs.Watcher(lambda: ["tools/x.py"], launch=fake_launch)
    w.start(0)
    return w


w = new()
check("start runs it, once", len(started) == 1 and w.poll(1) is None)
w.start(2)
check("starting it again changes nothing", len(started) == 1)
w.stop(3)
check("stop lets go of it, without force", started[0].let_go and not started[0].killed)
w.poll(cs.KILL_SECONDS + 3)
check("it gets time to finish", not started[0].killed)
w.poll(cs.KILL_SECONDS + 4)
check("but not for ever", started[0].killed)
w.poll(5 + cs.KILL_SECONDS)
check("then it is forgotten, and nothing starts again", w.leaving == [] and w.poll(9999) is None and len(started) == 1)
w = new()
check("the computer slept for hours: a running watcher is left alone", [w.poll(1), w.poll(1 + 3 * 3600)] == [None, None] and len(started) == 1
      and not started[0].let_go and not started[0].killed)
w = new()
started[0].code = cs.EXIT_SETUP
check("it needs setup: says so once, and doesn't try again", [w.poll(1), w.poll(2), w.poll(9999)] == ["setup", None, None] and len(started) == 1)
w = new()
started[0].code = cs.EXIT_TAKEN
check("one is already running: waits quietly", w.poll(1) is None and w.poll(cs.TAKEN_SECONDS) is None and len(started) == 1)
w.poll(cs.TAKEN_SECONDS + 1)
check("and takes over later", len(started) == 2)
w, now, said = new(), 0, []
for wait in cs.CRASH_WAITS:
    started[-1].code = 1
    said.append(w.poll(now))
    count = len(started)
    w.poll(now + wait - 1)
    said.append(len(started) == count)
    now += wait
    w.poll(now)
started[-1].code = 1
said.append(w.poll(now))
check("crashes: started again after longer and longer, then it gives up", said == [None, True] * 3 + ["failed"]
      and len(started) == 4 and w.poll(99999) is None and not w.on, said)
w = new()
for i in range(10):
    started[-1].code = 1
    now = (i + 1) * (100 + cs.STEADY_SECONDS)
    w.poll(now)
    w.poll(now + cs.CRASH_WAITS[0])
check("a crash now and then doesn't add up", w.on and len(started) == 11)


def broken(arguments):
    raise OSError("no such file")


w = cs.Watcher(lambda: ["tools/x.py"], launch=broken)
w.start(0)
check("a program that can't be started doesn't break the critter", w.poll(1) is None and w.on)
w.stop(2)

# ---------- the window, when you start a watcher by hand ----------
def shown(stdout, quiet=False):
    """What a Screen prints there."""
    real, sys.stdout = sys.stdout, stdout
    try:
        screen = cs.Screen(quiet)
        for line in ("first", "\u2603 snowman", "last"):
            screen.say(line)
        screen.close()
    finally:
        sys.stdout = real
    return stdout.buffer.getvalue().decode("ascii").split() if stdout else None


def window():
    return io.TextIOWrapper(io.BytesIO(), encoding="ascii")


check("a character the window can't show costs only that line", shown(window()) == ["first", "last"])
check("quiet: nothing at all", shown(window(), quiet=True) == [])
check("no window (pythonw): no problem", shown(None) is None)

# ---------- the real watchers ----------
home = tempfile.mkdtemp(prefix="critter_sources_test_")
folder = os.path.join(home, "exports")
os.mkdir(folder)
os.environ["HOME"] = os.environ["USERPROFILE"] = home
events = os.path.join(home, ".desk-critter", "events.log")
pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
if os.path.isfile(pythonw):
    sys.executable = pythonw                     # what the critter itself uses on Windows


def event_text():
    try:
        with open(events, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def until(condition, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


def alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    return str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], text=True, capture_output=True).stdout


EXPORTS = ["tools/critter_watch.py", folder, "-r", "--settle", "0.2", "--interval", "0.1", "--child"]
w = cs.Watcher(lambda: EXPORTS)
w.start(0)
process = w.process
number = 0


def export():
    """Keep exporting until it is noticed: what lands before the watcher is ready doesn't count."""
    global number
    number += 1
    with open(os.path.join(folder, f"part{number}.stl"), "w") as f:
        f.write("solid")
    return until(lambda: "export:" in event_text(), 1)


check("the real exports watcher tells the critter", until(export, 15) and "\tdone\twatch-" in event_text(), event_text())
check("and keeps running", process.poll() is None)
start = time.monotonic()
w.stop(0)
check("it stops by itself when told to", until(lambda: process.poll() is not None, 5) and process.poll() == 0, process.poll())
check("quickly", time.monotonic() - start < 3, time.monotonic() - start)
w.poll(1)

w = cs.Watcher(lambda: ["tools/critter_watch.py", os.path.join(home, "gone"), "--child"])
w.start(0)
check("a folder that doesn't exist: needs setup", until(lambda: w.process.poll() is not None) and w.poll(1) == "setup")
w = cs.Watcher(lambda: ["tools/critter_printer.py", "--child"])
w.start(0)
check("no printer set up: needs setup", until(lambda: w.process.poll() is not None) and w.poll(1) == "setup")
check("and it leaves the telling to the critter", "printer" not in event_text(), event_text())

crash = (f"import sys, os; sys.path.insert(0, {REPO!r}); import critter_sources as cs; w = cs.Watcher(lambda: {EXPORTS!r}); w.start(0); "
         "print(w.process.pid, flush=True); os._exit(1)")
pid = int(subprocess.run([sys.executable, "-c", crash], capture_output=True, text=True, timeout=30).stdout)
check("the critter crashes: its watcher stops too", until(lambda: not alive(pid), 10))

shutil.rmtree(home, ignore_errors=True)          # only the temporary folder this test made
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
