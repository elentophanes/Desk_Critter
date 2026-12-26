# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Watch folders and wave when an export lands: an STL from OpenSCAD's window (F6 then F7), a 3MF,
or G-code from your slicer. Standard library only; it only looks at file names, sizes and times.

    py tools\\critter_watch.py                              watch the current folder
    py tools\\critter_watch.py C:\\3D\\parts C:\\3D\\exports   watch these folders
    py tools\\critter_watch.py C:\\3D -r                      ... and every folder inside
    py tools\\critter_watch.py C:\\3D -r --ext stl,3mf,gcode,bgcode   also slicer output
    pyw tools\\critter_watch.py C:\\3D -r                     no console window (stop it in Task Manager)
    python3 tools/critter_watch.py ~/3D -r                  (macOS)

When a watched file is written and has stopped changing for a moment (so the export is complete):
    file written           green eyes and a wave     "export: part.stl (1.4 MB)"
    several at once        one wave                  "export: 3 files (lid.stl, box.stl, ...)"
    file is empty (0 B)    alert                     "export: part.stl is empty"
Files that are already there when it starts don't count; only new or changed ones. Ctrl+C stops it.

Options:
    --ext LIST       which file types count, comma-separated (default: stl,3mf,amf,off,obj)
    -r, --recursive  also watch every folder inside (hidden folders are skipped)
    --settle SEC     how long a file must stay unchanged before it counts (default 2)
    --interval SEC   how often to look (default 1)
    --name TEXT      what to call it in the critter's log (default: export)
    --quiet          print nothing (the critter still reacts)

The critter can also run it for you: right-click, Sources, Exports.

It writes to the same events file as tools/critter_run.py, so the critter needs no changes.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from critter_run import safe_send
from critter_sources import EXIT_SETUP, Screen, parent_gone

DEFAULT_EXTS = ("stl", "3mf", "amf", "off", "obj")
MAX_FILES = 50000            # a scan this big is probably the wrong folder: say so once
SESSION = f"watch-{os.getpid()}"


def human_size(n):
    for unit in ("B", "kB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def parse(args):
    """Returns an options dict. Raises ValueError with a message ('' means: show the help)."""
    opts = {"folders": [], "exts": DEFAULT_EXTS, "recursive": False, "settle": 2.0, "interval": 1.0,
            "name": "export", "quiet": False, "child": False}
    i = 0
    while i < len(args):
        a = args[i]
        key, value = (a.split("=", 1) + [None])[:2] if a.startswith("--") and "=" in a else (a, None)
        if key in ("--ext", "--settle", "--interval", "--name"):
            if value is None:
                if i + 1 >= len(args):
                    raise ValueError(f"{a} needs a value")
                i += 1
                value = args[i]
            if key == "--ext":
                exts = tuple(e.strip().lstrip(".").lower() for e in value.split(",") if e.strip())
                if not exts:
                    raise ValueError("--ext: no file types given")
                opts["exts"] = exts
            elif key == "--name":
                opts["name"] = value
            else:
                try:
                    num = float(value)
                except ValueError:
                    raise ValueError(f"{key} needs a number of seconds, not {value!r}")
                if not 0 < num <= 3600:
                    raise ValueError(f"{key} must be between 0 and 3600 seconds")
                opts[key[2:]] = num
        elif a in ("-r", "--recursive"):
            opts["recursive"] = True
        elif a == "--quiet":
            opts["quiet"] = True
        elif a == "--child":                             # started by the critter itself: see critter_sources.py
            opts["quiet"] = opts["child"] = True
        elif a in ("-h", "--help", "/?"):
            raise ValueError("")
        elif a.startswith("-") and len(a) > 1:
            raise ValueError(f"unknown option {a}")
        else:
            opts["folders"].append(a)
        i += 1
    if not opts["folders"]:
        opts["folders"] = ["."]
    return opts


def scan(folders, exts, recursive):
    """{path: (mtime_ns, size)} for every matching file. Folders that vanish or can't be read are skipped."""
    found = {}
    stack = list(folders)
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if recursive and not e.name.startswith("."):
                                stack.append(e.path)
                        elif e.is_file() and wanted(e.name, exts):
                            # not e.stat(): on Windows that can be out of date while the file is being written
                            st = os.stat(e.path)
                            found[e.path] = (st.st_mtime_ns, st.st_size)
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def wanted(filename, exts):
    if filename.startswith((".", "~")):            # hidden, editor and Office-style temp files
        return False
    return os.path.splitext(filename)[1].lstrip(".").lower() in exts


class Watcher:
    """Remembers what it saw; step() returns the files that have finished being written since."""

    def __init__(self, first_scan, settle):
        self.prev = dict(first_scan)        # what is already there doesn't count
        self.pending = {}                   # path -> when it last changed
        self.settle = settle

    def step(self, cur, now):
        for path, sig in cur.items():
            if self.prev.get(path) != sig:
                self.pending[path] = now                         # new or still changing
        ready = []
        for path, changed in list(self.pending.items()):
            if path not in cur:                                  # removed or renamed away
                del self.pending[path]
            elif self.settle <= now - changed:
                ready.append((path, cur[path][1]))
                del self.pending[path]
        self.prev = cur
        return sorted(ready)


def report(ready, name, say=lambda text: None):
    """Tell the critter about the files that are ready. Returns the text sent."""
    empty = [os.path.basename(p) for p, size in ready if size == 0]
    good = [(os.path.basename(p), size) for p, size in ready if size > 0]
    stamp = time.strftime("%H:%M:%S")
    for p, size in ready:
        say(f"{stamp}  {p}  ({human_size(size)})")
    if empty:
        text = f"{name}: {empty[0]} is empty" if len(empty) == 1 else f"{name}: {len(empty)} empty files ({', '.join(empty[:3])})"
        safe_send("help", text, SESSION)
        safe_send("end", "", SESSION)
        return text
    if len(good) == 1:
        text = f"{name}: {good[0][0]} ({human_size(good[0][1])})"
    else:
        names = ", ".join(n for n, _ in good[:3]) + (", ..." if len(good) > 3 else "")
        text = f"{name}: {len(good)} files ({names})"
    safe_send("done", text, SESSION)
    return text


def main(args):
    try:
        opts = parse(list(args))
    except ValueError as e:
        if str(e):
            print(f"critter_watch: {e}", file=sys.stderr)
        print(__doc__.strip())
        return 2
    gone = parent_gone() if opts["child"] else None
    missing = [f for f in opts["folders"] if not os.path.isdir(f)]
    if missing:
        print(f"critter_watch: not a folder: {', '.join(missing)}", file=sys.stderr)
        return EXIT_SETUP if opts["child"] else 2
    folders = [os.path.abspath(f) for f in opts["folders"]]
    screen = Screen(opts["quiet"])

    first = scan(folders, opts["exts"], opts["recursive"])
    watcher = Watcher(first, opts["settle"])
    screen.say(f"critter_watch: watching {', '.join(folders)}{' and the folders inside' if opts['recursive'] else ''} "
               f"for .{', .'.join(opts['exts'])} ({len(first)} already there). Ctrl+C to stop.")
    warned = False
    try:
        while True:
            if gone is None:
                time.sleep(opts["interval"])
            elif gone.wait(opts["interval"]):
                return 0
            if not all(os.path.isdir(f) for f in folders):       # a drive that is gone for a while: its files aren't new
                continue
            cur = scan(folders, opts["exts"], opts["recursive"])
            if len(cur) > MAX_FILES and not warned:
                screen.say(f"critter_watch: {len(cur)} files to check every {opts['interval']:g} s; "
                           f"a smaller folder or a longer --interval would be lighter")
                warned = True
            ready = watcher.step(cur, time.monotonic())
            if ready:
                report(ready, opts["name"], screen.say)
    except KeyboardInterrupt:
        screen.say("\ncritter_watch: stopped")
        return 0
    finally:
        screen.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
