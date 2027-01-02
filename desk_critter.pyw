# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Desk Critter - a little critter on your desktop that waves when something has finished
and bounces when something needs you: Claude, a long render, a compile, any command.
Version 3.6  (critter size, the printed figure in your filament's colour, a second try when the printer is silent)
             3.5: 3D printer: watches a Bambu Lab printer, a printer critter, Sources menu
             3.4: who wants you: signals kept per source, a dot per source, hover bubble, "What did I miss?"
             3.3: OpenSCAD: tools/critter_scad.py renders models, tools/critter_watch.py waves when an export lands
             3.2: security hardening: private events folder, log rotation, safer launching and commands
             3.1: right-click: About Desk Critter, Check for updates, Mute sounds; tests in a Test submenu
             3.0: renamed and published as Desk_Critter; general-purpose events
             2.9: tools/critter_run.py: run any command; working dots while it runs, then green eyes or an alert
             2.8: tools/critter_mcp.py: Claude Desktop tools "wave" and "alert", so chats can signal the critter
             2.7: tools/critter_event.py: wave or alert on demand, e.g. after a normal Claude chat reply
             2.6: every critter has its own alert sound and a quiet "done" sound
             2.5: critters can have their own alert sound: the cat meows
             2.4: "working right now": bouncing dots while a Claude Code session is busy
             2.3: Claude Code hooks: react even while Claude is the window in front
             2.2: Windows / macOS specifics moved to platforms/; macOS support
             2.1: robot and ESP32 board light up green much more clearly when done
             2.0: multiple critters: spider, robot, cat, owl, ESP32 board
             1.x: the original spider (taskbar flash, notifications, remembered position, green eyes)

What it does
  - A critter sits on top of the taskbar, bottom-right, above other windows
  - It blinks, bobs gently and waves; waves faster when the mouse is over it
  - Double-click: opens the Claude desktop app (falls back to claude.ai in the browser)
  - Drag with the left mouse button to move it; the position is remembered
    until you choose "Back to corner"
  - Hover: a small bubble shows who has finished or needs you, and why
  - Right-click: menu (Open Claude / What did I miss? / Critter > ... / Sources > Claude, 3D printer, Exports / Test > Alert, Done, Working, Printing /
    Mute sounds / Clear alert / Back to corner / About Desk Critter / Check for updates / Quit)

Critters
  Each critter is a file in the critters/ folder (see critters/__init__.py).
  Pick one from the right-click "Critter" menu, or start with
      pyw .\\desk_critter.pyw --critter robot
  The last choice, its size (Critter > Size: 100, 150, 200 or 300 %) and the position are remembered in
  desk_critter_settings.json.
      pyw .\\desk_critter.pyw --list      (prints the available critters)

Signals
  - Events file (~/.desk-critter/events.log), written by:
      critter_hook.py              Claude Code hooks (working, finished, needs you)
      tools/critter_run.py         any command (working while it runs, then finished or failed)
      tools/critter_scad.py        OpenSCAD renders (working, then finished or failed)
      tools/critter_watch.py       an exported file (STL, 3MF, G-code ...) landed in a watched folder
      tools/critter_printer.py     a Bambu Lab printer (printing, finished, paused or failed)
      tools/critter_event.py       by hand or from a script
      tools/critter_mcp.py         Claude Desktop chats (tools "wave" and "alert")
  - New system notifications from the Claude app: "needs help" -> alert, anything else -> done
  - Backup (Windows): the Claude app flashing its taskbar button -> alert
  Alert: red eyes and alert colours, a sound, and it bounces and waves fast. After about 30 seconds it
  calms down: the bouncing stops, the red eyes and colours stay.
  Done: green eyes, a happy wave and a quiet sound.
  Working: a bouncing dot per source, each in its own place (Claude left, scripts middle, printer right);
  the others are small and grey. No dots when nothing is working.
  Each source (Claude, scripts, printer) has its own signals, see critter_signals.py. If something finishes
  during an alert, the green eyes wait and show after it.
  Hovering over the critter or clicking it shows them in a bubble and clears them. Switching to Claude clears
  Claude's signals only. If Claude was already in front when a signal of its own came in, the
  critter keeps it up for FRONT_HOLD_SECONDS first.
  With DEBUG_LOG on, events are written to desk_critter.log next to this script.

This file is the same on every operating system. Everything Windows- or macOS-specific
(transparent window, notification watcher, sound, launching Claude) is in platforms/.

Requirements: Python 3 on Windows; on macOS Python 3.13 (Tk 8.6, see README "macOS"). Standard library only.
Save as .pyw so it runs without a console window (double-click the file).
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"

import argparse
import json
import math
import os
import platform
import queue
import re
import sys
import threading
import time
import tkinter as tk
import urllib.request
import webbrowser

VERSION = "3.6"
PROJECT_URL = "https://github.com/elentophanes/Desk_Critter"
UPDATES_URL = "https://api.github.com/repos/elentophanes/Desk_Critter/tags?per_page=100"   # only used on request

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import critter_signals                                  # noqa: E402  (needs HERE on sys.path)
import critter_panel                                    # noqa: E402
import critter_sources                                  # noqa: E402
import critters                                         # noqa: E402
from critters._painter import Painter, DW, DH, FEET_X, FEET_Y, working_dots   # noqa: E402
from platforms import current as plat                 # noqa: E402  (Windows / macOS specifics)

# ---------------- Settings you may want to tweak ----------------
DEFAULT_CRITTER = "spider"
SCALE = 0.55            # what 100 % is (1.0 = about 230 x 170 px)
SIZES = (100, 150, 200, 300)   # %, menu: Critter > Size. Not smaller: see OVERLAP in critters/printer.py
MARGIN_RIGHT = 20       # px from the right edge of the screen
FPS = 30                # animation frames per second
WAVE_PERIOD_IDLE = 2.8  # seconds per full wave, normal
WAVE_PERIOD_HOVER = 0.7 # seconds per full wave, when hovered
BLINK_EVERY = 4.5       # seconds between blinks
CLAUDE_URL = "https://claude.ai"   # last resort only

# Alert behaviour
ALERT_WAVE_PERIOD = 0.35   # seconds per wave while alerting
ALERT_HOP_HEIGHT = 14      # bounce height (design units)
ALERT_HOP_PERIOD = 0.45    # seconds per hop
ALERT_SOUND = True         # play the critter's alert sound (or the chime) when an alert starts
ALERT_SOUND_REPEAT = 0     # repeat that sound every N seconds while alerting (0 = once)
DEBUG_LOG = True           # log events to desk_critter.log
LOG_MAX_BYTES = 256 * 1024 # then desk_critter.log becomes desk_critter.log.1 and starts afresh
WATCH_NOTIFICATIONS = True # react to new system notifications from the Claude app
NOTIFY_POLL_SECONDS = 1.5  # how often to check for new notifications
WATCH_TASKBAR_FLASH = True # also react when Claude flashes its taskbar button

# "Done" behaviour (Claude finished something and doesn't need help): green eyes
# A notification containing any of these (lower case) means Claude NEEDS HELP -> full alert.
# Every other Claude notification counts as "done".
NEEDS_HELP_PHRASES = ("needs your input", "waiting for your input", "allow claude to",
                      "needs your permission")
DONE_WAVE_PERIOD = 1.2     # seconds per wave while the eyes are green
DONE_SOUND = False         # also play the chime for "done" (Windows already plays its own sound)
CRITTER_DONE_SOUNDS = True   # play the critter's own quiet "done" sound (SOUND_DONE) if it has one

# Events file (critter_hook.py defines the path, the tools import it; keep this the same)
WATCH_EVENTS = True        # react to events: Claude Code hooks, critter_run, critter_event, critter_mcp
EVENTS_PATH = os.path.join(os.path.expanduser("~"), ".desk-critter", "events.log")
LOCK_PATH = os.path.join(os.path.dirname(EVENTS_PATH), "critter.lock")   # held while a critter runs: only one at a time
EVENT_POLL_SECONDS = 0.4   # how often to look for new events
FRONT_HOLD_SECONDS = 10    # if Claude is already in front when it signals something, show it this long
BUBBLE_SECONDS = 4         # the hover bubble stays at least this long, and as long as the mouse is there
SOURCE_NAMES = {"claude": "Claude", "printer": "3D printer", "exports": "Exports"}     # menu: Sources
ABOUT_GAP = 30             # px between the critter and the About window (Windows; the Mac decides for itself)
BUBBLE_ROWS = 5            # more than this: the rest is in "What did I miss?"
EVENT_KINDS = ("help", "done", "busy", "tick", "end")

# "Working": dots above the critter, one place per source (drawn by working_dots() in critters/_painter.py)
WORKING_WAVE_PERIOD = 1.6  # seconds per wave while working
# (how long an alert bounces, how long a silent session counts as working: see critter_signals.py)

LOG_PATH = os.path.join(HERE, "desk_critter.log")
SETTINGS_PATH = os.path.join(HERE, "desk_critter_settings.json")


def load_settings():
    """Settings dict: {"critter": name, "size": one of SIZES, "position": [x, y] or None, "mute": bool,
    "sources": {name: bool}, "exports_folder": path,
    "printer_bed_moves": bool}."""
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def log(text):
    if not DEBUG_LOG:
        return
    try:
        if os.path.getsize(LOG_PATH) > LOG_MAX_BYTES:     # keep one old log, never grow forever
            os.replace(LOG_PATH, LOG_PATH + ".1")
    except OSError:
        pass
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except Exception:
        pass


def version_key(text):
    """'v3.10' or '3.10' -> (3, 10); None if it isn't a major.minor version."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)", text.strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def save_settings(settings):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except Exception as e:
        log(f"could not save settings: {e}")


def update_error_text(e):
    """Plain-language reason for a failed update check."""
    import ssl
    import urllib.error
    if isinstance(e, urllib.error.HTTPError):
        if e.code == 404:
            return "GitHub didn't find the project (it may not be public yet)."
        if e.code == 403:
            return "GitHub is limiting requests right now; try again in an hour."
        return f"GitHub answered with an error ({e.code})."
    reason = getattr(e, "reason", e)              # URLError wraps the real error
    if isinstance(reason, ssl.SSLCertVerificationError):
        return ("The secure connection to GitHub could not be verified, so it was not used "
                f"({reason.verify_message}).\n\nCheck the date and time of this computer. "
                "Antivirus software or a company network can also cause this.")
    if isinstance(reason, ssl.SSLError):
        return "The secure connection to GitHub failed. Antivirus software or a company network can cause this."
    if isinstance(e, (urllib.error.URLError, TimeoutError, OSError)):
        return "No connection to GitHub (offline, or blocked by a firewall)."
    return "GitHub's answer wasn't what was expected."


def latest_version(timeout=6):
    """Ask GitHub for the newest vX.Y tag. Returns e.g. 'v3.2'. Raises on network/HTTP errors."""
    req = urllib.request.Request(UPDATES_URL, headers={"User-Agent": f"Desk-Critter/{VERSION}",
                                                       "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout, context=plat.tls_context()) as r:
        tags = json.loads(r.read(1_000_000).decode("utf-8"))    # a tag list is a few kB
    versions = [t["name"] for t in tags if isinstance(t, dict) and version_key(t.get("name", ""))]
    if not versions:
        raise ValueError("no version tags found")
    return max(versions, key=version_key)


def update_message(latest, current=VERSION):
    """(newer_available, text) for the 'Check for updates' window."""
    if version_key(latest) > version_key(current):
        return True, (f"Desk Critter {latest.lstrip('v')} is available (you have {current}).\n\n"
                      "To update, see README \"Updating\": git pull, then py tools\\install.py.\n\n"
                      "Open the project page?")
    return False, f"You have the latest version ({current})."


def installed_version():
    """The tag written by tools/install.py next to this file ("v3.1 (abc1234)"), or None when run from a repo."""
    try:
        with open(os.path.join(HERE, "INSTALLED_VERSION.txt"), encoding="utf-8") as f:
            return f.read().split("installed by")[0].strip() or None
    except OSError:
        return None


ABOUT_TITLE = "About Desk Critter"


def play_critter_sound(critter, attr):
    """Play the critter's sound file named by attr (e.g. SOUND = "owl.wav", next to its .py).
    True if it played."""
    sound = getattr(critter, attr, None)
    if not sound:
        return False
    path = os.path.join(os.path.dirname(os.path.abspath(critter.__file__)), sound)
    return os.path.isfile(path) and plat.play_sound(path)


def about_text(critter_name, tk_version):
    installed = installed_version()
    return "\n".join([
        f"Desk Critter {VERSION}",
        f"Installed copy: {installed}" if installed else "Running from a repo folder (not an installed copy)",
        "",
        "A little critter that waves when something has finished",
        "and bounces when something needs you.",
        "",
        f"Critter: {critter_name}",
        f"Python {platform.python_version()}, Tk {tk_version}, {platform.system()} ({plat.NAME})",
        f"Folder: {HERE}",
        "",
        PROJECT_URL,
        "Copyright (c) 2026 Elentophanes and contributors",
        "Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).",
        "Commercial use requires a separate license (see COMMERCIAL.md).",
        "",
        "Independent project: not affiliated with Anthropic, Bambu Lab or any other maker of the products it works with.",
    ])


def kind_of(text):
    """'help' if the notification means Claude is waiting for the user, otherwise 'done'."""
    low = text.lower()
    return "help" if any(p in low for p in NEEDS_HELP_PHRASES) else "done"


def play_chime(critter=None):
    """The critter's own alert sound if it has one, else the chime."""
    if not play_critter_sound(critter, "SOUND"):
        plat.play_chime()


class EventWatcher(threading.Thread):
    """Follows the events file (one event per line: time TAB kind TAB session TAB text), written by
    critter_hook.py and the tools/critter_* scripts, and reports each new line. Same on every OS."""

    def __init__(self, on_event):
        super().__init__(daemon=True)
        self.on_event = on_event

    @staticmethod
    def size():
        try:
            return os.path.getsize(EVENTS_PATH)
        except OSError:
            return 0

    def run(self):
        offset = self.size()                    # ignore events from before we started
        log(f"event watcher started ({EVENTS_PATH})")
        while True:
            time.sleep(EVENT_POLL_SECONDS)
            try:
                size = self.size()
                if size < offset:               # the hook started the file afresh
                    offset = 0
                if size == offset:
                    continue
                with open(EVENTS_PATH, "rb") as f:
                    f.seek(offset)
                    chunk = f.read()
                end = chunk.rfind(b"\n") + 1    # only complete lines
                offset += end
                for line in chunk[:end].decode("utf-8", "replace").splitlines():
                    parts = line.split("\t")       # time, kind, session, text (2.3: no session)
                    if len(parts) >= 3 and parts[1] in EVENT_KINDS:
                        session = parts[2] if len(parts) >= 4 else ""
                        self.on_event(parts[1], session, parts[-1])
            except Exception as e:
                log(f"event watcher error: {e}")


class TkPainter(Painter):
    """Painter backend that draws on a tkinter Canvas."""

    def __init__(self, canvas, scale):
        super().__init__(scale)
        self.c = canvas

    def _poly(self, pts, colour):
        flat = [v for pt in pts for v in pt]
        self.c.create_polygon(*flat, fill=colour, outline="")

    def _line(self, pts, colour, width):
        flat = [v for pt in pts for v in pt]
        self.c.create_line(*flat, fill=colour, width=width,
                           capstyle=tk.ROUND, joinstyle=tk.ROUND)

    def _oval(self, x1, y1, x2, y2, colour):
        self.c.create_oval(x1, y1, x2, y2, fill=colour, outline="")


class DeskCritter:
    def __init__(self, critter_name=None):
        self.critters = critters.discover(log)
        if not self.critters:
            raise SystemExit("No critters found in the critters/ folder.")
        self.settings = load_settings()
        self.update_result = None                 # set by the update-check thread, shown by the tk loop
        self.update_pending = threading.Event()
        name = critter_name or self.settings.get("critter") or DEFAULT_CRITTER
        if name not in self.critters:
            log(f"critter '{name}' not found, using '{DEFAULT_CRITTER}'")
            name = DEFAULT_CRITTER if DEFAULT_CRITTER in self.critters else next(iter(self.critters))

        plat.init(log)
        self.dpi = plat.dpi_scale()                # must come before the window is created
        size = self.settings.get("size")
        self.use_size(size if size in SIZES else SIZES[0])

        self.root = tk.Tk()
        self.root.title(f"Desk Critter {VERSION}")
        background = plat.style_window(self.root)  # borderless, on top, see-through

        self.canvas = tk.Canvas(self.root, height=self.h, width=self.w,
                                highlightthickness=0, bg=background)
        self.canvas.pack()
        self.painter = TkPainter(self.canvas, self.s)

        self.hover = False
        self.phase = 0.0
        self.bob = 0.0
        self.last = time.monotonic()
        self.start = self.last
        self.drag_from = None
        self.dragged = False

        # What we have been told, per source. The watcher threads only queue it; the tk loop acts on it.
        self.signals = critter_signals.Signals()
        self.event_queue = queue.Queue()           # (kind, session, text)
        self.flash_pending = threading.Event()
        self.working = []                          # the sources that are working now
        self.alert_since = 0.0                     # when the bouncing started
        self.bouncing = False
        self.hop = 0                               # which jump it is in
        self.last_chime = 0.0
        self.claude_latest = None                  # Claude's newest signal you haven't seen
        self.next_fg_check = 0.0
        self.panel = critter_panel.Panel(self.root, plat)
        self.bubble_until = None                   # when the hover bubble closes (None: not a hover bubble)

        # Sources: what we listen to, and the watchers we run ourselves (remembered)
        saved = self.settings.get("sources")
        saved = saved if isinstance(saved, dict) else {}
        self.source_vars = {key: tk.BooleanVar(value=bool(saved.get(key, key == "claude"))) for key in SOURCE_NAMES}
        self.watchers = {key: critter_sources.Watcher(lambda key=key: self.watcher_arguments(key), log) for key in ("printer", "exports")}
        self.asked = {}                            # source -> when you switched it on
        self.next_source_check = 0.0
        if not self.source_vars["claude"].get():
            self.signals.follow(critter_signals.CLAUDE, False)
        for key, watcher in self.watchers.items():
            if self.source_vars[key].get():
                watcher.start(self.start)

        # Menu, with a "Critter" submenu listing every critter
        self.critter_var = tk.StringVar(value=name)
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(command=self.open_claude, label="Open Claude")
        self.menu.add_command(command=self.show_missed, label="What did I miss?")
        critter_menu = tk.Menu(self.menu, tearoff=0)
        for key, mod in self.critters.items():
            critter_menu.add_radiobutton(value=key, label=mod.NAME, command=lambda k=key: self.switch_critter(k),
                                       variable=self.critter_var)
        self.bed_var = tk.BooleanVar(value=bool(self.settings.get("printer_bed_moves", True)))
        size_menu = tk.Menu(critter_menu, tearoff=0)
        self.size_var = tk.IntVar(value=self.size)
        for size in SIZES:
            size_menu.add_radiobutton(label=f"{size} %", value=size, variable=self.size_var, command=self.resize)
        critter_menu.add_separator()
        critter_menu.add_cascade(menu=size_menu, label="Size")
        critter_menu.add_separator()
        for label, value in (("3D printer: bed moves down", True), ("3D printer: head moves up", False)):
            critter_menu.add_radiobutton(value=value, label=label, command=self.remember_bed, variable=self.bed_var)
        self.menu.add_cascade(label="Critter", menu=critter_menu)
        self.sources_menu = sources_menu = tk.Menu(self.menu, tearoff=0)
        for key, label in SOURCE_NAMES.items():
            sources_menu.add_checkbutton(label=label, variable=self.source_vars[key], command=lambda k=key: self.toggle_source(k))
        sources_menu.add_separator()
        sources_menu.add_command(command=self.choose_exports_folder, label="Exports folder…")
        self.menu.add_cascade(menu=sources_menu, label="Sources")
        test_menu = tk.Menu(self.menu, tearoff=0)
        test_menu.add_command(command=lambda: self.test_signal("help", "Test alert"), label="Alert")
        test_menu.add_command(command=lambda: self.test_signal("done", "Test done"), label="Done (green eyes)")
        test_menu.add_command(command=self.test_working, label="Working (dots, 8 s)")
        test_menu.add_command(label="Printing (15 s)", command=self.test_printing)
        self.menu.add_cascade(menu=test_menu, label="Test")
        self.mute_var = tk.BooleanVar(value=bool(self.settings.get("mute")))
        self.menu.add_checkbutton(variable=self.mute_var, label="Mute sounds", command=self.toggle_mute)
        self.menu.add_command(label="Clear alert", command=self.signals.seen)
        self.menu.add_command(label="Back to corner", command=self.back_to_corner)
        self.menu.add_separator()
        self.menu.add_command(command=self.show_about, label="About Desk Critter…")
        self.menu.add_command(label="Check for updates…", command=self.check_updates)
        self.menu.add_command(command=self.root.destroy, label="Quit")

        c = self.canvas
        c.bind("<Enter>", self.on_enter)
        c.bind("<Leave>", lambda e: self.set_hover(False))
        c.bind("<Double-Button-1>", self.open_claude)
        c.bind("<ButtonPress-1>", self.drag_start)
        c.bind("<B1-Motion>", self.drag_move)
        c.bind("<ButtonRelease-1>", self.drag_end)
        for event in plat.MENU_EVENTS:
            c.bind(event, self.show_menu)

        self.switch_critter(name)
        self.place_at_start()
        self.keep_on_top()
        self.tick()
        # Look up the Claude app in the background so the first double-click is instant
        threading.Thread(target=plat.warm_up, daemon=True).start()
        plat.start_watchers(self.on_notification, self.flash_pending.set, NOTIFY_POLL_SECONDS,
                            WATCH_NOTIFICATIONS, WATCH_TASKBAR_FLASH)
        if WATCH_EVENTS:
            EventWatcher(self.on_event).start()
        log(f"platform: {plat.NAME}")

    # ---------- critters ----------
    def switch_critter(self, key):
        self.critter_key = key
        self.critter = self.critters[key]
        self.critter_var.set(key)
        self.root.title(f"Desk Critter {VERSION} - {self.critter.NAME}")
        if self.settings.get("critter") != key:
            self.settings["critter"] = key
            save_settings(self.settings)
        log(f"critter: {key}")

    def remember_bed(self):
        """Menu: how the 3D printer critter prints, like your own printer."""
        self.settings["printer_bed_moves"] = bool(self.bed_var.get())
        save_settings(self.settings)

    # ---------- size ----------
    def use_size(self, percent):
        """The size belongs to this critter on the screen, whatever it looks like."""
        self.size = percent
        self.s = SCALE * self.dpi * percent / 100
        self.w, self.h = int(DW * self.s), int(DH * self.s)

    def resize(self):
        """Menu: Critter > Size. Its feet stay where they are, unless it would no longer fit on the screen."""
        self.panel.hide()                        # it opened next to the old size
        feet_x, feet_y = self.root.winfo_x() + FEET_X * self.s, self.root.winfo_y() + FEET_Y * self.s
        self.use_size(self.size_var.get())
        self.painter.s = self.s
        self.canvas.delete("all")                # the next frame draws it in the new size
        self.canvas.config(height=self.h, width=self.w)
        if self.settings.get("position"):
            left, top, right, bottom = plat.virtual_screen(self.root)
            x = min(max(round(feet_x - FEET_X * self.s), left), right - self.w)
            y = min(max(round(feet_y - FEET_Y * self.s), top), bottom - self.h)
            self.root.geometry(f"{self.w}x{self.h}+{x}+{y}")
            self.settings["position"] = [x, y]
        else:
            self.place_in_corner()
        self.settings["size"] = self.size
        save_settings(self.settings)
        log(f"size: {self.size} %")

    # ---------- window behaviour ----------
    def place_in_corner(self):
        left, top, right, bottom = plat.work_area(self.root)
        x = right - self.w - MARGIN_RIGHT
        y = bottom - self.h
        self.root.geometry(f"{self.w}x{self.h}+{x}+{y}")

    def place_at_start(self):
        """Go where the user last dragged us, if that spot is still on a screen."""
        pos = self.settings.get("position")
        if pos:
            try:
                x, y = int(pos[0]), int(pos[1])
                left, top, right, bottom = plat.virtual_screen(self.root)
                if left <= x <= right - self.w and top <= y <= bottom - self.h:
                    self.root.geometry(f"{self.w}x{self.h}+{x}+{y}")
                    return
                log(f"saved position {pos} is off-screen, using the corner")
            except Exception:
                pass
        self.place_in_corner()

    def back_to_corner(self):
        self.place_in_corner()
        self.settings["position"] = None
        save_settings(self.settings)

    def muted(self):
        return bool(self.settings.get("mute"))

    def toggle_mute(self):
        """Menu: Mute sounds (remembered). The critter still bounces and waves."""
        self.settings["mute"] = bool(self.mute_var.get())
        save_settings(self.settings)
        log(f"sounds {'muted' if self.settings['mute'] else 'on'}")

    def check_updates(self):
        """Menu: ask GitHub for the newest version, in the background (only when the user asks)."""
        if getattr(self, "_checking", False):
            return
        self._checking = True
        log("checking for updates")

        def work():
            try:
                self.update_result = ("ok", latest_version())
            except Exception as e:
                log(f"update check error: {e!r}")
                self.update_result = ("error", update_error_text(e))
            self.update_pending.set()

        threading.Thread(target=work, daemon=True).start()

    def show_about(self):
        """Menu: a small window with the version and where this copy runs from."""
        from tkinter import messagebox                  # only needed here
        try:
            tk_version = self.root.tk.call("info", "patchlevel")
        except Exception:
            tk_version = "?"
        log(f"about: version {VERSION}")
        self.root.after(10, self.move_about)            # showinfo() only returns when you close it
        messagebox.showinfo(ABOUT_TITLE, about_text(self.critter.NAME, tk_version), parent=self.root)

    def show_update_result(self):
        """tk thread: show what the update check found."""
        from tkinter import messagebox                  # only needed here
        self._checking = False
        status, value = self.update_result
        if status == "error":
            log(f"update check failed: {value}")
            messagebox.showinfo("Check for updates", f"Couldn't check for updates.\n\n{value}",
                                parent=self.root)
            return
        newer, text = update_message(value)
        log(f"update check: newest {value}, running {VERSION}")
        if newer:
            if messagebox.askyesno("Check for updates", text, parent=self.root):
                webbrowser.open(PROJECT_URL)
        else:
            messagebox.showinfo("Check for updates", text, parent=self.root)

    def keep_on_top(self):
        # Clicking the taskbar can push us behind it; re-assert every 2 s.
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.root.after(2000, self.keep_on_top)

    def move_about(self, tries=100):
        """The system opens it in the middle of the screen: put it next to the critter, as soon as it is there."""
        def place(size):
            return critter_panel.place(self.panel.critter_box(), size, plat.virtual_screen(self.root), ABOUT_GAP)

        if not plat.move_dialog(ABOUT_TITLE, place) and tries > 1:
            self.root.after(10, lambda: self.move_about(tries - 1))

    def on_enter(self, _e):
        self.set_hover(True)
        self.look()

    def set_hover(self, on):
        self.hover = on

    def drag_move(self, e):
        if self.drag_from:
            self.panel.hide()                    # it wouldn't move along
            dx, dy = self.drag_from
            self.root.geometry(f"+{e.x_root - dx}+{e.y_root - dy}")
            self.dragged = True

    def drag_start(self, e):
        self.look()                              # something may have come in while the mouse was here
        self.drag_from = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())
        self.dragged = False

    def show_menu(self, e):
        offline = self.source_vars["printer"].get() and self.signals.offline
        self.sources_menu.entryconfigure(list(SOURCE_NAMES).index("printer"),
                                         label=SOURCE_NAMES["printer"] + (" (not connected)" if offline else ""))
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def drag_end(self, _e):
        if self.drag_from and self.dragged:     # a plain click doesn't count as a move
            self.settings["position"] = [self.root.winfo_x(), self.root.winfo_y()]
            save_settings(self.settings)
        self.drag_from = None

    # ---------- sources ----------
    def watcher_arguments(self, key):
        if key == "printer":
            return ["tools/critter_printer.py", "--child"]
        return ["tools/critter_watch.py", self.settings.get("exports_folder") or "", "-r", "--child"]

    def remember_source(self, key, on):
        self.source_vars[key].set(on)
        self.settings["sources"] = {k: bool(v.get()) for k, v in self.source_vars.items()}
        save_settings(self.settings)
        log(f"source {key}: {'on' if on else 'off'}")

    def choose_exports_folder(self):
        """Menu: Exports folder. Choosing one also switches the watcher on."""
        from tkinter import filedialog                  # only needed here
        folder = filedialog.askdirectory(mustexist=True, parent=self.root, title="Wave when an export lands in this folder",
                                         initialdir=self.settings.get("exports_folder") or os.path.expanduser("~"))
        if not folder:
            return
        self.settings["exports_folder"] = os.path.normpath(folder)
        now = time.monotonic()
        self.asked["exports"] = now
        self.watchers["exports"].stop(now)
        self.watchers["exports"].start(now)
        self.remember_source("exports", True)

    def toggle_source(self, key):
        """Menu: Sources. Claude is only listened to or not; the others are programs of ours that run or not."""
        on = bool(self.source_vars[key].get())
        now = time.monotonic()
        if key == "printer":
            self.signals.offline = False          # not known (any more), until its watcher tells us
        if key == "claude":
            self.signals.follow(critter_signals.CLAUDE, on)
        elif not on:
            self.watchers[key].stop(now)
            if key == "printer":
                self.signals.job = self.signals.hot_at = None      # nobody is watching it any more
        elif key == "exports" and not self.settings.get("exports_folder"):
            self.source_vars[key].set(False)
            self.choose_exports_folder()          # switches it on
            return
        else:
            self.asked[key] = now
            self.watchers[key].start(now)
        self.remember_source(key, on)

    def check_sources(self, now):
        """About once a second: is every watcher still running? If one has given up, switch it off and say why."""
        if now < self.next_source_check:
            return
        self.next_source_check = now + 1
        for key, watcher in self.watchers.items():
            problem = watcher.poll(now)
            if not problem:
                continue
            self.remember_source(key, False)
            name = SOURCE_NAMES[key]
            if problem == "failed":
                short, text = f"{name}: the watcher keeps stopping, so it is off", "It stopped unexpectedly several times."
            elif key == "printer":
                script = os.path.join(HERE, "tools", "critter_setup.py")
                command = f"py '{script}' printer" if os.name == "nt" else f"python3 '{script}' printer"
                short = f"{name}: has to be set up (again)"
                text = ("The critter needs the address, serial number and access code of your printer. If you set it up before, "
                        f"one of them may have changed.\n\nRun this in {'PowerShell' if os.name == 'nt' else 'Terminal'}:\n\n{command}\n\n"
                        "Then choose Sources > 3D printer again.")
            else:
                short = f"{name}: the folder can't be found"
                text = f"{self.settings.get('exports_folder')}\n\nChoose it again with Sources > Exports folder."
            if now - self.asked.get(key, float("-inf")) < 30:     # you just asked for it: you are looking
                from tkinter import messagebox          # only needed here
                messagebox.showinfo(name, text, parent=self.root)
            else:
                session = critter_signals.PRINTER_SESSION if key == "printer" else "watch-menu"
                self.event_queue.put(("help", session, short))

    def stop_sources(self):
        for watcher in self.watchers.values():
            watcher.stop(time.monotonic())

    # ---------- signals ----------
    @property
    def alert(self):
        return self.signals.alert

    @property
    def done(self):
        return self.signals.done

    def on_event(self, kind, session, text):
        """Called from the event watcher thread: only queue it for the tk loop."""
        if kind != "tick":                       # ticks arrive after every tool call: too noisy
            log(f"event ({kind}): {text}")
        self.event_queue.put((kind, session, text))

    def on_notification(self, text):
        """Called from the watcher thread with a notification's text: only queue it for the tk loop."""
        kind = kind_of(text)
        log(f"Claude notification ({kind}): {text}")
        self.event_queue.put((kind, critter_signals.APP_SESSION, text))

    def read_signals(self, now):
        """Pass on everything that came in since the last frame (tk thread). At most one sound."""
        news = set()
        while True:
            try:
                kind, session, text = self.event_queue.get_nowait()
            except queue.Empty:
                break
            news.add(self.signals.handle(kind, session, text, now))
        if self.flash_pending.is_set():          # last, so what Claude just told us counts first
            self.flash_pending.clear()
            news.add(self.signals.flash(now))
        self.signals.expire(now)
        self.working = self.signals.working()
        if "alert" in news and self.alert:       # (it may have been solved within the same frame)
            self.announce_alert(now)
        elif "done" in news and self.done:
            self.announce_done()

    def look(self):
        """The mouse is on the critter: show who wanted you, and count all of it as seen."""
        news = self.signals.unseen()
        if not news:
            return
        more = len(news) - BUBBLE_ROWS
        self.panel.show(critter_panel.row_list(news[:BUBBLE_ROWS]),
                        footer=f"and {more} more: right-click, What did I miss?" if more > 0 else "")
        self.bubble_until = time.monotonic() + BUBBLE_SECONDS
        self.signals.seen()

    def close_bubble(self, now):
        """Close the hover bubble a moment after the mouse has left. The list from the menu stays."""
        if self.bubble_until is None:
            return
        if self.hover:
            self.bubble_until = max(self.bubble_until, now + 1)
        elif now >= self.bubble_until:
            self.bubble_until = None
            self.panel.hide()

    def show_missed(self):
        """Menu: the last messages, newest first, until you click the list."""
        rows = critter_panel.row_list(reversed(self.signals.history))
        self.panel.show(rows, title="What did I miss?", on_click=lambda _e: self.panel.hide(),
                        footer="Click to close" if rows else "Nothing since the critter started. Click to close")
        self.bubble_until = None
        self.signals.seen()

    def test_signal(self, kind, text):
        """Menu: pretend a script reported something."""
        self.event_queue.put((kind, "manual", text))

    def test_working(self):
        """Menu: pretend a script is working for a few seconds."""
        self.event_queue.put(("busy", "run-test", ""))
        self.root.after(8000, lambda: self.event_queue.put(("end", "run-test", "")))

    def announce_done(self):
        """Something finished and nothing needs you: a quiet sound with the green eyes."""
        if self.muted():
            return
        if not (CRITTER_DONE_SOUNDS and play_critter_sound(self.critter, "SOUND_DONE")) and DONE_SOUND:
            play_chime(self.critter)

    def test_printing(self):
        """Menu: pretend a 3D printer makes something small. Not while a real one is printing or waiting for you."""
        session = critter_signals.PRINTER_SESSION
        if session in self.signals.tasks:
            return
        self.event_queue.put(("busy", session, ""))
        steps = [(300, "tick", "0% layer 0 of 10, heating")]
        steps += [(3000 + i * 600, "tick", f"{5 * i}% layer {i // 2 + 1} of 10, printing, bed hot") for i in range(20)]
        for ms, kind, text in steps + [(15000, "done", "Test print finished"), (20000, "tick", critter_signals.COOLED)]:
            self.root.after(ms, lambda event=(kind, session, text): self.event_queue.put(event))

    def clear_when_claude_in_front(self, now):
        """Switching to Claude clears Claude's own signals; the scripts' ones stay."""
        latest = max((s.at for s in self.signals.unseen() if s.source == critter_signals.CLAUDE), default=None)
        if latest != self.claude_latest:         # a new one. Normally look again after a moment, but if Claude
            self.claude_latest = latest          # is ALREADY in front (you are looking at it), keep it up for a while
            if latest is not None:
                self.next_fg_check = now + (FRONT_HOLD_SECONDS if self.claude_in_front() else 1.0)
        elif latest is not None and self.next_fg_check <= now:
            self.next_fg_check = now + 0.5
            if self.claude_in_front():
                self.signals.seen(critter_signals.CLAUDE)

    def announce_alert(self, now):
        self.alert_since = now
        if ALERT_SOUND and not self.muted():
            play_chime(self.critter)
            self.last_chime = now

    def claude_in_front(self):
        return plat.claude_in_front()

    # ---------- launching Claude ----------
    def open_claude(self, _event=None):
        self.signals.seen(critter_signals.CLAUDE)
        if not plat.open_claude():
            webbrowser.open(CLAUDE_URL)

    # ---------- animation loop ----------
    def tick(self):
        now = time.monotonic()
        dt, self.last = now - self.last, now
        t = now - self.start

        self.read_signals(now)
        self.clear_when_claude_in_front(now)
        self.close_bubble(now)
        self.check_sources(now)
        if self.update_pending.is_set():
            self.update_pending.clear()
            self.show_update_result()

        if self.alert:
            if ALERT_SOUND and ALERT_SOUND_REPEAT and not self.muted() and ALERT_SOUND_REPEAT <= now - self.last_chime:
                play_chime(self.critter)
                self.last_chime = now

        # A fresh alert bounces; then it calms down, but only after landing (never stop in mid-air)
        hop = int((now - self.alert_since) / ALERT_HOP_PERIOD)
        self.bouncing = self.alert and (self.signals.bouncing(now) or (self.bouncing and hop == self.hop))
        self.hop = hop

        if self.bouncing:
            period = ALERT_WAVE_PERIOD
        elif self.done:
            period = DONE_WAVE_PERIOD
        elif self.hover:
            period = WAVE_PERIOD_HOVER
        else:
            period = WORKING_WAVE_PERIOD if self.working else WAVE_PERIOD_IDLE
        self.phase += dt * 2 * math.pi / period
        wave_deg = -1 + 13 * math.sin(self.phase)       # swings about +12 .. -14 degrees

        if self.bouncing:
            self.bob = -ALERT_HOP_HEIGHT * abs(math.sin(math.pi * (now - self.alert_since) / ALERT_HOP_PERIOD))
        else:
            self.bob = -1 - math.cos(math.pi * 2 * t / 2.6)  # 0 .. -2 design units
        blink = (t % BLINK_EVERY) > (BLINK_EVERY - 0.15)

        frame = critters.Frame(t=t, wave=wave_deg, alert=self.alert, blink=blink,
                              done=self.done, hover=self.hover, busy=bool(self.working),
                              job=self.signals.job, bed_moves=self.bed_var.get(),
                              bed_hot=self.signals.hot_at is not None)
        colours = self.critter.COLOURS["alert" if self.alert else "normal"]
        self.canvas.delete("all")
        self.painter.dy = self.bob
        try:
            self.critter.draw(self.painter, frame, colours)
            if not self.bouncing:                    # the bounce needs the headroom
                working_dots(self.painter, self.working, t)
        except Exception as e:                       # a buggy critter falls back to the spider
            log(f"critter '{self.critter_key}' failed to draw: {e!r}")
            if self.critter_key != DEFAULT_CRITTER and DEFAULT_CRITTER in self.critters:
                self.switch_critter(DEFAULT_CRITTER)
        self.root.after(int(1000 / FPS), self.tick)

    def run(self):
        try:
            self.root.mainloop()
        finally:
            self.stop_sources()


def main():
    ap = argparse.ArgumentParser(description="Desk Critter - waves when something finishes, bounces when something needs you")
    ap.add_argument("--critter", help="which critter to show (file name in critters/, e.g. robot)")
    ap.add_argument("--list", help="list the available critters and exit", action="store_true")
    args = ap.parse_args()
    if args.list:
        for key, mod in critters.discover(print).items():
            print(f"{key:10} {mod.NAME}")
        return
    plat.init(log)
    lock = plat.single_instance(LOCK_PATH)        # keep it until the program ends
    if lock is None:
        log("a critter is already running: not starting a second one")
        print("Desk Critter is already running. Right-click it to change the critter or to quit.")
        return
    DeskCritter(args.critter).run()


if __name__ == "__main__":
    main()
