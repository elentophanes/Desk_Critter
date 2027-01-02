# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
The small window next to the critter: the hover bubble (who wanted you) and "What did I miss?".
It only shows what it is given; when it opens and closes is up to desk_critter.pyw.

    panel = Panel(root, plat)
    panel.show(row_list(signals), title, footer)      open it, or replace what it shows
    panel.hide()
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import time
import tkinter as tk

from critter_signals import LABELS

TEXT_LENGTH = 60           # longer messages are cut
GAP = 4                    # px between the window and the critter
BACK, BORDER = "#23262D", "#5A606C"
TEXT, FAINT = "#F2F3F5", "#A3A9B5"
MARKS = {"help": ("!", "#FF6B5E"), "done": ("✓", "#5FE07C")}      # sign and colour: not by colour alone
WORDS = {"help": "needs you", "done": "finished"}


def short(text, length=TEXT_LENGTH):
    return text if len(text) <= length else text[:length - 1].rstrip() + "…"


def when(clock, now=None):
    """'10:42', or 'Fri 10:42' if it wasn't today."""
    then, today = time.localtime(clock), time.localtime(now)
    return time.strftime("%H:%M" if then[:3] == today[:3] else "%a %H:%M", then)


def row_list(signals, now=None):
    """[(kind, source, text, time)] to show for these signals."""
    return [(s.kind, LABELS[s.source], short(s.text) or WORDS[s.kind], when(s.clock, now)) for s in signals]


def place(critter, size, screen, gap=GAP):
    """Top left corner for a window of this size: centred above the critter, or below it if there is no room,
    and always on the screen. critter and screen: (left, top, right, bottom)."""
    left, top, right, bottom = critter
    width, height = size
    x = min(max((left + right - width) // 2, screen[0]), screen[2] - width)
    y = top - gap - height
    if screen[1] > y:
        y = min(bottom + gap, screen[3] - height)
    return x, y


class Panel:
    def __init__(self, root, plat):
        self.root, self.plat = root, plat
        self.window = None

    @property
    def visible(self):
        return self.window is not None

    def show(self, rows, title="", footer="", on_click=None):
        self.hide()
        window = tk.Toplevel(self.root)
        window.withdraw()                              # until it is in the right place
        self.plat.style_panel(window)
        window.config(bg=BORDER)
        inside = tk.Frame(window, padx=10, bg=BACK, pady=7)
        inside.pack(pady=1, padx=1)                    # leaves a thin border
        family, size = self.plat.PANEL_FONT

        def label(text, row, column, colour=TEXT, bold=False, span=1, sticky="w", padx=0):
            tk.Label(inside, text=text, bg=BACK, fg=colour, font=(family, size, "bold" if bold else "normal"),
                     justify="left").grid(row=row, column=column, columnspan=span, sticky=sticky, padx=padx)

        if title:
            label(title, 0, 0, bold=True, span=4)
        for i, (kind, source, text, clock) in enumerate(rows, 1):
            sign, colour = MARKS[kind]
            label(sign, i, 0, colour, bold=True)
            label(source, i, 1, padx=(6, 8), bold=True)
            label(text, i, 2)
            label(clock, i, 3, FAINT, padx=(12, 0), sticky="e")
        if footer:
            label(footer, len(rows) + 1, 0, FAINT, span=4)
        if on_click:
            for widget in (window, inside, *inside.winfo_children()):
                widget.bind("<Button-1>", on_click)
        window.update_idletasks()
        x, y = place(self.critter_box(), (window.winfo_reqwidth(), window.winfo_reqheight()),
                     self.plat.virtual_screen(self.root))
        window.geometry(f"+{x}+{y}")
        window.deiconify()
        self.window = window

    def critter_box(self):
        x, y = self.root.winfo_x(), self.root.winfo_y()
        return x, y, x + self.root.winfo_width(), y + self.root.winfo_height()

    def hide(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None
