"""Small shared widgets and helpers."""

import datetime
import tkinter as tk
from tkinter import ttk, filedialog

import customtkinter as ctk

from . import theme


# ── File pickers ─────────────────────────────────────────────────────────────

def browse_save(var, title="Save merged PDF as"):
    path = filedialog.asksaveasfilename(
        title=title, filetypes=[("PDF files", "*.pdf")], defaultextension=".pdf")
    if path:
        var.set(path)


# ── Little building blocks ───────────────────────────────────────────────────

def field_label(parent, text):
    return ctk.CTkLabel(parent, text=text, text_color=theme.SUBTLE,
                        font=theme.font(11, "bold"), anchor="w")


def hint_label(parent, text, wraplength=560):
    return ctk.CTkLabel(parent, text=text, text_color=theme.SUBTLE,
                        font=theme.font(11), anchor="w",
                        wraplength=wraplength, justify="left")


def keep_scroll(widget):
    """Let a list eat its own mouse wheel instead of scrolling the page
    behind it."""
    widget.bind("<MouseWheel>",
                lambda e: widget.yview_scroll(-1 * (e.delta // 120), "units") or "break")


def height_grip(parent, tree, row_px=24, min_rows=3):
    """A thin drag handle that grows / shrinks a Treeview by whole rows."""
    grip = tk.Frame(parent, bg=theme.BORDER, height=5, cursor="sb_v_double_arrow")
    state = {"y": None, "acc": 0}

    def press(e):
        state["y"], state["acc"] = e.y_root, 0

    def drag(e):
        if state["y"] is None:
            return
        state["acc"] += e.y_root - state["y"]
        state["y"] = e.y_root
        if abs(state["acc"]) >= row_px:
            delta = int(state["acc"] // row_px)
            state["acc"] -= delta * row_px
            tree.configure(height=max(min_rows, tree.cget("height") + delta))

    grip.bind("<ButtonPress-1>", press)
    grip.bind("<B1-Motion>", drag)
    grip.bind("<ButtonRelease-1>", lambda e: state.update(y=None, acc=0))
    return grip


class KelvinBar(tk.Canvas):
    """The colour-temperature strip from the site header — a horizontal
    gradient running warm amber → paper → cool teal. Repaints on resize."""

    def __init__(self, parent, height=4, **kw):
        super().__init__(parent, height=height, highlightthickness=0,
                         bd=0, bg=theme.PAGE_BG, **kw)
        self.bind("<Configure>", lambda e: self._paint(e.width))

    @staticmethod
    def _lerp(a, b, t):
        return int(round(a + (b - a) * t))

    def _colour_at(self, t):
        stops = theme.KELVIN_STOPS
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if t <= p1:
                span = (t - p0) / (p1 - p0) if p1 > p0 else 0
                r0, g0, b0 = self.winfo_rgb(c0)
                r1, g1, b1 = self.winfo_rgb(c1)
                return "#{:04x}{:04x}{:04x}".format(
                    self._lerp(r0, r1, span),
                    self._lerp(g0, g1, span),
                    self._lerp(b0, b1, span))
        return stops[-1][1]

    def _paint(self, width):
        self.delete("all")
        if width < 2:
            return
        for x in range(width):
            self.create_line(x, 0, x, self.winfo_height(),
                             fill=self._colour_at(x / (width - 1)))


class Section(ctk.CTkFrame):
    """A titled card that folds away when you click its header."""

    def __init__(self, parent, title, expanded=True, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self.columnconfigure(0, weight=1)
        self._open = expanded
        self._title = title

        self._head = ctk.CTkButton(
            self, text=self._head_text(), anchor="w",
            fg_color="transparent", hover_color=theme.PANEL,
            text_color=theme.ACCENT_DARK, font=theme.font(12, "bold"),
            height=30, corner_radius=6, command=self._toggle)
        self._head.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))

        self.body = ctk.CTkFrame(self, fg_color=theme.CARD, corner_radius=8,
                                 border_width=1, border_color=theme.BORDER)
        if expanded:
            self.body.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))

    def _head_text(self):
        return ("▾   " if self._open else "▸   ") + self._title

    def _toggle(self):
        if self._open:
            self.body.grid_remove()
        else:
            self.body.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))
        self._open = not self._open
        self._head.configure(text=self._head_text())


class LogPanel(tk.Frame):
    """Dark console-style output pane with colour-tagged lines."""

    def __init__(self, parent, **kw):
        super().__init__(parent, bg=theme.LOG_BG, **kw)
        self.txt = tk.Text(self, bg=theme.LOG_BG, fg=theme.LOG_FG,
                           font=(theme.MONO, 9), wrap="word",
                           state="disabled", relief="flat", bd=0,
                           insertbackground=theme.LOG_FG)
        sb = ttk.Scrollbar(self, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        sb.pack(side="right", fill="y")

        self.txt.tag_config("ok",      foreground="#7FB68A")
        self.txt.tag_config("err",     foreground="#D98A7A")
        self.txt.tag_config("hdr",     foreground="#6FA3BE", font=(theme.MONO, 9, "bold"))
        self.txt.tag_config("sep",     foreground="#4A515C")
        self.txt.tag_config("sep_lbl", foreground="#C6CAD1", font=(theme.MONO, 9, "bold"))

    def write(self, msg, tag=""):
        self.txt.configure(state="normal")
        self.txt.insert("end", msg + "\n", tag)
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def separator(self, run_num, label):
        now  = datetime.datetime.now().strftime("%d %b %Y  %H:%M:%S")
        rule = "─" * 52
        self.txt.configure(state="normal")
        if self.txt.index("end-1c") != "1.0":
            self.txt.insert("end", "\n", "sep")
        self.txt.insert("end", f" {rule}\n", "sep")
        self.txt.insert("end", f"  Run {run_num}  ·  {label}  ·  {now}\n", "sep_lbl")
        self.txt.insert("end", f" {rule}\n", "sep")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def clear(self):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.configure(state="disabled")
