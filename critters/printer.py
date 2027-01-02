# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""3D printer: a closed printer with a face on top. Behind its window a little figure grows with your print (f.job,
from tools/critter_printer.py); when nothing is being printed it just stands there empty and waves like the others.
It prints in two ways (f.bed_moves): the bed goes down, as in most closed printers (CoreXY), or the head goes up.
The figure has the colour of your filament (f.job.colour), if the printer knows it."""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import math

from ._painter import eye, mix, done_pulse, rotate_all, DONE_BRIGHT, DONE_DIM

NAME = "3D printer"
ORDER = 6
SOUND = "printer.wav"              # made by tools/make_sounds.py
SOUND_DONE = "printer_done.wav"

COLOURS = {
    "normal": {"body": "#64748B", "trim": "#475569", "panel": "#E2E8F0", "window": "#1E293B", "light": "#2CCFC0",
               "bed": "#94A3B8", "hot": "#FF7A45", "print": "#B18CF5", "dark": "#2B2B2B", "white": "#FFFFFF", "cheek": "#F5A3A3"},
    "alert":  {"body": "#FF5A36", "trim": "#D9361A", "panel": "#FFF4E6", "window": "#4A1A12", "light": "#FFD34D",
               "bed": "#C98A7A", "hot": "#FF7A45", "print": "#FFD34D", "dark": "#2B2B2B", "white": "#FFFFFF", "cheek": "#F5A3A3"},
}

BED, HEIGHT = 219, 54              # the top of the bed (at its lowest), and how high the finished figure is
OVERLAP = 2                        # more than a pixel at the smallest size: otherwise rounding leaves dark gaps between the lines
TOP = BED - HEIGHT                 # where it prints if the bed moves: just under the head
GLIDE = 36                         # how fast the bed moves, per second: from bottom to top in 1.5 s
LINES = 14                         # the figure is drawn as this many printed lines, however many layers your print has
EDGE, LIGHT_FACE = "#CBD5E1", "#F4F6FA"      # for filament that would be hard to see
EDGE_WIDTH = 2
CLEAR = 3                          # the least contrast between two colours that is easy to see (from the WCAG guidelines)


last_bed = {"t": 0.0, "y": BED}      # where the bed was in the previous frame


def glide(target, t):
    """Where the bed is now, on its way to target. After a gap (or for a single picture) it is there at once."""
    passed, y = t - last_bed["t"], last_bed["y"]
    step = GLIDE * passed if 0 < passed <= .5 else HEIGHT
    last_bed.update(t=t, y=min(max(target, y - step), y + step))
    return last_bed["y"]


def printed_lines(grown):
    return math.ceil(grown * LINES - 1e-9)


def contrast(a, b):
    """1 (the same) to 21 (black and white)."""
    low, high = sorted((luminance(a), luminance(b)))
    return (high + .05) / (low + .05)


def luminance(colour):
    """How light a colour looks, 0 to 1 (WCAG)."""
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [v / 12.92 if v <= .04045 else ((.055 + v) / 1.055) ** 2.4 for v in parts]
    return .2126 * red + green * .7152 + blue * .0722


def figure(p, c, colour, behind, grown, bed, highest):
    """The figure, as far as it is printed, on a bed at this y; nothing above highest, where the nozzle is. behind: the window's colour."""
    dark = contrast(colour, c["dark"]) < CLEAR
    if contrast(colour, behind) < CLEAR:
        for corners in stripes(grown, bed, highest, EDGE_WIDTH):
            p.poly(corners, EDGE)
    other = mix(colour, "#FFFFFF", .20) if dark else mix(colour, "#000000", .10)      # every second line, so that you see them
    for i, corners in enumerate(stripes(grown, bed, highest)):
        p.poly(corners, other if i % 2 else colour)
    if grown >= 1:                                         # finished: it gets a face
        face = LIGHT_FACE if dark else c["dark"]
        for side in (-1, 1):
            p.oval(340 + side * HEIGHT * .15, bed - HEIGHT * .60, 4, 5.4, face)
        p.curve((335, bed - 22), (340, bed - 17), (345, bed - 22), face, 1.8)


def stripes(grown, bed, highest, more=0):
    """The corners of every printed line, from the bottom up; with more, that much larger at the sides and the top."""
    line = HEIGHT / LINES
    for i in range(printed_lines(grown)):
        half = HEIGHT * .40 * math.sqrt(max(0, 1 - ((i + .5) / LINES * 1.75 - .80) ** 2)) + more
        top, bottom = max(bed - (i + 1) * line, highest) - more, bed - i * line + (OVERLAP if i else 0)
        if bottom <= top:
            break
        yield [(340 - half, top), (half + 340, top), (half + 340, bottom), (340 - half, bottom)]


def draw(p, f, c):
    job = getattr(f, "job", None)
    grown, doing = (job.grown, job.doing) if job else (0, "")
    pulse = done_pulse(f)

    # Left arm, feet and cabinet
    p.line([(296, 190), (278, 206), (276, 220)], c["trim"], 9)
    p.oval(276, 222, 6.5, 6.5, c["trim"])
    p.oval(312, 239, 12, 5, c["trim"])
    p.oval(368, 239, 12, 5, c["trim"])
    p.rrect(290, 96, 390, 238, 12, c["body"])

    # Face
    p.rrect(298, 102, 382, 140, 9, c["panel"])
    for x in (322, 358):
        eye(p, f, x, 118, 6.5, 8.5, c["dark"], c["white"])
    p.oval(308, 129, 4, 3.5, c["cheek"])
    p.oval(372, 129, 4, 3.5, c["cheek"])
    p.curve((333, 130), (340, 136), (347, 130), c["dark"], 2.4)

    # Window. It and the power light turn green when the print has finished; the eyes do that for everything, also Claude
    ready = f.done and grown >= 1
    p.rrect(300, 146, 380, 228, 7, mix(c["window"], DONE_DIM, .35 + pulse * .35) if ready else c["window"])
    height = printed_lines(grown) * HEIGHT / LINES
    bed_moves = job and getattr(f, "bed_moves", True)
    sunk = max(grown * HEIGHT, HEIGHT / LINES if grown else 0)     # not in steps of a whole line, but the first one shows at once
    bed = glide(TOP + sunk if bed_moves else BED, f.t)
    if doing == "heating":                                 # it pulses while it heats, and stays orange while it is hot
        plate = mix(c["bed"], c["hot"], .2 + .8 * pulse)
    else:
        plate = c["hot"] if getattr(f, "bed_hot", False) else c["bed"]
    p.rrect(308, bed, 372, bed + 4, 2, plate)
    colour = "" if f.alert else getattr(job, "colour", "")     # an alert has its own colours
    behind = mix(c["window"], DONE_DIM, .525) if ready else c["window"]      # (halfway the pulse: the edge mustn't come and go with it)
    figure(p, c, colour or c["print"], behind, grown, bed, TOP if bed_moves else 0)

    # Print head: just above the figure (so always at the top if the bed moves), going to and fro while it prints; parked when
    # there is nothing to do
    parked = grown >= 1 or not job
    y = 154 if parked else TOP - 9 if bed_moves else max(154, bed - height - 9)
    x = 340 + (math.sin(f.t * 5) * 16 if doing == "printing" else 0)
    p.line([(303, y - 2), (377, y - 2)], c["bed"], 2.5)
    if not grown >= 1:                                     # (out of the way of the finished figure)
        p.rrect(x - 7, y - 6, x + 7, 3 + y, 2, c["panel"])
        p.poly([(x - 3.5, 3 + y), (x + 3.5, 3 + y), (x, y + 8)], c["light"])

    # Power light
    p.oval(382, 233, 2.6, 2.6, mix(DONE_DIM, DONE_BRIGHT, pulse) if ready else c["light"])

    # The right arm waves, drawn last so it is in front
    shoulder = (388, 186)
    arm = [shoulder] + rotate_all([(406, 168), (412, 144)], *shoulder, -f.wave)
    p.line(arm, c["trim"], 9)
    p.oval(*arm[-1], 6.5, 6.5, c["trim"])
