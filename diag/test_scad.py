# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for the OpenSCAD tools (tools/critter_scad.py and tools/critter_watch.py). No screen and no
OpenSCAD needed, and it does NOT touch your real critter: it runs in a temporary folder with a fake
home folder and a fake "openscad", which are removed at the end.

    py diag\\test_scad.py          (macOS: python3 diag/test_scad.py)

Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import io
import os
import shutil
import sys
import tempfile
import threading
import time
import types

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="critter_scad_test_")
home = os.path.join(tmp, "home")
os.makedirs(home)
os.environ["HOME"] = os.environ["USERPROFILE"] = home     # critter_hook reads ~ on import
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import critter_scad   # noqa: E402
import critter_watch  # noqa: E402
from critter_hook import EVENTS_PATH  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   ({detail})" if detail and not ok else ""))


def events():
    try:
        with open(EVENTS_PATH, encoding="utf-8") as f:
            lines = [l.rstrip("\n").split("\t") for l in f if l.strip()]
    except OSError:
        return []
    open(EVENTS_PATH, "w").close()                       # start each test afresh
    return [(l[1], l[3]) for l in lines]


# A fake OpenSCAD: writes the -o file unless told otherwise by the name of the .scad file
FAKE = os.path.join(tmp, "fake_openscad.py")
with open(FAKE, "w") as f:
    f.write(r'''
import sys
args = sys.argv[1:]
out = args[args.index("-o") + 1]
src = args[-1]
if "comerr" in src:                 # like openscad.com on Windows: messages on stdout
    print("ERROR: Parser error on stdout"); sys.exit(1)
if "slow" in src:                   # like openscad.com: the real work is done by a second program
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-c", "import sys, time; time.sleep(4); open(sys.argv[1], 'w').write('late')", out]))
sys.stderr.write("Parsing design (AST generation)...\n")
if "exit1" in src:
    sys.stderr.write("ERROR: Parser error in file %s, line 1\n" % src); sys.exit(1)
if "exit3" in src:
    sys.exit(3)
if "noout" in src:
    sys.exit(0)
if "errline" in src:
    sys.stderr.write("ERROR: Assertion failed\n")
if "warn" in src:
    sys.stderr.write("WARNING: Ignoring unknown variable 'x'\n")
if "nogeom" in src:
    sys.stderr.write("Current top level object is empty.\n"); sys.exit(0)
with open(out, "w") as f:
    if "empty" not in src:
        f.write("solid fake\n" + " ".join(a for a in args if a.startswith("w")) + "\n"
                + ("set=" + args[args.index("-P") + 1] if "-P" in args else "") + "\nendsolid\n")
''')
OPENSCAD = [sys.executable, FAKE]

models = os.path.join(tmp, "models")
os.makedirs(models)
for n in ("part", "lid", "exit1", "errline", "warn", "nogeom", "empty", "exit3", "noout", "comerr", "slow"):
    open(os.path.join(models, n + ".scad"), "w").write("cube(10);\n")
open(os.path.join(models, "notes.txt"), "w").write("x")

# ---- 1. argument parsing -------------------------------------------------------------
o, ins, extra = critter_scad.parse(["a.scad", "-f", "3MF,.png", "-o", "out", "-D", "w=40", "-Dh=3",
                                     "--strict", "b.scad", "--", "--backend=manifold"])
check("parse: formats, out, defines, strict, extra args",
      o["formats"] == ["3mf", "png"] and o["out"] == "out" and o["defines"] == ["w=40", "h=3"]
      and o["strict"] and ins == ["a.scad", "b.scad"] and extra == ["--backend=manifold"], (o, ins, extra))
o, _, _ = critter_scad.parse(["--format=stl", "x.scad"])
check("parse: --format=stl", o["formats"] == ["stl"])
for bad in (["-D", "novalue", "x.scad"], ["-f"], ["--backend=x", "a.scad"], ["-f", ",", "a.scad"]):
    try:
        critter_scad.parse(bad); ok = False
    except ValueError:
        ok = True
    check(f"parse refuses {bad}", ok)

# ---- 2. finding files and naming outputs ---------------------------------------------
files, probs = critter_scad.expand([models])
check("a folder means its .scad files", len(files) == 11 and not probs, files)
files, probs = critter_scad.expand([os.path.join(models, "p*.scad"), os.path.join(models, "part.scad"),
                                    os.path.join(models, "missing.scad")])
check("wildcards, no duplicates, missing file reported",
      [os.path.basename(f) for f in files] == ["part.scad"] and len(probs) == 1, (files, probs))
check("output next to the .scad", critter_scad.output_path(os.path.join("a", "b.scad"), "stl")
      == os.path.join("a", "b.stl"))
check("output in --out folder", critter_scad.output_path(os.path.join("a", "b.scad"), "3mf", "o")
      == os.path.join("o", "b.3mf"))
check("command line order", critter_scad.build_cmd(["oscad"], "p.scad", "p.stl", ["w=1"], ["--x"])
      == ["oscad", "-o", "p.stl", "-D", "w=1", "--x", "p.scad"])

# ---- 3. finding OpenSCAD -------------------------------------------------------------
check("--openscad with a real file", critter_scad.find_openscad(FAKE) == FAKE)
check("--openscad with a missing file", critter_scad.find_openscad(os.path.join(tmp, "nope")) is None)
import critter_run  # noqa: E402
used = []
real_find = critter_scad.find_program
critter_scad.find_program = lambda n: used.append(n) or None
critter_scad.find_openscad()
critter_scad.find_program = real_find
check("PATH lookup goes through critter_run.find_program (no current folder on Windows)",
      used[:2] == ["openscad", "OpenSCAD"], used)
os.environ["OPENSCAD"] = FAKE
check("$OPENSCAD is used", critter_scad.find_openscad() == FAKE)
del os.environ["OPENSCAD"]

# ---- 4. rendering with the fake OpenSCAD ---------------------------------------------
quiet = io.StringIO()


def run(names, **kw):
    opts = {"formats": ["stl"], "out": None, "defines": [], "strict": False, "name": "openscad",
            "sets": None, "only": []}
    opts.update(kw)
    srcs = [os.path.join(models, n + ".scad") for n in names]
    return critter_scad.render_all(OPENSCAD, critter_scad.plan(srcs, opts), opts, [], "test", err=quiet)


events()
failed, total, _, _ = run(["part", "lid"])
ev = events()
check("two good renders: nothing failed", failed == [] and total == 2, failed)
check("good renders write the files", all(os.path.getsize(os.path.join(models, n + ".stl")) > 0
                                           for n in ("part", "lid")))
check("good renders send busy, then tick per file", [k for k, _ in ev] == ["busy", "tick"], ev)
for name, reason in (("exit1", "Parser error in file exit1.scad, line 1"), ("errline", "Assertion failed"),
                     ("nogeom", "nothing to render (the model is empty)"), ("exit3", "exit 3"), ("comerr", "Parser error on stdout"), ("noout", "no output file"),
                     ("empty", "empty output file")):
    failed, _, _, _ = run([name])
    check(f"{name}.scad counts as failed ({reason})", failed == [(name + ".stl", reason)], failed)
failed, _, warned, _ = run(["warn"])
check("a warning is fine normally, and counted", failed == [] and warned == 1, (failed, warned))
failed, _, _, _ = run(["warn"], strict=True)
check("a warning fails with --strict", failed == [("warn.stl", "warning: Ignoring unknown variable 'x'")], failed)
outdir = os.path.join(tmp, "out")
failed, total, _, _ = run(["part"], formats=["stl", "3mf"], out=outdir, defines=["w=40"])
check("--out folder made, one render per format", failed == [] and total == 2
      and sorted(os.listdir(outdir)) == ["part.3mf", "part.stl"], os.listdir(outdir) if os.path.isdir(outdir) else "")
check("-D reaches OpenSCAD", "w=40" in open(os.path.join(outdir, "part.stl")).read())

if os.name == "nt":                                  # Ctrl+C must also stop the program behind openscad.com
    import _thread
    import threading
    import time
    threading.Timer(1.5, _thread.interrupt_main).start()
    began = time.monotonic()
    try:
        run(["slow"]); stopped = False
    except KeyboardInterrupt:
        stopped = True
    quick = time.monotonic() - began < 3.5
    time.sleep(5)
    check("Ctrl+C stops the render at once, nothing left running in the background",
          stopped and quick and not os.path.exists(os.path.join(models, "slow.stl")), (stopped, quick))

# ---- 4b. -o as a file, Customizer parameter sets ---------------------------------------
single = os.path.join(tmp, "single", "anna.stl")
failed, total, _, _ = run(["part"], out=single)
check("one render: -o names the output file (folder made)", failed == [] and total == 1 and os.path.isfile(single))
outdir2 = os.path.join(tmp, "out2")
failed, total, _, _ = run(["part", "lid"], out=outdir2)
check("several renders: -o is a folder", failed == [] and sorted(os.listdir(outdir2)) == ["lid.stl", "part.stl"])
sets = os.path.join(models, "part.json")
import json  # noqa: E402
json.dump({"fileFormatVersion": "1", "parameterSets": {"Small": {"w": "10"}, "Large / XL": {"w": "90"}}},
          open(sets, "w"))
failed, total, _, _ = run(["part"], sets=sets)
check("--sets: one render per set, safe file names", failed == [] and total == 2
      and os.path.isfile(os.path.join(models, "part_Small.stl"))
      and os.path.isfile(os.path.join(models, "part_Large___XL.stl")), os.listdir(models))
check("--sets: OpenSCAD gets -p and -P", "set=Small" in open(os.path.join(models, "part_Small.stl")).read())
failed, total, _, _ = run(["part"], sets=sets, only=["Small"])
check("--set: only that set", failed == [] and total == 1)
for kw, why in (({"only": ["Huge"]}, "unknown set"), ({}, "two .scad files")):
    try:
        names = ["part"] if kw else ["part", "lid"]
        critter_scad.plan([os.path.join(models, n + ".scad") for n in names],
                          dict({"formats": ["stl"], "out": None, "sets": sets, "only": []}, **kw)); ok = False
    except ValueError:
        ok = True
    check(f"--sets refused: {why}", ok)
try:
    critter_scad.parse(["--set", "Small", "x.scad"]); ok = False
except ValueError:
    ok = True
check("--set without --sets refused", ok)

# ---- 4c. two renders writing the same file -----------------------------------------------
clash = os.path.join(models, "clash.json")
json.dump({"parameterSets": {"A B": {}, "A/B": {}}}, open(clash, "w"))
other = os.path.join(tmp, "other")
os.makedirs(other)
open(os.path.join(other, "part.scad"), "w").write("cube(1);\n")
part, part2 = os.path.join(models, "part.scad"), os.path.join(other, "part.scad")
base = {"formats": ["stl"], "out": None, "sets": None, "only": []}
for srcs, kw, why in (([part], {"sets": clash}, "sets 'A B' and 'A/B'"),
                      ([part, part2], {"out": outdir}, "part.scad from two folders into one -o folder")):
    try:
        critter_scad.plan(srcs, dict(base, **kw)); msg = ""
    except ValueError as e:
        msg = str(e)
    check(f"same output file refused: {why}", "would both write" in msg, msg)
check("same file name in two folders is fine without -o", len(critter_scad.plan([part, part2], base)) == 2)
check("-f stl,stl is one render", critter_scad.parse(["-f", "stl,.STL", "x.scad"])[0]["formats"] == ["stl"])
check("shorten: full path and forward slashes become the file name",
      critter_scad.shorten(f"error in file {os.path.abspath(part)}, line 3", part) == "error in file part.scad, line 3"
      and critter_scad.shorten("in file " + os.path.abspath(part).replace("\\", "/"), part) == "in file part.scad")
check("shorten: relative paths, spaces and included files",
      critter_scad.shorten("syntax error in file ../../App Data/x/part.scad, line 3", part)
      == "syntax error in file part.scad, line 3"
      and critter_scad.shorten(r"failed in file C:\My Libs\lib.scad, line 7", part) == "failed in file lib.scad, line 7")
check("safe_name", critter_scad.safe_name("a/b c") == "a_b_c" and critter_scad.safe_name("..") == "set")

# ---- 5. main(): what the critter is told ---------------------------------------------
saved_err = sys.stderr
sys.stderr = quiet
real_render_all = critter_scad.render_all          # the fake is a .py file: run it with this Python
critter_scad.render_all = lambda exe, *a, **k: real_render_all(OPENSCAD, *a, **k)
try:
    events()
    code = critter_scad.main(["--openscad", FAKE, os.path.join(models, "part.scad")])
    ev = events()
    check("main: 1 good file -> exit 0 and 'done'", code == 0 and ev[-1][0] == "done"
          and "1 file rendered" in ev[-1][1], (code, ev))
    code = critter_scad.main(["--openscad", FAKE, os.path.join(models, "part.scad"),
                              os.path.join(models, "exit1.scad")])
    ev = events()
    check("main: 1 of 2 failed -> exit 1, alert names the file, then 'end'",
          code == 1 and ev[-2][0] == "help" and ev[-1][0] == "end"
          and ev[-2][1].startswith("openscad: exit1.stl failed: Parser error in file exit1.scad, line 1 (1 of 2 failed; "),
          (code, ev))
    code = critter_scad.main(["--openscad", FAKE, os.path.join(models, "warn.scad")])
    ev = events()
    check("main: warnings are counted in 'done'", code == 0 and ev[-1][0] == "done"
          and ev[-1][1].endswith(", 1 warning"), (code, ev))
    code = critter_scad.main(["--openscad", FAKE, "-o", outdir, part, part2])
    check("main: clash -> exit 2, critter not told", code == 2 and events() == [])
    code = critter_scad.main(["--openscad", os.path.join(tmp, "nope"), os.path.join(models, "part.scad")])
    ev = events()
    check("main: OpenSCAD not found -> exit 127 and alert", code == 127 and ev[0] == ("help", "openscad: not found"),
          (code, ev))
    code = critter_scad.main([os.path.join(models, "nothing*.scad")])
    check("main: nothing to render -> exit 2", code == 2)
    events()
    code = critter_scad.main(["--openscad", FAKE, "--sets", os.path.join(tmp, "missing.json"),
                              os.path.join(models, "part.scad")])
    check("main: unreadable parameter file -> exit 2, critter not told", code == 2 and events() == [])
    events()
    out = io.StringIO()
    saved_out, sys.stdout = sys.stdout, out
    try:
        code = critter_scad.main(["--dry-run", "--openscad", FAKE, "-f", "3mf", os.path.join(models, "lid.scad")])
    finally:
        sys.stdout = saved_out
    ev = events()
    check("--dry-run prints the command and tells the critter nothing",
          code == 0 and "lid.3mf" in out.getvalue() and ev == [], (code, out.getvalue(), ev))
finally:
    sys.stderr = saved_err
    critter_scad.render_all = real_render_all

# ---- 6. critter_watch ----------------------------------------------------------------
o = critter_watch.parse(["a", "-r", "--ext", "STL,.gcode", "--settle=0.5"])
check("watch parse", o["folders"] == ["a"] and o["recursive"] and o["exts"] == ("stl", "gcode")
      and o["settle"] == 0.5, o)
check("watch parse default folder", critter_watch.parse([])["folders"] == ["."])
for bad in (["--settle", "abc"], ["--settle", "0"], ["--interval"], ["-x"]):
    try:
        critter_watch.parse(bad); ok = False
    except ValueError:
        ok = True
    check(f"watch parse refuses {bad}", ok)
check("wanted: stl yes, txt no, temp no", critter_watch.wanted("a.STL", ("stl",))
      and not critter_watch.wanted("a.txt", ("stl",)) and not critter_watch.wanted("~a.stl", ("stl",))
      and not critter_watch.wanted(".a.stl", ("stl",)))

w = os.path.join(tmp, "watch")
os.makedirs(os.path.join(w, "sub"))
os.makedirs(os.path.join(w, ".hidden"))
open(os.path.join(w, "old.stl"), "w").write("old")
open(os.path.join(w, ".hidden", "h.stl"), "w").write("h")
s = critter_watch.scan([w], ("stl",), True)
check("scan skips hidden folders", sorted(os.path.basename(p) for p in s) == ["old.stl"], s)

with open(os.path.join(w, "open.stl"), "w") as f:            # still open, as during a long export
    f.write("x" * 5000)
    f.flush()
    size = critter_watch.scan([w], ("stl",), True)[os.path.join(w, "open.stl")][1]
os.remove(os.path.join(w, "open.stl"))
check("scan sees the real size of a file still being written", size == 5000, size)

watcher = critter_watch.Watcher(s, settle=2)
check("files already there don't count", watcher.step(dict(s), 100) == [])
cur = dict(s)
cur[os.path.join(w, "sub", "new.stl")] = (1, 10)
check("new file waits until it settles", watcher.step(dict(cur), 101) == [])
cur[os.path.join(w, "sub", "new.stl")] = (2, 5000)            # still being written
check("still changing: not yet", watcher.step(dict(cur), 102) == [])
check("not yet after 1 s quiet", watcher.step(dict(cur), 103) == [])
got = watcher.step(dict(cur), 104)
check("ready after 2 s quiet, once", got == [(os.path.join(w, "sub", "new.stl"), 5000)]
      and watcher.step(dict(cur), 105) == [], got)
cur[os.path.join(w, "old.stl")] = (9, 4)                     # re-exported over the old one
watcher.step(dict(cur), 106)
check("changed file counts again", watcher.step(dict(cur), 108) == [(os.path.join(w, "old.stl"), 4)])
cur[os.path.join(w, "gone.stl")] = (1, 1)
watcher.step(dict(cur), 109)
del cur[os.path.join(w, "gone.stl")]
check("file removed before settling: nothing", watcher.step(dict(cur), 112) == [])

events()
critter_watch.report([(os.path.join(w, "a.stl"), 1536)], "export")
check("report one file: 'done' with size", events() == [("done", "export: a.stl (1.5 kB)")])
critter_watch.report([(os.path.join(w, n), 9) for n in ("a.stl", "b.stl", "c.stl", "d.stl")], "export")
check("report several: one 'done'", events() == [("done", "export: 4 files (a.stl, b.stl, c.stl, ...)")])
critter_watch.report([(os.path.join(w, "a.stl"), 0), (os.path.join(w, "b.stl"), 9)], "export")
ev = events()
check("empty file: alert", ev and ev[0] == ("help", "export: a.stl is empty"), ev)


# Selected text in a Windows console stops a program at its next print. The watching and the signals must go on.
class Window:
    """Stands in for the console: while frozen, whoever prints has to wait."""

    def __init__(self):
        self.text, self.thawed = "", threading.Event()
        self.thawed.set()

    def write(self, text):
        self.thawed.wait(30)
        self.text += text

    def flush(self):
        pass


def until(condition, seconds=3):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        time.sleep(0.02)
    return bool(condition())


def export(name):
    """Write a file; returns whether the critter was told."""
    with open(os.path.join(frozen, name), "w") as f:
        f.write("solid")
    return until(lambda: told.extend(events()) or ("done", f"export: {name} (5 B)") in told)


def sleep(seconds):
    if stop.is_set():
        raise KeyboardInterrupt                          # Ctrl+C
    time.sleep(seconds)


frozen = os.path.join(tmp, "frozen")
os.makedirs(frozen)
events()
window, stop, told, code = Window(), threading.Event(), [], []
critter_watch.time = types.SimpleNamespace(sleep=sleep, monotonic=time.monotonic, strftime=time.strftime)
real_stdout, sys.stdout = sys.stdout, window
try:
    running = threading.Thread(target=lambda: code.append(critter_watch.main([frozen, "--settle", "0.05", "--interval", "0.05"])), daemon=True)
    running.start()
    ready = until(lambda: "watching" in window.text)
    normal = export("before.stl") and until(lambda: "before.stl" in window.text)
    window.thawed.clear()                                # you select some text
    during = [export("one.stl"), export("two.stl")]
    nothing_shown = "one.stl" not in window.text
    stop.set()
    running.join(5)
    stopped = code == [0]
    window.thawed.set()                                  # you press Esc
    afterwards = until(lambda: "stopped" in window.text)
    running.join(5)
finally:
    window.thawed.set()
    sys.stdout = real_stdout
    critter_watch.time = time
check("watching in a window: shown and told", ready and normal, (window.text, told))
check("text selected in the window: the critter is still told", during == [True, True], (during, told))
check("    Ctrl+C still stops it", stopped, code)
places = [window.text.find(word) for word in ("before.stl", "one.stl", "two.stl", "stopped")]
check("    the lines appear afterwards, in order", nothing_shown and afterwards and -1 not in places and places == sorted(places), window.text)

shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
