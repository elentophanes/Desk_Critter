# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for the tools for making and examining critters: make_sounds.py, make_meow.py, preview_critters.py and the read-only diagnostic scripts.
Everything is written to a temporary folder; the diagnostic scripts get a made-up notification database.

    py diag\\test_tools.py          (macOS: python3 diag/test_tools.py)

Each system can only test its own diagnostic scripts; the others are reported as SKIPPED.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import array
import contextlib
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import wave
import xml.etree.ElementTree as ET

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))
import make_meow                                                       # noqa: E402
import make_sounds                                                     # noqa: E402
import preview_critters                                                # noqa: E402

CRITTERS = os.path.join(REPO, "critters")
results = []


def read(path):
    with open(path, "rb") as f:
        return f.read()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"\n      {detail}" if detail and not ok else ""))


def said(function, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        function(*args)
    return out.getvalue()


def samples(path):
    with wave.open(path) as w:
        values = array.array("h", w.readframes(w.getnframes()))
        if sys.byteorder == "big":
            values.byteswap()
        return (w.getnchannels(), w.getsampwidth(), w.getframerate()), values


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, prefix="critter_tools_") as tmp:
    # ---------- sounds ----------
    prints = json.loads(read(make_sounds.FINGERPRINTS))
    shipped = {n for n in os.listdir(CRITTERS) if n.endswith(".wav")}
    changed = [n for n in shipped if prints.get(n) != hashlib.sha256(read(os.path.join(CRITTERS, n))).hexdigest()]
    check("the sounds in critters/ are the ones these scripts made", not changed and set(prints) == shipped, (changed, set(prints) ^ shipped))
    make_sounds.OUT_DIR, make_sounds.FINGERPRINTS = tmp, os.path.join(tmp, "prints.json")
    make_meow.OUT = os.path.join(tmp, "cat.wav")
    said(make_sounds.main, [])
    said(make_meow.main, [])
    made = {n for n in os.listdir(tmp) if n.endswith(".wav")}
    check("they make every one of them", made == shipped, made ^ shipped)
    different, wrong = [], []
    for name in sorted(made & shipped):
        (kind, new), (_, old) = samples(os.path.join(tmp, name)), samples(os.path.join(CRITTERS, name))
        if kind != (1, 2, 22050) or not 0.05 < len(new) / 22050 < 3 or max(map(abs, new)) < 3000:
            wrong.append(name)
        if len(new) != len(old) or max(abs(a - b) for a, b in zip(new, old)) > 3:       # (another computer may round differently)
            different.append(name)
    check("each is a short, audible 16-bit mono WAV", not wrong, wrong)
    check("and the same as the one in critters/", not different, different)
    owl = os.path.join(tmp, "owl_done.wav")
    with open(owl, "wb") as f:
        f.write(b"my own recording")
    text = said(make_sounds.main, ["owl_done"])
    check("your own recording is never overwritten", read(owl) == b"my own recording" and "skipped owl_done.wav" in text, text)
    said(make_sounds.main, ["owl_done", "--force"])
    check("unless you say --force", read(owl) == read(os.path.join(CRITTERS, "owl_done.wav")) or samples(owl)[0] == (1, 2, 22050))
    text = said(make_sounds.main, ["dragon"])
    check("an unknown name: says what there is", "unknown sound 'dragon'" in text and "owl_done" in text and not os.path.exists(os.path.join(tmp, "dragon.wav")), text)
    with open(make_sounds.FINGERPRINTS, "w") as f:
        f.write("{broken")
    before = read(owl)
    text = said(make_sounds.main, ["owl_done"])
    check("a damaged fingerprint file: nothing is overwritten", read(owl) == before and "skipped" in text, text)

    # ---------- the preview ----------
    svg = preview_critters.render()
    root = ET.fromstring(svg)
    labels = [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]
    names = {n[:-3] for n in os.listdir(CRITTERS) if n.endswith(".py") and not n.startswith("_")}
    check("preview: every critter in every pose", len(labels) == len(set(labels)) == len(names) * len(preview_critters.POSES), len(labels))
    check("preview: only real numbers", "nan" not in svg and "inf" not in svg)
    one = ET.fromstring(preview_critters.render(["owl"]))
    check("preview: one critter", len(list(one.iter("{http://www.w3.org/2000/svg}text"))) == len(preview_critters.POSES))
    check("preview: an unknown one gives an empty picture, no error", not list(ET.fromstring(preview_critters.render(["dragon"]))))
    target = os.path.join(tmp, "out.svg")
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "preview_critters.py"), target, "owl"], text=True, capture_output=True)
    check("preview: written where you say", r.returncode == 0 and ET.parse(target) is not None, r.stderr[-300:])

    # ---------- the diagnostic scripts ----------
    def probe(script, **env):
        return subprocess.run([sys.executable, script], text=True, capture_output=True, encoding="utf-8", timeout=60, cwd=tmp,
                              env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", **env))

    if sys.platform == "win32":
        folder = os.path.join(tmp, "it's #1", "Microsoft", "Windows", "Notifications")
        os.makedirs(folder)
        db = os.path.join(folder, "wpndatabase.db")
        script = os.path.join(REPO, "diag", "notif_probe.py")
        local = os.path.join(tmp, "it's #1")
        r = probe(script, LOCALAPPDATA=local)
        check("notif_probe, no database: says so and makes none", "exists: False" in r.stdout and not os.listdir(folder), r.stdout + r.stderr[-300:])
        check("    without a crash report", "Traceback" not in r.stderr, r.stderr[-200:])
        with contextlib.closing(sqlite3.connect(db)) as con:
            con.executescript("""create table NotificationHandler(RecordId integer, PrimaryId text);
                                 create table Notification(Id integer, HandlerId integer, ArrivalTime integer, Payload blob);
                                 insert into NotificationHandler values (1, 'Claude_x!Claude'), (2, 'Mail');
                                 insert into Notification values (7, 1, 100, '<toast>Ready 🕷</toast>'), (8, 2, 200, 'private mail');""")
        before = read(db)
        r = probe(script, LOCALAPPDATA=local)
        check("notif_probe: shows Claude's notifications, not the text of others", r.returncode == 0 and "Ready 🕷" in r.stdout and "'Mail', 1" in r.stdout
              and "private mail" not in r.stdout, r.stdout + r.stderr[-300:])
        check("    and changes nothing", read(db) == before and os.listdir(folder) == ["wpndatabase.db"], os.listdir(folder))

        with open(os.path.join(REPO, "diag", "attention_diag.pyw"), encoding="utf-8") as f:
            code = f.read()
        copy = os.path.join(tmp, "attention_diag.pyw")          # it writes its log next to itself
        with open(copy, "w", encoding="utf-8") as f:
            short, found = re.subn(r"SetTimer\(hwnd, 1, [^,]+, None\)", "SetTimer(hwnd, 1, 500, None)", code)     # half a second
            f.write(short if found == 1 else "")               # not found: fail at once instead of recording for 20 minutes
        r = probe(copy)
        log = read(os.path.join(tmp, "attention_diag.log")).decode("utf-8") if os.path.exists(os.path.join(tmp, "attention_diag.log")) else ""
        check("attention_diag: starts, records, and stops by itself", found == 1 and r.returncode == 0
              and "diag started" in log and "diag stopped" in log and "err " not in log, r.stderr[-300:])
    else:
        print("SKIPPED  notif_probe.py and attention_diag.pyw: only for Windows")
    if sys.platform != "darwin":
        r = probe(os.path.join(REPO, "diag", "notif_probe_mac.py"))
        check("notif_probe_mac, not on a Mac: says so", r.returncode == 1 and "This probe is for macOS." in r.stderr, r.stderr[-300:])
        print("SKIPPED  notif_probe_mac.py itself: only for a Mac")
    else:
        print("SKIPPED  notif_probe_mac.py: run it by hand, it needs Full Disk Access")

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
