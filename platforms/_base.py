# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Defaults for every platform. windows.py and macos.py start with
`from ._base import *` and replace what they can do better.

The contract (what desk_critter.pyw calls):
    NAME                      short name for the log
    MENU_EVENTS               tk events that open the right-click menu
    init(log_func)            give the platform code the core's log function
    lock_file(f)              lock an open file until this program ends, without waiting; raises
                              OSError if another program has it
    single_instance(path)     make sure only one critter runs (uses lock_file): returns something to
                              keep until the program ends, or None if a critter is already running
    dpi_scale()               call BEFORE creating the tk window; returns the DPI factor
    style_window(root)        make the window borderless, on top and see-through;
                              returns the background colour the canvas must use
    style_panel(window)       make the small message window borderless and on top, without taking the focus
    PANEL_FONT                (font family, size) for that window
    move_dialog(title, place) move our own open message box to place((width, height)) -> (x, y), and keep it on top;
                              False if it isn't open yet. Where that can't be done: True, and it stays where it is
    work_area(root)           (left, top, right, bottom) of the screen minus taskbar/Dock
    virtual_screen(root)      (left, top, right, bottom) of all monitors together
    play_chime()              the alert sound
    play_sound(path)          play a .wav file (a critter's own sound); False if it can't
    claude_in_front()         True if the Claude app is the foreground window
    warm_up()                 optional slow preparation, run in a background thread
    open_claude()             start / bring up the Claude app; True if it worked
    tls_context()             the settings for a secure (https) connection; certificates are always checked
    SECRET_STORE              what the system's password store is called, for messages
    secret_save(name, text)   keep a secret (printable ASCII) in that store, replacing an older one
    secret_read(name)         the secret, or None if there is none
    secret_delete(name)       True if it was there and is now gone, False if there was none
                              All three raise SecretStoreError if the store can't be used. There is no
                              fallback to a file, and no message ever contains the secret.
    start_watchers(on_text, on_flash, poll_seconds, watch_notifications, watch_flash)
                              start background threads that call
                                  on_text(text)   for every new Claude notification
                                  on_flash()      when Claude flashes its taskbar button
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import errno
import os
import time

TRANSPARENT = "#ff00fe"   # on Windows this exact colour becomes see-through
NAME = "generic"
MENU_EVENTS = ("<Button-3>",)
PANEL_FONT = ("Helvetica", 9)
SECRET_STORE = "password store"
SECRET_PREFIX = "Desk_Critter:"      # so the critter only ever touches its own entries

_log = [lambda text: None]


def log(text):
    _log[0](text)


def init(log_func):
    _log[0] = log_func


def tls_context():
    import ssl                           # only needed for the update check
    return ssl.create_default_context()


def sqlite_ro_uri(path):
    """'file:...?mode=ro' for sqlite3.connect(..., uri=True). The path is URL-quoted, so a '#', '?'
    or '%' in it (e.g. in a user name) cannot cut off '?mode=ro' and open the file read-write."""
    from urllib.request import pathname2url
    return "file:" + pathname2url(path) + "?mode=ro"


def without_expired(context):
    """The same secure settings as context, but without trusted certificates that have expired.
    They are no use anyway, and OpenSSL (so Python) can pick an expired one even though the website
    sends a valid one with the same name; the connection then fails with "certificate has expired"."""
    import ssl

    def valid(info):
        try:
            return ssl.cert_time_to_seconds(info["notAfter"]) > time.time()
        except (KeyError, ValueError):   # no readable date: leave it to OpenSSL
            return True

    infos, certs = context.get_ca_certs(), context.get_ca_certs(binary_form=True)
    keep = [cert for info, cert in zip(infos, certs) if valid(info)]
    if not keep or len(keep) == len(certs):
        return context
    return ssl.create_default_context(cadata=b"".join(keep))


class SecretStoreError(Exception):
    """The system's password store can't be used. The message never contains the secret."""


def check_secret(text):
    if not text or len(text) > 256 or not all(" " <= c <= "~" for c in text):
        raise SecretStoreError("a secret must be 1 to 256 plain characters")


def secret_target(name):
    """The entry's name in the store. Only simple names, so a name can't be mistaken for anything else."""
    if not name or not all(c.isascii() and (c.isalnum() or c in "_:-") for c in name):
        raise SecretStoreError("not a valid name for a stored secret")
    return SECRET_PREFIX + name


def secret_save(name, text):
    raise SecretStoreError("no password store is supported on this operating system")


def secret_read(name):
    raise SecretStoreError("no password store is supported on this operating system")


def secret_delete(name):
    raise SecretStoreError("no password store is supported on this operating system")


def lock_file(f):
    import fcntl                         # macOS, Linux
    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)


def single_instance(path, wait=2.0, lock=None):
    """Lock the file at path for as long as this program runs. The system releases the lock when the
    program ends, also after a crash, so a file left behind never blocks the next start.
    Tries for `wait` seconds, in case the previous critter is just closing. If locking doesn't work
    here at all, returns True: rather two critters than none."""
    lock = lock or lock_file
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True, mode=0o700)
        f = open(path, "a+b")
    except OSError as e:
        log(f"can't check for another critter: {e}")
        return True
    end = time.monotonic() + wait
    while True:
        try:
            f.seek(0)
            lock(f)
            return f
        except OSError as e:
            if e.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                f.close()
                log(f"can't check for another critter: {e}")
                return True
            if time.monotonic() >= end:
                f.close()
                return None
            time.sleep(0.2)


def dpi_scale():
    return 1.0


def style_window(root):
    root.overrideredirect(True)          # no border, no taskbar button
    root.attributes("-topmost", True)
    root.config(bg=TRANSPARENT)
    return TRANSPARENT                   # no transparency here: shows a magenta box


def style_panel(window):
    window.overrideredirect(True)
    window.attributes("-topmost", True)


def move_dialog(title, place):
    return True


def work_area(root):
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


def play_chime():
    pass


def virtual_screen(root):
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def play_sound(path):
    return False


def claude_in_front():
    return False


def warm_up():
    pass


def open_claude():
    return False


def start_watchers(on_text, on_flash, poll_seconds=1.5, watch_notifications=True, watch_flash=True):
    log("no notification watcher on this operating system")
