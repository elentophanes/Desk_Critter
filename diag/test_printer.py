# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for tools/critter_printer.py with a fake printer on this computer (127.0.0.1). No real printer is
contacted and nothing leaves the computer.

    py diag\\test_printer.py          (macOS: python3 diag/test_printer.py)

The fake printer records everything it receives, so the tests can prove that the access code is only sent
after the checks, and that nothing but login, "send me your status" and sign-off is ever sent.
The encrypted connection itself is tested with a throw-away certificate if the openssl program is found
(it comes with Git for Windows); otherwise that part is skipped, and it says so.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "tools"), REPO]
import critter_printer as cp

SERIAL, CODE = "00M00A000000001", "Zq7!made-up"
TOPIC = f"device/{SERIAL}/report"
results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{detail}]" if detail and not cond else ""))


def publish(data, topic=TOPIC, qos=0):
    body = data if isinstance(data, bytes) else json.dumps(data).encode()
    return cp.packet(cp.PUBLISH | qos << 1, cp.text_field(topic) + (b"\0\x07" if qos else b"") + body)


def split(data):
    """What the printer received, as a list of (kind, body)."""
    reader = cp.Printer.__new__(cp.Printer)
    reader.buffer, found = bytearray(data), []
    while True:
        got = reader.take()
        if not got:
            return found
        found.append(got)


class FakePrinter(threading.Thread):
    """Answers one connection: `login` after the login, `reports` after the request for status."""

    def __init__(self, login=b"\x20\x02\0\0", accept=b"\x90\x03\0\x01\0", reports=(publish({"print": {"gcode_state": "IDLE"}}),),
                 hang_up=None, tls=None, full=(), pong=b"\xD0\0"):
        super().__init__(daemon=True)
        self.login, self.accept, self.reports, self.hang_up, self.tls = login, accept, reports, hang_up, tls
        self.received, self.full, self.pong = b"", full, pong
        self.server = socket.create_server(("127.0.0.1", 0))
        self.server.settimeout(10)
        cp.PORT = self.server.getsockname()[1]
        self.start()

    def run(self):
        try:
            conn, _ = self.server.accept()
            self.conn = conn
            conn.settimeout(10)
            if self.tls:
                conn = self.tls.wrap_socket(conn, server_side=True)
            with conn:
                answered = 0
                while True:
                    data = conn.recv(4096)
                    if not data:
                        if self.hang_up == "never":
                            time.sleep(3)
                        return
                    self.received += data
                    for kind, _body in split(self.received)[answered:]:
                        answered += 1
                        if kind == cp.CONNECT:
                            if self.hang_up == "login":
                                return
                            conn.sendall(self.login)
                        elif kind == cp.SUBSCRIBE:
                            conn.sendall(self.accept)
                            for part in self.reports:
                                conn.sendall(part)
                            if self.hang_up == "status":
                                return
                        elif kind == cp.PUBLISH:             # asked for the full status
                            for part in self.full:
                                conn.sendall(part)
                            if self.hang_up == "full":
                                return
                        elif kind == cp.PINGREQ:
                            conn.sendall(self.pong)
        except (OSError, cp.PrinterError):       # hung up, or it wasn't what this printer understands
            pass
        finally:
            self.server.close()

    def heard(self):
        self.join(10)
        return self.received


class Plain:
    """Stands in for the encrypted connection: a normal one that shows a made-up certificate."""

    def __init__(self, sock, certificate):
        self.sock, self.certificate = sock, certificate

    def getpeercert(self, _binary):
        return self.certificate

    def __getattr__(self, name):
        return getattr(self.sock, name)


CERTIFICATE = b"made-up certificate for " + SERIAL.encode()
shown = [CERTIFICATE]
real_secure = cp.secure
cp.secure = lambda sock: Plain(sock, shown[0])
cp.CONNECT_SECONDS, cp.REPORT_SECONDS, cp.QUICK_SECONDS = 1.0, 1.0, 0.2


def attempt(printer, **changes):
    """(result or None, error text, what the printer heard)"""
    details = {"address": "127.0.0.1", "serial": SERIAL, "access_code": CODE, **changes}
    try:
        result, error = cp.check(details), ""
    except cp.PrinterError as e:
        result, error = None, f"{type(e).__name__}: {e}"
    errors.append(error)
    return result, error, printer.heard() if printer else b""


errors = []

# ---- it works, and only reads ----
result, error, heard = attempt(FakePrinter())
sent = split(heard)
check("login and one report: it works", result and len(result["certificate"]) == 64, error)
check("sent exactly: login, request for status, sign-off", [k for k, _ in sent] == [cp.CONNECT, cp.SUBSCRIBE, cp.DISCONNECT], sent)
check("the login has the name and the code", sent and cp.text_field("bblp") + cp.text_field(CODE) in sent[0][1])
check("it asks for this printer's own reports only", len(sent) > 1 and sent[1][1] == b"\0\x01" + cp.text_field(TOPIC) + b"\0")
fingerprint = result and result["certificate"]
result, error, heard = attempt(FakePrinter(), certificate=fingerprint)
check("the remembered certificate: works again", result == {"certificate": fingerprint}, error)
result, error, heard = attempt(FakePrinter(), serial=SERIAL.lower())
check("serial number typed in small letters: works", bool(result), error)
big = publish({"print": {"x": "y" * 200000}})
result, error, heard = attempt(FakePrinter(reports=[big[:7], big[7:90000], big[90000:]]))
check("a big report in pieces: works", bool(result), error)
result, error, heard = attempt(FakePrinter(reports=[publish(b"not json"), publish({"a": 1}, "device/other/report"), publish([1]),
                                                   publish({"print": {}}, qos=1)]))
check("nonsense and other topics are skipped", bool(result), error)

# ---- the code is not sent ----
result, error, heard = attempt(FakePrinter(), certificate="0" * 64)
check("another certificate than remembered: refused, nothing sent", "CertificateChanged" in error and heard == b"", (error, heard))
shown[0] = b"some other device"
result, error, heard = attempt(FakePrinter())
check("the certificate is for another device: refused, nothing sent", "isn't the printer" in error and heard == b"", (error, heard))
shown[0] = None
result, error, heard = attempt(FakePrinter())
check("no certificate: refused, nothing sent", "isn't the printer" in error and heard == b"", (error, heard))
shown[0] = CERTIFICATE
real_lookup = socket.getaddrinfo
for answer, name in ((["8.8.8.8"], "an internet address"), (["192.168.1.5", "8.8.8.8"], "home and internet addresses")):
    cp.socket.getaddrinfo = lambda *a, **k: [(2, 1, 6, "", (ip, 1)) for ip in answer]
    result, error, heard = attempt(None, address="my-printer")
    check(f"a name that leads to {name}: refused", "outside your home network" in error, error)


def unknown(*a, **k):
    raise socket.gaierror("not found")


cp.socket.getaddrinfo = unknown
result, error, heard = attempt(None, address="my-printer")
check("an unknown name: says so", "no device called my-printer" in error, error)
cp.socket.getaddrinfo = real_lookup

# ---- the printer says no, or nothing ----
for reason in (4, 5):
    result, error, heard = attempt(FakePrinter(login=bytes([0x20, 2, 0, reason])))
    check(f"wrong code (reason {reason}): says so", "refused the access code" in error, error)
    check("and it doesn't try again", [k for k, _ in split(heard)] == [cp.CONNECT, cp.DISCONNECT], split(heard))
result, error, heard = attempt(FakePrinter(login=b"\x20\x02\0\x03"))
check("another refusal: gives the reason", "reason 3" in error, error)
result, error, heard = attempt(FakePrinter(hang_up="login"))
check("it hangs up at login: says so", "closed the connection at login" in error, error)
result, error, heard = attempt(FakePrinter(accept=b"\x90\x03\0\x01\x80"))
check("it refuses to send its status: says so", "refused to send its status" in error, error)
result, error, heard = attempt(FakePrinter(reports=[]))
check("no status at all: says so, and signs off", "sent no status" in error and split(heard)[-1][0] == cp.DISCONNECT, error)
result, error, heard = attempt(FakePrinter(reports=[], hang_up="status"))
check("it hangs up while we wait: says so", "closed the connection" in error, error)
result, error, heard = attempt(FakePrinter(login=b""))
check("no answer to the login: gives up", "doesn't answer like a printer" in error, error)
result, error, heard = attempt(FakePrinter(login=b"\x20\xff\xff\xff\xff\xff"))
check("nonsense instead of an answer: gives up", "doesn't answer like a printer" in error, error)
result, error, heard = attempt(FakePrinter(login=b"\x30\xff\xff\xff\x7f"))
check("a packet that claims to be huge: refused", "far more than" in error, error)

with socket.create_server(("127.0.0.1", 0)) as s:
    cp.PORT = s.getsockname()[1]
result, error, heard = attempt(None)
check("nothing listens there: says so", "refuses the connection" in error or "no answer" in error, error)
real_connect = socket.create_connection


connects = []                                # when a connection was tried


def silent_first(times, problem=socket.timeout):
    """A printer that doesn't answer the first few connections."""
    connects.clear()

    def connect(*a, **k):
        connects.append(time.monotonic())
        if len(connects) <= times:
            raise problem("made up")
        return real_connect(*a, **k)

    cp.socket.create_connection = connect


silent_first(99)
result, error, heard = attempt(None)
check("printer off: says so", "NoAnswer: no answer from 127.0.0.1" in error, error)
check("and that too many programs may be connected", "close extra Bambu Studio windows" in error, error)
check("after two attempts, no more, with a moment in between", len(connects) == 2 and .9 * cp.QUICK_SECONDS <= connects[1] - connects[0], connects)
silent_first(1)
result, error, heard = attempt(FakePrinter())
check("no answer at first, but the second time: it works", bool(result) and len(connects) == 2, (error, connects))
check("and it logs in only once", [k for k, _ in split(heard)] == [cp.CONNECT, cp.SUBSCRIBE, cp.DISCONNECT], split(heard))
silent_first(99, ConnectionRefusedError)
result, error, heard = attempt(None)
check("a refused connection: no second attempt", "refuses the connection" in error and len(connects) == 1, (error, connects))
cp.socket.create_connection = real_connect

# ---- reading a report ----
full = {"print": {"gcode_state": "RUNNING", "layer_num": 12, "total_layer_num": 200, "mc_percent": "45", "mc_remaining_time": 23,
                  "print_error": 0, "stg_cur": 0, "subtask_name": "secret project"}}
check("a report becomes a status", cp.read_status(full) == {"state": "RUNNING", "layer": 12, "layers": 200, "percent": 45,
                                                            "minutes": 23, "error": 0, "step": 0}, cp.read_status(full))
check("the name of the print isn't kept", "secret" not in str(cp.read_status(full)))
odd = {"print": {"gcode_state": "A\tB\n" + "x" * 99, "layer_num": True, "mc_percent": None, "print_error": [1], "stg_cur": "9" * 50}}
check("odd values are left out", cp.read_status(odd) == {}, cp.read_status(odd))
check("no print part: nothing", cp.read_status({"info": 1}) == {} and cp.read_status({"print": 3}) == {})

# ---- the filament ----
def spool(place, colour="9D2235FF", kind="PLA", **more):
    return {"id": str(place), "tray_color": colour, "tray_type": kind, "remain": -1, "tag_uid": "secret1", "tray_uuid": "secret2", **more}


def ams(now=None, *units, **more):
    """A report: the slot in use, then (number, spools) for every AMS."""
    box = {"ams": [{"id": str(number), "chip_id": "secret3", "tray": trays} for number, trays in units]} if units else {}
    return {"print": {"ams": {**box, **({"tray_now": now} if now is not None else {})}, **more}}


four = [spool(0, "000000FF"), spool(1), spool(2, "FFFFFFFF"), spool(3, "00ae42ff")]
status = cp.read_status(ams("1", (0, four)))
check("one AMS: the slot in use and the four colours", status == {"slot": 1, "filaments": {0: "#000000", 1: "#9D2235", 2: "#FFFFFF", 3: "#00AE42"}}, status)
check("the spool's own IDs aren't kept", "secret" not in str(status))
status = cp.read_status(ams(6, (0, four), (1, [spool(2, "112233FF")]), (128, [spool(0, "445566FF")])))
check("more than one AMS: numbered as in tray_now", status["slot"] == 6 and status["filaments"][6] == "#112233" and status["filaments"][128] == "#445566", status)
outside = cp.read_status(ams("254", vt_tray=spool(254, "0A2CA5FF")))
check("the spool outside the AMS", outside == {"slot": cp.OUTSIDE, "filaments": {cp.OUTSIDE: "#0A2CA5"}}, outside)
check("without a type it is unknown", cp.read_status(ams("254", vt_tray=spool(254, "00000000", ""))) == {"slot": 254, "filaments": {254: ""}})
check("an empty slot, which has only its number: nothing", cp.read_status(ams("255", (0, [{"id": "0"}]))) == {"slot": cp.NO_SLOT})
for colour in ("", "9D2235", "9D2235FF0", "GG2235FF", "#9D2235F", "9D223500", 12345678, [], True, "9D2235FF\n", "٣٣٣٣٣٣FF"):
    check(f"an odd colour ({ascii(colour)}) is unknown", cp.read_status(ams("0", (0, [spool(0, colour)])))["filaments"] == {0: ""})
for odd_ams in (None, [], "x", 3, {}, {"tray_now": None}, {"tray_now": True}, {"tray_now": "A2"}, {"ams": None}, {"ams": {}}, {"ams": [None, 3, {}]}, {"ams": [{"id": "0"}]},
                {"ams": [{"id": "0", "tray": {}}]}, {"ams": [{"id": "0", "tray": [None, "x", {}]}]}, {"ams": [{"id": "x", "tray": four}]}, {"ams": [{"tray": four}]},
                {"ams": [{"id": "9", "tray": four}]}, {"ams": [{"id": "-1", "tray": four}]}, {"ams": [{"id": "0", "tray": [spool(7)]}]}, {"ams": [{"id": "128", "tray": [spool(1)]}]}):
    check(f"an odd AMS ({str(odd_ams)[:40]}): nothing, and no error", cp.read_status({"print": {"ams": odd_ams}}) == {}, cp.read_status({"print": {"ams": odd_ams}}))
check("an odd outside spool: nothing", cp.read_status({"print": {"vt_tray": [1]}}) == {})
both = cp.merged(cp.read_status(ams("1", (0, four))), cp.read_status(ams(None, (0, [spool(2, "123456FF")]))))
check("a report with one spool changes only that one", both == {"slot": 1, "filaments": {0: "#000000", 1: "#9D2235", 2: "#123456", 3: "#00AE42"}}, both)
check("a report without spools keeps them all", cp.merged(both, {"percent": 3}) == {**both, "percent": 3})


def filament_ticks(*reports, watcher=None):
    """The colour in the progress after each report; None for a lost connection, after which the status starts afresh."""
    w, status, out = watcher or cp.Watcher(), {}, []
    for at, report in enumerate(reports):
        if report is None:
            status = {}
            w.step("lost", "gone", 10 * at)
            continue
        w.step("connected", None, 10 * at)
        status = cp.merged(status, cp.read_status(report))
        w.step("status", dict(status), 10 * at)
        found = re.search("filament (#[0-9A-F]{6})", w.progress())
        out.append(found[1] if found else "")
    return out


def run_report(now=None, *units, state="RUNNING", **more):
    report = ams(now, *units, **more)
    report["print"].update(gcode_state=state, mc_percent=50, stg_cur=0)
    return report


full_ams = (0, four)
check("no AMS: no colour", filament_ticks({"print": {"gcode_state": "RUNNING", "mc_percent": 50}}) == [""])
check("no slot in use yet: no colour", filament_ticks(run_report("255", full_ams)) == [""])
got = filament_ticks(run_report("1", full_ams), run_report("255"), run_report("3"), run_report("3", (0, [spool(3, "", "")])))
check("another filament: the last colour until the new one is in use; then unknown if the printer says so", got == ["#9D2235", "#9D2235", "#00AE42", ""], got)
got = filament_ticks(run_report("1", full_ams), run_report("6"), run_report("6", (1, [spool(2, "112233FF")])))
check("a slot we know nothing about: not the old colour", got == ["#9D2235", "", "#112233"], got)
got = filament_ticks(run_report("1", full_ams), None, run_report("1"), run_report("255"), run_report("2"), run_report(None, full_ams))
check("after a lost connection the colours can come later: the same slot keeps its colour", got == ["#9D2235", "#9D2235", "#9D2235", "", "#FFFFFF"], got)
got = filament_ticks(run_report("1", full_ams), run_report("1", state="FINISH"), run_report("255"), run_report("2"))
check("the next print doesn't start in the colour of the last one", got == ["#9D2235", "", "", "#FFFFFF"], got)
got = filament_ticks(run_report("1", full_ams), run_report("255", state="PAUSE"), run_report("255"))
check("a pause keeps the colour", got[0] == got[2] == "#9D2235", got)
w = cp.Watcher()
w.step("connected", None, 0)
told = [(at, text) for at in range(0, 21) for kind, text in w.step("status", cp.merged(cp.read_status(run_report("1" if at < 7 else "3", full_ams)), {"hot": True}), at) if kind == "tick"]
check("the critter is told when the colour changes, not more often", told == [(5, "50%, printing, filament #9D2235, bed hot"), (10, "50%, printing, filament #00AE42, bed hot")], told)

line = cp.describe({"state": "RUNNING", "percent": 35, "layer": 0, "layers": 3, "minutes": 10, "error": 0, "step": 1})
check("a line ends with what the printer is doing", line == "RUNNING  35%  layer 0 of 3  10 min left  (bed levelling)", line)
line = cp.describe({"state": "PAUSE", "error": 0x03008001, "step": 6})
check("a pause gives the error and the reason", line == "PAUSE  error 0300-8001  (paused: filament ran out)", line)
check("an unknown step is shown as a number", cp.step_text({"state": "RUNNING", "step": 999}) == "step 999")
check("no step while idle or finished", not any(cp.step_text(s) for s in (
    {"state": "IDLE", "step": 255}, {"state": "FINISH", "step": 0}, {"state": "RUNNING", "step": -1}, {"state": "RUNNING"})))

# ---- staying connected ----
cp.PULSE, cp.PING_SECONDS, cp.SILENCE_SECONDS, cp.RETRY_FIRST, cp.RETRY_MAX = 0.03, 0.1, 0.5, 0.1, 0.4
DETAILS = {"address": "127.0.0.1", "serial": SERIAL, "access_code": CODE, "certificate": fingerprint}


def events_until(following, wanted, seconds=8):
    """The events up to and including the wanted kind, without the idle ones."""
    found, end = [], time.monotonic() + seconds
    for event in following:
        if event[0] != "idle":
            found.append(event)
        if event[0] == wanted:
            return found
        if time.monotonic() > end:
            break
    return found + ["TOO LATE"]


ask = (cp.PUBLISH, cp.text_field(f"device/{SERIAL}/request") + cp.FULL_STATUS)
first = FakePrinter(reports=(), full=[publish(full)])
following = cp.follow(DETAILS)
got = events_until(following, "status")
check("connected, then the full status", [e[0] for e in got] == ["connected", "status"] and got[1][1]["layer"] == 12, got)
end = time.monotonic() + 0.8
quiet = []
while time.monotonic() < end:
    quiet.append(next(following)[0])
check("nothing new: only idle, so the caller stays in control", set(quiet) == {"idle"} and len(quiet) > 10, set(quiet))
following.close()
sent = split(first.heard())
check("stays connected longer than the silence limit, with signs of life", [k for k, _ in sent].count(cp.PINGREQ) >= 3, sent)
check("stopping signs off", sent[-1] == (cp.DISCONNECT, b""), sent[-1])
check("asks for the full status once", sent.count(ask) == 1)
check("and that is the only thing it ever publishes", [s for s in sent if s[0] & 0xF0 == cp.PUBLISH] == [ask])

parts = [publish({"print": {"mc_percent": 46}}), publish({"print": {"mc_percent": 46}}), publish({"print": {"gcode_state": "PAUSE"}})]
fake = FakePrinter(reports=(), full=[publish(full), *parts])
following = cp.follow(DETAILS)
got = [events_until(following, "status")[-1] for _ in range(3)]
check("later reports only say what changed: the rest is kept", got[-1][1] == {**cp.read_status(full), "percent": 46, "state": "PAUSE"}, got)
following.close()
fake.heard()

parts = [publish(run_report("1", full_ams)), publish(ams("255")), publish(ams(None, (0, [spool(3, "112233FF")]))), publish(ams("3"))]
fake = FakePrinter(full=parts, reports=())
following = cp.follow(DETAILS)
got = [events_until(following, "status")[-1][1] for _ in range(4)]
check("the same for the filament, over the connection", [s["slot"] for s in got] == [1, 255, 255, 3] and got[-1]["filaments"] == {0: "#000000", 1: "#9D2235", 2: "#FFFFFF", 3: "#112233"}, got)
following.close()
check("and nothing more is asked for it", [s for s in split(fake.heard()) if s[0] & 0xF0 == cp.PUBLISH] == [ask])

fake = FakePrinter(reports=[publish({"print": {"mc_percent": 5}})], full=())
following = cp.follow(DETAILS)
got = [next(following) for _ in range(8)]
check("no status is given before the state is known", {e[0] for e in got} == {"connected", "idle"}, got)
following.close()
fake.heard()

flood, signed_off = [publish(full)] + [publish({"print": {"x": "y" * 20000}})] * 10, 0
for _ in range(20):
    fake = FakePrinter(full=flood, reports=())
    following = cp.follow(DETAILS)
    events_until(following, "status")
    following.close()                        # with most of what the printer sent still unread
    signed_off += split(fake.heard())[-1] == (cp.DISCONNECT, b"")
check("the sign-off arrives even if the printer is still sending (20 times)", signed_off == 20, signed_off)

slowest = 0
for _ in range(3):
    fake = FakePrinter(reports=(), full=[publish(full)], hang_up="never")
    following = cp.follow(DETAILS)
    events_until(following, "status")
    start = time.monotonic()
    following.close()
    slowest = max(slowest, time.monotonic() - start)
check("stopping is quick, also if the printer doesn't hang up", slowest < 1, slowest)
check("and the sign-off still arrives", split(fake.received)[-1] == (cp.DISCONNECT, b""))

# ---- losing the connection ----
first = FakePrinter(reports=(), full=[publish(full)], hang_up="full")
following = cp.follow(DETAILS)
got = events_until(following, "lost")
check("the printer goes away: said once", [e[0] for e in got] == ["connected", "status", "lost"], got)
second = FakePrinter(reports=[publish({"print": {"gcode_state": "FINISH"}})])
got = events_until(following, "status")
check("it comes back: connected again, by itself", [e[0] for e in got] == ["connected", "status"], got)
check("and nothing old is mixed in", got[-1][1] == {"state": "FINISH"}, got[-1])
following.close()
check("the full status isn't asked again within 5 minutes", ask in split(first.heard()) and ask not in split(second.heard()))

cp.FULL_EVERY = 0.3
first = FakePrinter(reports=(), full=[publish(full)], hang_up="full")
following = cp.follow(DETAILS)
events_until(following, "lost")
second = FakePrinter(reports=(), full=[publish(full)])
got = events_until(following, "status")
check("when the 5 minutes are over, it is", got[-1][0] == "status", got)
following.close()
check("once", split(second.heard()).count(ask) == 1)
cp.FULL_EVERY = 300

fake = FakePrinter(reports=(), full=[publish(full)], pong=b"")
got = events_until(cp.follow(DETAILS), "lost")
check("the printer goes silent without hanging up: noticed", "stopped answering" in str(got[-1]), got)
fake.heard()

tries, real_printer = [], cp.Printer


def off(details):
    tries.append(time.monotonic())
    raise cp.PrinterError("no answer")


cp.Printer = off
following, found, end = cp.follow(DETAILS), [], time.monotonic() + 2.0
while time.monotonic() < end:
    found.append(next(following))
gaps = [b - a for a, b in zip(tries, tries[1:])]
check("printer off: said once, however often it tries", [e for e in found if e[0] == "lost"] == [("lost", "no answer")])
check("it waits longer each time, up to the limit", len(gaps) >= 3 and gaps[0] < 0.25 and gaps[0] < gaps[1] and gaps[2] > 0.35
      and max(gaps) < 0.7, gaps)
following.close()
for wrong in (cp.NeedsSetup("wrong code"), cp.CertificateChanged("another certificate")):
    tries.clear()

    def refuse(details, wrong=wrong):
        tries.append(1)
        raise wrong

    cp.Printer = refuse
    try:
        list(cp.follow(DETAILS))
        stopped = False
    except cp.NeedsSetup:
        stopped = True
    check(f"{wrong}: stops at once, no second try", stopped and len(tries) == 1)
cp.Printer = real_printer

# ---- no answer at all: one quick second attempt ----
cp.QUICK_SECONDS, cp.RETRY_FIRST, cp.RETRY_MAX = 0.2, 0.8, 1.6
silent_first(1)
fake = FakePrinter(reports=(), full=[publish(full)])
following = cp.follow(DETAILS)
got = events_until(following, "status")
check("the second attempt works: connected soon, and no word about a lost connection", [e[0] for e in got] == ["connected", "status"]
      and len(connects) == 2 and .15 < connects[1] - connects[0] < .7, (got, connects))
following.close()
fake.heard()

silent_first(99)
following, found, end = cp.follow(DETAILS), [], 3.4 + time.monotonic()
while time.monotonic() < end:
    kind, value = next(following)
    if kind == "lost":
        found.append((len(connects), value))
gaps = [b - a for a, b in zip(connects, connects[1:])]
check("both attempts fail: said once, after the second", len(found) == 1 and found[0][0] == 2 and "Bambu Studio" in found[0][1], found)
check("only one is quick, then the usual waits", len(gaps) >= 3 and gaps[0] < .7 and .75 < gaps[1] < 1.4 and gaps[2] > 1.5, gaps)
following.close()

first = FakePrinter(reports=(), full=[publish(full)], hang_up="full")
silent_first(0)
following = cp.follow(DETAILS)
events_until(following, "lost")
silent_first(1)
second = FakePrinter(reports=[publish(full)])
got = events_until(following, "status")
check("the next outage has its own quick attempt", [e[0] for e in got] == ["connected", "status"] and connects[1] - connects[0] < .7, (got, connects))
following.close()
first.heard(), second.heard()

silent_first(99, ConnectionRefusedError)
following, end = cp.follow(DETAILS), time.monotonic() + .6
got = [next(following) for _ in range(3)]
while time.monotonic() < end:
    next(following)
check("refused: said at once, no quick attempt", got[0][0] == "lost" and len(connects) == 1, (got, connects))
following.close()

cp.QUICK_SECONDS = 5
silent_first(99)
following = cp.follow(DETAILS)
got, start = [next(following)[0] for _ in range(5)], time.monotonic()
following.close()
check("it can be stopped while it waits for the second attempt", got == ["idle"] * 5 and len(connects) == 1 and time.monotonic() - start < .5, (got, connects))
cp.socket.create_connection = real_connect
cp.QUICK_SECONDS, cp.RETRY_FIRST, cp.RETRY_MAX = 0.2, 0.1, 0.4
try:
    next(cp.follow({**DETAILS, "certificate": ""}))
    stopped = False
except cp.NeedsSetup:
    stopped = True
check("without a remembered certificate it doesn't even connect", stopped)
cp.CONNECT_SECONDS, cp.REPORT_SECONDS = 1.0, 1.0

# ---- telling the critter ----
def replay(*events, watcher=None):
    """Feed (time, state or event, other fields) to a Watcher; returns it and the signals, without the ticks."""
    w, told = watcher or cp.Watcher(), []
    if not watcher:
        w.step("connected", None, events[0][0])
    for at, what, *more in events:
        event = (what, None) if what in ("idle", "lost", "connected") else ("status", {"state": what, **(more[0] if more else {})})
        told += w.step(*event, at)
    return w, [t for t in told if t[0] != "tick"]


w = cp.Watcher()
told = [w.step(kind, "x", at) for at, kind in enumerate(("lost", "idle", "lost", "connected", "idle", "connected", "lost"))]
check("the connection: told when it changes, quietly", told == [[("tick", cp.OFFLINE)], [], [], [("tick", cp.ONLINE)], [], [], [("tick", cp.OFFLINE)]], told)
beds = [cp.read_status({"print": {"bed_temper": t}}) for t in (54.97, 40, 39.96, 35, 34.9)]
check("the bed: how warm, and whether that is hot or cool", [(b["bed"], b["hot"], b["cool"]) for b in beds]
      == [(55, True, False), (40, True, False), (40, False, False), (35, False, False), (34.9, False, True)], beds)
check("nonsense instead of a temperature is ignored",
      not any(cp.read_status({"print": {"bed_temper": t}}) for t in ("60", None, True, [], float("nan"), float("inf"), -float("inf"), 1e9)))
w = cp.Watcher()
w.step("connected", None, 0)
print_run = [w.step("status", {"state": state, "percent": percent, "step": 0, "hot": hot}, at)
             for at, state, percent, hot in ((0, "RUNNING", 50, True), (9, "RUNNING", 60, True), (20, "FINISH", 100, True), (30, "FINISH", 100, True),
                                             (900, "FINISH", 100, False), (999, "FINISH", 100, False))]
check("a hot bed is passed on, and after the print once that it has cooled down", print_run == [[("busy", "printing")], [("tick", "60%, printing, bed hot")],
      [("done", "Finished")], [], [("tick", cp.COOLED)], []], print_run)


def ticks(*events):
    """(time, state, hot) -> (time, text) of every tick."""
    w, out = cp.Watcher(), []
    w.step("connected", None, 0)
    for at, state, hot in events:
        out += [(at, text) for kind, text in w.step("status", {"state": state, "percent": 50, "hot": hot}, at) if kind == "tick"]
    return w, out


w, told = ticks((0, "IDLE", False), (5, "IDLE", True), (30, "IDLE", True), (65, "IDLE", True), (70, "IDLE", False), (80, "IDLE", False))
check("a hot bed without a print: told at once, again every minute, and once that it cooled down",
      told == [(5, cp.BED_HOT), (65, cp.BED_HOT), (70, cp.COOLED)], told)
w, told = ticks((0, "RUNNING", True), (9, "RUNNING", True), (20, "IDLE", True), (80, "IDLE", True), (400, "IDLE", False))
check("also after a cancelled print", told == [(9, "50%, bed hot"), (80, cp.BED_HOT), (400, cp.COOLED)], told)
w, told = ticks((0, "FINISH", True))
check("we stop watching: the critter doesn't go on showing a hot bed", w.stop() == [("tick", cp.COOLED)] and cp.Watcher().stop() == [])
w.step("lost", "gone", 10)
check("no connection: we don't know, so we don't say it is hot", w.step("idle", None, 500) == [])


def cooling(*events):
    """(time, state, bed temperature, or None for a lost connection) -> (time, kind, text) of what is told, without the hot bed."""
    w, out = cp.Watcher(), []
    w.step("connected", None, 0)
    for at, state, bed in events:
        if bed is None:
            told = w.step("lost", "gone", at) + w.step("idle", None, at)
        else:
            told = w.step("connected", None, at)
            told += w.step("status", {"state": state, **cp.read_status({"print": {"bed_temper": bed}})}, at)
        out += [(at, *t) for t in told if t[0] == "done" or t[1].startswith(cp.COOLED)]
    return out


told = cooling((0, "RUNNING", 55), (20, "FINISH", 55), (300, "FINISH", 39.9), (301, "FINISH", 39.8), (600, "FINISH", 35), (700, "FINISH", 34.9), (800, "FINISH", 30))
check("after a print: first cooled down, then once that it is ready to remove",
      told == [(20, "done", "Finished"), (300, "tick", cp.COOLED + ", 39.9 °C"), (700, "done", cp.REMOVE)], told)
told = cooling((0, "RUNNING", 55), (20, "FINISH", 55), (30, "IDLE", 50), (700, "IDLE", 39), (900, "IDLE", 34))
check("also if the printer goes from FINISH to IDLE", told[-1] == (900, "done", cp.REMOVE), told)
told = cooling((0, "RUNNING", 55), (20, "FINISH", 55), (30, "", None), (900, "FINISH", 25), (901, "FINISH", 25), (902, "FINISH", 25))
check("cooled down while the connection was lost: told afterwards, once", told[1:] == [(900, "tick", cp.COOLED + ", 25.0 °C"), (901, "done", cp.REMOVE)], told)
w = cp.Watcher()
w.step("connected", None, 0)
told = [(at, text) for at in range(0, 121) for kind, text in w.step("status", {"state": "RUNNING", "percent": 35, "step": 0,
        **cp.read_status({"print": {"bed_temper": 55 + at % 7 / 10}})}, at) if kind == "tick"]
check("the temperature is in the log during a print, but a change of it alone gives no extra lines",
      [at for at, _ in told] == [5, 65] and all(re.fullmatch("35%, printing, bed hot, 55[.][0-9] °C", text) for _, text in told), told)
for name, events in {"preheating without a print": ((0, "IDLE", 50), (9, "IDLE", 39), (99, "IDLE", 30), (100, "IDLE", 30)),
                     "a cancelled print": ((0, "RUNNING", 55), (9, "IDLE", 55), (99, "IDLE", 30), (100, "IDLE", 30)),
                     "already finished when we start": ((0, "FINISH", 50), (99, "FINISH", 30), (100, "FINISH", 30))}.items():
    check(f"{name}: nothing to remove", not [t for t in cooling(*events) if t[1] == "done"], cooling(*events))
told = cooling((0, "RUNNING", 25), (20, "FINISH", 25), (30, "FINISH", 25))
check("printed on a cold bed: only finished", told == [(20, "done", "Finished")], told)
told = cooling((0, "RUNNING", 55), (20, "FINISH", 55), (30, "RUNNING", 50), (40, "RUNNING", 30), (50, "IDLE", 30), (60, "IDLE", 30))
check("the next print has started: the old one is gone", [t for t in told if t[1] == "done"] == [(20, "done", "Finished")], told)
w, told = replay((0, "RUNNING", {"percent": 97, "step": 0, "layer": 3, "layers": 3}), (2, "RUNNING", {"percent": 97, "step": 255}),
                 (8, "RUNNING", {"percent": 98, "step": 255, "minutes": 0}))
check("the end of a real print: still working at 98% with no step and no time left", told == [("busy", "printing")] and w.phase == "working", told)
_, told = replay((47, "FINISH", {"percent": 100}), (48, "FINISH", {"percent": 100, "step": 255}), watcher=w)
check("FINISH: finished, once", told == [("done", "Finished")], told)
_, told = replay((60, "PREPARE"), (70, "RUNNING"), watcher=w)
check("the next print: working again, once", told == [("busy", "printing")], told)
for state in ("FINISH", "FAILED", "IDLE", "OFFLINE"):
    check(f"already {state} when we start: not news", replay((0, state), (99, "idle"))[1] == [])
w = cp.Watcher()
w.step("connected", None, 0)
told = [t for second in range(0, 301) for t in w.step("status" if not second else "idle", {"state": "RUNNING"}, second)]
check("a sign of life every minute while printing", [k for k, _ in told] == ["busy"] + ["tick"] * 5, told)
w.step("lost", "gone", 301)
check("but none without a connection: we don't know", not [t for s in range(302, 900) for t in w.step("idle", None, s)])
_, told = replay((900, "connected"), (901, "FINISH"), watcher=w)
check("finished while we were away: still told", told == [("done", "Finished")], told)

w = cp.Watcher()
w.step("connected", None, 0)
told = []
for second, state, percent in [(0, "PREPARE", 100), (15, "PREPARE", 100), (17, "RUNNING", 0), (18, "RUNNING", 1), (19, "RUNNING", 2), (30, "RUNNING", 3)]:
    told += [(second, *t) for t in w.step("status", {"state": state, "percent": percent}, second)]
check("the progress: not while preparing (that is the old print's), then when it changes, at most every 5 seconds",
      told == [(0, "busy", "printing"), (17, "tick", "0%"), (30, "tick", "3%")], told)
check("and again after a minute, in case the critter was restarted", w.step("idle", None, 89) == [] and w.step("idle", None, 90) == [("tick", "3%")])

texts = []
for more in ({"layer": 0, "layers": 5, "step": 54}, {"layer": 2, "layers": 5, "step": 0}, {"layer": 2, "layers": 5, "step": 14}, {"layer": 9, "layers": 5}, {"layers": 0}):
    w = cp.Watcher()
    w.step("status", {"state": "RUNNING", "percent": 7, **more}, 0)
    texts.append(w.progress())
check("the critter is told the layers and what the printer does", texts == ["7% layer 0 of 5, heating", "7% layer 2 of 5, printing", "7% layer 2 of 5", "7%", "7%"], texts)
import critter_signals                                                  # noqa: E402
w.step("status", cp.read_status(run_report("1", full_ams)), 0)
texts.append(w.progress())
check("and understands all of that", texts[-1].endswith("filament #9D2235") and all(critter_signals.Job.TEXT.fullmatch(t) for t in texts), texts)

w, told = replay((0, "RUNNING"), (10, "PAUSE", {"step": 0, "layer": 12, "layers": 200}),
                 (11, "PAUSE", {"step": 6, "error": 0x03008001, "layer": 12, "layers": 200}), (12, "idle"))
check("a pause waits a moment for the reason", told == [("busy", "printing")], told)
_, told = replay((13, "idle"), (14, "idle"), (500, "idle"), watcher=w)
check("then one alert, with the reason", told == [("help", "Paused at layer 12 of 200: filament ran out (0300-8001)")], told)
_, told = replay((600, "lost"), (700, "connected"), (701, "PAUSE"), (710, "idle"), watcher=w)
check("the same pause after a lost connection: no second alert", told == [], told)
_, told = replay((720, "RUNNING"), (730, "PAUSE", {"step": 16}), (740, "idle"), watcher=w)
check("resumed and paused again: a new alert", told == [("busy", "resumed"), ("help", "Paused: by the user")], told)
check("stopping then leaves the alert", w.stop() == [])
check("already paused when we start: that needs you", replay((0, "PAUSE"), (3, "idle"))[1] == [("help", "Paused")])
check("a pause of a second isn't worth an alert", replay((0, "RUNNING"), (5, "PAUSE"), (6, "RUNNING"), (20, "idle"))[1] == [("busy", "printing")])

w, told = replay((0, "RUNNING"), (5, "FAILED"), (6, "FAILED", {"error": 0x03008001}), (9, "idle"), (99, "idle"))
check("a failed print: one alert with the number", told[1:] == [("help", "Failed (0300-8001)")] and w.stop() == [], told)
for name, events in (("the cancel comes first", ((5, "RUNNING", {"error": cp.CANCELLED}), (6, "FAILED", {"error": 0}))),
                     ("the cancel comes last", ((5, "FAILED"), (6, "FAILED", {"error": cp.CANCELLED})))):
    check(f"cancelled by you, no alert: {name}", replay((0, "RUNNING"), *events, (12, "idle"))[1][1:] == [("end", "")])
check("back to idle in the middle of a print: the dot just stops", replay((0, "RUNNING"), (5, "IDLE"))[1][1:] == [("end", "")])
check("stopping while it prints takes the dot away", replay((0, "RUNNING"))[0].stop() == [("end", "")])

# ---- the computer sleeps during a print ----
# The real connection and watcher, and the critter's own signals, with a clock that runs fast and can jump. While Windows sleeps
# the program's clock goes on, so afterwards it has jumped; on a Mac it stands still.
class Clock:
    def __init__(self):
        self.ahead = 0.0

    def monotonic(self):
        return time.monotonic() + self.ahead

    def sleep(self, _seconds):
        self.ahead += 1                      # waiting to try again: a second passes at once


class Desk:
    """A computer with a critter on it, watching a printer."""

    def __init__(self, status):
        self.clock = cp.time = Clock()
        self.watcher, self.signals = cp.Watcher(), critter_signals.Signals()
        self.told, self.tries, self.no_network, self.lost = [], [], 0, 0
        cp.socket.create_connection = self.connect
        self.printer = FakePrinter(reports=(), full=[publish({"print": status})], pong=b"")
        self.following = cp.follow(DETAILS)
        self.run(until="status")
        self.run(12)

    def run(self, seconds=0, until=None):
        """Let time pass. until: a kind of event. Gives up after 15 minutes on the clock."""
        begin = now = self.clock.monotonic()
        while now - begin < (900 if until else seconds):
            kind, value = next(self.following)
            now = self.clock.monotonic()
            self.lost += kind == "lost"
            self.signals.expire(now)
            for signal, text in self.watcher.step(kind, value, now):
                self.told.append((signal, text))
                self.signals.handle(signal, cp.SESSION, text, now)
            self.signals.expire(now)
            if kind == until:
                return True
            if kind == "idle":
                self.clock.ahead += 2
        return until is None

    def connect(self, *a, **k):
        self.tries.append(self.clock.monotonic())
        if self.no_network:
            self.no_network -= 1
            raise OSError("network is unreachable")
        return real_connect(*a, **k)

    def close(self):
        self.following.close()

    def sleep(self, seconds, status, jumps=True, hangs_up=False, no_network=0):
        """Sleep, wake up to a printer in this state, and go on until the critter knows. Returns what it was told since."""
        old, self.told, self.tries, self.lost = self.printer, [], [], 0
        if hangs_up:
            old.conn.shutdown(socket.SHUT_RDWR)
        self.printer = FakePrinter(reports=[publish({"print": status})], full=[publish({"print": status})], pong=b"")
        self.no_network = no_network
        self.clock.ahead += seconds if jumps else 0
        woke = self.clock.monotonic()
        self.back = self.run(until="connected") and self.run(until="status")
        self.after = self.clock.monotonic() - woke
        self.run(12)
        if not hangs_up:                     # the old connection was simply forgotten
            with contextlib.suppress(OSError):
                old.conn.close()
        return [t for t in self.told if t[0] != "tick"]


import contextlib                                                       # noqa: E402
usual = {name: getattr(cp, name) for name in ("QUICK_SECONDS", "PULSE", "PING_SECONDS", "SILENCE_SECONDS", "RETRY_FIRST", "RETRY_MAX", "CONNECT_SECONDS")}
cp.PULSE, cp.PING_SECONDS, cp.SILENCE_SECONDS, cp.RETRY_FIRST, cp.RETRY_MAX, cp.CONNECT_SECONDS = 0.005, 30, 90, 60, 600, 60       # as in real use
cp.QUICK_SECONDS = 5


def printing(percent, layer, state="RUNNING", bed=55, **more):
    return {"gcode_state": state, "mc_percent": percent, "layer_num": layer, "total_layer_num": 100, "stg_cur": 0, "bed_temper": bed, **more}


HOURS = 3 * 3600
for name, seconds, options in (("three hours", HOURS, {}), ("three hours, the printer hung up", HOURS, {"hangs_up": True}),
                               ("three hours, the clock stood still (Mac)", HOURS, {"jumps": False}), ("two minutes", 120, {}),
                               ("three hours, Wi-Fi comes back late", HOURS, {"no_network": 2})):
    desk = Desk(printing(20, 20))
    before = desk.signals.job.grown
    told = desk.sleep(seconds, printing(60, 60), **options)
    job = desk.signals.job
    check(f"asleep for {name}, still printing: connected again, no false alarm", desk.back and told == [] and desk.lost == 1 + bool(options.get("no_network")), (told, desk.lost))
    check("    the dot and the new progress are back", desk.signals.working() == ["printer"] and job and before < .25 and .55 < job.grown < .65, job and job.grown)
    limit = 500 if options.get("no_network") else 160
    check(f"    within {limit} seconds, without hurry", desk.after < limit and len(desk.tries) == options.get("no_network", 0) + 1, (desk.after, desk.tries))
    told = desk.sleep(HOURS, printing(100, 100, "FINISH", 25), **options)
    check("    finished during the next sleep: green eyes, once", told == [("done", "Finished")] and desk.signals.done and desk.signals.working() == [], told)
    desk.close()

desk = Desk(printing(20, 20))
told = desk.sleep(HOURS, printing(100, 100, "FINISH", 25))
job = desk.signals.job
check("finished while asleep: the 3D printer critter shows the finished figure", job is not None and job.grown == 1, job)
desk.signals.seen()
check("    until you have seen it", desk.signals.job is None)
desk.close()

for name, status, want in (("paused", printing(50, 50, "PAUSE", stg_cur=6), ("help", "Paused at layer 50 of 100: filament ran out")),
                           ("failed", printing(50, 50, "FAILED", print_error=0x03008001), ("help", "Failed at layer 50 of 100 (0300-8001)")),
                           ("cancelled by you", printing(50, 50, "FAILED", print_error=cp.CANCELLED), ("end", "")),
                           ("switched off and on again", {"gcode_state": "IDLE", "bed_temper": 25}, ("end", ""))):
    desk = Desk(printing(20, 20))
    told = desk.sleep(HOURS, status)
    check(f"{name} while asleep: told once, with the reason", told == [want] and desk.signals.alert == (want[0] == "help"), told)
    if name == "paused":
        told = desk.sleep(HOURS, status)
        check("    still paused after sleeping again: the alert stays, no second one", told == [] and desk.signals.alert, told)
        told = desk.sleep(HOURS, printing(55, 55))
        check("    resumed while asleep: the alert goes away by itself", told == [("busy", "resumed")] and not desk.signals.alert and desk.signals.working() == ["printer"], told)
    desk.close()

desk = Desk(printing(80, 80))
told = desk.sleep(HOURS, printing(10, 10))
check("finished, and the next print started while asleep: shows the new one", told == [] and desk.signals.job.grown < .15, (told, desk.signals.job.grown))
desk.close()

desk = Desk({**printing(20, 20), **run_report("1", full_ams)["print"], "gcode_state": "RUNNING", "mc_percent": 20})
before = desk.signals.job.colour
desk.sleep(HOURS, {**printing(60, 60), "ams": {"tray_now": "255"}})
check("asleep during a print: the figure keeps its colour", before == desk.signals.job.colour == "#9D2235", (before, desk.signals.job.colour))
desk.sleep(HOURS, {**printing(70, 70), **ams("3", full_ams)["print"]})
check("    and takes the new one if the filament has changed", desk.signals.job.colour == "#00AE42", desk.signals.job.colour)
desk.close()

desk = Desk(printing(99, 99))
desk.told.clear()
told = [desk.sleep(HOURS, printing(100, 100, "FINISH", bed)) for bed in (50, 25, 25)]
check("finished with a hot bed, which cools down during the next sleep: ready to remove, once", told == [[("done", "Finished")], [("done", cp.REMOVE)], []], told)
desk.close()

asked, really_ask = [], cp.Printer.ask_full_status
cp.Printer.ask_full_status = lambda printer: asked.append(cp.time.monotonic()) or really_ask(printer)
desk = Desk(printing(20, 20))
told = [desk.sleep(60, printing(20 + i, 20 + i)) for i in range(1, 5)]
cp.Printer.ask_full_status = really_ask
gaps = [b - a for a, b in zip(asked, asked[1:])]
check("in and out of sleep every few minutes: no false alarms", told == [[]] * 4, told)
check("    and the full status is asked again, but never within 5 minutes", gaps and min(gaps) >= cp.FULL_EVERY, gaps)
desk.close()

desk = Desk(printing(20, 20))
desk.no_network = 99
desk.printer.conn.shutdown(socket.SHUT_RDWR)
desk.run(3000)                               # by now it only tries every ten minutes
tries = len(desk.tries)
desk.no_network = 0
desk.printer = FakePrinter(reports=[publish({"print": printing(70, 70)})])
desk.clock.ahead += HOURS
woke = desk.clock.monotonic()
back = desk.run(until="status")
check("asleep while it waits to try again: tries at once after waking up", back and desk.clock.monotonic() - woke < 5 and 4 < tries < 12, (tries, desk.clock.monotonic() - woke))
desk.close()

cp.time, cp.socket.create_connection = time, real_connect
for name, value in usual.items():
    setattr(cp, name, value)

import io                                                               # noqa: E402
import critter_run                                                      # noqa: E402
import critter_setup                                                    # noqa: E402
home = tempfile.mkdtemp(prefix="critter_test_")
cp.LOCK_PATH = os.path.join(home, "printer.lock")
sent_events = []
critter_run.safe_send = lambda kind, text, session: sent_events.append((kind, text, session))
critter_setup.load = lambda source: DETAILS
real_follow = cp.follow


def run_main(args, ending):
    """Run the program with made-up events; returns (exit code, output, errors, signals)."""
    def scripted(details):
        yield "connected", None
        yield "status", {"state": "RUNNING", "percent": 5}
        raise ending

    cp.follow = scripted
    sent_events.clear()
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cp.main(args)
    cp.follow = real_follow
    return code, out.getvalue(), err.getvalue(), list(sent_events)


code, out, err, told = run_main([], KeyboardInterrupt())
check("run normally: shows the lines and signals the critter", code == 0 and "RUNNING  5%" in out and "Stopped." in out
      and told == [("tick", cp.ONLINE, "printer"), ("busy", "printing", "printer"), ("end", "", "printer")], (code, out, err, told))
code, out, err, quiet_told = run_main(["--quiet"], KeyboardInterrupt())
check("--quiet: the same signals, no lines", code == 0 and out == err == "" and quiet_told == told, (code, out, err, quiet_told))
code, out, err, told = run_main(["--quiet"], cp.NeedsSetup("wrong code"))
check("it has to give up: the critter says so, also with --quiet", code == 1 and "wrong code" in err
      and [t[0] for t in told] == ["tick", "busy", "end", "help"], (code, err, told))
frozen, seen_in_time = threading.Event(), []


class FrozenWindow(io.StringIO):
    """Like a Windows console in which text is selected: printing doesn't return until it is let go."""
    def write(self, text):
        frozen.wait(5)
        return super().write(text)


def busy_print(details):
    start = time.monotonic()
    yield "connected", None
    for percent in range(5):
        yield "status", {"state": "RUNNING", "percent": percent}
    yield "status", {"state": "FINISH"}
    seen_in_time.append((time.monotonic() - start < 1, [e[0] for e in sent_events]))
    frozen.set()
    raise KeyboardInterrupt


cp.follow = busy_print
sent_events.clear()
window = FrozenWindow()
with contextlib.redirect_stdout(window):
    cp.main([])
cp.follow = real_follow
check("a window that stands still doesn't hold up the signals", seen_in_time == [(True, ["tick", "busy", "done"])], seen_in_time)
check("and its lines appear afterwards, in order", "RUNNING  0%" in window.getvalue() and window.getvalue().endswith("Stopped.\n"), window.getvalue())
held = critter_setup.plat.single_instance(cp.LOCK_PATH, 0)
code, out, err, told = run_main([], KeyboardInterrupt())
check("a second one doesn't start", code == 1 and "Already watching" in err and told == [], (code, err, told))
if hasattr(held, "close"):
    held.close()
# started by the critter (Sources menu)
import critter_sources                                                  # noqa: E402
real_gone, let_go, closed = critter_sources.parent_gone, threading.Event(), []


def until_let_go(details):
    try:
        yield "connected", None
        yield "status", {"state": "RUNNING", "percent": 5}
        let_go.set()
        for _ in range(100):
            yield "idle", None
    finally:
        closed.append(True)


critter_sources.parent_gone = lambda: let_go
cp.follow = until_let_go
sent_events.clear()
out = io.StringIO()
with contextlib.redirect_stdout(out):
    code = cp.main(["--child"])
check("the critter lets go: signs off, clears its dot, ends well, prints nothing", code == 0 and closed == [True] and out.getvalue() == ""
      and [e[0] for e in sent_events] == ["tick", "busy", "end"], (code, closed, out.getvalue(), sent_events))
let_go.clear()
code, out, err, told = run_main(["--child"], cp.NeedsSetup("wrong code"))
check("under the critter, needing setup is an exit code, not a second alert", code == critter_sources.EXIT_SETUP
      and [t[0] for t in told] == ["tick", "busy", "end"], (code, told))
real_instance = critter_setup.plat.single_instance
critter_setup.plat.single_instance = lambda path, seconds: None
code, out, err, told = run_main(["--child"], KeyboardInterrupt())
critter_setup.plat.single_instance = real_instance
check("under the critter, another one already watching is an exit code too", code == critter_sources.EXIT_TAKEN and told == [], (code, told))
critter_sources.parent_gone = real_gone
with contextlib.redirect_stdout(io.StringIO()):
    check("an unknown option shows the help", cp.main(["--nonsense"]) == 2)
shutil.rmtree(home, ignore_errors=True)          # only the temporary folder this test made

# ---- encrypted, with a throw-away certificate ----
cp.secure = real_secure
git = shutil.which("git") or ""
places = [os.path.join(os.path.dirname(git), *p) for p in (("..", "usr", "bin"), ("..", "..", "usr", "bin"), ("..", "mingw64", "bin"))]
openssl = shutil.which("openssl") or next((p for p in (os.path.join(d, "openssl.exe") for d in places if git) if os.path.isfile(p)), None)
if not openssl:
    print("SKIPPED  the encrypted connection: no openssl program found to make a test certificate")
else:
    tmp = tempfile.mkdtemp(prefix="critter_test_")
    cert, key = os.path.join(tmp, "cert.pem"), os.path.join(tmp, "key.pem")
    subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", f"/CN={SERIAL}",
                    "-keyout", key, "-out", cert], capture_output=True, check=True, timeout=60)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    result, error, heard = attempt(FakePrinter(tls=tls))
    check("encrypted: it works", bool(result), error)
    check("encrypted: signs off", split(heard)[-1:] == [(cp.DISCONNECT, b"")], split(heard))
    fake = FakePrinter(tls=tls, reports=(), full=[publish(full)])
    following = cp.follow({**DETAILS, "certificate": result["certificate"]})
    got = events_until(following, "status")
    end = time.monotonic() + 0.8
    while time.monotonic() < end:
        next(following)
    following.close()
    sent = split(fake.heard())
    check("encrypted: stays connected and signs off", got[-1][0] == "status" and [k for k, _ in sent].count(cp.PINGREQ) >= 3
          and sent[-1][0] == cp.DISCONNECT, (got, sent))
    result, error, heard = attempt(FakePrinter(tls=tls), certificate="0" * 64)
    check("encrypted: another certificate than remembered, nothing sent", "CertificateChanged" in error and heard == b"", error)
    result, error, heard = attempt(FakePrinter(tls=tls), serial="00M00A000000002")
    check("encrypted: another printer's certificate, nothing sent", "isn't the printer" in error and heard == b"", error)
    shutil.rmtree(tmp, ignore_errors=True)       # only the temporary folder this test made
result, error, heard = attempt(FakePrinter())
check("a device without encryption: refused, no code sent", result is None and CODE.encode() not in heard, error)

check("the code is in no error message", not any(CODE in e for e in errors))
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
