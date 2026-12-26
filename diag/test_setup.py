# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for tools/critter_setup.py and the password store code in platforms/.

    py diag\\test_setup.py            (macOS: python3 diag/test_setup.py)
    py diag\\test_setup.py --real     also save, read and delete one made-up entry in your real
                                     password store (its own name; your other entries are not touched)

Without --real it uses a stand-in store and a temporary home folder, removed at the end.
Checks above all that a code never appears in output, files, or another program's command line.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import contextlib
import getpass
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import types
import warnings

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="critter_test_")
os.environ["HOME"] = os.environ["USERPROFILE"] = tmp        # before the import: the paths are made then
sys.path[:0] = [REPO, os.path.join(REPO, "tools")]
import critter_setup as cs
from platforms import _base, current
from platforms._base import SecretStoreError

results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{detail}]" if detail and not cond else ""))


class FakeStore:
    """Stands in for the platform module."""
    SECRET_STORE = "stand-in store"

    def __init__(self):
        self.kept, self.broken, self.forgets = {}, False, False

    def secret_save(self, name, text):
        if self.broken:
            raise SecretStoreError("stand-in store is locked")
        _base.check_secret(text)
        self.kept[_base.secret_target(name)] = "other" if self.forgets else text

    def secret_read(self, name):
        return self.kept.get(_base.secret_target(name))

    def secret_delete(self, name):
        return self.kept.pop(_base.secret_target(name), None) is not None


class Window(io.StringIO):
    def __init__(self, tty=True):
        super().__init__()
        self.tty = tty

    def isatty(self):
        return self.tty


CODE, CODE2 = "Zq7!made-up", "Xw9?second"
SERIAL = "00M00A000000001"
ENTRY = "Desk_Critter:printer:access_code"
seen = []                                    # everything ever printed


def run(*args, typed=(), hidden=(), tty=True):
    """Run the tool with these answers. Returns (exit code, output)."""
    typed, hidden, out = list(typed), list(hidden), io.StringIO()

    def answer(answers):
        def give(question=""):
            print(question)
            if not answers:
                raise EOFError
            a = answers.pop(0)
            if isinstance(a, BaseException):
                raise a
            return a
        return give

    saved = cs.getpass.getpass, sys.stdin
    cs.getpass.getpass, cs.input, sys.stdin = answer(hidden), answer(typed), Window(tty)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cs.main(list(args))
    finally:
        cs.getpass.getpass, sys.stdin = saved
        del cs.input
    seen.append(out.getvalue())
    return code, out.getvalue()


def settings():
    try:
        return json.load(open(cs.SETTINGS_PATH, encoding="utf-8"))
    except FileNotFoundError:
        return None


store = cs.plat = FakeStore()
check("the settings file is in the temporary home folder", cs.SETTINGS_PATH.startswith(tmp), cs.SETTINGS_PATH)

CERT = "ab" * 32
tested = []


def good(details):
    tested.append(dict(details))
    return {"certificate": CERT}


cs.SOURCES["printer"]["test"] = good          # the real one has its own tests: test_printer.py

# ---- setup, list, load, remove ----
code, out = run("list")
check("list: nothing set up", code == 0 and "not set up" in out)
code, out = run("printer", typed=["192.168.1.50", SERIAL], hidden=[CODE])
check("setup stores the code in the password store", code == 0 and store.kept == {ENTRY: CODE}, out)
check("the rest goes into the settings file, without the code",
      settings() == {"printer": {"address": "192.168.1.50", "serial": SERIAL, "certificate": CERT}}, settings())
check("it was tested first, with every detail", tested == [{"address": "192.168.1.50", "serial": SERIAL, "access_code": CODE}])
if os.name != "nt":
    check("only you can read the settings file", os.stat(cs.SETTINGS_PATH).st_mode & 0o777 == 0o600)
check("no half-written file is left", os.listdir(os.path.dirname(cs.SETTINGS_PATH)) == ["sources.json"])
check("load gives everything back", cs.load("printer") == {"address": "192.168.1.50", "serial": SERIAL, "access_code": CODE,
                                                              "certificate": CERT})
code, out = run("list")
check("list shows the address and the end of the serial number only",
      code == 0 and "192.168.1.50" in out and SERIAL[-4:] in out and SERIAL not in out, out)
code, out = run("test", "printer")
check("test: uses the stored details and the remembered certificate", code == 0 and "It works" in out
      and tested[-1] == {"address": "192.168.1.50", "serial": SERIAL, "access_code": CODE, "certificate": CERT})
code, out = run("printer", typed=["", ""], hidden=[CODE2])
check("setup again: Enter keeps address and serial, the code is replaced",
      code == 0 and store.kept == {ENTRY: CODE2} and settings()["printer"]["serial"] == SERIAL)
code, out = run("remove", "printer")
check("remove deletes the code and the details", code == 0 and store.kept == {} and settings() == {})
code, out = run("remove", "printer")
check("remove again: says there was nothing", code == 0 and "nothing was stored" in out)
check("load: not set up gives None", cs.load("printer") is None)

# ---- when the test fails ----
def bad(details):
    raise cs.PrinterError("the printer refused the code")


cs.SOURCES["printer"]["test"] = bad
code, out = run("printer", typed=["10.0.0.5", SERIAL], hidden=[CODE])
check("test fails: nothing is stored", code == 1 and store.kept == {} and settings() == {} and "refused" in out)
cs.SOURCES["printer"]["test"] = good
code, out = run("printer", typed=["10.0.0.5", SERIAL], hidden=[CODE])
check("test passes: stored", code == 0 and store.kept == {ENTRY: CODE})
cs.SOURCES["printer"]["test"] = bad
code, out = run("printer", typed=["10.0.0.9", SERIAL], hidden=[CODE2])
check("a failed new setup keeps the old one", code == 1 and store.kept == {ENTRY: CODE}
      and settings()["printer"]["address"] == "10.0.0.5")
code, out = run("test", "printer")
check("test printer fails: says why, exit code 1", code == 1 and "refused" in out)


def renewed(details):
    if details.get("certificate"):
        raise cs.CertificateChanged("another certificate")
    return {"certificate": "cd" * 32}


cs.SOURCES["printer"]["test"] = renewed
before = settings()
code, out = run("test", "printer")
check("changed certificate: test printer refuses", code == 1 and settings() == before)
code, out = run("printer", typed=["", "", "no"], hidden=[CODE2])
check("changed certificate, answer no: nothing changes", code == 1 and settings() == before and store.kept == {ENTRY: CODE})
code, out = run("printer", typed=["", "", "yes"], hidden=[CODE])
check("changed certificate, answer yes: the new one is remembered", code == 0 and settings()["printer"]["certificate"] == "cd" * 32)
cs.SOURCES["printer"]["test"] = good
code, out = run("printer", typed=["", "00M00A000000002"], hidden=[CODE])
check("another printer: the old certificate isn't used for it", code == 0 and "certificate" not in tested[-1])

# ---- things that go wrong ----
before = settings()
store.broken = True
code, out = run("printer", typed=["10.0.0.9", SERIAL], hidden=[CODE2])
check("store locked: says so, writes no file instead", code == 1 and "locked" in out and settings() == before)
store.broken, store.forgets = False, True
code, out = run("printer", typed=["10.0.0.9", SERIAL], hidden=[CODE2])
check("store gives back something else: refused", code == 1 and "did not give back" in out and settings() == before)
store.forgets = False
store.kept[ENTRY] = CODE
real_write = cs.write_settings


def stopped(data):
    raise KeyboardInterrupt


def full(data):
    raise cs.SetupError("disk full")


cs.write_settings = full
code, out = run("printer", typed=["10.0.0.9", SERIAL], hidden=[CODE2])
check("settings can't be written: the old code is put back", code == 1 and store.kept == {ENTRY: CODE})
cs.write_settings = stopped
code, out = run("printer", typed=["10.0.0.9", SERIAL], hidden=[CODE2])
check("Ctrl+C while storing: the old code is put back", code == 130 and store.kept == {ENTRY: CODE})
cs.write_settings = real_write
code, out = run("printer", typed=["10.0.0.9", KeyboardInterrupt()])
check("Ctrl+C while asking: nothing changes", code == 130 and store.kept == {ENTRY: CODE} and settings() == before)
del store.kept[ENTRY]
code, out = run("list")
check("list: a missing code is called incomplete", "INCOMPLETE" in out and "missing" in out)
check("load: a missing code gives None", cs.load("printer") is None)
store.kept[ENTRY] = CODE
with open(cs.SETTINGS_PATH, "w") as f:
    f.write("{damaged")
code, out = run("printer", typed=["10.0.0.9", SERIAL], hidden=[CODE2])
check("damaged settings file: refused and left as it is",
      code == 1 and open(cs.SETTINGS_PATH).read() == "{damaged" and store.kept == {ENTRY: CODE})
os.remove(cs.SETTINGS_PATH)

# ---- what you type ----
code, out = run("printer", typed=["bad address!", "10.0.0.5", "a/#", SERIAL], hidden=["has space", "\x16", CODE])
check("wrong answers are asked again", code == 0 and settings()["printer"]["address"] == "10.0.0.5")
check("a wrong code isn't shown", "has space" not in out)
code, out = run("printer", typed=["10.0.0.5", SERIAL], hidden=["a", "b", "c"])
check("three wrong codes: gives up", code == 1 and "3 tries" in out)
code, out = run("printer", CODE)
check("a code on the command line: refused, not repeated, and warned about", code == 2 and CODE not in out and "history" in out)
code, out = run("printer", tty=False)
check("no real window: refused before asking", code == 1 and "window" in out)


def showing(question=""):
    warnings.warn("can't hide", getpass.GetPassWarning)
    return CODE


real_getpass, cs.getpass.getpass = cs.getpass.getpass, showing
try:
    cs.ask_hidden("?")
    refused = False
except cs.SetupError:
    refused = True
cs.getpass.getpass = real_getpass
check("a window that would show the code: refused", refused)

# ---- only addresses on your own network ----
for text in ("192.168.1.50", "10.0.0.5", "172.16.4.4", "169.254.7.7", "printer", "my-printer.local", "p1.fritz.box"):
    check(f"address {text!r} is accepted", cs.home_address(text))
for text in ("192.169.1.50", "8.8.8.8", "172.32.0.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "192.168.1", "192.168.1.500",
             "192.168.1.50:8883", "http://printer", "a b", "-", ""):
    check(f"address {text!r} is refused", not cs.home_address(text))
code, out = run("printer", typed=["192.169.1.50", "192.168.1.50", SERIAL], hidden=[CODE])
check("a mistyped address is asked again, before the code", code == 0 and "home network" in out
      and settings()["printer"]["address"] == "192.168.1.50")
cs.write_settings({"printer": {"address": "192.168.1.50", "serial": SERIAL}})
check("stored without a certificate (so never tested): load refuses it", cs.load("printer") is None)
cs.write_settings({"printer": {"address": "192.169.1.50", "serial": SERIAL, "certificate": CERT}})
check("an internet address stored earlier: load refuses it", cs.load("printer") is None)
code, out = run("list")
check("and list says so", "INCOMPLETE or not valid" in out)
code, out = run("printer", typed=["", "192.168.1.50", ""], hidden=[CODE])
check("and it isn't offered again as the default", code == 0 and settings()["printer"]["address"] == "192.168.1.50")

# ---- the shared rules and the platforms ----
for name in ("", "a b", "x;y", "a\nb", "é"):
    try:
        _base.secret_target(name)
        ok = False
    except SecretStoreError:
        ok = True
    check(f"entry name {name!r} is refused", ok)
for call in (lambda: _base.secret_save("printer", CODE), lambda: _base.secret_read("printer"), lambda: _base.secret_delete("printer")):
    try:
        call()
        ok = False
    except SecretStoreError as e:
        ok = CODE not in str(e)
    check("other operating systems: an error, no fallback to a file", ok)

from platforms import macos                  # imports anywhere; its `security` command is replaced here
keychain, calls = {}, []


def fake_security(cmd, input=None, **kw):
    calls.append((cmd, input))
    words = input.split() if cmd[1] == "-i" else cmd[1:]
    opt = {words[i]: words[i + 1] for i in range(1, len(words) - 1) if words[i] in ("-a", "-s", "-X")}
    entry, reply = (opt["-a"], opt["-s"]), lambda code, out="": types.SimpleNamespace(returncode=code, stdout=out)
    if words[0] == "add-generic-password":
        keychain[entry] = bytes.fromhex(opt["-X"]).decode()
        return reply(0)
    if entry not in keychain:
        return reply(44)
    if words[0] == "delete-generic-password":
        del keychain[entry]
        return reply(0)
    return reply(0, keychain[entry] + "\n")


real_run, macos.subprocess.run = subprocess.run, fake_security
try:
    macos.secret_save("printer:access_code", CODE)
    check("Mac: saved and read back", macos.secret_read("printer:access_code") == CODE)
    check("Mac: the code is never in a command's arguments", all(CODE not in " ".join(c) and CODE.encode().hex() not in " ".join(c)
                                                                 for c, _ in calls))
    check("Mac: only Apple's own security program is used", all(c[0] == "/usr/bin/security" for c, _ in calls))
    check("Mac: deleted, then gone", macos.secret_delete("printer:access_code") is True
          and macos.secret_read("printer:access_code") is None and macos.secret_delete("printer:access_code") is False)
    macos.subprocess.run = lambda cmd, **kw: types.SimpleNamespace(returncode=44 if "find" in cmd[1] else 0, stdout="")
    try:
        macos.secret_save("printer:access_code", CODE)
        ok = False
    except SecretStoreError:
        ok = True
    check("Mac: a save that didn't work is noticed", ok)
finally:
    macos.subprocess.run = real_run

if "--real" in sys.argv:
    name, made_up = "selftest:" + secrets.token_hex(4), secrets.token_urlsafe(16)
    try:
        check(f"real store ({current.SECRET_STORE}): a new name isn't there yet", current.secret_read(name) is None)
        current.secret_save(name, made_up)
        check("real store: saved and read back", current.secret_read(name) == made_up)
        current.secret_save(name, made_up + "~!\"'\\ x")
        check("real store: replaced, special characters too", current.secret_read(name) == made_up + "~!\"'\\ x")
        if sys.platform == "win32":
            listed = subprocess.run(["cmdkey", "/list"], capture_output=True, text=True, errors="replace").stdout
            check("real store: Windows lists the entry, without the code", name in listed and made_up not in listed)
    finally:
        gone = current.secret_delete(name)
    check("real store: deleted, then gone", gone and current.secret_read(name) is None and current.secret_delete(name) is False)

# ---- nothing leaked, in anything printed or written above ----
files = "".join(open(os.path.join(d, n), errors="replace").read() for d, _dirs, names in os.walk(tmp) for n in names)
check("no code in anything the tool printed", not any(c in text for c in (CODE, CODE2) for text in seen))
check("no code in any file it wrote", files and not any(c in files for c in (CODE, CODE2)))

shutil.rmtree(tmp, ignore_errors=True)       # only the temporary folder this test made
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
