# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests that desk_critter.pyw shows and announces its signals correctly. Runs the real critter code,
frame by frame, with a stand-in window, sound and clock: no screen or waiting, and it does NOT touch
your real critter, its settings or its events file.

    py diag\\test_core.py          (macOS: python3 diag/test_core.py)

Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import types

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   ({detail})" if detail != "" and not ok else ""))


# ---------- stand-ins ----------
class Widget:
    """Accepts any tk call. Remembers menu entries, bindings and timers, so the tests can use them."""

    def __init__(self, *_a, **_k):
        self.commands, self.bindings, self.timers = {}, {}, []

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: 0

    def add_command(self, label, command):
        self.commands[label] = command

    def winfo_children(self):
        return []

    def bind(self, event, command):
        self.bindings[event] = command

    def after(self, ms, command):
        self.timers.append((ms, command))


class Var:
    def __init__(self, value=None):
        self.value = value

    def set(self, value):
        self.value = value

    def get(self):
        return self.value


tk = types.ModuleType("tkinter")
tk.Tk = tk.Canvas = tk.Menu = Widget
tk.StringVar = tk.BooleanVar = Var
labels = []                                   # the texts in the bubble or list that was opened last


class Toplevel(Widget):
    def __init__(self, *_a, **_k):
        super().__init__()
        labels.clear()


class Label(Widget):
    def __init__(self, *_a, text="", **_k):
        super().__init__()
        labels.append(text)


tk.Toplevel, tk.Frame, tk.Label = Toplevel, Widget, Label
tk.ROUND = "round"
sys.modules["tkinter"] = tk

loader = importlib.machinery.SourceFileLoader("desk_critter", os.path.join(REPO, "desk_critter.pyw"))
dc = importlib.util.module_from_spec(importlib.util.spec_from_loader("desk_critter", loader))
loader.exec_module(dc)
from critters._painter import ALERT_EYE, DOTS, DOT_IDLE, Painter, working_dots      # noqa: E402

tmp = tempfile.mkdtemp(prefix="critter_core_test_")
dc.DEBUG_LOG = False
dc.WATCH_EVENTS = False                       # events are handed over directly
dc.SETTINGS_PATH = os.path.join(tmp, "settings.json")
clock = types.SimpleNamespace(now=1000.0)
dc.time = types.SimpleNamespace(monotonic=lambda: clock.now, strftime=lambda f: "", sleep=lambda s: None)
claude = types.SimpleNamespace(front=False)
sounds = []


def play(path):
    sounds.append("done" if path.endswith("_done.wav") else "alert")
    return True


dc.plat = types.SimpleNamespace(
    NAME="test", MENU_EVENTS=("<Button-3>",), init=lambda log: None, dpi_scale=lambda: 1.0,
    style_window=lambda root: "black", work_area=lambda root: (0, 0, 1920, 1040),
    virtual_screen=lambda root: (0, 0, 1920, 1080), play_sound=play, play_chime=lambda: sounds.append("alert"),
    claude_in_front=lambda: claude.front, open_claude=lambda: True, warm_up=lambda: None,
    start_watchers=lambda *a: None, style_panel=lambda window: None, PANEL_FONT=("Helvetica", 9))

CODE = "3f2a9c1e-aaaa"
cs = dc.critter_signals


class Drawing(Painter):
    """Remembers the colours and places of all ovals."""

    def __init__(self):
        super().__init__(1.0)
        self.ovals = []

    def _poly(self, pts, colour):
        pass

    def _line(self, pts, colour, width):
        pass

    def _oval(self, x1, y1, x2, y2, colour):
        self.ovals.append((round((x1 + x2) / 2), colour, y1, x2 - x1))


def dots(working):
    """[(colour, size)] of the dots, left to right."""
    p = Drawing()
    working_dots(p, working, 0.3)
    return [(colour, round(size, 1)) for _x, colour, _y, size in sorted(p.ovals)]


def eyes(mod, alert=False, done=False):
    """The red eyes this critter shows in this state."""
    p = Drawing()
    f = types.SimpleNamespace(t=0.0, wave=0, blink=False, alert=alert, done=done, hover=False, busy=False)
    mod.draw(p, f, mod.COLOURS["alert" if alert else "normal"])
    return [colour for _x, colour, _y, _size in p.ovals if colour == ALERT_EYE]


def critter(front=False, name="spider"):
    """A new critter, one frame old."""
    claude.front = front
    c = dc.DeskCritter(name)
    sounds.clear()
    return c


def run(c, seconds=0.0):
    """Let time pass, at ten frames a second; at least one frame."""
    for _ in range(max(1, round(10 * seconds))):
        clock.now += 0.1
        c.tick()


def state(c):
    return ("alert" if c.alert else "") + ("done" if c.done else "") + (" working" if c.working else "")


def tell(c, *events):
    for kind, session in events:
        c.on_event(kind, session, f"{session} {kind}")
    run(c)


# ---------- one signal: as before ----------
c = critter()
check("nothing told: calm", state(c) == "" and sounds == [])
tell(c, ("busy", CODE))
check("Claude Code working", state(c) == " working" and sounds == [])
tell(c, ("done", CODE))
check("finished: green eyes and the quiet sound", state(c) == "done" and sounds == ["done"], (state(c), sounds))
run(c, 60)
check("they stay until you look", state(c) == "done")
claude.front = True
run(c, 1)
check("switching to Claude clears them", state(c) == "")

c = critter()
c.on_notification("Claude needs your permission to use Bash")
run(c)
check("a notification that asks for you: alert and sound", state(c) == "alert" and sounds == ["alert"])


def highest(c):
    """How high the critter jumps within two seconds."""
    bobs = []
    for _ in range(20):
        run(c)
        bobs.append(c.bob)
    return -min(bobs)


check("the critter bounces", highest(c) > 10)
run(c, cs.BOUNCE_SECONDS - 5)
check("and still does shortly before the time is up", highest(c) > 10)
bobs = []
while c.bouncing and len(bobs) < 200:
    clock.now += 0.01
    c.tick()
    bobs.append(c.bob)
check("it lands before it stops, not in mid-air", len(bobs) < 200 and bobs[-2] > -2.5, bobs[-3:])
run(c, 60)
check("then it stays calm, but the alert is still there", state(c) == "alert" and highest(c) < 3)
c.on_event("help", "run-9", "another source")
run(c)
check("an alert from another source bounces again, with a sound", highest(c) > 10 and sounds == ["alert", "alert"])
c.on_enter(None)
run(c)
check("hovering clears it", state(c) == "")

c = critter(front=True)
tell(c, ("done", CODE))
run(c, dc.FRONT_HOLD_SECONDS - 1)
check("Claude already in front: kept up for a while", state(c) == "done")
run(c, 2)
check("then cleared", state(c) == "")

c = critter()
c.flash_pending.set()
run(c)
check("a taskbar flash alerts", state(c) == "alert" and sounds == ["alert"])
c = critter()
c.flash_pending.set()
c.on_notification("All done")
run(c)
check("a flash together with 'finished' doesn't", state(c) == "done" and sounds == ["done"], (state(c), sounds))

# ---------- several signals: new ----------
c = critter()
tell(c, ("help", "run-1"), ("end", "run-1"), ("done", CODE))
check("a failed script and Claude finishing at once: the alert, one sound", state(c) == "alert" and sounds == ["alert"])
claude.front = True
run(c, 30)
check("being in Claude doesn't clear the script's alert", state(c) == "alert")
c.on_enter(None)
run(c)
check("hovering does", state(c) == "")

c = critter()
tell(c, ("help", CODE), ("done", "run-1"))
tell(c, ("busy", CODE))
check("green eyes that waited behind an alert appear once it is solved", state(c) == "done working")
c.drag_start(types.SimpleNamespace(x_root=5, y_root=5))
check("and a click clears them", not c.done and c.panel.visible)

c = critter()
tell(c, ("help", CODE))
tell(c, ("help", "run-1"))
check("a second source alerts: a second sound", sounds == ["alert", "alert"])
tell(c, ("busy", CODE))
check("Claude goes on by itself: the script's alert remains", state(c) == "alert working")
c.open_claude()
check("opening Claude from the critter leaves it too", c.alert)
c.menu.commands["Clear alert"]()
check("the menu's Clear alert clears everything", not c.alert and not c.done)

c = critter(front=True)
tell(c, ("done", CODE))
run(c, 8)
tell(c, ("done", "77b0d4e2-bbbb"))
run(c, 8)
check("a second Claude signal gets its own full time", state(c) == "done")
run(c, 3)
check("and then both are cleared", state(c) == "")

c = critter()
tell(c, ("help", CODE), ("busy", CODE))
check("an alert solved within the same moment makes no sound", state(c) == " working" and sounds == [], sounds)

# ---------- hover bubble ----------
c = critter()
c.on_enter(None)
check("nothing to tell: no bubble", not c.panel.visible)
c.set_hover(False)
c.on_event("help", "run-1", "backup failed")
c.on_event("done", CODE, "All tests pass")
run(c)
c.on_enter(None)
check("the bubble says who and what, alerts first",
      [x for i, x in enumerate(labels) if i % 4 != 3] == ["!", "Scripts", "backup failed", "✓", "Claude", "All tests pass"], labels)
run(c)
check("one hover is enough: also the green eyes behind the alert are seen", state(c) == "")
run(c, 20)
check("it stays while the mouse is there", c.panel.visible)
c.set_hover(False)
run(c, 0.5)
check("and a moment longer", c.panel.visible)
run(c, 1)
check("then it closes", not c.panel.visible)
tell(c, ("done", CODE))
c.on_enter(None)
c.set_hover(False)
run(c, dc.BUBBLE_SECONDS - 0.5)
check("just passing over it: long enough to read", c.panel.visible)
run(c, 1)
check("and then it closes too", not c.panel.visible)
for i in range(8):
    tell(c, ("done", f"run-{i}"))
c.on_enter(None)
check("a lot at once: five, and how many more",
      labels.count("✓") == dc.BUBBLE_ROWS and labels[-1].startswith("and 3 more"), labels)
c.drag_start(types.SimpleNamespace(x_root=5, y_root=5))
c.drag_move(types.SimpleNamespace(x_root=50, y_root=50))
check("dragging the critter closes it", not c.panel.visible)
c.drag_end(None)
c.set_hover(False)

# ---------- What did I miss? ----------
c.menu.commands["What did I miss?"]()
check("the list has everything again, newest first",
      labels[0] == "What did I miss?" and labels.count("✓") == 10 and labels[3] == "run-7 done", labels)
run(c, 60)
check("it stays open", c.panel.visible)
tell(c, ("help", CODE))
c.menu.commands["What did I miss?"]()
run(c)
check("opening it counts as seeing everything", state(c) == "")
c.panel.hide()
c = critter()
c.menu.commands["What did I miss?"]()
check("nothing yet: it says so", labels[-1].startswith("Nothing since the critter started"))

panel = dc.critter_panel
screen = (0, 0, 1920, 1080)
check("it opens above the critter, centred", panel.place((800, 900, 900, 1000), (300, 100), screen) == (700, 796))
check("in the corner it stays on the screen", panel.place((1790, 940, 1910, 1040), (460, 100), screen) == (1460, 836))
check("at the top it opens below", panel.place((0, 10, 100, 110), (300, 100), screen) == (0, 114))
check("also on a screen to the left of the main one", panel.place((-1900, 900, -1800, 1000), (300, 100), (-1920, 0, 1920, 1080)) == (-1920, 796))
check("long messages are cut", len(panel.short("x" * 99)) == panel.TEXT_LENGTH and panel.short("short") == "short")
now = 1_800_000_000
check("today: only the time; earlier: the day too",
      len(panel.when(now, now)) == 5 and len(panel.when(now - 3 * 86400, now)) > 6)

# ---------- menu ----------
c = critter()
c.settings["mute"] = True
tell(c, ("done", "run-1"), ("help", CODE))
check("muted: shown, but silent", state(c) == "alert" and sounds == [])
c.settings["mute"] = False
menus = []
dc.tk.Menu = lambda *a, **k: menus.append(Widget()) or menus[-1]
c = critter()
test = next(m for m in menus if "Alert" in m.commands).commands
dc.tk.Menu = Widget
test["Alert"]()
run(c)
check("Test > Alert", state(c) == "alert" and sounds == ["alert"])
c.signals.seen()
test["Done (green eyes)"]()
run(c)
check("Test > Done", state(c) == "done" and sounds == ["alert", "done"])
c.signals.seen()
test["Working (dots, 8 s)"]()
run(c)
check("Test > Working", state(c) == " working")
[command for ms, command in c.root.timers if ms == 8000][0]()
run(c)
check("and it ends after 8 seconds", state(c) == "")

# ---------- dots ----------
BLUE, PURPLE = DOTS[0][1], DOTS[1][1]
check("nothing working: no dots at all", dots([]) == [])
check("Claude working: its dot on the left, the other places small and grey",
      [d[0] for d in dots(["claude"])] == [BLUE, DOT_IDLE, DOT_IDLE] and dots(["claude"])[0][1] > dots(["claude"])[1][1])
check("scripts working: the middle one", [d[0] for d in dots(["scripts"])] == [DOT_IDLE, PURPLE, DOT_IDLE])
check("both", [d[0] for d in dots(["claude", "scripts"])] == [BLUE, PURPLE, DOT_IDLE])
tops = []
for i in range(110):
    p = Drawing()
    working_dots(p, ["claude", "scripts"], i / 100)
    tops += [y for _x, _c, y, _s in p.ovals]
check("they never stick out of the window", min(tops) >= 0, min(tops))
drawn = []
dc.working_dots = lambda p, working, t: drawn.append(list(working))
c = critter()
tell(c, ("busy", CODE), ("busy", "run-1"))
check("the critter passes on who is working", drawn[-1] == ["claude", "scripts"], drawn)
tell(c, ("help", "run-2"))
drawn.clear()
run(c, 5)
check("no dots while it bounces", drawn == [])
run(c, cs.BOUNCE_SECONDS)
check("they return once the alert is calm", drawn and drawn[-1] == ["claude", "scripts"])
dc.working_dots = working_dots

# ---------- every critter ----------
for name in dc.critters.discover(lambda text: None):
    mod = dc.critters.discover()[name]
    check(f"{name} has two red eyes in an alert, and only then",
          len(eyes(mod, alert=True)) == 2 and eyes(mod) == [] and eyes(mod, done=True) == [])
    c = critter(name=name)
    tell(c, ("busy", CODE), ("done", "run-1"))
    first = state(c)
    tell(c, ("help", "run-2"))
    check(f"{name} draws working, finished and alert", first == "done working" and state(c) == "alert working"
          and c.critter_key == name, (first, state(c), c.critter_key))

shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
