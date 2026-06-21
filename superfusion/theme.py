"""Palette, fonts and ttk styling — kept in one place so the whole window
reads as a single sheet of warm paper.

The colours are lifted from my site (archieapa.com): a technical-wiki look
with an ink-on-paper base and a warm amber / cool teal accent pair that
mirror the two ends of a colour-temperature scale.
"""

import tkinter.font as tkfont
from tkinter import ttk

import customtkinter as ctk

# ── Palette ──────────────────────────────────────────────────────────────────
PAGE_BG   = "#FAFAF7"   # paper
PANEL     = "#F2F1EB"   # slightly recessed panel
CARD      = "#FFFFFF"
TEXT      = "#232830"   # ink
SUBTLE    = "#5D6470"   # muted
BORDER    = "#E1DFD5"   # hairline
CHIP_BG   = "#ECEAE1"

# Warm end (amber) — the "make something" colour, used for the primary action.
AMBER      = "#B06A12"
AMBER_DARK = "#8F560E"
AMBER_SOFT = "#FBF3E4"

# Cool end (teal) — the interactive colour: headings, selection, focus.
ACCENT      = "#2E6F8E"
ACCENT_DARK = "#1E5C7A"
ACCENT_SOFT = "#EAF2F6"

# Console keeps the site's dark-paper values so the log feels like a terminal.
LOG_BG = "#1B1E24"
LOG_FG = "#E8E6DF"

# The colour-temperature strip under the header. Same stops as the site's bar.
KELVIN_STOPS = [
    (0.00, "#B06A12"),
    (0.18, "#D99A45"),
    (0.38, "#EFE0BD"),
    (0.50, "#FAFAF7"),
    (0.62, "#CFE2EC"),
    (0.82, "#6FA3BE"),
    (1.00, "#2E6F8E"),
]

# Resolved in setup() once a Tk root exists. Space Grotesk / IBM Plex Mono are
# what the site uses; fall back to whatever the machine has.
FAMILY = "Segoe UI"
MONO   = "Consolas"


def font(size=12, weight="normal"):
    return ctk.CTkFont(family=FAMILY, size=size, weight=weight)


def _first_installed(root, candidates, fallback):
    available = set(tkfont.families(root))
    for name in candidates:
        if name in available:
            return name
    return fallback


def setup(root):
    global FAMILY, MONO
    FAMILY = _first_installed(root, ["Space Grotesk", "Segoe UI", "Inter"], "Segoe UI")
    MONO   = _first_installed(root, ["IBM Plex Mono", "Cascadia Mono", "Consolas"],
                              "Consolas")

    ctk.set_appearance_mode("light")

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Treeview",
                    background=CARD, foreground=TEXT, fieldbackground=CARD,
                    rowheight=27, font=(FAMILY, 10), borderwidth=0)
    style.configure("Treeview.Heading",
                    background=PANEL, foreground=SUBTLE,
                    font=(FAMILY, 8, "bold"), relief="flat", padding=[6, 6])
    style.map("Treeview",
              background=[("selected", ACCENT)],
              foreground=[("selected", "#FFFFFF")])
    style.configure("TScrollbar",
                    background=PANEL, troughcolor=PAGE_BG,
                    bordercolor=PAGE_BG, arrowcolor=SUBTLE)
    # Tighter tree indent so nested sequence numbers stay put.
    style.configure("Fusion.Treeview", indent=10)
