# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Lets the critter run its own watchers (right-click, Sources): each one is a separate program, without a window.

The critter's side:
    watcher = Watcher(lambda: ["tools/critter_printer.py", "--child"], log)
    watcher.start(now), watcher.stop(now)
    watcher.poll(now)       about once a second; returns "setup" or "failed" when it has given up, otherwise None

The watcher's side (when started with --child):
    gone = parent_gone()    an Event that is set when the critter stops the watcher, quits or crashes
    exit code EXIT_SETUP    something has to be set up first; trying again won't help
    exit code EXIT_TAKEN    another one is already running, for example one you started by hand
    Screen(quiet)           prints without ever holding up the watching; for when you start it by hand

How it stops: the critter holds the other end of the watcher's standard input. The system closes that when the critter ends,
however it ends, so no watcher is left behind, and each has the time to finish properly. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import os
import queue
import subprocess
import sys
import threading

EXIT_SETUP, EXIT_TAKEN = 3, 4
TAKEN_SECONDS = 60                 # look again this often whether the other one has stopped
CRASH_WAITS = (10, 60, 300)        # wait before starting it again after the 1st, 2nd and 3rd crash; then give up
STEADY_SECONDS = 3600              # after running this long, earlier crashes no longer count
KILL_SECONDS = 20                  # one that was told to stop gets this long

HERE = os.path.dirname(os.path.abspath(__file__))


def parent_gone():
    """For the watcher: an Event that is set once the critter lets go of us."""
    gone = threading.Event()

    def wait():
        try:
            while os.read(0, 1024):            # nothing is ever sent; it ends when the other side is closed
                pass
        except OSError:                        # no standard input at all: nobody could ever stop us
            pass
        gone.set()

    threading.Thread(target=wait, daemon=True).start()
    return gone


class Screen:
    """For a watcher that runs in a window: prints from its own thread. On Windows, selecting text in the window (or just clicking
    in it) stops a program at its next print until you press Esc; the watching must go on meanwhile. The lines appear afterwards."""

    def __init__(self, quiet):
        self.lines, self.quiet = queue.Queue(), quiet or sys.stdout is None      # None: pythonw, no window at all
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def say(self, *text):
        if not self.quiet:
            self.lines.put(" ".join(text))

    def run(self):
        while (line := self.lines.get()) is not None:
            try:
                print(line, flush=True)
            except (OSError, ValueError):      # a character this window can't show, or it has been closed: the next line may work
                pass

    def close(self):
        """Finish printing, but don't wait long for a window that stands still."""
        self.lines.put(None)
        self.thread.join(2)


def launch(arguments):
    """Start one of our own scripts (a path relative to this folder, then its options)."""
    script, *options = arguments
    return subprocess.Popen([sys.executable, os.path.join(HERE, *script.split("/")), *options],
                            stdout=subprocess.DEVNULL, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            cwd=os.path.expanduser("~"),               # (staying in our folder would block replacing it)
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Watcher:
    def __init__(self, arguments, log=lambda text: None, launch=launch):
        """arguments: a function that returns the script and its options."""
        self.arguments, self.log, self.launch = arguments, log, launch
        self.on = False
        self.process = None
        self.started = 0
        self.next_start = None
        self.crashes = 0
        self.leaving = []              # (process, since when): told to stop, not gone yet

    def stop(self, now):
        self.on, self.next_start = False, None
        if self.process:
            self._let_go(self.process)
            self.leaving.append((self.process, now))
            self.process = None

    def start(self, now):
        if not self.on:
            self.on, self.crashes = True, 0
            self._launch(now)

    def poll(self, now):
        for process, since in self.leaving[:]:
            if process.poll() is not None:
                self.leaving.remove((process, since))
            elif now - since > KILL_SECONDS:
                self.log("a watcher didn't stop by itself: ended it")
                process.kill()
        if not self.on:
            return None
        if self.process is None:
            if self.next_start is not None and now >= self.next_start:
                self._launch(now)
            return None
        code = self.process.poll()
        if code is None:
            return None
        self._let_go(self.process)
        self.process = None
        if code == EXIT_SETUP:
            self.on = False
            return "setup"
        if code == EXIT_TAKEN:
            self.next_start = now + TAKEN_SECONDS
            return None
        return self._crashed(now, f"exit code {code}")

    # ---------- inside ----------
    def _launch(self, now):
        self.started, self.next_start = now, None
        try:
            self.process = self.launch(self.arguments())
        except OSError as e:
            self.log(f"a watcher could not be started: {e}")
            self.next_start = now + CRASH_WAITS[-1]

    def _crashed(self, now, why):
        if now - self.started > STEADY_SECONDS:
            self.crashes = 0
        self.crashes += 1
        self.log(f"{os.path.basename(self.arguments()[0])} stopped unexpectedly ({why}), time {self.crashes}")
        if self.crashes > len(CRASH_WAITS):
            self.on = False
            return "failed"
        self.next_start = now + CRASH_WAITS[self.crashes - 1]
        return None

    @staticmethod
    def _let_go(process):
        try:
            process.stdin.close()
        except OSError:
            pass
