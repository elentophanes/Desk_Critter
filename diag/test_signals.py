# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for critter_signals.py: several sources reporting at once, and none of it getting lost.
No screen, no files, no waiting (the clock is made up), and your real critter isn't touched.

    py diag\\test_signals.py          (macOS: python3 diag/test_signals.py)

Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, REPO)
import critter_signals as cs                                            # noqa: E402
from critter_signals import CLAUDE, SCRIPTS, Signals, source_of         # noqa: E402

CODE = "3f2a9c1e-aaaa"         # Claude Code session ids look like this
CODE2 = "77b0d4e2-bbbb"
results = []


def play(*events, signals=None):
    """Feed (time, kind, session[, text]) events; returns the Signals and what each event returned."""
    s = signals or Signals()
    return s, [s.handle(kind, session, text[0] if text else kind, now) for now, kind, session, *text in events]


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   ({detail})" if detail and not ok else ""))


def texts(s):
    return [x.text for x in s.unseen()]


# ---------- sources ----------
check("the tools' sessions belong to Scripts",
      all(source_of(x) == SCRIPTS for x in ("run-12", "scad-12", "watch-12", "manual")))
check("everything else belongs to Claude",
      all(source_of(x) == CLAUDE for x in (CODE, "claude-chat", "", cs.APP_SESSION, cs.FLASH_SESSION)))

# ---------- working ----------
s, _ = play((0, "busy", CODE), (1, "busy", "run-1"))
check("both sources show as working, in a fixed order", s.working() == [CLAUDE, SCRIPTS], s.working())
play((2, "done", CODE), signals=s)
check("Claude finishing leaves the script working", s.working() == [SCRIPTS])
play((3, "tick", CODE), signals=s)
check("a late tick doesn't undo 'finished'", s.working() == [SCRIPTS])
play((4, "busy", CODE), signals=s)
check("a new turn does", s.working() == [CLAUDE, SCRIPTS])
s.expire(4 + cs.WORKING_TIMEOUT)
check("silent for exactly the timeout: still working", CLAUDE in s.working())
s.expire(5 + cs.WORKING_TIMEOUT)
check("silent for longer: forgotten", s.working() == [])
s, _ = play((0, "busy", CODE), (1, "help", CODE))
check("waiting for you isn't working", s.working() == [] and s.alert)
s, _ = play((0, "busy", CODE), (1, "end", CODE), (2, "tick", CODE))
check("a late tick doesn't reopen a closed session", s.working() == [])
s, _ = play(*[(i, "done", f"session-{i}") for i in range(cs.FINISHED_MAX + 50)])
check("the list of ended sessions stays short, and keeps the newest",
      len(s.finished) == cs.FINISHED_MAX and f"session-{cs.FINISHED_MAX + 49}" in s.finished)

# ---------- finished and alert at the same time ----------
s, said = play((0, "help", "run-1"), (1, "end", "run-1"), (2, "done", CODE))
check("finished during an alert: the alert shows, no second sound", s.alert and not s.done and said == ["alert", None, None])
s.seen(SCRIPTS)
check("after the alert is seen the green eyes appear", s.done and not s.alert)
s.seen(CLAUDE)
check("and after that nothing is left", not s.done and not s.alert and s.unseen() == [])
s, said = play((0, "done", "run-1"), (1, "help", CODE))
check("an alert after green eyes takes over with a sound", s.alert and said == ["done", "alert"])
s.seen(CLAUDE)
check("and the green eyes come back", s.done)
s, said = play((0, "done", CODE), (1, "done", "run-1"))
check("a second 'finished' is quiet, but kept", said == ["done", None] and len(s.unseen()) == 2)

# ---------- alerts calm down ----------
s, _ = play((0, "help", "run-1"))
check("an alert bounces", s.bouncing(0) and s.bouncing(cs.BOUNCE_SECONDS - 0.1))
check("then calms down, but stays", not s.bouncing(cs.BOUNCE_SECONDS) and s.alert)
_, said = play((5, "help", CODE), signals=s)
check("another source alerts during the bounce: sound again", said == ["alert"])
check("and bounces for its own full time", s.bouncing(4 + cs.BOUNCE_SECONDS) and not s.bouncing(5 + cs.BOUNCE_SECONDS))
s, said = play((0, "help", "run-1"), (5, "help", "run-2"), (60, "help", "run-3"))
check("same source: quiet while still bouncing, sound again once calm", said == ["alert", None, "alert"], said)
check("and all three are kept", len(s.unseen()) == 3)
s, said = play((0, "help", CODE), (60, "help", CODE))
check("a reminder from the same Claude session doesn't bounce again", said == ["alert", None] and not s.bouncing(61))
s, _ = play((0, "help", CODE))
s.seen()
_, said = play((10, "help", CODE), signals=s)
check("but once seen, a new request does", said == ["alert"] and s.bouncing(11))
check("nothing bounces without an alert", not Signals().bouncing(0))

# ---------- each source clears its own ----------
s, _ = play((0, "help", "run-1"), (1, "help", CODE), (2, "done", CODE2))
s.seen(CLAUDE)
check("opening Claude clears only Claude's signals", s.alert and [x.source for x in s.unseen()] == [SCRIPTS])
s, _ = play((0, "help", CODE), (1, "done", "run-1"))
s.seen(CLAUDE)
check("the script's green eyes stay too", s.done)
s.seen()
check("seeing everything clears everything", s.unseen() == [])

# ---------- solved by itself ----------
s, _ = play((0, "help", CODE), (1, "help", CODE2), (2, "busy", CODE))
check("a session that works again clears its own alert, not another's", [x.session for x in s.unseen()] == [CODE2])
s, _ = play((0, "help", CODE), (1, "tick", CODE))
check("a tick doesn't clear it: another tool call may be waiting", s.alert)
s, said = play((0, "help", CODE), (60, "done", CODE))
check("finishing turns its alert into green eyes", s.done and said == ["alert", "done"])
s, _ = play((0, "help", CODE), (1, "end", CODE))
check("closing the session clears its alert", not s.alert)
s, _ = play((0, "done", CODE), (60, "help", CODE), (70, "busy", CODE))
check("a session's older 'finished' doesn't return after its alert", not s.done)
for session, what in (("run-1", "a failed command"), ("scad-1", "a failed render"), ("watch-1", "an empty export")):
    s, _ = play((0, "help", session), (0, "end", session))
    check(f"{what} sends 'help' then 'end': the alert stays", s.alert and s.working() == [])
s, _ = play((0, "help", "watch-1", "empty.stl"), (0, "end", "watch-1"), (9, "done", "watch-1", "good.stl"))
check("a good export doesn't hide the empty one", texts(s) == ["empty.stl", "good.stl"], texts(s))
for session in ("manual", "claude-chat", ""):
    s, _ = play((0, "help", session), (9, "done", session), (10, "busy", session))
    check(f"shared session name {session!r}: 'done' doesn't clear someone else's alert", s.alert)
s, _ = play((0, "help", "run-7"), (0, "end", "run-7"), (500, "busy", "run-7"))
check("a new command that gets the same number doesn't clear the old alert", s.alert)

# ---------- the same thing reported twice ----------
s, said = play((0, "done", CODE, "Repo | Claude Code finished"))
said.append(s.notification("done", "My chat | All tests pass", 1.5))
check("hook, then notification: one signal, with the clearer text",
      said == ["done", None] and texts(s) == ["My chat | All tests pass"] and len(s.history) == 1, texts(s))
s = Signals()
said = [s.notification("help", "Claude needs your permission", 0), s.handle("help", CODE, "hook", 1)]
check("notification, then hook: one signal", said == ["alert", None] and texts(s) == ["Claude needs your permission"])
s.handle("busy", CODE, "", 5)
check("and it now belongs to the session, which can solve it", not s.alert)
s, _ = play((0, "done", CODE))
s.seen()
check("seen before the notification arrives: stays seen", s.notification("done", "x", 1) is None and not s.done)
s, _ = play((0, "done", CODE), (0.5, "done", CODE2))
s.notification("done", "one", 1)
s.notification("done", "two", 1.2)
check("two sessions and two notifications: two signals", len(s.unseen()) == 2 and len(s.history) == 2)
s, _ = play((0, "done", CODE))
s.notification("done", "later", 1 + cs.DUPLICATE_SECONDS)
check("a much later notification is a new signal", len(s.unseen()) == 2)
s, _ = play((0, "done", CODE), (1, "done", "run-1"))
check("Claude and a script at the same moment are never combined", len(s.history) == 2)
s, _ = play((0, "done", CODE), (60, "busy", CODE))
s.notification("help", "waiting", 60)
play((60.2, "help", CODE), (70, "busy", CODE), signals=s)
check("notification first: the older 'finished' doesn't return either", not s.done)

# ---------- Claude waves with its own tool, and then finishes ----------
CHAT = cs.CHAT_SESSION
s, said = play((0, "done", CHAT, "Tests are ready"), (6, "done", CODE, "Repo | Claude Code finished"))
said.append(s.notification("done", "My chat | a summary", 10))
check("wave, finished and notification: one signal, with Claude's own words",
      said == ["done", None, None] and texts(s) == ["Tests are ready"] and len(s.history) == 1, texts(s))
s, said = play((0, "help", CHAT, "Shall I go on?"), (6, "done", CODE))
said.append(s.notification("done", "My chat | a summary", 10))
check("alert, finished and notification: one alert, no green eyes behind it",
      said == ["alert", None, None] and texts(s) == ["Shall I go on?"] and len(s.history) == 1, texts(s))
play((60, "busy", CODE), signals=s)
check("answering Claude clears that alert", not s.alert and not s.done)
s, _ = play((0, "help", CHAT))
s.seen()
_, said = play((6, "done", CODE), signals=s)
check("seen before it finishes: no green eyes for the same thing", said == [None] and not s.done)
s, _ = play((0, "done", CHAT), (1 + cs.CHAT_SECONDS, "done", CODE))
check("finishing much later is a new signal", len(s.unseen()) == 2)
s, _ = play((0, "done", CHAT), (3, "done", CODE), (5, "done", CODE2))
check("one wave stands for one session only", len(s.unseen()) == 2)
s, _ = play((0, "done", CHAT), (3, "done", "run-1"))
check("a script finishing just after it is its own signal", len(s.unseen()) == 2)

# ---------- taskbar flash ----------
s = Signals()
check("a flash alone alerts", s.flash(0) == "alert" and s.alert)
check("the same flash's notification and hook are combined with it",
      s.notification("help", "needs you", 1) is None and s.handle("help", CODE, "hook", 2) is None
      and texts(s) == ["needs you"] and len(s.history) == 1, (texts(s), list(s.history)))
s, _ = play((0, "done", CODE))
check("a flash just after 'finished' isn't an alert", s.flash(10) is None and not s.alert)
s.seen()
check("not even when that was already seen", s.flash(12) is None)
check("a later one is", s.flash(cs.FLASH_IGNORE_SECONDS) == "alert")
s, _ = play((0, "done", "run-1"))
check("a script finishing doesn't hide a flash from Claude", s.flash(1) == "alert")
s, _ = play((0, "help", CODE))
check("a flash during Claude's alert adds nothing", s.flash(100) is None and len(s.unseen()) == 1)

# ---------- the printer ----------
PRINTER = cs.PRINTER
check("the printer is its own source, with its own dot", source_of("printer") == PRINTER and play((0, "busy", "printer"))[0].working() == [PRINTER])
s, said = play((0, "done", CHAT, "Claude's words"), (3, "done", "printer", "Finished"))
check("Claude waving just before the printer finishes: two signals", len(s.unseen()) == 2, texts(s))
s, _ = play((0, "help", "printer", "Paused"), (60, "busy", "printer"))
check("resuming the print clears its alert", not s.alert and s.working() == [PRINTER])
s, _ = play((0, "done", "printer", "Finished"), (60, "busy", "printer"), (90, "help", "printer", "Paused"))
check("a finished print isn't forgotten when the next one pauses", texts(s) == ["Paused", "Finished"], texts(s))
s, _ = play((0, "help", "printer"))
s.seen(CLAUDE)
check("opening Claude doesn't clear the printer's alert", s.alert)

# ---------- what the printer makes ----------
def grow(*steps, s=None):
    """How far the thing has grown after each (percent, layer), of 3 layers."""
    s = s or play((0, "busy", "printer"))[0]
    out = []
    for percent, layer in steps:
        s.handle("tick", "printer", f"{percent}% layer {layer} of 3, printing", 1)
        out.append(round(s.job.grown, 2))
    return s, out


s, real = grow((0, 0), (35, 0), (36, 1), (50, 1), (65, 1), (66, 2), (75, 2), (79, 3), (90, 3), (98, 3), (100, 3))     # percentages of a real P1S print
check("nothing exists while it heats and levels, however far the percentage is", real[:3] == [0, 0, 0], real)
check("then it grows within the layers too, never back", real == sorted(real) and real[3] > .1 and real[5] == .33 and real[7] == .67, real)
check("but it isn't finished before the printer says so", real[-1] == .99 and s.job.doing == "printing", real)
s.handle("help", "printer", "Paused", 2)
check("a pause keeps what is there, and stops the head", s.job.grown == .99 and s.job.doing == "")
s.handle("busy", "printer", cs.RESUMED, 3)
check("resuming keeps it too", s.job.grown == .99)
s.handle("done", "printer", "Finished", 4)
check("finished: it stays on the bed", s.job.grown == 1)
s.seen(cs.CLAUDE)
check("also when you have seen something else", s.job is not None)
s.seen()
check("until you have seen it: then the window is empty", s.job is None)
s.handle("busy", "printer", "printing", 5)
s.handle("done", "printer", "Finished", 6)
s.handle("busy", "printer", "printing", 7)
check("or until the next print", s.job.grown == 0)
s.seen()
check("and seeing the last one doesn't touch the new one", s.job is not None)
s.handle("end", "printer", "", 6)
check("cancelled: gone", s.job is None)
s, _ = play((0, "busy", "printer"))
hot = []
for text in ("5%, heating", "9%, bed hot", "50% layer 1 of 5, printing, bed hot", "60% layer 2 of 5, printing"):
    s.handle("tick", "printer", text, 1)
    hot.append(s.hot_at is not None)
check("the bed is hot when the printer says so", hot == [False, True, True, False], hot)
s.handle("tick", "printer", "90% layer 5 of 5, printing, bed hot", 2)
s.handle("done", "printer", "Finished", 3)
s.seen()
check("still hot after the print, also when you have seen it", s.job is None and s.hot_at is not None)
s.handle("tick", "printer", cs.BED_HOT, 500)
s.expire(900)
check("for as long as the printer says so; that isn't work", s.hot_at is not None and s.working() == [] and s.job is None)
s.handle("tick", "printer", cs.COOLED, 950)
check("until it has cooled down", s.hot_at is None and s.working() == [])
for seen in (False, True):
    s = Signals()
    s.handle("busy", "printer", "printing", 0)
    s.handle("done", "printer", "Finished", 3)
    if seen:
        s.seen()
    check(f"ready to remove, 'Finished' {'seen' if seen else 'not seen yet'}: green eyes and the sound again",
          s.handle("done", "printer", "Ready to remove", 900) == "done" and s.done and s.working() == [] and (s.job is None) == seen)
    check("    both are in the history", [x.text for x in s.history] == ["Finished", "Ready to remove"], s.history)
s = Signals()
s.handle("tick", "printer", cs.BED_HOT + ", 47.2 °C", 0)
check("hot, with the temperature: the same, and no work", s.hot_at is not None and s.job is None and s.working() == [])
s.handle("tick", "printer", cs.COOLED + ", 39.9 °C", 1)
check("cooled down, with the temperature: the same", s.hot_at is None and s.job is None and s.working() == [])
s.handle("tick", "printer", "35% layer 2 of 5, printing, bed hot, 55.0 °C", 2)
check("progress with the temperature: the same", s.hot_at == 2 and (s.job.percent, s.job.layer, s.job.layers, s.job.doing) == (35, 2, 5, "printing"))
s, _ = play((0, "busy", "printer"))
colours = [s.job.colour]
for text in ("35% layer 2 of 5, printing, filament #9D2235, bed hot, 55.0 °C", "36% layer 2 of 5, filament #00AE42", "37%, filament #000000, bed hot",
             "38% layer 2 of 5, printing"):
    s.handle("tick", "printer", text, 2)
    colours.append(s.job.colour)
check("the filament's colour: the latest one, and none if it isn't given", colours == ["", "#9D2235", "#00AE42", "#000000", ""], colours)
s.handle("tick", "printer", "40% layer 2 of 5, printing, filament #9D2235, bed hot", 3)
for text in ("41%, filament 9D2235", "41%, filament #9D223", "41%, filament #9D2235FF", "41%, filament #9d2235", "41%, filament red", "41%, bed hot, filament #00AE42"):
    s.handle("tick", "printer", text, 4)
check("anything that isn't a colour: the whole line is ignored", (s.job.percent, s.job.colour) == (40, "#9D2235"), (s.job.percent, s.job.colour))
s.handle("help", "printer", "Paused", 5)
s.handle("busy", "printer", cs.RESUMED, 6)
check("the colour stays after a pause", s.job.colour == "#9D2235")
s.handle("done", "printer", "Finished", 7)
check("and on the finished print", s.job.grown == 1 and s.job.colour == "#9D2235")
s.handle("busy", "printer", "printing", 8)
check("the next print starts without one", s.job.colour == "")
s = Signals()
s.handle("help", CODE, "Claude needs you", 0)
check("but quiet while something else is showing", s.handle("done", "printer", "Ready to remove", 900) is None and s.alert)
s = Signals()
s.handle("tick", "printer", cs.BED_HOT, 0)
check("hot without a print", s.hot_at is not None and s.job is None and s.working() == [])
s.expire(cs.WORKING_TIMEOUT + 1)
check("nothing heard for a long time: we don't know, so not hot", s.hot_at is None)
s = Signals()
check("the printer's connection: nothing known, nothing said", not s.offline)
got = [(s.handle("tick", "printer", text, 0), s.offline, s.working(), s.job, s.alert, s.done) for text in (cs.OFFLINE, cs.ONLINE)]
check("not connected, and connected again: no alert, no dot, no print", got == [(None, True, [], None, False, False), (None, False, [], None, False, False)], got)
s.handle("tick", CODE, cs.OFFLINE, 1)
check("only the printer can say that too", not s.offline)
s, _ = play((0, "busy", "printer"))
s.handle("tick", "printer", "35% layer 2 of 5, printing", 1)
s.handle("tick", "printer", cs.OFFLINE, 2)
check("lost during a print: the dot and the figure stay for now", s.offline and s.working() == ["printer"] and s.job.percent == 35)
s.expire(cs.WORKING_TIMEOUT + 2)
check("but not longer than without a sign of life", s.offline and s.working() == [] and s.job is None)
sys.path.insert(1, os.path.join(REPO, "tools"))
import critter_printer                                                  # noqa: E402
check("the printer tool uses the same words", all(getattr(critter_printer, n) == getattr(cs, n) for n in ("ONLINE", "OFFLINE", "BED_HOT", "COOLED")))
s = Signals()
s.handle("tick", CODE, cs.BED_HOT, 1000)
check("only the printer can say so", s.hot_at is None)
for text, stays in (("Paused at layer 1 of 5", True), ("Failed at layer 1 of 5", False)):
    s, _ = play((0, "busy", "printer"))
    s.handle("tick", "printer", "50% layer 1 of 5, printing", 1)
    s.handle("help", "printer", text, 2)
    before = s.job is not None
    s.seen()
    s.expire(cs.WORKING_TIMEOUT + 3)
    check(f"{text[:6].lower()}, and you have seen it: {'it stays, however long' if stays else 'gone'}", before and (s.job is not None) == stays)
s, _ = play((0, "busy", "printer"))
s.expire(cs.WORKING_TIMEOUT + 1)
check("nothing heard from the printer for a long time: gone", s.job is None)
s = Signals()
s.handle("tick", "printer", "50% layer 2 of 3, printing", 0)
check("the critter starts during a print: halfway through that layer, as a guess", round(s.job.grown, 2) == .5, s.job.grown)
s.handle("tick", "printer", "75% layer 3 of 3, printing", 1)
check("the next layer is counted from its beginning", round(s.job.grown, 2) == .67, s.job.grown)
seen_all, _ = grow((0, 0), (9, 0), *((n, 1) for n in range(10, 23)))
joined, later = grow(*((n, 1) for n in range(22, 28)))
check("a real print, joined at 22%: about as high as when we had seen it all", abs(seen_all.job.grown - later[0]) < .05, (seen_all.job.grown, later))
check("and it goes on growing", later == sorted(later) and later[-1] > later[0] and later[-1] < .33, later)      # (the first of 3 layers)
s.handle("tick", "printer", "80%", 1)
check("no layers known: the percentage", s.job.grown == .8)
s.handle("tick", "printer", "still working", 2)
s.handle("tick", "printer", "101%", 3)
s.handle("tick", CODE, "20%", 4)
check("no number, an impossible one, or another source's: ignored", s.job.grown == .8)

# ---------- what did I miss ----------
s, _ = play((0, "done", "printer", "Finished"), *[(60 * i, "done", CODE, f"n{i}") for i in range(1, 40)])
check("many messages from Claude don't push out the printer's", len(s.history) == cs.HISTORY and s.history[0].text == "Finished"
      and s.history[-1].text == "n39", texts(s))
s, _ = play(*[(60 * i, "done", "printer", f"p{i}") for i in range(6)], *[(60 * i, "done", CODE, f"n{i}") for i in range(10, 40)])
check("it keeps the last few of each", [x.text for x in s.history if x.source == PRINTER] == ["p3", "p4", "p5"], [x.text for x in s.history])
s, _ = play((0, "busy", CODE), (1, "tick", CODE), (2, "done", CODE, "a\tb\n c"), (3, "end", CODE))
check("the history holds only 'finished' and 'needs you', as one line", [x.text for x in s.history] == ["a b c"])
s, _ = play(*[(10 * i, "done", "manual", f"n{i}") for i in range(25)])
check("and only the last ten", [x.text for x in s.history] == [f"n{i}" for i in range(15, 25)])
s, _ = play(*[(10 * i, "help", f"run-{i}") for i in range(25)])
check("but an unseen alert is never dropped", len(s.unseen()) == 25)
s, _ = play((0, "done", CODE, "first"), (1, "help", "run-1", "second"), (2, "help", CODE2, "third"))
check("unseen: alerts first, then by age", texts(s) == ["second", "third", "first"])
check("very long texts are cut", len(play((0, "done", CODE, "x" * 999))[0].unseen()[0].text) == cs.TEXT_MAX)

# ---------- a critter that follows only some sources ----------
s, said = play((0, "help", CODE), (1, "busy", CODE), (2, "help", "run-1"), signals=Signals([SCRIPTS]))
check("other sources are ignored completely", said == [None, None, "alert"] and len(s.history) == 1 and s.working() == [])
check("also the Claude app's flash and notifications", s.flash(100) is None and s.notification("done", "x", 101) is None)

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
