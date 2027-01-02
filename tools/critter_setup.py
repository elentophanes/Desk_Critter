# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Set up a source that needs a password or code, such as a 3D printer. Standard library only.

    py tools\\critter_setup.py printer            ask for the details, test them, then store them
    py tools\\critter_setup.py list               show what is set up (never shows a code)
    py tools\\critter_setup.py test printer       check the connection, whenever you like
    py tools\\critter_setup.py remove printer     forget the details and the code

The access code is kept in Windows Credential Manager or the macOS Keychain, for this computer only.
Testing really connects to the printer, on your own network, and only reads its status (see critter_printer.py).
The rest (address, serial number, the printer's certificate) goes into ~/.desk-critter/sources.json. If the password store can't be
used, nothing is stored: there is no fallback to a file.

Never put a code on the command line: it would stay in your shell's history. This tool asks for it and
doesn't show what you type.

Exit code: 0 = done, 1 = it didn't work, 2 = wrong command, 130 = Ctrl+C.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import getpass
import json
import os
import re
import sys
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import critter_printer
from critter_hook import EVENTS_PATH, ensure_events_dir
from critter_printer import CertificateChanged, PrinterError, home_address
from platforms import current as plat
from platforms._base import SecretStoreError

SETTINGS_PATH = os.path.join(os.path.dirname(EVENTS_PATH), "sources.json")
TRIES = 3


class SetupError(Exception):
    """Something the user can act on. The message must never contain a secret."""


# Each source: its fields, and test(details), which raises PrinterError if they don't work and otherwise returns what
# else to remember: a dict with the keys in "learned". Details that fail the test are never stored.
# A field is (key, question, secret?, pattern or function that checks the answer, what a good answer looks like).
SOURCES = {
    "printer": {
        "title": "Bambu Lab printer",
        "fields": [
            ("address", "IP address", False, home_address, "on your home network, e.g. 192.168.1.50"),
            ("serial", "Serial number", False, r"[A-Za-z0-9]{8,32}", "letters and digits only"),
            ("access_code", "Access code", True, r"[!-~]{4,64}", "no spaces"),
        ],
        "learned": ("certificate",),
        "test": critter_printer.check,
    },
}


def valid(field, value):
    rule = field[3]
    return isinstance(value, str) and bool(rule(value) if callable(rule) else re.fullmatch(rule, value))


# ---------------- storing ----------------
def secret_name(source, key):
    return f"{source}:{key}"


def write_settings(data):
    """Written next to the old file and then swapped in, so a crash can't leave half a file."""
    new = SETTINGS_PATH + ".new"
    try:
        ensure_events_dir()
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(new, SETTINGS_PATH)
    except OSError as e:
        raise SetupError(f"can't write {SETTINGS_PATH} ({type(e).__name__})") from None


def read_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise SetupError(f"can't read {SETTINGS_PATH} ({type(e).__name__}). Repair it or move it away, then try again.") from None
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise SetupError(f"{SETTINGS_PATH} doesn't look right. Repair it or move it away, then try again.")
    return data


def store(source, details):
    """Store tested details. If anything fails, what was stored before is put back."""
    settings = read_settings()                       # first: a damaged file must stop us before anything changes
    secrets = {f[0]: details[f[0]] for f in SOURCES[source]["fields"] if f[2]}
    before = {key: plat.secret_read(secret_name(source, key)) for key in secrets}
    try:
        for key, value in secrets.items():
            plat.secret_save(secret_name(source, key), value)
            if plat.secret_read(secret_name(source, key)) != value:
                raise SetupError(f"{plat.SECRET_STORE} did not give back what was stored")
        settings[source] = {key: value for key, value in details.items() if key not in secrets}
        write_settings(settings)
    except BaseException:                            # also Ctrl+C
        for key, value in before.items():
            try:
                if value is None:
                    plat.secret_delete(secret_name(source, key))
                else:
                    plat.secret_save(secret_name(source, key), value)
            except SecretStoreError:
                pass                                 # the first error is the one to report
        raise


def load(source):
    """Everything stored for a source, secrets included, or None if it isn't (completely) set up.
    For the watchers. Don't log or print the result."""
    details = dict(read_settings().get(source, {}))
    for field in SOURCES[source]["fields"]:
        key = field[0]
        if field[2]:
            details[key] = plat.secret_read(secret_name(source, key))
        if not valid(field, details.get(key)):
            return None
    return details if all(details.get(key) for key in SOURCES[source]["learned"]) else None


def remove(source):
    """True if anything was stored."""
    settings = read_settings()
    found = [plat.secret_delete(secret_name(source, f[0])) for f in SOURCES[source]["fields"] if f[2]]
    if source in settings:
        del settings[source]
        write_settings(settings)
        found.append(True)
    return any(found)


# ---------------- asking ----------------
def ask_hidden(question):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)      # it would show what you type
        try:
            return getpass.getpass(question)
        except getpass.GetPassWarning:
            raise SetupError("this window can't hide what you type. Use a normal PowerShell or Terminal window.") from None


def ask(field, old=""):
    _key, question, secret, _rule, hint = field
    for _ in range(TRIES):
        if secret:
            answer = ask_hidden(f"{question} (not shown while you type): ").strip()
        else:
            answer = input(f"{question} [{old}]: " if old else f"{question} ({hint}): ").strip() or old
        if valid(field, answer):
            return answer
        print(f"  That isn't a valid {question}: {hint}."
              + (" If you pasted it, try right-click to paste, or type it." if secret else ""))
    raise SetupError(f"no valid {question} after {TRIES} tries")


# ---------------- commands ----------------
def run_test(source, details):
    print("Connecting, this can take up to a minute ...", flush=True)
    return SOURCES[source]["test"](details)


def do_list():
    settings = read_settings()
    for source, info in SOURCES.items():
        kept = settings.get(source, {})
        codes = [plat.secret_read(secret_name(source, f[0])) is not None for f in info["fields"] if f[2]]
        if not kept and not any(codes):
            print(f"{source}: not set up")
            continue
        print(f"{source}: {info['title']}" + ("" if load(source) else "   INCOMPLETE or not valid: run setup again"))
        for key, question, secret, _pattern, _hint in info["fields"]:
            if secret:
                value = f"stored in {plat.SECRET_STORE}" if plat.secret_read(secret_name(source, key)) else "missing"
            else:
                value = str(kept.get(key, "missing"))
                if key == "serial" and key in kept:
                    value = "..." + value[-4:]       # enough to recognise it, safe in a screenshot
            print(f"  {question}: {value}")


def do_setup(source):
    if sys.stdin is None or not sys.stdin.isatty():
        raise SetupError("this needs a window you can type in. Use a normal PowerShell or Terminal window.")
    info = SOURCES[source]
    old = read_settings().get(source, {})
    print(f"Setting up: {info['title']}")
    details = {f[0]: ask(f, "" if f[2] or not valid(f, old.get(f[0])) else old[f[0]]) for f in info["fields"]}
    known = {key: old[key] for key in info["learned"] if old.get(key) and old.get("serial") == details.get("serial")}
    try:
        learned = run_test(source, {**details, **known})
    except CertificateChanged as e:
        print(f"{e}.\nThat is normal after a factory reset or a firmware update. Otherwise, something may be posing as "
              "your printer.")
        if input("Trust the new certificate and send the code? Type yes or no: ").strip().lower() != "yes":
            raise SetupError("the new certificate isn't trusted; nothing was changed") from None
        learned = run_test(source, details)
    print("It works.")
    store(source, {**details, **learned})
    print(f"Stored. The code is in {plat.SECRET_STORE}, the rest in {SETTINGS_PATH}")


def do_test(source):
    details = load(source)
    if not details:
        raise SetupError(f"{source} isn't set up (completely). Run: critter_setup.py {source}")
    run_test(source, details)
    print("It works.")


def do_remove(source):
    print(f"{source}: removed" if remove(source) else f"{source}: nothing was stored")


def main(args):
    names = ", ".join(SOURCES)
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip() + f"\n\nSources: {names}")
        return 0 if args else 2
    if len(args) == 1 and args[0] == "list":
        command = do_list
    elif len(args) == 1 and args[0] in SOURCES:
        command = lambda: do_setup(args[0])
    elif len(args) == 2 and args[0] in ("test", "remove") and args[1] in SOURCES:
        command = lambda: {"test": do_test, "remove": do_remove}[args[0]](args[1])
    else:                                            # don't repeat the arguments: one of them may be a code
        print(f"Use: critter_setup.py <source> | list | test <source> | remove <source>     (sources: {names})\n"
              "If you typed a code on the command line: it is now in your shell's history, so clear that.",
              file=sys.stderr)
        return 2
    try:
        command()
        return 0
    except (SetupError, PrinterError, SecretStoreError) as e:
        print(f"Not done: {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
