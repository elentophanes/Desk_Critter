# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
What the critter has been told, per source: who is working, who has finished, who needs you.
Only the logic: no window, no sound, no files, so diag/test_signals.py can test it without a screen.

    signals = Signals()
    signals.handle("help", "run-123", "backup failed", now)     -> "alert": bounce and play the alert sound
    signals.handle("done", "run-124", "build finished", now)    -> None: waits quietly behind the alert
    signals.alert, signals.bouncing(now), signals.done, signals.working(), signals.job     what to show
    signals.unseen(), signals.history                           for the hover bubble and "What did I miss?"
    signals.seen(CLAUDE)                                        you saw everything from Claude (or from all: seen())

Rules
  - An alert wins. Finished signals wait behind it and show once it has been seen.
  - An alert bounces for BOUNCE_SECONDS, then stays without bouncing. A new alert from another source
    bounces again; one from the same source does so once the first has calmed down.
  - A Claude Code session can solve its own alert: by working again, finishing or closing. So can the printer. Nothing else can,
    because scripts send "end" straight after "help", and some senders share one session name.
  - Claude can report the same thing twice, through a hook and a notification, or by waving with
    the Claude Desktop tool (tools/critter_mcp.py) and then finishing: that counts once.

"now" is time.monotonic(). Call everything from one thread. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import re
import time
from collections import Counter

CLAUDE = "claude"
SCRIPTS = "scripts"
PRINTER = "printer"
LABELS = {CLAUDE: "Claude", SCRIPTS: "Scripts", PRINTER: "Printer"}          # in the order they are shown

# Session names used by the tools; every other session is a Claude Code session
SCRIPT_PREFIXES = ("run-", "scad-", "watch-")
SCRIPT_SESSIONS = ("manual",)
PRINTER_SESSION = "printer"        # tools/critter_printer.py
FAILED = "Failed"                  # how the text of its "help" begins when the print is over; otherwise it is paused
BED_HOT, COOLED = "bed hot", "bed cooled down"      # the texts of its "tick" when nothing is being printed
ONLINE, OFFLINE = "connected", "not connected"      # the same, about the connection to the printer
BED_TEMPERATURE = re.compile(", -?[0-9]{1,3}[.][0-9] °C$")      # can follow these and the progress; only for people reading the log
RESUMED = "resumed"                # the text of its "busy" when a paused print goes on: the same print, not a new one
CHAT_SESSION = "claude-chat"       # tools/critter_mcp.py: shared by all Claude Desktop chats
APP_SESSION = "(app)"              # the Claude app's notifications: they don't say which session
FLASH_SESSION = "(flash)"          # the Claude app's taskbar flash: says nothing at all
NO_SESSION = ("", CHAT_SESSION, APP_SESSION, FLASH_SESSION)

BOUNCE_SECONDS = 30                # then the alert calms down
WORKING_TIMEOUT = 600              # seconds without a sign of life before a session stops counting as working
DUPLICATE_SECONDS = 8              # a hook and a notification this close together are the same thing
CHAT_SECONDS = 15                  # Claude waves or alerts, writes its answer, and finishes: the same thing
FLASH_IGNORE_SECONDS = 15          # a taskbar flash this soon after another Claude signal adds nothing
HISTORY = 10                       # "What did I miss?"
HISTORY_EACH = 3                   # of which at least the last few of every source
FINISHED_MAX = 200                 # how many ended sessions to remember
TEXT_MAX = 300


def source_of(session):
    """Which source a session name belongs to."""
    if session in SCRIPT_SESSIONS or session.startswith(SCRIPT_PREFIXES):
        return SCRIPTS
    return PRINTER if session == PRINTER_SESSION else CLAUDE


def follows_one_task(session):
    """True for a Claude Code session: its later events are about the same work as its earlier ones."""
    return source_of(session) == CLAUDE and session not in NO_SESSION


def solves_own_alert(session):
    """True if going on means that its alert is out of date: a print that was resumed, too."""
    return follows_one_task(session) or session == PRINTER_SESSION


class Signal:
    """Something finished ("done") or needs you ("help")."""

    def __init__(self, source, kind, session, text, now):
        self.source, self.kind, self.session, self.text = source, kind, session, text
        self.at = now                  # monotonic, for comparing
        self.clock = time.time()       # for showing
        self.seen = False
        self.merged = False            # a hook and a notification, already combined
        self.from_chat = False         # sent by Claude itself, and combined with the hook's "finished"

    def __repr__(self):
        return f"<{self.source} {self.kind} {self.session}: {self.text!r}{' seen' if self.seen else ''}>"


class Job:
    """What the 3D printer is making, from the text of its signs of life: "35% layer 2 of 5, printing, filament #9D2235, bed hot"."""
    TEXT = re.compile("(100|[0-9]{1,2})%(?: layer ([0-9]{1,6}) of ([0-9]{1,6}))?(?:, (heating|printing))?"
                      "(?:, filament (#[0-9A-F]{6}))?(?:, bed hot)?")

    def __init__(self):
        self.percent = None            # the printer's own percentage; it counts heating and levelling too
        self.layer = self.layers = 0
        self.began = 0                 # the percentage when this layer began
        self.head_start = 0            # .5 if we came in during this layer: how much of it is done is unknown, so say half
        self.doing = ""                # "heating", "printing" or ""
        self.colour = ""               # of the filament in use, such as "#9D2235"; "" if unknown
        self.finished = False
        self.over = False              # finished or failed: it goes away once you have seen that

    def update(self, text):
        """Returns False if the text says nothing about the print."""
        found = self.TEXT.fullmatch(text)
        if not found:
            return False
        first = self.percent is None
        self.percent, layer, self.layers = int(found[1]), int(found[2] or 0), int(found[3] or 0)
        if layer != self.layer:
            self.layer, self.began, self.head_start = layer, self.percent, .5 if first else 0
        self.doing, self.colour = found[4] or "", found[5] or ""
        return True

    @property
    def grown(self):
        """How much of the thing itself exists, 0 to 1. It follows the layers; within a layer, which can take minutes, it
        estimates: the rest of the percentage, shared equally among the layers still to do. 1 only when it's finished."""
        if self.finished:
            return 1.0
        if not self.layers:
            return min((self.percent or 0) / 100, .99)
        if not self.layer:
            return 0.0
        left = max(1, self.layers - self.layer + 1)
        within = min(1, max(0, self.percent - self.began) * left / max(1, 100 - self.began))
        within = self.head_start + (1 - self.head_start) * within
        return min((self.layer - 1 + within) / self.layers, .99)


class Signals:
    def __init__(self, sources=None):
        """sources: which ones to follow (None = all). Events from the others are ignored."""
        self.sources = None if sources is None else frozenset(sources)
        self.tasks = {}                # session -> ["busy" | "wait", last sign of life]
        self.job = None                # what the 3D printer is making (a Job); kept after the end until you have seen it
        self.hot_at = None             # when we last heard that the 3D printer's bed is hot; None: it isn't
        self.offline = False           # the 3D printer's watcher runs, but can't reach the printer
        self.finished = {}             # ended sessions, oldest first (a dict keeps the order)
        self.waiting = {}              # (kind, session) -> Signal you haven't seen
        self.announced = {}            # source -> when its last alert started to bounce
        self.history = []              # oldest first

    # ---------- what happened ----------
    def handle(self, kind, session, text, now):
        """One event. Returns "alert" or "done" if it should be announced (sound), otherwise None."""
        source = source_of(session)
        if not self.follows(source):
            return None
        if kind == "tick" and source == PRINTER:
            text = BED_TEMPERATURE.sub("", text)
        if kind == "busy":                             # a turn or a command has started
            self.tasks[session] = ["busy", now]
            if source == PRINTER and not (self.job and text == RESUMED):
                self.job = Job()
            self.finished.pop(session, None)
            self._solved(session)
        elif kind == "tick" and source == PRINTER and text in (BED_HOT, COOLED):       # no sign of work
            self.hot_at = now if text == BED_HOT else None
        elif kind == "tick" and source == PRINTER and text in (ONLINE, OFFLINE):       # nor is this
            self.offline = text == OFFLINE
        elif kind == "tick":                           # still working; a late one must not undo "finished"
            if session not in self.finished:           # (nor clear an alert: another tool call may be waiting)
                self.tasks[session] = ["busy", now]
                if source == PRINTER:
                    self.job = self.job or Job()
                    if self.job.update(text):
                        self.hot_at = now if text.endswith(BED_HOT) else None
        elif kind == "help":
            if session not in (APP_SESSION, FLASH_SESSION):
                self.tasks[session] = ["wait", now]
            if source == PRINTER and self.job:
                self.job.doing, self.job.over = "", text.startswith(FAILED)
            return self._help(source, session, text, now)
        elif kind == "done":
            self._ended(session)
            self._solved(session)
            if source == PRINTER and self.job:
                self.job.finished, self.job.over, self.job.doing = True, True, ""
            return self._done(source, session, text, now)
        elif kind == "end":
            self._ended(session)
            self._solved(session)
            if source == PRINTER:
                self.job = None
        return None

    def notification(self, kind, text, now):
        """A notification from the Claude app ("help" or "done"). Returns the same as handle()."""
        return self.handle(kind, APP_SESSION, text, now)

    def expire(self, now):
        """Forget sessions without a sign of life: closed or crashed while working."""
        for session in [s for s, (_state, last) in self.tasks.items() if now - last > WORKING_TIMEOUT]:
            state, _last = self.tasks.pop(session)
            if session == PRINTER_SESSION and state == "busy":      # (a pause can take as long as it likes)
                self.job = None
        if self.hot_at is not None and WORKING_TIMEOUT < now - self.hot_at:
            self.hot_at = None

    def flash(self, now):
        """The Claude app flashed its taskbar button: only a backup, so ignored if we know more already."""
        if any(s.source == CLAUDE and (s.kind == "help" or FLASH_IGNORE_SECONDS > now - s.at)
               for s in self.waiting.values()):
            return None
        if any(s.source == CLAUDE and FLASH_IGNORE_SECONDS > now - s.at for s in self.history):
            return None
        return self.handle("help", FLASH_SESSION, "Claude wants your attention", now)

    # ---------- what to show ----------
    @property
    def alert(self):
        return any(s.kind == "help" for s in self.waiting.values())

    @property
    def done(self):
        """Green eyes: something finished, and no alert is in the way."""
        return bool(self.waiting) and not self.alert

    def bouncing(self, now):
        """True while an alert is still fresh; after that it stays, calmly."""
        return any(s.kind == "help" and now - self.announced[s.source] < BOUNCE_SECONDS
                   for s in self.waiting.values())

    def working(self):
        """The sources that are working now, in display order."""
        busy = {source_of(session) for session, (state, _last) in self.tasks.items() if state == "busy"}
        return [source for source in LABELS if source in busy]

    def unseen(self):
        """Signals you haven't seen: alerts first, then the oldest first."""
        return sorted(self.waiting.values(), key=lambda s: (s.kind != "help", s.at))

    # ---------- you saw it ----------
    def seen(self, source=None):
        """You saw everything from this source (None = from all of them)."""
        self._mark_seen(lambda s: source in (None, s.source))

    # ---------- inside ----------
    def follows(self, source):
        return self.sources is None or source in self.sources

    def follow(self, source, on):
        """Listen to this source from now on, or not any more: then forget what it told us, except in the history."""
        sources = frozenset(LABELS) if self.sources is None else self.sources
        self.sources = sources | {source} if on else sources - {source}
        if not on:
            self.seen(source)
            self.tasks = {session: task for session, task in self.tasks.items() if source_of(session) != source}

    def _mark_seen(self, which):
        for key in [k for k, s in self.waiting.items() if which(s)]:
            self.waiting.pop(key).seen = True
        if self.job and self.job.over and not any(s.source == PRINTER for s in self.waiting.values()):
            self.job = None

    def _ended(self, session):
        self.tasks.pop(session, None)
        if session != APP_SESSION:
            self.finished.pop(session, None)           # to the end of the line
            self.finished[session] = True
            while len(self.finished) > FINISHED_MAX:
                del self.finished[next(iter(self.finished))]

    def _solved(self, session):
        """The session went on, so its alert is out of date."""
        if solves_own_alert(session):
            self._mark_seen(lambda s: s.kind == "help" and s.session == session)

    def _help(self, source, session, text, now):
        if follows_one_task(session):                  # it needs you now: its earlier "finished" is old news
            self._mark_seen(lambda s: s.kind == "done" and s.session == session)
        if self._same_thing(source, "help", session, text, now):
            return None
        fresh = now - self.announced.get(source, float("-inf")) < BOUNCE_SECONDS
        had_alert = any(s.kind == "help" and s.source == source for s in self.waiting.values())
        reminder = follows_one_task(session) and ("help", session) in self.waiting
        self._add(source, "help", session, text, now)
        if had_alert and (reminder or fresh):
            return None
        self.announced[source] = now
        return "alert"

    def _add(self, source, kind, session, text, now):
        signal = Signal(source, kind, session, " ".join(text.split())[:TEXT_MAX], now)
        self.waiting[(kind, session)] = signal
        self.history.append(signal)
        if len(self.history) > HISTORY:                # drop the oldest, but not the last few of a quiet source
            count = Counter(s.source for s in self.history)
            self.history.remove(next(s for s in self.history if HISTORY_EACH < count[s.source]))

    def _done(self, source, session, text, now):
        if self._same_thing(source, "done", session, text, now):
            return None
        # Quiet if something is showing already. But the printer's "ready to remove" is news, also if you haven't seen "finished"
        quiet = any(key != ("done", PRINTER_SESSION) or session != PRINTER_SESSION for key in self.waiting)
        self._add(source, "done", session, text, now)
        return None if quiet else "done"

    def _take_over(self, s, session):
        """This signal turns out to come from this session."""
        if self.waiting.get((s.kind, s.session)) is s:
            del self.waiting[(s.kind, s.session)]
            self.waiting[(s.kind, session)] = s
        s.session = session

    def _same_thing(self, source, kind, session, text, now):
        """Combine reports of one event by the taskbar flash, the app's notification and the hook, in any order."""
        for s in reversed(self.history):
            if kind == "done" and s.session == CHAT_SESSION and follows_one_task(session) and now - s.at <= CHAT_SECONDS:
                self._take_over(s, session)            # its own message says more, also if that was "needs you"
                s.from_chat, s.at = True, now
                return True
            if (kind == "done" and session == APP_SESSION and s.from_chat and not s.merged
                    and DUPLICATE_SECONDS >= now - s.at):
                s.merged = True
                return True
            if s.source != source or s.kind != kind or now - s.at > DUPLICATE_SECONDS:
                continue
            after_flash = s.session == FLASH_SESSION and session != FLASH_SESSION
            hook_first = session == APP_SESSION and follows_one_task(s.session)
            app_first = s.session == APP_SESSION and follows_one_task(session)
            if not after_flash and (s.merged or not (hook_first or app_first)):
                continue
            if after_flash or hook_first:              # the notification says more than the others
                s.text = " ".join(text.split())[:TEXT_MAX] or s.text
            if not hook_first:                         # now we know more about where it came from
                self._take_over(s, session)
            s.merged = not after_flash                 # a flash can be followed by both others
            return True
        return False
