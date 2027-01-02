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
tk.StringVar = tk.BooleanVar = tk.IntVar = Var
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
from critters._painter import ALERT_EYE, DONE_EYE, DOTS, DOT_IDLE, Painter, mix, working_dots      # noqa: E402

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

# ---------- About ----------
c = critter()
shown, moved, ready = [], [], [False, False, True]           # the window isn't there at once
tk.messagebox = types.SimpleNamespace(showinfo=lambda title, text, parent: shown.append((title, text)))
dc.plat.move_dialog = lambda title, place: ready[0] and moved.append((title, place((400, 300)))) is None or ready.pop(0)
c.panel.critter_box = lambda: (1790, 900, 1910, 1000)
c.root.timers.clear()
c.menu.commands["About Desk Critter…"]()
while c.root.timers and len(c.root.timers) < 50:
    c.root.timers.pop(0)[1]()
check("About: the version and the licence", len(shown) == 1 and dc.VERSION in shown[0][1] and "PolyForm" in shown[0][1], shown)
check("moved next to the critter with some space, once it is open", moved == [(shown[0][0], (1920 - 400, 900 - dc.ABOUT_GAP - 300))], moved)
check("and then left alone", c.root.timers == [], c.root.timers)
dc.plat.move_dialog, tries = (lambda title, place: False), 0
c.move_about()
while c.root.timers and tries < 500:
    c.root.timers.pop(0)[1]()
    tries += 1
check("never found: it stops looking", 50 < tries < 150, tries)
check("at the top of the screen it goes below the critter", panel.place((0, 10, 100, 110), (300, 100), screen, 30) == (0, 140))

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

# ---------- size ----------
SCREEN = dc.plat.virtual_screen(None)
FEET = dc.FEET_X, dc.FEET_Y


def start_with(**settings):
    """A critter that finds these settings, in a window that remembers where it is."""
    real = Widget.geometry if hasattr(Widget, "geometry") else None
    places = []
    Widget.geometry = lambda self, text=None: places.append(text)
    dc.save_settings({**saved(), "size": None, "position": None, **settings})
    c = critter()
    if real is None:
        del Widget.geometry
    c.root.geometry = places.append
    c.root.winfo_x = lambda: where(c)[0]
    c.root.winfo_y = lambda: where(c)[1]
    c.places = places
    return c


def saved():
    return dc.load_settings()


def feet(c):
    x, y, _w, _h = where(c)
    return x + FEET[0] * c.s, y + FEET[1] * c.s


def where(c):
    """(x, y, width, height)"""
    size, x, y = next(text for text in reversed(c.places) if text and "x" in text).split("+")
    return (int(x), int(y), *map(int, size.split("x")))


def choose_size(c, size):
    c.size_var.set(size)
    c.resize()


def on_screen(c):
    x, y, w, h = where(c)
    return x >= SCREEN[0] and SCREEN[1] <= y and x + w <= SCREEN[2] and SCREEN[3] >= y + h


c = start_with()
normal = where(c)
check("at first 100 %, as large as before", c.size == 100 and normal[2:] == (int(228 * .55), int(170 * .55)), normal)
c.canvas.config = lambda **k: c.__dict__.update(canvas_size=(k["width"], k["height"]))
for size in dc.SIZES[1:]:
    choose_size(c, size)
    x, y, w, h = where(c)
    check(f"{size} %: window, canvas and drawing all follow", abs(w - normal[2] * size / 100) <= 3 and c.canvas_size == (w, h) and c.painter.s == c.s
          and abs(c.s - dc.SCALE * size / 100) < 1e-9, (w, h, c.canvas_size, c.painter.s))
    check("    in the corner it stays in the corner", (x + w, y + h) == (normal[0] + normal[2], normal[1] + normal[3]) and not saved()["position"], where(c))
    check("    remembered", critter().size == size and saved()["size"] == size, saved())
c.switch_critter("owl")
check("another look keeps the size", c.size == 300 and critter(name="owl").size == 300)
choose_size(c, 100)
check("and back to 100 %: exactly where it was", where(c) == normal, where(c))
c = start_with(position=[800, 500])
stood = feet(c)
for size in (*dc.SIZES, 100):
    choose_size(c, size)
    now_at = feet(c)
    check(f"dragged somewhere, {size} %: its feet stay where they are", max(abs(a - b) for a, b in zip(stood, now_at)) <= 2.5 and on_screen(c)
          and saved()["position"] == list(where(c)[:2]), (stood, now_at))
for name, spot in (("top left", [0, 0]), ("bottom right", [1920 - normal[2], 1080 - normal[3]])):
    c = start_with(position=spot)
    choose_size(c, 300)
    check(f"{name} at 300 %: completely on the screen", on_screen(c), where(c))
    again = start_with(size=300, position=saved()["position"])
    check("    and in the same place after a restart", where(again) == where(c), (where(again), where(c)))
c = start_with(size=300, position=[1800, 1000])
check("a remembered place where it doesn't fit: the corner", on_screen(c) and where(c)[0] + where(c)[2] == normal[0] + normal[2], where(c))
check("a wrong size in the settings file: 100 %", all(start_with(size=wrong).size == 100 for wrong in (None, 0, -150, 120, 1e9, "200", True, [200], {})))
c = start_with()
tell(c, ("done", CODE))
c.on_enter(None)
opened = c.panel.visible
choose_size(c, 200)
check("an open bubble closes: it was next to the old size", opened and not c.panel.visible)
tell(c, ("busy", CODE), ("help", "run-1"))
check("signals work as before", state(c) == "alert working", state(c))
menus = []
Widget.add_radiobutton = lambda self, label, **k: menus.append(label)
critter()
del Widget.add_radiobutton
check("the menu offers all sizes", [label for label in menus if label.endswith("%")] == [f"{size} %" for size in dc.SIZES], menus)
start_with()                                  # 100 % in the corner again

# ---------- sources ----------
class FakeWatcher:
    def __init__(self, arguments, log):
        self.arguments, self.on, self.answer, self.did = arguments, False, None, []

    def stop(self, now):
        self.on = False
        self.did.append("stop")

    def start(self, now):
        self.on = True
        self.did.append("start")

    def poll(self, now):
        answer, self.answer = self.answer, None
        return answer


real_watcher, dc.critter_sources.Watcher = dc.critter_sources.Watcher, FakeWatcher
boxes, folders = [], []
tk.messagebox = types.SimpleNamespace(showinfo=lambda title, text, parent: boxes.append((title, text)))
tk.filedialog = types.SimpleNamespace(askdirectory=lambda **k: folders.pop())


def choose(c, key, on):
    """Click on it in the menu (tk changes the tick, then calls us)."""
    c.source_vars[key].set(on)
    c.toggle_source(key)


def ticks(c):
    return {key: var.get() for key, var in c.source_vars.items()}


c = critter()
check("at first only Claude is on, and nothing is started", ticks(c) == {"claude": True, "printer": False, "exports": False}
      and not any(w.did for w in c.watchers.values()), ticks(c))
choose(c, "printer", True)
check("Sources > 3D printer starts its watcher", c.watchers["printer"].on and c.watchers["printer"].arguments()[1:] == ["--child"])
check("the next critter starts it by itself", critter().watchers["printer"].did == ["start"])
c.watchers["printer"].answer = "setup"
run(c, 2)
check("not set up: a window says what to do, and the tick goes away", len(boxes) == 1 and "critter_setup.py" in boxes[0][1]
      and not ticks(c)["printer"] and state(c) == "", (boxes, ticks(c), state(c)))
check("that is remembered too", critter().watchers["printer"].did == [])
choose(c, "printer", True)
run(c, 60)
c.watchers["printer"].answer = "failed"
run(c, 2)
check("it gives up later, when you aren't looking: an alert instead", state(c) == "alert" and len(boxes) == 1 and not ticks(c)["printer"], state(c))
c.signals.seen()
choose(c, "printer", True)
tell(c, ("busy", "printer"))
c.on_event("tick", "printer", cs.BED_HOT)
run(c)
hot = c.signals.hot_at is not None
choose(c, "printer", False)
check("(the bed was hot)", hot)
check("taking the tick away stops it, and empties the window", c.watchers["printer"].did[-1] == "stop" and c.signals.job is None and c.signals.hot_at is None)
tell(c, ("end", "printer"))



def connection(c, text):
    c.on_event("tick", "printer", text)
    run(c)


def printer_label(c):
    """Open the menu; the text of the 3D printer in Sources."""
    changed = []
    c.sources_menu.entryconfigure = lambda index, label: changed.append((index, label))
    c.show_menu(types.SimpleNamespace(x_root=5, y_root=5))
    return changed[0][1] if [i for i, _ in changed] == [list(dc.SOURCE_NAMES).index("printer")] else changed


sounds.clear()
connection(c, cs.OFFLINE)
check("the printer is switched off in Sources: nothing about its connection", printer_label(c) == "3D printer", printer_label(c))
choose(c, "printer", True)
check("just switched on: not known yet, so nothing", printer_label(c) == "3D printer", printer_label(c))
connection(c, cs.OFFLINE)
check("it can't be reached: the menu says so", printer_label(c) == "3D printer (not connected)", printer_label(c))
check("without an alert, a sound or a dot", state(c) == "" and sounds == [], (state(c), sounds))
connection(c, cs.ONLINE)
check("connected again: gone from the menu", printer_label(c) == "3D printer", printer_label(c))
connection(c, cs.OFFLINE)
c.watchers["printer"].answer = "failed"
run(c, 2)
check("the watcher has given up: off, so no 'not connected'", printer_label(c) == "3D printer" and not ticks(c)["printer"], printer_label(c))
c.signals.seen()
choose(c, "printer", True)
check("and on again: not known yet", printer_label(c) == "3D printer", printer_label(c))
choose(c, "printer", False)

folders[:] = [""]
choose(c, "exports", True)
check("exports: it asks for a folder, and without one it stays off", not ticks(c)["exports"] and c.watchers["exports"].did == [])
folders[:] = [os.path.join(tmp, "parts")]
choose(c, "exports", True)
check("with one it starts there", ticks(c)["exports"] and c.watchers["exports"].arguments()[1] == os.path.join(tmp, "parts"))
c.stop_sources()
check("quitting stops them all", not any(w.on for w in c.watchers.values()))
check("but they are on again next time", critter().watchers["exports"].on)
choose(c, "exports", False)

tell(c, ("busy", CODE), ("done", "claude-chat"), ("done", "run-1"))
choose(c, "claude", False)
run(c)
check("Claude off: its signals go, the scripts' stay", state(c) == "done" and [s.source for s in c.signals.unseen()] == ["scripts"], state(c))
c.look()
tell(c, ("help", CODE))
c.on_notification("Claude needs your input")
c.flash_pending.set()
run(c)
check("and nothing from Claude comes in", state(c) == "", state(c))
check("also not after a restart", not critter().signals.follows("claude"))
choose(c, "claude", True)
tell(c, ("help", CODE))
check("on again: it does", state(c) == "alert")
dc.critter_sources.Watcher = real_watcher

# ---------- dots ----------
BLUE, PURPLE = DOTS[0][1], DOTS[1][1]
check("nothing working: no dots at all", dots([]) == [])
check("Claude working: its dot on the left, the other places small and grey",
      [d[0] for d in dots(["claude"])] == [BLUE, DOT_IDLE, DOT_IDLE] and dots(["claude"])[0][1] > dots(["claude"])[1][1])
check("scripts working: the middle one", [d[0] for d in dots(["scripts"])] == [DOT_IDLE, PURPLE, DOT_IDLE])
check("printer working: the right one", [d[0] for d in dots(["printer"])] == [DOT_IDLE, DOT_IDLE, DOTS[2][1]])
class Shapes(Drawing):
    def __init__(self):
        super().__init__()
        self.polys = []

    def _poly(self, pts, colour):
        self.polys.append((colour, pts))


check("every source has a dot, in the same order", [name for name, _c in DOTS] == list(cs.LABELS))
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

# ---------- the 3D printer critter ----------
printer = dc.critters.discover()["printer"]
PURPLE_PRINT = printer.COLOURS["normal"]["print"]
stripes = []


def plates(hot, **job):
    """The colours of the bed during three seconds."""
    seen = set()
    for i in range(90):
        p = Shapes()
        p.rrect = lambda x1, y1, x2, y2, r, colour: seen.add(colour) if x1 == 308 else None
        printer.draw(p, types.SimpleNamespace(t=i / 30, wave=0, blink=False, alert=False, done=False, hover=False, bed_hot=hot,
                                              job=types.SimpleNamespace(grown=.5, **job) if job else None), printer.COLOURS["normal"])
    return seen


def places(grown, bed_moves, doing="printing", t=0.0):
    """The y of the bed, the figure's top and the head's tip."""
    p, rects = Shapes(), []
    p.rrect = lambda x1, y1, x2, y2, r, colour: rects.append((x1, y1, colour))
    job = types.SimpleNamespace(grown=grown, doing=doing) if grown is not None else None
    f = types.SimpleNamespace(t=t, wave=0, blink=False, alert=False, done=False, hover=False, job=job, bed_moves=bed_moves)
    colours = printer.COLOURS["normal"]
    printer.draw(p, f, colours)
    ys = [y for colour, pts in p.polys if colour in (PURPLE_PRINT, mix(PURPLE_PRINT, "#000000", .1)) for _x, y in pts]
    tips = [y for colour, pts in p.polys if colour == colours["light"] for _x, y in pts]
    return round(next(y for x, y, _c in rects if x == 308), 1), round(min(ys), 1) if ys else None, round(max(tips), 1) if tips else None


def greens(grown, done):
    """(window, light): do they turn green? And how many green eyes."""
    p, windows = Shapes(), []
    p.rrect = lambda x1, y1, x2, y2, r, colour: windows.append(colour) if (x1, y1) == (300, 146) else None
    job = types.SimpleNamespace(grown=grown, doing="", hot=True) if grown is not None else None
    colours = printer.COLOURS["normal"]
    printer.draw(p, types.SimpleNamespace(t=1.0, wave=0, blink=False, alert=False, done=done, hover=False, job=job), colours)
    light = next(colour for x, colour, _y, _s in p.ovals if x == 382 - 226)
    return windows != [colours["window"]], light != colours["light"], sum(colour == DONE_EYE for _x, colour, _y, _s in p.ovals)


def printed(c):
    """How many lines of the figure are drawn, and whether it is finished (it then has a face)."""
    p = Shapes()
    f = types.SimpleNamespace(t=0.0, wave=0, blink=False, alert=False, done=False, hover=False, job=c.signals.job)
    printer.draw(p, f, printer.COLOURS["normal"])
    stripes[:] = [pts for colour, pts in p.polys if colour in (PURPLE_PRINT, mix(PURPLE_PRINT, "#000000", .1))]
    return len(stripes), any(colour == printer.COLOURS["normal"]["dark"] and size == 8 for _x, colour, _y, size in p.ovals)


down, up = ([places(g, moves) for g in (0, .25, .5, .75, .99)] for moves in (True, False))
check("bed moves: it goes down, and the head stays where it is", [d[0] for d in down] == sorted({d[0] for d in down}) and len({d[2] for d in down}) == 1, down)
check("head moves: it goes up, and the bed stays where it is", [u[2] for u in up] == sorted((u[2] for u in up), reverse=True) and up[0][2] > up[-1][2]
      and len({u[0] for u in up}) == 1, up)
check("either way the head is just above the figure", all(0 <= top - tip <= 2 for _bed, top, tip in down[1:] + up[1:]), (down, up))
check("finished, or nothing to print: both look the same", places(1, True, "") == places(1, False, "") and places(None, True) == places(None, False))


def smooth(frames):
    beds = [bed for bed, _top, _tip in frames]
    return max(abs(a - b) for a, b in zip(beds, beds[1:])) <= 1.3 and beds in (sorted(beds), sorted(beds, reverse=True))


def film(first, then, seconds=2):
    """30 frames a second: one of how it was, then how it goes on."""
    return [places(first, True, t=1.0)] + [places(then, True, t=1.0 + i / 30) for i in range(1, round(30 * seconds) + 1)]


start, on, cancel = film(None, 0), film(.5, .6), film(.5, None)
check("a print starts: the bed glides up to the head", smooth(start) and (start[0][0], start[-1][0]) == (printer.BED, printer.TOP), start)
check("the head doesn't come down to meet it", len({tip for _bed, _top, tip in start[1:]}) == 1, start)
check("it grows: the bed glides down, and nothing sticks up past the nozzle", smooth(on) and on[-1][0] > on[0][0]
      and all(0 <= top - tip <= 2 for _bed, top, tip in on), on)
first = places(.02, True)
check("the first layer has only just begun: one whole line shows", first[0] - first[1] >= 3.8, first)
check("also for less than a line", places(.51, True)[0] > places(.505, True)[0], (places(.505, True), places(.51, True)))
check("cancelled: the bed glides down", smooth(cancel) and cancel[-1][0] == printer.BED, cancel)
check("the bed pulses while it heats", len(plates(doing="heating", hot=False)) > 10 and len(plates(hot=True, doing="heating")) > 10)
check("it stays orange while it is hot, and is grey when it isn't", plates(doing="printing", hot=True) == {printer.COLOURS["normal"]["hot"]}
      and plates(doing="printing", hot=False) == {printer.COLOURS["normal"]["bed"]})
check("also without a print", plates(hot=True) == {printer.COLOURS["normal"]["hot"]} and plates(hot=False) == {printer.COLOURS["normal"]["bed"]})
check("the print has finished: green window, light and eyes", greens(1, True) == (True, True, 2), greens(1, True))
for grown, when in ((None, "nothing printing"), (0, "heating"), (.99, "almost done")):
    check(f"Claude finished, {when}: only the eyes are green", greens(grown, True) == (False, False, 2), greens(grown, True))
check("nothing to tell: nothing green", greens(None, False) == greens(.5, False) == (False, False, 0))
c = critter(name="printer")
check("the bed moves unless you choose otherwise", c.bed_var.get() is True)
c.bed_var.set(False)
c.remember_bed()
check("that is remembered", critter(name="printer").bed_var.get() is False)
c.bed_var.set(True)
c.remember_bed()
c = critter(name="printer")
run(c)
check("no printer: an empty window", printed(c) == (0, False), printed(c))
test = c.test_printing
c.root.timers.clear()
test()
run(c)
seen = [printed(c)]
for ms, step in sorted(c.root.timers, key=lambda timer: timer[0]):
    if 300 <= ms <= 15000:
        step()
        run(c)
        seen.append(printed(c))
heights = [lines for lines, _face in seen]
check("Test > Printing: the figure grows from nothing to finished", heights[:2] == [0, 0] and heights == sorted(heights) and heights[-1] == printer.LINES
      and len(set(heights)) == printer.LINES + 1, heights)
scales = sorted({dc.SCALE * dpi / 100 * size / 100 for dpi in range(100, 301, 5) for size in dc.SIZES})
gaps = [(scale, bob) for scale in scales for bob in range(-20, 1) for low, high in zip(stripes, stripes[1:])
        if round((max(y for _x, y in high) + bob / 10) * scale) <= round((min(y for _x, y in low) + bob / 10) * scale)]
check("no gaps between its lines, at any size and display scale, and while it sways", len(stripes) == printer.LINES and not gaps, gaps)
check("it gets its face only at the end", [face for _lines, face in seen].index(True) == len(seen) - 1, seen)
check("and the critter waves", state(c) == "done", state(c))
c.look()
run(c)
check("you have seen it: the window is empty again", printed(c) == (0, False), printed(c))
c = critter(name="printer")
tell(c, ("busy", "printer"))
was = len(c.root.timers)
c.test_printing()
check("the test doesn't start during a real print", len(c.root.timers) == was)

# ---------- the figure in the colour of the filament ----------
def coloured(colour, grown=.5, done=False, alert=False, t=0.0):
    """(edge lines, the two colours of its lines, colour of the face or None)"""
    p = Shapes()
    job = types.SimpleNamespace(grown=grown, doing="", colour=colour)
    f = types.SimpleNamespace(t=t, wave=0, blink=False, alert=alert, done=done, hover=False, job=job)
    printer.draw(p, f, printer.COLOURS["alert" if alert else "normal"])
    edge = [pts for c, pts in p.polys if c == printer.EDGE]
    lines = [c for c, pts in p.polys if len(pts) == 4 and c != printer.EDGE]
    face = {c for _x, c, _y, size in p.ovals if size == 8 and c in (printer.LIGHT_FACE, "#2B2B2B")}
    return len(edge), lines[:2], face.pop() if face else None


DARK_FACE, half_way = "#2B2B2B", printer.printed_lines(.5)
check("unknown colour: the figure as always", coloured("") == (0, [PURPLE_PRINT, mix(PURPLE_PRINT, "#000000", .1)], None), coloured(""))
check("black: a light edge, lighter lines", coloured("#000000") == (half_way, ["#000000", "#333333"], None), coloured("#000000"))
check("    finished: a light face", coloured("#000000", 1, True) == (printer.LINES, ["#000000", "#333333"], printer.LIGHT_FACE), coloured("#000000", 1, True))
check("white: no edge, a dark face", coloured("#FFFFFF", 1, True) == (0, ["#FFFFFF", mix("#FFFFFF", "#000000", .1)], DARK_FACE), coloured("#FFFFFF", 1, True))
check("dark red: an edge, also on the green window", coloured("#9D2235")[0] == half_way and coloured("#9D2235", 1, True)[::2] == (printer.LINES, printer.LIGHT_FACE))
check("green: an edge only once the window is green too", coloured("#00AE42")[0] == 0 and coloured("#00AE42", 1, True)[::2] == (printer.LINES, DARK_FACE),
      (coloured("#00AE42"), coloured("#00AE42", 1, True)))
check("the edge doesn't come and go while the window pulses",
      all(len({coloured(colour, 1, True, t=i / 30)[0] for i in range(60)}) == 1 for colour in ("#000000", "#9D2235", "#00AE42", "#FF7A45", "#808080", "")))
check("an alert keeps its own colours", coloured("#9D2235", alert=True) == coloured("", alert=True) and coloured("", alert=True)[1][0] == printer.COLOURS["alert"]["print"])
check("nothing printed yet: no edge either", coloured("#000000", 0)[0] == 0)
unclear = []
for red in range(0, 256, 15):
    for green in range(0, 256, 15):
        for blue in range(0, 256, 15):
            colour = f"#{red:02X}{green:02X}{blue:02X}"
            for done, behind in ((False, printer.COLOURS["normal"]["window"]), (True, mix(printer.COLOURS["normal"]["window"], dc.critters._painter.DONE_DIM, .525))):
                edge, _lines, face = coloured(colour, 1, done)
                if printer.contrast(printer.EDGE if edge else colour, behind) < printer.CLEAR or printer.contrast(face, colour) < printer.CLEAR:
                    unclear.append((colour, done))
check("every colour can be told from the window, and its face from the figure", not unclear, (len(unclear), unclear[:5]))
c = critter(name="printer")
tell(c, ("busy", "printer"))
c.on_event("tick", "printer", "50% layer 5 of 10, printing, filament #9D2235, bed hot, 55.0 °C")
seen_jobs, real_draw = [], printer.draw
printer.draw = lambda p, f, col: seen_jobs.append(f.job.colour) or real_draw(p, f, col)
run(c, 1)
printer.draw = real_draw
check("the critter draws it in the colour the printer gave", seen_jobs and seen_jobs[-1] == "#9D2235", seen_jobs[-1:])

# ---------- the computer sleeps for three hours: the clock jumps between two frames ----------
c = critter(name="printer")
tell(c, ("busy", "printer"))
c.on_event("tick", "printer", "20% layer 20 of 100, printing, bed hot")
run(c, 1)
before = printed(c)[0]
clock.now += 3 * 3600
run(c)
check("asleep during a print: nothing is announced, and the old progress is gone", 0 < before < printer.LINES and state(c) == "" and sounds == []
      and printed(c)[0] == 0 and c.signals.hot_at is None, (before, state(c), sounds, printed(c)))
c.on_event("tick", "printer", "60% layer 60 of 100, printing, bed hot")
run(c)
check("    connected again: the dot and the progress are back, quietly", state(c) == " working" and printed(c)[0] > before and sounds == [], (state(c), printed(c), sounds))
clock.now += 3 * 3600
c.on_event("tick", "printer", "60% layer 60 of 100, printing")
c.on_event("done", "printer", "Finished")
run(c)
check("    finished during the next sleep: the figure, green eyes, one quiet sound", state(c) == "done" and printed(c) == (printer.LINES, True) and sounds == ["done"],
      (state(c), printed(c), sounds))
c = critter(name="printer")
tell(c, ("busy", "printer"), ("help", "printer"))
clock.now += 3 * 3600
run(c, 1)
check("an alert from before the sleep is still there afterwards, calm and without a second sound", state(c) == "alert" and not c.bouncing and sounds == ["alert"],
      (state(c), c.bouncing, sounds))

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
