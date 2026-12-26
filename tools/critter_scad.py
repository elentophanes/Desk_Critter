# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Render OpenSCAD files from the command line and let the critter show how it went. Standard library only.

    py tools\\critter_scad.py part.scad                     part.stl next to part.scad
    py tools\\critter_scad.py *.scad -f 3mf                  every .scad in the folder, as 3MF
    py tools\\critter_scad.py lid.scad box.scad -f stl,png   each file as STL and as a PNG picture
    py tools\\critter_scad.py models -o out                  every .scad in models\\, results in out\\
    py tools\\critter_scad.py box.scad -D width=40 -D "label=\\"Hi\\""   set variables (OpenSCAD's -D)
    py tools\\critter_scad.py box.scad -- --backend=manifold        anything after -- goes to OpenSCAD
    py tools\\critter_scad.py tag.scad -o anna.stl -D "name=\\"Anna\\""      one file: -o can name it
    py tools\\critter_scad.py tag.scad --sets tag.json              every Customizer parameter set
    py tools\\critter_scad.py tag.scad --sets tag.json --set Small --set Large   only those sets
    python3 tools/critter_scad.py part.scad                  (macOS)

While it renders the critter shows its blue working dots. When all files are done:
    all rendered          green eyes and a wave     "openscad: 3 files rendered (2 min 13 s), 1 warning"
    any failed            alert                     "openscad: lid.stl failed: Parser error ... line 3 (1 of 3 failed; 2 min 13 s)"
    OpenSCAD not found    alert                     "openscad: not found"
    Ctrl+C                the dots just stop (no alert)

A render counts as failed if OpenSCAD exits with an error, prints an "ERROR:" line, or does not
write the output file. Warnings count as success and their number is reported; with --strict they
count as failures. OpenSCAD's own messages appear as usual, and the first error is in the alert.
Two renders that would write the same file are refused before anything starts.
Exit code: 0 all rendered, 1 some failed, 2 bad arguments, 127 OpenSCAD not found, 130 Ctrl+C.

Options (before the files, or between them):
    -f, --format LIST   output type(s), comma-separated: stl (default), 3mf, amf, off, obj, png,
                        svg, dxf, pdf, csg ... (whatever your OpenSCAD can export)
    -o, --out PATH      a folder for the results (made if needed) instead of next to each .scad;
                        for a single render it can also be the output file itself (e.g. -o anna.stl)
    -D NAME=VALUE       set a variable, as OpenSCAD's own -D (repeat for more)
    --sets FILE.json    the parameter file OpenSCAD's Customizer saves: one render per parameter
                        set, named <model>_<set>.<format> (one .scad file only)
    --set NAME          only this parameter set (repeat for more; needs --sets)
    --strict            treat OpenSCAD warnings as failures
    --openscad PATH     which OpenSCAD to run (default: $OPENSCAD, then PATH, then the usual
                        install folders)
    --name TEXT         what to call the job in the critter's log (default: openscad)
    --dry-run           only print the commands it would run
    --                  everything after this goes straight to OpenSCAD

A folder name means every .scad file directly in it; wildcards (* ?) work also in cmd.exe and
PowerShell. Files that only hold modules for "use <...>" are rendered too if you name them, so
point it at the top-level files. Writes to the same events file as tools/critter_run.py.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import glob
import json
import os
import re
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from critter_run import duration, find_program, safe_send, TICK_SECONDS   # same wording, rhythm and PATH rules

DEFAULT_FORMATS = ["stl"]


def find_openscad(explicit=None):
    """The OpenSCAD program to run, or None."""
    if explicit:
        return find_program(explicit) or (explicit if os.path.isfile(explicit) else None)
    env = os.environ.get("OPENSCAD")
    if env:
        return find_program(env) or (env if os.path.isfile(env) else None)
    for name in ("openscad", "OpenSCAD"):          # on Windows PATHEXT finds openscad.com before .exe
        found = find_program(name)
        if found:
            return found
    return next((p for p in candidate_paths() if os.path.isfile(p)), None)


def candidate_paths():
    """Where OpenSCAD is usually installed, most likely first."""
    if os.name == "nt":
        out = []
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LOCALAPPDATA") and os.path.join(os.environ["LOCALAPPDATA"], "Programs")):
            if base:
                for folder in ("OpenSCAD", "OpenSCAD (Nightly)"):
                    # openscad.com is the console version: its messages appear in the terminal
                    out += [os.path.join(base, folder, "openscad.com"), os.path.join(base, folder, "openscad.exe")]
        return out
    if sys.platform == "darwin":
        return [os.path.join(d, app, "Contents", "MacOS", "OpenSCAD")
                for d in ("/Applications", os.path.expanduser("~/Applications"))
                for app in ("OpenSCAD.app", "OpenSCAD-Nightly.app")]
    return ["/usr/bin/openscad", "/usr/local/bin/openscad", "/snap/bin/openscad"]


def parse(args):
    """Returns (options dict, list of input patterns, extra OpenSCAD args). Raises ValueError."""
    opts = {"formats": list(DEFAULT_FORMATS), "out": None, "defines": [], "strict": False,
            "openscad": None, "name": "openscad", "dry_run": False, "sets": None, "only": []}
    inputs, extra = [], []
    takes_value = {"-f": "formats", "--format": "formats", "-o": "out", "--out": "out",
                   "-D": "defines", "--openscad": "openscad", "--name": "name",
                   "--sets": "sets", "--set": "only"}
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            extra = args[i + 1:]
            break
        key, value = a, None
        if a.startswith("--") and "=" in a:
            key, value = a.split("=", 1)
        elif a.startswith("-D") and len(a) > 2:            # -Dwidth=40, like OpenSCAD
            key, value = "-D", a[2:]
        if key in takes_value:
            if value is None:
                if i + 1 >= len(args):
                    raise ValueError(f"{a} needs a value")
                i += 1
                value = args[i]
            field = takes_value[key]
            if field == "formats":
                fmts = [f.strip().lstrip(".").lower() for f in value.split(",") if f.strip()]
                if not fmts:
                    raise ValueError(f"{a}: no format given")
                opts["formats"] = list(dict.fromkeys(fmts))     # "stl,stl" is one render
            elif field == "defines":
                if "=" not in value:
                    raise ValueError(f"-D {value}: expected NAME=VALUE")
                opts["defines"].append(value)
            elif field == "only":
                opts["only"].append(value)
            else:
                opts[field] = value
        elif a == "--strict":
            opts["strict"] = True
        elif a == "--dry-run":
            opts["dry_run"] = True
        elif a in ("-h", "--help", "/?"):
            raise ValueError("")
        elif a.startswith("-") and len(a) > 1:
            raise ValueError(f"unknown option {a} (put OpenSCAD's own options after --)")
        else:
            inputs.append(a)
        i += 1
    if opts["only"] and not opts["sets"]:
        raise ValueError("--set needs --sets FILE.json")
    return opts, inputs, extra


def expand(patterns):
    """Turn file names, folders and wildcards into a list of .scad files (no duplicates, in order).
    Returns (files, problems)."""
    files, problems, seen = [], [], set()
    for p in patterns:
        if os.path.isdir(p):
            found = sorted(glob.glob(os.path.join(glob.escape(p), "*.scad")))
            if not found:
                problems.append(f"no .scad files in {p}")
        elif glob.has_magic(p):
            found = sorted(f for f in glob.glob(p) if f.lower().endswith(".scad") and os.path.isfile(f))
            if not found:
                problems.append(f"nothing matches {p}")
        elif os.path.isfile(p):
            found = [p]
        else:
            problems.append(f"not found: {p}")
            found = []
        for f in found:
            key = os.path.normcase(os.path.abspath(f))
            if key not in seen:
                seen.add(key)
                files.append(f)
    return files, problems


def output_path(src, fmt, out_dir=None, label=None):
    base = (label or os.path.splitext(os.path.basename(src))[0]) + "." + fmt
    return os.path.join(out_dir if out_dir else os.path.dirname(src), base)


def parameter_sets(path, only):
    """Names of the parameter sets in an OpenSCAD Customizer JSON file (only those in `only`, if given).
    Raises ValueError (or OSError / json.JSONDecodeError if the file can't be read)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    names = list((data.get("parameterSets") or {}).keys()) if isinstance(data, dict) else []
    if not names:
        raise ValueError(f"no parameter sets in {path}")
    missing = [n for n in only if n not in names]
    if missing:
        raise ValueError(f"not in {os.path.basename(path)}: {', '.join(missing)} (it has: {', '.join(names)})")
    return [n for n in names if not only or n in only]


def safe_name(text):
    """A parameter set's name made safe for a file name."""
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in text).strip("_.") or "set"


def check_clashes(jobs):
    """Raises ValueError if two renders would write the same file (the second would replace the first)."""
    ignore_case = os.name == "nt" or sys.platform == "darwin"       # Small.stl and small.stl are one file there
    seen = {}
    for src, out, extra in jobs:
        what = f'{src} set "{extra[-1]}"' if extra else src
        key = os.path.abspath(out)
        key = os.path.normcase(key).casefold() if ignore_case else key
        if key in seen:
            raise ValueError(f"{seen[key]} and {what} would both write {out}: rename one or render them separately")
        seen[key] = what


def build_cmd(openscad, src, out, defines, extra):
    """openscad is a list (the program, plus anything that must come first)."""
    cmd = list(openscad) + ["-o", out]
    for d in defines:
        cmd += ["-D", d]
    return cmd + list(extra) + [src]


def plan(files, opts):
    """The renders to do: a list of (source, output file, extra OpenSCAD arguments). Raises ValueError."""
    if opts["sets"]:
        if len(files) != 1:
            raise ValueError("--sets works with one .scad file")
        src = files[0]
        model = os.path.splitext(os.path.basename(src))[0]
        keys = [(src, f"{model}_{safe_name(s)}", ["-p", opts["sets"], "-P", s])
                for s in parameter_sets(opts["sets"], opts["only"])]
    else:
        keys = [(f, None, []) for f in files]
    out = opts["out"]
    single = len(keys) * len(opts["formats"]) == 1
    if out and single and not os.path.isdir(out) and os.path.splitext(out)[1]:
        return [(keys[0][0], out, keys[0][2])]                 # one render: -o names the file
    jobs = [(src, output_path(src, fmt, out, label), extra)
            for src, label, extra in keys for fmt in opts["formats"]]
    check_clashes(jobs)
    return jobs


def shorten(message, src):
    """Paths in an OpenSCAD message cut to the file name: 'in file tag.scad, line 3'. OpenSCAD may write
    the path as given, in full, or relative to the current folder (../../x/tag.scad); also for included files."""
    message = re.sub(r"in file (.+?), line", lambda m: "in file " + re.split(r"[/\\]", m[1])[-1] + ", line", message)
    for path in (os.path.abspath(src), src):
        for form in (path, path.replace("\\", "/")):
            message = message.replace(form, os.path.basename(src))
    return message


def plural(n, word):
    return f"{n} {word}{'s' if n != 1 else ''}"


def render_one(cmd, out, strict, err=None):
    """Run one OpenSCAD render, echoing its messages. Returns (ok, reason, number of warnings).
    reason is '' on success, else OpenSCAD's first error, or a few words: 'exit 1', 'no output file', ..."""
    err = err or sys.stderr
    src = cmd[-1]
    found = {"ERROR": [], "WARNING": []}
    empty = []                        # OpenSCAD said there is nothing to export
    try:
        before = os.stat(out).st_mtime_ns
    except OSError:
        before = None
    # OpenSCAD writes its messages to stderr, but openscad.com (Windows) passes them on to stdout: read both.
    # On Windows, Ctrl+C would stop only openscad.com and leave the real openscad.exe rendering in the
    # background, so keep Ctrl+C away from it (own process group) and stop both in stop_render().
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    proc = subprocess.Popen(cmd, stderr=subprocess.STDOUT, stdout=subprocess.PIPE, creationflags=flags)

    def pump():                       # show and count the messages
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace")
            try:
                err.write(line)
                err.flush()
            except Exception:
                pass
            text = line.strip()
            for k in found:
                if text.upper().startswith(k + ":"):
                    found[k].append(shorten(text[len(k) + 1:].strip(), src))
            if text.startswith("Current top level object is empty"):
                empty.append(text)

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    try:
        while True:                   # in short steps: on Windows a plain wait() can't be interrupted by Ctrl+C
            try:
                code = proc.wait(timeout=0.25)
                break
            except subprocess.TimeoutExpired:
                pass
    except KeyboardInterrupt:
        stop_render(proc)
        raise
    reader.join(timeout=5)

    warnings = len(found["WARNING"])
    if found["ERROR"]:
        return False, found["ERROR"][0] or "error", warnings
    if code < 0:
        return False, f"stopped by signal {-code}", warnings
    if empty:
        return False, "nothing to render (the model is empty)", warnings
    if code != 0:
        return False, f"exit {code}", warnings
    if strict and warnings:
        return False, f"warning: {found['WARNING'][0]}", warnings
    try:
        st = os.stat(out)
    except OSError:
        return False, "no output file", warnings
    if before is not None and st.st_mtime_ns == before:
        return False, "output file not updated", warnings
    if st.st_size == 0:
        return False, "empty output file", warnings
    return True, "", warnings


def stop_render(proc):
    """After Ctrl+C: make sure OpenSCAD has stopped, including the openscad.exe that openscad.com starts."""
    if os.name == "nt":
        taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
        try:
            subprocess.run([taskkill, "/T", "/F", "/PID", str(proc.pid)], timeout=10,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        proc.wait(timeout=5)          # macOS, Linux: Ctrl+C in the terminal reached OpenSCAD too
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        proc.kill()


def render_all(openscad, jobs, opts, extra, session, err=None):
    """Do every render in jobs (from plan()). Returns (failed, count, warned, took): failed is a list of
    (output file name, reason), count the number of renders, warned the number of warnings, took the time as text."""
    err = err or sys.stderr
    name = opts["name"]
    failed, warned = [], 0
    start = time.monotonic()
    safe_send("busy", f"{name}: rendering {len(jobs)} file{'s' if len(jobs) != 1 else ''}", session)
    for n, (src, out, job_extra) in enumerate(jobs, 1):
        label = os.path.basename(out)
        print(f"critter_scad: [{n}/{len(jobs)}] {src} -> {out}", file=err)
        folder = os.path.dirname(os.path.abspath(out))
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            failed.append((label, f"can't make {folder} ({e})"))
            continue
        cmd = build_cmd(openscad, src, out, opts["defines"], job_extra + list(extra))
        if n > 1:
            safe_send("tick", f"{name}: {label} ({n}/{len(jobs)})", session)
        stop = threading.Event()

        def ticker(stop=stop, label=label):          # keep the dots up during a long render
            while not stop.wait(TICK_SECONDS):
                safe_send("tick", f"{name}: {label} still rendering ({duration(time.monotonic() - start)})",
                          session)
        t = threading.Thread(target=ticker, daemon=True)
        t.start()
        try:
            ok, reason, warnings = render_one(cmd, out, opts["strict"], err)
        except OSError as e:
            ok, reason, warnings = False, f"could not start ({e})", 0
        finally:
            stop.set()
        warned += warnings
        if not ok:
            failed.append((label, reason))
            print(f"critter_scad: {label} failed: {reason}", file=err)
    return failed, len(jobs), warned, duration(time.monotonic() - start)


def main(args):
    try:
        opts, patterns, extra = parse(list(args))
    except ValueError as e:
        if str(e):
            print(f"critter_scad: {e}", file=sys.stderr)
        print(__doc__.strip())
        return 2
    if not patterns:
        print(__doc__.strip())
        return 2
    name = opts["name"]
    session = f"scad-{os.getpid()}"

    files, problems = expand(patterns)
    for p in problems:
        print(f"critter_scad: {p}", file=sys.stderr)
    if not files:
        if not opts["dry_run"]:
            safe_send("help", f"{name}: no .scad files to render", session)
            safe_send("end", "", session)
        return 2

    try:
        jobs = plan(files, opts)
    except ValueError as e:
        print(f"critter_scad: {e}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as e:
        print(f"critter_scad: could not read the parameter file: {e}", file=sys.stderr)
        return 2

    exe = find_openscad(opts["openscad"])
    if exe is None:
        if opts["dry_run"]:
            exe = "openscad"
        else:
            safe_send("help", f"{name}: not found", session)
            safe_send("end", "", session)
            print("critter_scad: OpenSCAD not found. Put it on PATH, set OPENSCAD to its full path, or use "
                  "--openscad PATH.", file=sys.stderr)
            return 127

    if opts["dry_run"]:
        for src, out, job_extra in jobs:
            cmd = build_cmd([exe], src, out, opts["defines"], job_extra + list(extra))
            print(subprocess.list2cmdline(cmd) if os.name == "nt" else " ".join(cmd))
        return 0

    try:
        failed, total, warned, took = render_all([exe], jobs, opts, extra, session)
    except KeyboardInterrupt:
        safe_send("end", f"{name} interrupted", session)
        print(f"\ncritter_scad: {name} interrupted", file=sys.stderr)
        return 130

    notes = f", {plural(warned, 'warning')}" if warned else ""
    if not failed:
        text = f"{name}: {plural(total, 'file')} rendered ({took}){notes}"
        safe_send("done", text, session)
        code = 0
    else:
        label, reason = failed[0]
        reason = reason if len(reason) <= 180 else reason[:177] + "..."      # leave room for the count
        text = (f"{name}: {label} failed: {reason} "
                + (f"({took})" if total == 1 else f"({len(failed)} of {total} failed; {took})"))
        safe_send("help", text, session)
        safe_send("end", "", session)        # not working any more (the alert stays up)
        code = 1
    print(f"critter_scad: {text}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
