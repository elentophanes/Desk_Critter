# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Watches a Bambu Lab printer on your own network and tells the critter. Standard library only.

    py tools\\critter_printer.py            show the printer's status too, until you press Ctrl+C
    py tools\\critter_printer.py --quiet    only tell the critter; prints nothing but problems
    pyw tools\\critter_printer.py           no console window (stop it in Task Manager)
    right-click the critter, Sources       the critter runs it for you: the easiest way
    python3 tools/critter_printer.py       (macOS)

    printing            the printer's own working dot (teal, on the right); the 3D printer critter also shows the progress
    finished            green eyes and a wave
    paused or failed    alert, with the reason if the printer gives one; no alert if you cancel the print yourself

Set the printer up first: py tools\\critter_setup.py printer. If the connection is lost, it tries again after 1 minute,
then 2, 4 and so on, up to every 10 minutes. If the printer doesn't answer at all, there is one extra attempt after 5 seconds.
That is no alert: the critter only shows "not connected" in its Sources menu, and the dot goes away after 10 minutes.

It is read-only: it can't start, pause, stop or change anything on the printer. All it ever sends is the login, the
request to receive status reports, one fixed "send your full status" message (FULL_STATUS) per connection and at most
every 5 minutes, a sign of life every 30 seconds, and the sign-off.

The access code is only sent after these checks:
  1. the address is on your own network, also when you gave a name
  2. the device's certificate contains the printer's serial number
  3. the certificate is the one remembered at setup (from the second time on)
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import contextlib
import hashlib
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import sys
import time

LOCK_PATH = os.path.join(os.path.expanduser("~"), ".desk-critter", "printer.lock")     # held while watching: only one at a time
PORT = 8883
USER = "bblp"                          # the same for every Bambu Lab printer
CONNECT_SECONDS = 6
REPORT_SECONDS = 20                    # an idle printer reports about every 5 seconds
MAX_PACKET = 1024 * 1024               # far more than a status report needs
PING_SECONDS = 30                      # sign of life; the printer drops us after 90 seconds without one
SILENCE_SECONDS = 90                   # nothing heard for this long: the connection is dead
FULL_EVERY = 300                       # asking for the full status more often can slow some printers down
RETRY_FIRST, RETRY_MAX = 60, 600       # printers can block everyone after too many connections: go easy
QUICK_SECONDS = 5                      # no answer at all: one extra attempt this soon, because the next one often works
PULSE = 0.25                           # follow() gives control back at least this often (Windows only notices Ctrl+C then)
GOODBYE_QUIET, GOODBYE_MAX = 0.3, 2.0  # when signing off: wait until it has been quiet this long, but no longer than the second

CONNECT, CONNACK, PUBLISH, SUBSCRIBE, SUBACK, PINGREQ, DISCONNECT = 0x10, 0x20, 0x30, 0x82, 0x90, 0xC0, 0xE0
FULL_STATUS = b'{"pushing": {"sequence_id": "0", "command": "pushall"}}'     # the only message this program can publish


class PrinterError(Exception):
    """Something the user can act on. The message never contains the access code."""


class NoAnswer(PrinterError):
    """Nothing came back at all. The printer may be off, but a busy one is silent too."""


class NeedsSetup(PrinterError):
    """Trying again won't help: the user has to run the setup again."""


class CertificateChanged(NeedsSetup):
    pass


# ---------------- where to connect ----------------
def home_address(text):
    """True for an address on your own network, or a device name. An internet address is refused: with one typing
    mistake (192.169... instead of 192.168...) the code would otherwise be sent to a stranger's computer.
    A name can still lead anywhere: see resolve()."""
    try:
        ip = ipaddress.IPv4Address(text)
    except ValueError:
        return bool(re.fullmatch(r"([A-Za-z0-9-]{1,63}\.){0,5}[A-Za-z][A-Za-z0-9-]{0,62}", text))
    return not (ip.is_global or ip.is_multicast or ip.is_unspecified or ip.is_reserved)


def resolve(address):
    """The numeric address to connect to."""
    try:
        found = [info[4][0] for info in socket.getaddrinfo(address, PORT, socket.AF_INET, socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        raise PrinterError(f"no device called {address} was found on your network") from None
    if not found or not all(home_address(ip) for ip in found):
        raise PrinterError(f"{address} leads to an address outside your home network, so nothing was sent")
    return found[0]


def network_hint(ip):
    """A hint if this computer seems to be on another network than ip. Sends nothing: connecting a UDP socket only
    makes the system choose which of its own addresses it would use."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((ip, PORT))
            own = s.getsockname()[0]
    except OSError:
        return ""
    here, there = own.rsplit(".", 1)[0], ip.rsplit(".", 1)[0]
    return "" if here == there else f" This computer is on {here}.x and that address is on {there}.x: is it right?"


# ---------------- the connection ----------------
def text_field(text):
    data = text.encode("utf-8")
    return len(data).to_bytes(2, "big") + data


def secure(sock):
    """Encrypt the connection. Python's own certificate check can't be used: printers make their own certificates,
    which no public authority signs. check_certificate() does the checking, before anything secret is sent."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context.wrap_socket(sock)


def packet(kind, body=b""):
    size, length = len(body), b""
    while True:
        size, digit = size >> 7, size & 127
        length += bytes([digit | (128 if size else 0)])
        if not size:
            return bytes([kind]) + length + body


def check_certificate(certificate, serial, known):
    """Returns the certificate's fingerprint, or raises PrinterError."""
    if not certificate or serial.encode() not in certificate:
        raise NeedsSetup("the device at that address isn't the printer with that serial number, so the code was not "
                         "sent. Check the address and the serial number.")
    fingerprint = hashlib.sha256(certificate).hexdigest()
    if known and known != fingerprint:
        raise CertificateChanged("the printer's certificate is not the one remembered at setup, so the code was not sent")
    return fingerprint


class Printer:
    """An open connection: Printer(details), then report(seconds) as often as you like, then close()."""

    def __init__(self, details):
        self.serial = details["serial"].upper()
        self.topic = f"device/{self.serial}/report"
        self.buffer = bytearray()
        self.greeted = False
        self.heard = self.pinged = time.monotonic()
        ip = resolve(details["address"])
        try:
            self.sock = socket.create_connection((ip, PORT), CONNECT_SECONDS)
        except ConnectionRefusedError:
            raise PrinterError(f"{ip} refuses the connection. Is it the printer? If so, too many programs may be "
                               "connected to it: close some, or restart the printer.") from None
        except OSError:
            raise NoAnswer(f"no answer from {ip}. Is the printer on, and is the address still the same? If so, too many "
                           "programs may be connected to it: close extra Bambu Studio windows." + network_hint(ip)) from None
        try:
            self.sock = secure(self.sock)
            self.certificate = check_certificate(self.sock.getpeercert(True), self.serial, details.get("certificate"))
            self.log_in(details["access_code"])
        except PrinterError:
            self.close()
            raise
        except OSError as e:
            self.close()
            raise PrinterError(f"the connection to {ip} failed ({type(e).__name__})") from None
        except BaseException:                       # Ctrl+C: still sign off
            self.close()
            raise

    def send(self, data):
        try:
            self.sock.settimeout(CONNECT_SECONDS)
            self.sock.sendall(data)
        except OSError:
            raise PrinterError("the connection to the printer was lost") from None

    def log_in(self, code):
        body = (text_field("MQTT") + bytes([4, 0xC2]) + (60).to_bytes(2, "big")      # version 3.1.1; name, password, new session
                + text_field("critter-" + secrets.token_hex(6)) + text_field(USER) + text_field(code))
        self.greeted = True
        self.send(packet(CONNECT, body))
        reply = self.wait_for(CONNACK, "the printer closed the connection at login. Is the access code right?")
        if len(reply) != 2 or reply[1] in (4, 5):
            raise NeedsSetup("the printer refused the access code. It is on the printer's network screen, and it changes "
                             "when you renew it there.")
        if reply[1]:
            raise PrinterError(f"the printer refused the login (reason {reply[1]})")
        self.send(packet(SUBSCRIBE, (1).to_bytes(2, "big") + text_field(self.topic) + b"\0"))
        reply = self.wait_for(SUBACK, "the printer closed the connection when asked for its status")
        if reply[2:] != b"\0":
            raise PrinterError("the printer refused to send its status")

    def ask_full_status(self):
        """Otherwise some printers only report what changes."""
        self.send(packet(PUBLISH, text_field(f"device/{self.serial}/request") + FULL_STATUS))

    def keep_alive(self):
        """Call this regularly. Raises PrinterError if the printer has gone quiet."""
        now = time.monotonic()
        if SILENCE_SECONDS < now - self.heard:
            raise PrinterError("the printer stopped answering")
        if now - self.pinged >= PING_SECONDS:
            self.pinged = now
            self.send(packet(PINGREQ))

    def receive(self, end, closed="the printer closed the connection"):
        """The next (kind, body), or None if nothing complete has come in when the time is up."""
        while True:
            got = self.take()
            if got:
                return got
            left = end - time.monotonic()
            if left <= 0:
                return None
            self.sock.settimeout(left)
            try:
                data = self.sock.recv(16384)
            except socket.timeout:
                return None
            except OSError:
                data = b""
            if not data:
                raise PrinterError(closed)
            self.heard = time.monotonic()
            self.buffer += data

    def wait_for(self, kind, closed):
        end = time.monotonic() + CONNECT_SECONDS
        while True:
            got = self.receive(end, closed)
            if got is None:
                raise PrinterError("the device doesn't answer like a printer")
            if got[0] == kind:
                return got[1]

    def report(self, seconds=None):
        """The next status report as a dict, or None if none came in time."""
        end = time.monotonic() + (REPORT_SECONDS if seconds is None else seconds)
        while True:
            got = self.receive(end)
            if got is None:
                return None
            kind, body = got
            if kind & 0xF0 != PUBLISH:
                continue
            start = int.from_bytes(body[:2], "big") + 2
            if body[2:start] != self.topic.encode():
                continue
            try:
                data = json.loads(body[start + (2 if kind & 0x06 else 0):])
            except (ValueError, RecursionError):
                continue
            if isinstance(data, dict):
                return data

    def take(self):
        """One complete packet from what has come in, or None."""
        b, size = self.buffer, 0
        for i in range(1, 5):
            if i >= len(b):
                return None
            size |= (b[i] & 127) << 7 * (i - 1)
            if not b[i] & 128:
                break
        else:
            raise PrinterError("the device doesn't answer like a printer")
        if MAX_PACKET < size:
            raise PrinterError("the device sent far more than a status report")
        end = i + 1 + size
        if len(b) < end:
            return None
        got = b[0], bytes(b[i + 1:end])
        del b[:end]
        return got

    def close(self):
        """Sign off properly: the printer only accepts a few connections at a time."""
        try:
            self.sock.settimeout(2)
            if self.greeted:
                self.sock.sendall(packet(DISCONNECT))
                # Closing while the printer's last data is still unread would cut the connection, and the sign-off could
                # get lost. So: say that we are done, then read until the printer hangs up or has nothing more to say.
                self.sock.shutdown(socket.SHUT_WR)
                self.sock.settimeout(GOODBYE_QUIET)
                end = time.monotonic() + GOODBYE_MAX
                while time.monotonic() < end and self.sock.recv(65536):
                    pass
        except (OSError, ValueError):
            pass
        finally:
            self.sock.close()


def check(details):
    """Connect (with a second attempt if there is no answer), log in, wait for one report, sign off. Returns what to remember;
    raises PrinterError."""
    try:
        printer = Printer(details)
    except NoAnswer:
        time.sleep(QUICK_SECONDS)
        printer = Printer(details)
    try:
        if printer.report() is None:
            raise PrinterError("the login works, but the printer sent no status. Try again in a minute.")
        return {"certificate": printer.certificate}
    finally:
        printer.close()


# ---------------- following the printer ----------------
FIELDS = {"layer": "layer_num", "layers": "total_layer_num", "percent": "mc_percent", "minutes": "mc_remaining_time",
          "error": "print_error", "step": "stg_cur"}


BED_HOT, COOLED = "bed hot", "bed cooled down"      # (the same in critter_signals)
ONLINE, OFFLINE = "connected", "not connected"      # (these too)
HOT = 40                           # from this temperature the critter shows a hot bed; below it, it is safe to touch
COOL = 35                          # below this, a finished print usually comes off easily
REMOVE = f"Ready to remove: the bed is below {COOL} °C"
NO_SLOT, OUTSIDE = 255, 254        # tray_now when no filament is in use, and when it comes from the spool holder outside the AMS


def filament_colour(tray):
    """'#9D2235' from tray_color '9D2235FF' (the last two are the opacity). '' if the printer doesn't know it: an empty slot, or a
    spool nobody has described. None if this report says nothing about it."""
    colour, kind = tray.get("tray_color"), tray.get("tray_type")
    if kind == "":
        return ""
    if colour is None:
        return None
    known = isinstance(colour, str) and re.fullmatch("[0-9A-Fa-f]{8}", colour) and colour[6:] != "00"
    return "#" + colour[:6].upper() if known else ""


def whole_number(value):
    """The printer sends numbers as numbers or as text. None if it isn't one."""
    return int(value) if type(value) in (int, str) and re.fullmatch(r"-?[0-9]{1,12}", str(value)) else None


def merged(status, new):
    """The status with what a new report adds to it. The spools are merged one by one: a report can hold only one of them."""
    both = {**status, **new}
    if "filaments" in new:
        both["filaments"] = {**status.get("filaments", {}), **new["filaments"]}
    return both


def read_filaments(data):
    """{slot: colour} for what this report says about the spools, with the slots numbered as in tray_now: 0 to 3 for the first AMS, 4 to 7
    for the second and so on, from 128 for an AMS with a single slot. Only the slot's number, type and colour are looked at, never the
    spool's own IDs."""
    found = {}

    def add(slot, tray):
        colour = filament_colour(tray)
        if colour is not None:
            found[slot] = colour

    def parts(box, name):
        items = box.get(name) if isinstance(box, dict) else None
        return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []

    for unit in parts(data.get("ams"), "ams"):
        number = whole_number(unit.get("id"))
        for tray in parts(unit, "tray"):
            place = whole_number(tray.get("id"))
            if number in range(4) and place in range(4):
                add(number * 4 + place, tray)
            elif number in range(128, 136) and place == 0:
                add(number, tray)
    if isinstance(data.get("vt_tray"), dict):
        add(OUTSIDE, data["vt_tray"])
    return found


def read_status(report):
    """What we use from a report: state (IDLE, PREPARE, RUNNING, PAUSE, FINISH, FAILED, perhaps others) and FIELDS as whole
    numbers, the bed temperature and whether that is hot or cool, the slot in use and the filaments' colours. A report can hold only what
    changed, so anything can be missing. Everything else, such as the name of the print, is ignored."""
    data = report.get("print")
    if not isinstance(data, dict):
        return {}
    status = {}
    state = data.get("gcode_state")
    if isinstance(state, str) and re.fullmatch(r"[A-Za-z_]{1,30}", state):
        status["state"] = state.upper()
    for ours, theirs in FIELDS.items():
        value = whole_number(data.get(theirs))
        if value is not None:
            status[ours] = value
    bed = data.get("bed_temper")                 # in degrees Celsius
    if type(bed) in (int, float) and -100 < bed < 1000:      # (also keeps out NaN and infinity)
        status["hot"], status["cool"] = bed >= HOT, bed < COOL
        status["bed"] = round(bed, 1)
    slot = whole_number(data["ams"].get("tray_now")) if isinstance(data.get("ams"), dict) else None
    if slot is not None:
        status["slot"] = slot
    filaments = read_filaments(data)
    if filaments:
        status["filaments"] = filaments
    return status


# What the step numbers (stg_cur) mean, in our own words. Bambu Lab publishes no list; the meanings come from the Home Assistant
# integration https://github.com/greghesp/ha-bambulab (MIT licence). Seen on a real P1S: 0, 1, 14, 54, 255.
NO_STEP = (-1, 255)
STEPS = {
    0: "printing", 1: "bed levelling", 2: "preheating the bed", 3: "vibration compensation", 4: "changing filament",
    5: "paused by the print file", 6: "paused: filament ran out", 7: "heating the nozzle", 8: "calibrating extrusion",
    9: "scanning the bed", 10: "inspecting the first layer", 11: "checking the build plate type", 12: "calibrating the lidar",
    13: "homing the toolhead", 14: "cleaning the nozzle", 15: "checking the nozzle temperature", 16: "paused by the user",
    17: "paused: front cover came off", 18: "calibrating the lidar", 19: "calibrating the flow",
    20: "paused: nozzle temperature problem", 21: "paused: bed temperature problem", 22: "unloading filament",
    23: "paused: skipped steps", 24: "loading filament", 25: "calibrating motor noise", 26: "paused: AMS lost",
    27: "paused: heat break fan too slow", 28: "paused: chamber temperature problem", 29: "cooling the chamber",
    30: "paused by the print file", 31: "motor noise demo", 32: "paused: filament stuck around the nozzle",
    33: "paused: cutter problem", 34: "paused: first layer problem", 35: "paused: nozzle clogged",
    36: "checking accuracy", 37: "calibrating accuracy", 38: "checking accuracy", 39: "calibrating the nozzle offset",
    40: "bed levelling, hot", 41: "checking the quick release", 42: "checking door and cover", 43: "calibrating the laser",
    44: "checking the platform", 45: "checking the top camera", 46: "calibrating the top camera", 47: "bed levelling, part 1",
    48: "bed levelling, part 2", 49: "heating the chamber", 50: "cooling the bed", 51: "printing calibration lines",
    52: "checking the material", 53: "calibrating the camera", 54: "heating the bed", 55: "checking the material position",
    58: "warming up evenly", 63: "waiting for an even chamber temperature", 64: "preparing the hotend",
    65: "calibrating clump detection", 66: "cleaning the chamber air", 69: "cooling the nozzle", 72: "checking the hotend type",
    73: "checking the plate position", 74: "checking for objects on the bed", 75: "checking for objects under the bed",
    76: "priming the nozzle", 77: "preparing the AMS",
}


def step_text(status):
    """What the printer is doing, or '' if it isn't doing anything. A number we don't know is shown as a number."""
    step = status.get("step")
    if step is None or step in NO_STEP or status.get("state") not in ("PREPARE", "RUNNING", "PAUSE"):
        return ""
    return STEPS.get(step, f"step {step}")


def error_text(status):
    """The error number the way Bambu Lab's own pages write it, e.g. 0300-8001, or ''."""
    code = status.get("error", 0) & 0xFFFFFFFF
    return f"{code >> 16:04X}-{code & 0xFFFF:04X}" if code else ""


def describe(status):
    text = status["state"]
    if "percent" in status:
        text += f"  {status['percent']}%"
    if status.get("layers"):
        text += f"  layer {status.get('layer', 0)} of {status['layers']}"
    if status.get("minutes"):
        text += f"  {status['minutes']} min left"
    if error_text(status):
        text += f"  error {error_text(status)}"
    if step_text(status):
        text += f"  ({step_text(status)})"
    return text


def follow(details):
    """Stay connected, and yield (kind, value) for ever. Close the generator (or press Ctrl+C) to sign off.
        "connected", None
        "status", dict      something changed; the complete status, see read_status()
        "lost", message     no connection; said once, then it keeps trying. If the printer doesn't answer at all, only
                            after a quick second attempt (one per outage)
        "idle", None        nothing new, at least every PULSE seconds
    Raises NeedsSetup if trying again won't help."""
    if not details.get("certificate"):
        raise NeedsSetup("the printer isn't set up completely")
    wait, said, asked, quick = RETRY_FIRST, None, None, True       # quick: the quick second attempt is still to be had
    while True:
        printer, message, silent, start = None, "", False, time.monotonic()
        try:
            printer = Printer(details)
            said, status, need_full, quick = None, {}, True, True
            yield "connected", None
            while True:
                if need_full and (asked is None or time.monotonic() - asked >= FULL_EVERY):
                    printer.ask_full_status()
                    asked, need_full = time.monotonic(), False
                report = printer.report(PULSE)
                printer.keep_alive()
                new = merged(status, read_status(report)) if report else status
                if new != status and "state" in new:
                    yield "status", dict(new)
                else:
                    yield "idle", None
                status = new
        except NeedsSetup:
            raise
        except PrinterError as e:
            message, silent = str(e), isinstance(e, NoAnswer)
        finally:
            if printer:
                printer.close()
        if silent and quick:
            quick, pause = False, QUICK_SECONDS
        else:
            if message != said:
                said = message
                yield "lost", message
            if printer and time.monotonic() - start > RETRY_MAX:       # it worked for a good while: start over
                wait = RETRY_FIRST
            pause, wait = wait, min(wait * 2, RETRY_MAX)
        end = time.monotonic() + pause
        while time.monotonic() < end:
            time.sleep(PULSE)
            yield "idle", None


# ---------------- telling the critter ----------------
SESSION = "printer"
TICK_SECONDS = 60                      # "still printing" this often; the critter drops the dot after 600 s of silence
PERCENT_SECONDS = 5                    # the progress is passed on when it changes, but not more often than this
SETTLE_SECONDS = 3                     # the reason for a pause or failure can come in a later report than the pause itself
CANCELLED = 0x0300400C                 # the "error" when you cancel a print yourself (source: ha-bambulab, as above)
HEATING_STEPS = (2, 7, 54)             # see STEPS
WORKING_STATES = ("PREPARE", "SLICING", "RUNNING")


def problem_text(status):
    """'Paused at layer 12 of 200: filament ran out (0300-8001)'. Only what the printer told us."""
    text = "Paused" if status["state"] == "PAUSE" else "Failed"      # (critter_signals.FAILED)
    if status.get("layers"):
        text += f" at layer {status.get('layer', 0)} of {status['layers']}"
    step = step_text(status)
    if step.startswith("paused"):
        text += ": " + step[len("paused"):].lstrip(": ")
    if error_text(status):
        text += f" ({error_text(status)})"
    return text


class Watcher:
    """Turns what follow() yields into signals for the critter: step(kind, value, now) returns a list of (kind, text).
    What was already over when we started isn't news; a pause is, because it still needs you."""

    def __init__(self):
        self.status = {}
        self.phase = ""                # what the critter knows: "" (nothing going on), "working" or "problem"
        self.connected = None          # not known yet; then True or False
        self.since = None              # when the pause or failure began that we haven't told yet
        self.cancelled = False
        self.ticked, self.told = 0, ""  # the last sign of life: when, and the progress we gave
        self.hot_told = None           # when we last told that the bed is hot; None: the critter shows a cold one
        self.on_bed = False            # a finished print is waiting for the bed to cool down
        self.slot, self.colour = None, ""      # the filament of this print: the last slot in use, and its colour ("" if unknown)

    def step(self, kind, value, now):
        news = []
        if kind in ("connected", "lost"):
            before, self.connected = self.connected, kind == "connected"
            if self.connected != before:           # for the Sources menu; no alert, as the printer may simply be off
                news = [("tick", ONLINE if self.connected else OFFLINE)]
        return news + self.print_news(kind, value, now)

    def print_news(self, kind, value, now):
        """What there is to tell about the print and the bed."""
        if kind == "status":
            before, self.status = self.status.get("state"), value
            if value.get("error") == CANCELLED:
                self.cancelled = True
            self.note_filament()
            state = value["state"]
            if state in WORKING_STATES:
                self.since, self.on_bed = None, False
                if self.phase != "working":
                    paused = self.phase == "problem"
                    self.phase, self.ticked, self.told, self.cancelled = "working", now, "", False
                    if not paused:
                        self.slot, self.colour = None, ""
                        self.note_filament()
                    return [("busy", "resumed" if paused else "printing")]
            elif state in ("PAUSE", "FAILED"):
                if state != before and (state == "PAUSE" or self.phase):
                    self.since = now
            elif state in ("FINISH", "IDLE"):
                was, self.phase, self.since = self.phase, "", None
                if was:
                    self.on_bed = state == "FINISH" and value.get("cool") is False      # (never warm: "Finished" says enough)
                    return [("done", "Finished")] if state == "FINISH" else [("end", "")]
        if self.since is not None and now - self.since >= SETTLE_SECONDS:
            self.since = None
            if self.status["state"] == "FAILED":
                self.phase = ""
                if self.cancelled:     # you did that yourself
                    return [("end", "")]
            elif self.phase == "problem":
                return []              # the same pause, seen again after a lost connection
            else:
                self.phase = "problem"
            return [("help", problem_text(self.status))]
        hot = bool(self.status.get("hot"))
        if self.phase != "working" and self.connected:      # the bed is hot after a print too, in a pause, or when you preheat it
            if hot and (self.hot_told is None or now - self.hot_told >= TICK_SECONDS):
                self.hot_told = now
                return [("tick", self.with_bed(BED_HOT))]
            if not hot and self.hot_told is not None:
                self.hot_told = None
                return [("tick", self.with_bed(COOLED))]
            if self.on_bed and self.status.get("cool"):
                self.on_bed = False
                return [("done", REMOVE)]
        if self.phase == "working" and self.connected and self.since is None:
            text = self.progress()
            if now - self.ticked >= (TICK_SECONDS if text == self.told else PERCENT_SECONDS):
                self.ticked, self.told = now, text
                if text:
                    self.hot_told = now if hot else None
                return [("tick", self.with_bed(text) if hot else text)]
        return []

    def note_filament(self):
        """Remember the colour in use. While the printer changes filament no slot is in use: then the last one still counts."""
        slot = self.status.get("slot", NO_SLOT)
        if slot == NO_SLOT:
            return
        known = self.status.get("filaments", {})
        if slot in known or slot != self.slot:         # (after a lost connection the colours can come later than the slot)
            self.slot, self.colour = slot, known.get(slot, "")

    def with_bed(self, text):
        """Adds the bed temperature for whoever reads the log; the critter ignores it. Not part of progress(): it changes all the
        time, and that isn't news."""
        return f"{text}, {self.status['bed']:.1f} °C" if text and "bed" in self.status else text

    def progress(self):
        """'35% layer 2 of 5, printing, filament #9D2235, bed hot', or '' if unknown (critter_signals.Job reads this). While preparing, a P1S still
        gives the numbers of the previous print."""
        s = self.status
        if s["state"] != "RUNNING" or not 0 <= s.get("percent", -1) <= 100:
            return ""
        text = f"{s['percent']}%"
        if 0 <= s.get("layer", 0) <= s.get("layers", 0) <= 999999 and s.get("layers"):
            text += f" layer {s.get('layer', 0)} of {s['layers']}"
        text += ", heating" if s.get("step") in HEATING_STEPS else ", printing" if s.get("step") == 0 else ""
        return text + (f", filament {self.colour}" if self.colour else "") + (", " + BED_HOT if s.get("hot") else "")

    def stop(self):
        """We stop watching. An alert stays: it still needs you. A hot bed doesn't: nobody would tell when it has cooled down."""
        return ([("end", "")] if self.phase == "working" else []) + ([("tick", COOLED)] if self.hot_told is not None else [])


def main(args):
    child = args == ["--child"]                  # started by the critter itself: see critter_sources.py
    quiet = child or args == ["--quiet"]
    if args and not quiet:
        print(__doc__.strip())
        return 0 if args[0] in ("-h", "--help") else 2
    import critter_setup                        # it imports this file, so not at the top
    from critter_sources import EXIT_SETUP, EXIT_TAKEN, Screen, parent_gone
    gone = parent_gone() if child else None
    watcher = Watcher()
    lock = critter_setup.plat.single_instance(LOCK_PATH, 10 if child else 0.5)      # only one at a time; the last one may be signing off
    if lock is None:
        print("Already watching the printer, in another window or without one.", file=sys.stderr)
        return EXIT_TAKEN if child else 1
    screen = Screen(quiet)
    try:
        details = critter_setup.load("printer")
        if not details:
            raise NeedsSetup("no printer is set up (completely)")
        screen.say("Connecting ... (Ctrl+C to stop)")
        shown = None
        with contextlib.closing(follow(details)) as following:       # closing it signs off
            for kind, value in following:
                tell(watcher.step(kind, value, time.monotonic()))
                text = {"connected": "connected", "lost": f"no connection: {value}{'' if str(value).endswith(('.', '?')) else '.'} Trying again by itself.",
                        "status": describe(value) if kind == "status" else ""}.get(kind)
                if text and text != shown:
                    screen.say(time.strftime("%H:%M:%S"), text)
                    shown = text
                if gone and gone.is_set():
                    return 0
    except KeyboardInterrupt:
        screen.say("Stopped.")
        return 0
    except (NeedsSetup, critter_setup.SetupError, critter_setup.SecretStoreError) as e:
        if child:
            return EXIT_SETUP                   # the critter tells you
        tell(watcher.stop() + [("help", "Not watching any more: the printer has to be set up again")])
        watcher = Watcher()
        screen.close()
        print(f"Stopped: {e}\nTo set it up again: py tools\\critter_setup.py printer", file=sys.stderr)
        return 1
    finally:
        tell(watcher.stop())
        screen.close()
        if lock is not True:                    # True: locking doesn't work here
            lock.close()


def tell(signals):
    from critter_run import safe_send           # only needed here, not for the setup
    for kind, text in signals:
        safe_send(kind, text, SESSION)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
