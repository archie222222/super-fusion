"""The main window: masthead, the file list, and the output log."""

import json
import queue
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from . import __version__, APP_NAME, theme
from .paths import resource_path
from .filelist import FusionPanel
from .widgets import KelvinBar, LogPanel

try:
    from tkinterdnd2 import TkinterDnD
    HAS_DND = True
except ImportError:
    HAS_DND = False

if HAS_DND:
    class _Root(ctk.CTk, TkinterDnD.DnDWrapper):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.TkdndVersion = TkinterDnD._require(self)
else:
    _Root = ctk.CTk


class App(_Root):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME}  v{__version__}")
        self.geometry("820x820")
        self.minsize(700, 620)
        theme.setup(self)
        self.configure(fg_color=theme.PAGE_BG)
        try:
            self.iconbitmap(resource_path("favicon.ico"))
        except Exception:
            pass

        self.log_q = queue.Queue()
        self._run_count = 0
        self._current_file = None   # last opened / saved .sfusion path
        self._running = False       # a worker thread is active

        self._build_menubar()
        self._build_header()
        self._build_main_area()
        self.after(100, self._poll)

    # ── Layout ───────────────────────────────────────────────────────────────

    def _build_menubar(self):
        menubar = tk.Menu(self, bg=theme.CARD, fg=theme.TEXT,
                          activebackground=theme.ACCENT,
                          activeforeground="#FFFFFF", relief="flat", bd=0)
        self.configure(menu=menubar)

        def submenu():
            return tk.Menu(menubar, tearoff=0, bg=theme.CARD, fg=theme.TEXT,
                           activebackground=theme.ACCENT,
                           activeforeground="#FFFFFF")

        file_menu = submenu()
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Save", command=self._session_save,
                              accelerator="Ctrl+S")
        file_menu.add_command(label="Save As…", command=self._session_save_as,
                              accelerator="Ctrl+Shift+S")
        file_menu.add_command(label="Open…", command=self._session_load,
                              accelerator="Ctrl+O")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)

        help_menu = submenu()
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Shortcuts…", command=self._show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="About…", command=self._show_about)

        self.bind_all("<Control-s>", lambda e: self._session_save())
        self.bind_all("<Control-S>", lambda e: self._session_save_as())
        self.bind_all("<Control-o>", lambda e: self._session_load())

    def _build_header(self):
        KelvinBar(self, height=4).pack(fill="x")

        header = ctk.CTkFrame(self, fg_color=theme.PAGE_BG, corner_radius=0, height=62)
        header.pack(fill="x")
        header.pack_propagate(False)

        # Site mark — click it to open archieapa.com.
        try:
            from PIL import Image
            img = Image.open(resource_path("favicon.png"))
            self._logo = ctk.CTkImage(light_image=img, size=(40, 40))
            logo = ctk.CTkLabel(header, image=self._logo, text="", cursor="hand2")
            logo.pack(side="left", padx=(18, 0), pady=8)
            logo.bind("<Button-1>", self._open_site)
        except Exception:
            pass

        title = ctk.CTkFrame(header, fg_color="transparent")
        title.pack(side="left", padx=(12, 18), pady=8)
        ctk.CTkLabel(title, text="Super Fusion", text_color=theme.TEXT,
                     font=theme.font(21, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(title, text="PDF MERGE UTILITY", text_color=theme.SUBTLE,
                     font=theme.font(11), anchor="w").pack(anchor="w")

        self.run_btn = ctk.CTkButton(header, text="Super Fusion",
                                     command=self._run,
                                     fg_color=theme.AMBER, hover_color=theme.AMBER_DARK,
                                     text_color="#FFFFFF",
                                     font=theme.font(13, "bold"),
                                     height=36, corner_radius=7)
        self.run_btn.pack(side="right", padx=18, pady=13)

        ctk.CTkFrame(self, fg_color=theme.BORDER, height=1).pack(fill="x")

    def _open_site(self, _event=None):
        webbrowser.open("https://archieapa.com")

    def _build_main_area(self):
        # Vertical paned window: the file list on top, resizable log below.
        self._paned = tk.PanedWindow(self, orient="vertical", sashwidth=5,
                                     sashrelief="flat", bg=theme.BORDER, sashpad=0)
        self._paned.pack(fill="both", expand=True)

        top = tk.Frame(self._paned, bg=theme.PAGE_BG)
        self.panel = FusionPanel(top, self.log_q)
        self.panel.pack(fill="both", expand=True, padx=6, pady=(4, 0))
        self._paned.add(top, stretch="always", minsize=200)

        # Log pane: a slim always-visible bar plus the collapsible console.
        BAR_H = 26
        self._log_expanded = True
        self._saved_sash_y = None

        log_frame = tk.Frame(self._paned, bg=theme.LOG_BG)
        bar = tk.Frame(log_frame, bg=theme.PANEL, height=BAR_H)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="  OUTPUT LOG", bg=theme.PANEL, fg=theme.SUBTLE,
                 font=(theme.FAMILY, 8, "bold")).pack(side="left", pady=3)
        self._log_toggle = tk.Button(bar, text="▼", bg=theme.PANEL,
                                     fg=theme.SUBTLE, font=(theme.FAMILY, 8, "bold"),
                                     relief="flat", bd=0, cursor="hand2",
                                     activebackground=theme.PANEL,
                                     command=self._toggle_log)
        self._log_toggle.pack(side="left", padx=2)
        tk.Button(bar, text="Clear", bg=theme.PANEL, fg=theme.SUBTLE,
                  font=(theme.FAMILY, 8), relief="flat", bd=0,
                  activebackground=theme.PANEL,
                  command=lambda: self.log.clear()).pack(side="right", padx=10)
        self.log = LogPanel(log_frame)
        self.log.pack(fill="both", expand=True)
        self._paned.add(log_frame, stretch="never", minsize=BAR_H)

        self.log.write("Ready.  Add some PDFs above, arrange them, then hit "
                       "\"Super Fusion\".", "hdr")
        self.after(200, self._init_sash)

    def _init_sash(self):
        h = self._paned.winfo_height()
        if h > 1:
            self._paned.sash_place(0, 0, int(h * 0.78))

    def _toggle_log(self):
        h = self._paned.winfo_height()
        if self._log_expanded:
            self._saved_sash_y = self._paned.sash_coord(0)[1]
            self._paned.sash_place(0, 0, h - 26)
            self._log_toggle.configure(text="▲")
        else:
            y = self._saved_sash_y or int(h * 0.78)
            self._paned.sash_place(0, 0, y)
            self._log_toggle.configure(text="▼")
        self._log_expanded = not self._log_expanded

    # ── Running ──────────────────────────────────────────────────────────────

    def _run(self):
        if self._running:
            return
        self._run_count += 1
        self.log.separator(self._run_count, "Super Fusion")
        if self.panel.start():
            self._running = True
            self.run_btn.configure(fg_color=theme.ACCENT, hover_color=theme.ACCENT_DARK,
                                   text="■  Cancel", command=self._cancel)

    def _cancel(self):
        self.panel.cancel()
        self.run_btn.configure(state="disabled", text="Cancelling…")

    def _reset_run_btn(self):
        self.run_btn.configure(state="normal", text="Super Fusion",
                               fg_color=theme.AMBER, hover_color=theme.AMBER_DARK,
                               command=self._run)

    def _poll(self):
        try:
            while True:
                tag, msg = self.log_q.get_nowait()
                if tag == "__done__":
                    self._running = False
                    self._reset_run_btn()
                else:
                    self.log.write(msg, tag)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    # ── Save / open ──────────────────────────────────────────────────────────

    def _session_save(self):
        if self._current_file:
            self._write_session(self._current_file)
        else:
            self._session_save_as()

    def _session_save_as(self):
        path = filedialog.asksaveasfilename(
            title="Save Project As", defaultextension=".sfusion",
            filetypes=[("Super Fusion Project", "*.sfusion"), ("All files", "*.*")])
        if path:
            self._write_session(path)

    def _write_session(self, path):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.panel.get_state(), f, indent=2, ensure_ascii=False)
            self._current_file = path
            self.log.write(f"Project saved to: {path}", "ok")
        except Exception as exc:
            messagebox.showerror("Save Failed", str(exc))

    def _session_load(self):
        path = filedialog.askopenfilename(
            title="Open Project",
            filetypes=[("Super Fusion Project", "*.sfusion"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                state = json.load(f)
            self.panel.set_state(state)
            self._current_file = path
            self.log.write(f"Project opened from: {path}", "ok")
        except Exception as exc:
            messagebox.showerror("Open Failed", str(exc))

    # ── Help windows ─────────────────────────────────────────────────────────

    SHORTCUT_SECTIONS = [
        ("Project", [
            ("Ctrl + S",           "Save to the current file (or prompt if none)"),
            ("Ctrl + Shift + S",   "Save as a new file"),
            ("Ctrl + O",           "Open a saved project"),
        ]),
        ("File list", [
            ("Delete",             "Remove selected item(s)"),
            ("Ctrl + Space",       "Toggle bookmark on selected item(s)"),
            ("Ctrl + Tab",         "Indent selected item(s) one level deeper"),
            ("Ctrl + Shift + Tab", "Outdent selected item(s) one level up"),
            ("F2",                 "Rename the bookmark of the selected item"),
            ("Double-click",       "Edit the Bookmark Name cell"),
            ("Right-click",        "Context menu: preview, replace, remove, indent / outdent"),
            ("Right-click header", "Toggle column visibility"),
        ]),
    ]

    def _show_shortcuts(self):
        if getattr(self, "_shortcuts_win", None) and self._shortcuts_win.winfo_exists():
            self._shortcuts_win.lift()
            return
        win = ctk.CTkToplevel(self, fg_color=theme.PAGE_BG)
        win.title("Shortcuts")
        win.resizable(False, False)
        win.transient(self)
        self._shortcuts_win = win

        KelvinBar(win, height=4).pack(fill="x")
        ctk.CTkLabel(win, text="Shortcuts", text_color=theme.TEXT,
                     font=theme.font(16, "bold")).pack(anchor="w", padx=20, pady=(12, 0))

        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", padx=20, pady=14)

        row = 0
        for section, shortcuts in self.SHORTCUT_SECTIONS:
            if row > 0:
                ctk.CTkFrame(body, fg_color=theme.BORDER, height=1).grid(
                    row=row, column=0, columnspan=2, sticky="ew", pady=(10, 4))
                row += 1
            ctk.CTkLabel(body, text=section.upper(), text_color=theme.AMBER,
                         font=theme.font(11, "bold"), anchor="w").grid(
                row=row, column=0, columnspan=2, sticky="w", pady=(4, 6))
            row += 1
            for keys, desc in shortcuts:
                ctk.CTkLabel(body, text=keys, text_color=theme.TEXT,
                             font=theme.font(11, "bold"), anchor="w",
                             width=170).grid(row=row, column=0, sticky="w",
                                             padx=(8, 8), pady=1)
                ctk.CTkLabel(body, text=desc, text_color=theme.SUBTLE,
                             font=theme.font(11), anchor="w").grid(
                    row=row, column=1, sticky="w", pady=1)
                row += 1

        ctk.CTkButton(win, text="Close", command=win.destroy, width=90,
                      fg_color=theme.ACCENT, hover_color=theme.ACCENT_DARK,
                      font=theme.font(12)).pack(pady=(4, 16))

        win.update_idletasks()
        x = self.winfo_x() + (self.winfo_width()  - win.winfo_width())  // 2
        y = self.winfo_y() + (self.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{x}+{y}")

    def _show_about(self):
        if getattr(self, "_about_win", None) and self._about_win.winfo_exists():
            self._about_win.lift()
            return
        win = ctk.CTkToplevel(self, fg_color=theme.PAGE_BG)
        win.title("About")
        win.resizable(False, False)
        win.transient(self)
        self._about_win = win

        KelvinBar(win, height=4).pack(fill="x")

        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", padx=24, pady=(16, 4))
        ctk.CTkLabel(head, text="Super Fusion", text_color=theme.TEXT,
                     font=theme.font(22, "bold")).pack(anchor="w")
        ctk.CTkLabel(head, text="PDF MERGE UTILITY", text_color=theme.SUBTLE,
                     font=theme.font(11)).pack(anchor="w")

        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", padx=24, pady=8)

        def info_row(label, value):
            ctk.CTkLabel(body, text=label.upper(), text_color=theme.SUBTLE,
                         font=theme.font(10, "bold"), anchor="w").pack(anchor="w")
            ctk.CTkLabel(body, text=value, text_color=theme.TEXT,
                         font=theme.font(12), anchor="w").pack(anchor="w", pady=(0, 8))

        info_row("Author",     "Archie A. Apa")
        info_row("Version",    __version__)
        info_row("Built with", "Python 3  ·  CustomTkinter  ·  PyMuPDF")

        ctk.CTkFrame(win, fg_color=theme.BORDER, height=1).pack(fill="x", padx=24)

        features = ctk.CTkFrame(win, fg_color="transparent")
        features.pack(fill="x", padx=24, pady=14)
        ctk.CTkLabel(features, text="WHAT IT DOES", text_color=theme.AMBER,
                     font=theme.font(10, "bold")).pack(anchor="w", pady=(0, 6))
        for line in [
            "Merges any number of PDFs into one, in whatever order you arrange them",
            "Nest files into a hierarchy — the outline follows the nesting",
            "Tick a row to drop a bookmark; rename it inline",
            "Drag PDFs straight in from File Explorer",
            "Save the arrangement as a project and pick it up later",
        ]:
            ctk.CTkLabel(features, text=f"·  {line}", text_color=theme.TEXT,
                         font=theme.font(10), anchor="w", wraplength=440,
                         justify="left").pack(anchor="w", pady=1)

        ctk.CTkFrame(win, fg_color=theme.BORDER, height=1).pack(fill="x", padx=24)

        footer = ctk.CTkFrame(win, fg_color="transparent")
        footer.pack(fill="x", padx=24, pady=12)
        ctk.CTkLabel(footer, text="archieapa.com",
                     text_color=theme.SUBTLE, font=theme.font(10)).pack(side="left")
        ctk.CTkButton(footer, text="Close", command=win.destroy, width=80,
                      fg_color=theme.ACCENT, hover_color=theme.ACCENT_DARK,
                      font=theme.font(12)).pack(side="right")

        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = self.winfo_x() + (self.winfo_width()  - w) // 2
        y = self.winfo_y() + (self.winfo_height() - h) // 2
        win.geometry(f"{w}x{h}+{x}+{y}")


def main():
    App().mainloop()
