# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Run any command and let the critter show how it went. Standard library only.

    py tools\\critter_run.py openscad -o part.stl part.scad
    py tools\\critter_run.py --name "ESP32 upload" arduino-cli upload -p COM5 --fqbn esp32:esp32:esp32 sketch
    python3 tools/critter_run.py make                                   (macOS)

While the command runs the critter shows its blue "working" dots. When it ends:
    exit code 0           green eyes and a wave     "openscad finished (2 min 13 s)"
    any other exit code   alert                     "openscad failed (exit 1, 4 s)"
    can't be started      alert                     "openscad: command not found"
    Ctrl+C                the dots just stop (no alert)

The command's own output appears as usual, and critter_run exits with the command's exit code,
so it can be used inside scripts. Options (before the command):
    --name TEXT   what to call the job in the critter's log (default: the program's name)
    --            end of options (needed only if the command itself starts with "--")

It writes to the same events file as the Claude Code hooks (see tools/critter_event.py), so the
critter needs no changes; any critter from v2.4 on shows the dots.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from critter_event import send          # writes the line the critter follows

CMD_SPECIAL = set('&|<>^%!"\r\n')   # cmd.exe would act on these in a .bat/.cmd argument
EXE_SPECIAL = set('%!')             # cmd.exe acts on these even inside quotes, so not allowed in a batch file's path
NO_CWD = "NoDefaultCurrentDirectoryInExePath"   # Windows: don't look for programs in the current folder
TICK_SECONDS = 60      # "still working" this often; the critter drops the dots after 600 s of silence


def duration(seconds):
    seconds = int(round(seconds))
    if seconds < 60:
        return f"{seconds} s"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} min {seconds} s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min"


def safe_send(kind, text, session):
    """Never let a problem with the events file break the user's command."""
    try:
        send(kind, text, session)
    except Exception as e:
        print(f"critter_run: could not tell the critter ({e})", file=sys.stderr)


def find_program(name):
    """Full path of the program to run, or None. Like PowerShell, a bare name is looked up on PATH only:
    on Windows Python would otherwise try the current folder first, so a git.bat in a downloaded project
    would run instead of the real git. An explicit path (.\\build.bat, C:\\x\\y.exe) still works.
    The setting is only changed during the lookup, so the command itself runs with your normal environment."""
    if os.name != "nt":
        return shutil.which(name)
    saved = os.environ.get(NO_CWD)
    os.environ[NO_CWD] = "1"
    try:
        return shutil.which(name)
    finally:
        if saved is None:
            os.environ.pop(NO_CWD, None)
        else:
            os.environ[NO_CWD] = saved


def unsafe_for_cmd(args):
    """The cmd.exe special characters found in args (sorted text), or '' if none.
    Python cannot quote these safely for a batch file, so they could run a second command."""
    return "".join(sorted({ch for a in args for ch in a if ch in CMD_SPECIAL}))


def batch_command_line(exe, args):
    """The command line cmd.exe gets for a .bat/.cmd file. The batch file's path is always in quotes, and so is
    every argument with a space or a bracket, so '&', '(' or ')' in them are plain text to cmd.exe.
    (Arguments with CMD_SPECIAL characters have already been refused, so none contains a quote.)"""
    parts = [f'"{exe}"']
    for a in args:
        q = subprocess.list2cmdline([a])
        if ("(" in q or ")" in q) and not q.startswith('"'):
            q = f'"{q}"'
        parts.append(q)
    return " ".join(parts)


def parse(args):
    name = None
    while args:
        if args[0] == "--name" and len(args) > 1:
            name, args = args[1], args[2:]
        elif args[0] == "--":
            args = args[1:]
            break
        else:
            break
    return name, args


def main(args):
    name, command = parse(list(args))
    if not command:
        print(__doc__.strip())
        return 2
    name = name or os.path.splitext(os.path.basename(command[0]))[0]
    session = f"run-{os.getpid()}"

    exe = find_program(command[0])
    if exe is None:
        safe_send("help", f"{name}: command not found ({command[0]})", session)
        safe_send("end", "", session)
        print(f"critter_run: command not found: {command[0]}", file=sys.stderr)
        return 127
    argv = [exe] + command[1:]
    use_shell = os.name == "nt" and exe.lower().endswith((".bat", ".cmd"))   # batch files need cmd.exe
    if use_shell:
        bad = unsafe_for_cmd(command[1:])
        if bad:
            safe_send("help", f"{name}: refused, argument has {bad!r} (batch file)", session)
            safe_send("end", "", session)
            print(f"critter_run: refused: {os.path.basename(exe)} is a batch file and an argument contains "
                  f"{bad!r}, which cmd.exe would treat as a command character. Run it with cmd /c yourself "
                  f"if you mean it.", file=sys.stderr)
            return 2
        bad = "".join(sorted(set(exe) & EXE_SPECIAL))
        if bad:
            safe_send("help", f"{name}: refused, batch file path has {bad!r}", session)
            safe_send("end", "", session)
            print(f"critter_run: refused: the path {exe} contains {bad!r}, which cmd.exe would treat as a "
                  f"variable. Move or rename the batch file.", file=sys.stderr)
            return 2

    start = time.monotonic()
    safe_send("busy", f"{name} running", session)
    try:
        proc = subprocess.Popen(batch_command_line(exe, command[1:]) if use_shell else argv, shell=use_shell)
    except OSError as e:
        safe_send("help", f"{name}: could not start ({e})", session)
        safe_send("end", "", session)
        print(f"critter_run: could not start {command[0]}: {e}", file=sys.stderr)
        return 126

    try:
        while True:
            try:
                code = proc.wait(timeout=TICK_SECONDS)
                break
            except subprocess.TimeoutExpired:
                safe_send("tick", f"{name} still running ({duration(time.monotonic() - start)})", session)
    except KeyboardInterrupt:                 # Ctrl+C reaches the command too; let it stop
        try:
            proc.wait(timeout=5)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            proc.kill()
        safe_send("end", f"{name} interrupted", session)
        print(f"\ncritter_run: {name} interrupted", file=sys.stderr)
        return 130

    took = duration(time.monotonic() - start)
    if code == 0:
        text = f"{name} finished ({took})"
        safe_send("done", text, session)
    else:
        how = f"exit {code}" if code > 0 else f"stopped by signal {-code}"
        text = f"{name} failed ({how}, {took})"
        safe_send("help", text, session)
        safe_send("end", "", session)        # not working any more (the alert stays up)
    print(f"critter_run: {text}", file=sys.stderr)
    return code if code >= 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
