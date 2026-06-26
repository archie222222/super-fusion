"""The file list — an outline of the PDFs to merge, with ordering, nesting
and per-row bookmarks.

The list is a Treeview used as an outline: the sequence number sits in the
tree column (#0) so it indents automatically with depth, and the file name
carries its own manual indent so both columns read as a hierarchy.
"""

import os
import re
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from . import fusion, theme
from .widgets import Section, browse_save, field_label, height_grip, hint_label, keep_scroll

try:
    from tkinterdnd2 import DND_FILES
    HAS_DND = True
except ImportError:
    HAS_DND = False

BM_ON  = "☑"
BM_OFF = "☐"

TREE_INDENT_PX = 10  # matches the Fusion.Treeview style


class FusionPanel(ctk.CTkScrollableFrame):
    def __init__(self, parent, log_q):
        super().__init__(parent, fg_color="transparent")
        self.log_q = log_q
        self.columnconfigure(0, weight=1)

        self._drag_iid   = None
        self._drag_group = []
        self._drag_par   = ""
        self._drop_idx   = None
        self._cancel     = None
        self.seq_from_zero = tk.BooleanVar(value=False)

        self._build_files_section()
        self._build_output_section()

    # ── Layout ───────────────────────────────────────────────────────────────

    def _build_files_section(self):
        sec = Section(self, "PDF FILES")
        sec.grid(row=0, column=0, sticky="ew")
        body = sec.body
        body.columnconfigure(0, weight=1)

        hint = ("Drop PDFs from File Explorer onto the list, or use Add Files.  "
                "Drag rows to reorder.  Use → / ← to indent or outdent; "
                "click ☑ to set a bookmark.")
        if not HAS_DND:
            hint += "  (Install tkinterdnd2 to enable drag-from-Explorer.)"
        hint_label(body, hint).grid(row=0, column=0, columnspan=2,
                                    sticky="w", padx=14, pady=(10, 4))

        holder = tk.Frame(body, bg=theme.CARD,
                          highlightbackground=theme.BORDER, highlightthickness=1)
        holder.grid(row=1, column=0, columnspan=2, sticky="ew", padx=14, pady=4)
        self._holder = holder

        self.tree = ttk.Treeview(holder, columns=("name", "bm", "bm_name", "path"),
                                 show="tree headings", selectmode="extended",
                                 style="Fusion.Treeview", height=13)
        self.tree.heading("#0",      text="#",             anchor="w")
        self.tree.heading("name",    text="File Name",     anchor="w")
        self.tree.heading("bm",      text=BM_ON,           anchor="center")
        self.tree.heading("bm_name", text="Bookmark Name", anchor="w")
        self.tree.heading("path",    text="File Path",     anchor="w")
        self.tree.column("#0",      width=46,  minwidth=30,  stretch=False)
        self.tree.column("name",    width=240, minwidth=100, stretch=True,  anchor="w")
        self.tree.column("bm",      width=30,  minwidth=30,  stretch=False, anchor="center")
        self.tree.column("bm_name", width=160, minwidth=60,  stretch=False, anchor="w")
        self.tree.column("path",    width=0,   minwidth=0,   stretch=False)
        self._col_visible = {"bm": True, "bm_name": True, "path": False}
        self._col_widths  = {"bm": 30,  "bm_name": 160,  "path": 200}
        self.tree.tag_configure("bookmarked", font=(theme.FAMILY, 9, "bold"))

        sb = ttk.Scrollbar(holder, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        keep_scroll(self.tree)

        # thin accent line shown at the drop position while dragging
        self._insert_line = tk.Frame(holder, bg=theme.ACCENT, height=2)

        self.tree.bind("<ButtonPress-1>",   self._drag_start)
        self.tree.bind("<B1-Motion>",       self._drag_motion)
        self.tree.bind("<ButtonRelease-1>", self._drag_end)
        self.tree.bind("<Button-3>",        self._right_click)
        self.tree.bind("<Control-Tab>",       lambda e: (self._indent(), "break")[1])
        self.tree.bind("<Control-Shift-Tab>", lambda e: (self._outdent(), "break")[1])
        self.tree.bind("<Double-Button-1>", self._double_click)
        self.tree.bind("<F2>",     lambda e: self._edit_selected_bm_name())
        self.tree.bind("<Delete>", lambda e: self._remove_selected())
        self.tree.bind("<Control-space>",
                       lambda e: (self._toggle_bookmark_selection(), "break")[1])

        if HAS_DND:
            self.tree.drop_target_register(DND_FILES)
            self.tree.dnd_bind("<<DragEnter>>",  self._ext_drag_enter)
            self.tree.dnd_bind("<<DragLeave>>",  self._ext_drag_leave)
            self.tree.dnd_bind("<<DragMotion>>", self._ext_drag_motion)
            self.tree.dnd_bind("<<Drop>>",       self._ext_drop)

        height_grip(body, self.tree).grid(row=2, column=0, columnspan=2,
                                          sticky="ew", padx=14)

        ctrl = ctk.CTkFrame(body, fg_color="transparent")
        ctrl.grid(row=3, column=0, columnspan=2, sticky="w", padx=14, pady=(6, 12))
        for text, cmd, width in [("Add Files…",      self._add_files,       90),
                                 ("Remove Selected", self._remove_selected, 118),
                                 ("Clear All",       self._clear_all,       70),
                                 ("▲",               self._move_up,         30),
                                 ("▼",               self._move_down,       30),
                                 ("→",               self._indent,          30),
                                 ("←",               self._outdent,         30)]:
            ctk.CTkButton(ctrl, text=text, command=cmd, width=width,
                          height=28, corner_radius=6,
                          fg_color=theme.CARD, hover_color=theme.PANEL,
                          border_width=1, border_color=theme.BORDER,
                          text_color=theme.ACCENT_DARK, font=theme.font(11)).pack(
                side="left", padx=2)
        ctk.CTkSwitch(ctrl, text="Start # from 0",
                      variable=self.seq_from_zero, onvalue=True, offvalue=False,
                      command=self._renumber, font=theme.font(11),
                      progress_color=theme.ACCENT).pack(side="left", padx=(14, 0))

    def _build_output_section(self):
        sec = Section(self, "OUTPUT")
        sec.grid(row=1, column=0, sticky="ew")
        body = sec.body
        body.columnconfigure(1, weight=1)

        field_label(body, "Merged PDF path").grid(
            row=0, column=0, sticky="w", padx=(14, 6), pady=(12, 12))
        self.out_var = tk.StringVar(value="Merged.pdf")
        ctk.CTkEntry(body, textvariable=self.out_var, height=30,
                     border_color=theme.BORDER).grid(
            row=0, column=1, sticky="ew", padx=(0, 4), pady=(12, 12))
        ctk.CTkButton(body, text="Browse…", width=76, height=28, corner_radius=6,
                      fg_color=theme.CARD, hover_color=theme.PANEL,
                      border_width=1, border_color=theme.BORDER,
                      text_color=theme.ACCENT_DARK, font=theme.font(11),
                      command=lambda: browse_save(self.out_var)).grid(
            row=0, column=2, padx=(0, 14), pady=(12, 12))

    # ── Drop-position indicator ──────────────────────────────────────────────

    def _insert_index_at(self, y, siblings):
        """Where in `siblings` a drop at y-coordinate `y` should land."""
        item = self.tree.identify_row(y)
        if item and item in siblings:
            idx  = siblings.index(item)
            bbox = self.tree.bbox(item)
            if bbox and y > bbox[1] + bbox[3] // 2:
                idx += 1
            return idx
        for i, iid in enumerate(siblings):
            bbox = self.tree.bbox(iid)
            if bbox and y <= bbox[1] + bbox[3] // 2:
                return i
        return len(siblings)

    def _show_insert_line(self, idx, siblings):
        if not siblings:
            self._insert_line.place_forget()
            return
        if idx <= 0:
            bbox = self.tree.bbox(siblings[0])
            y = bbox[1] if bbox else 0
        elif idx >= len(siblings):
            bbox = self.tree.bbox(siblings[-1])
            y = (bbox[1] + bbox[3]) if bbox else 0
        else:
            bbox = self.tree.bbox(siblings[idx])
            y = bbox[1] if bbox else 0
        width = max(4, self.tree.winfo_width())
        self._insert_line.place(x=2, y=max(1, y - 1), width=width - 4, height=2)
        self._insert_line.lift()

    def _hide_insert_line(self):
        self._insert_line.place_forget()

    # ── Bookmarks ────────────────────────────────────────────────────────────

    def _toggle_bookmark(self, iid):
        on = self.tree.set(iid, "bm") != BM_ON
        self.tree.set(iid, "bm", BM_ON if on else BM_OFF)
        self.tree.item(iid, tags=("bookmarked",) if on else ())

    def _toggle_bookmark_selection(self):
        for iid in self.tree.selection():
            self._toggle_bookmark(iid)

    # ── Inline bookmark-name editing ─────────────────────────────────────────

    def _double_click(self, event):
        if (self.tree.identify_region(event.x, event.y) == "cell"
                and self.tree.identify_column(event.x) == "#3"):  # bm_name
            iid = self.tree.identify_row(event.y)
            if iid:
                self._edit_bm_name(iid)
                return "break"

    def _edit_selected_bm_name(self):
        sel = self.tree.selection()
        if sel:
            self._edit_bm_name(sel[0])

    def _edit_bm_name(self, iid):
        bbox = self.tree.bbox(iid, "bm_name")
        if not bbox:
            return
        x, y, w, h = bbox
        var = tk.StringVar(value=self.tree.set(iid, "bm_name"))
        entry = tk.Entry(self.tree, textvariable=var,
                         font=(theme.FAMILY, 9), relief="flat",
                         highlightthickness=1,
                         highlightcolor=theme.ACCENT,
                         highlightbackground=theme.ACCENT)
        entry.place(x=x, y=y, width=w, height=h)
        entry.focus_set()
        entry.select_range(0, "end")

        def commit(_e=None):
            if entry.winfo_exists():
                self.tree.set(iid, "bm_name", var.get())
                entry.destroy()

        entry.bind("<Return>",   commit)
        entry.bind("<KP_Enter>", commit)
        entry.bind("<Tab>",      commit)
        entry.bind("<FocusOut>", commit)
        entry.bind("<Escape>",   lambda e: entry.destroy() if entry.winfo_exists() else None)

    # ── Context menus ────────────────────────────────────────────────────────

    def _right_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region == "heading":
            self._column_menu(event)
        elif region in ("cell", "tree"):
            iid = self.tree.identify_row(event.y)
            if iid:
                self._row_menu(event, iid)

    def _column_menu(self, event):
        menu = tk.Menu(self.winfo_toplevel(), tearoff=0,
                       bg=theme.CARD, fg=theme.TEXT,
                       activebackground=theme.ACCENT, activeforeground="#FFFFFF")
        self._menu_vars = {}
        for col, label in [("bm",      "☑  (bookmark)"),
                           ("bm_name", "Bookmark Name"),
                           ("path",    "File Path")]:
            var = tk.BooleanVar(value=self._col_visible[col])
            self._menu_vars[col] = var
            menu.add_checkbutton(label=label, variable=var,
                                 selectcolor=theme.ACCENT, font=(theme.FAMILY, 9),
                                 command=lambda c=col: self._toggle_column(c))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _row_menu(self, event, iid):
        sel = self.tree.selection()
        if iid not in sel:
            self.tree.selection_set(iid)
            sel = (iid,)
        menu = tk.Menu(self.winfo_toplevel(), tearoff=0,
                       bg=theme.CARD, fg=theme.TEXT,
                       activebackground=theme.ACCENT, activeforeground="#FFFFFF")
        if len(sel) == 1:
            menu.add_command(label="Preview", font=(theme.FAMILY, 9),
                             command=lambda: self._preview_item(sel[0]))
            menu.add_separator()
            menu.add_command(label="Replace…", font=(theme.FAMILY, 9),
                             command=lambda: self._replace_item(sel[0]))
            menu.add_separator()
        n = len(sel)
        menu.add_command(label=f"Remove  ({n} files)" if n > 1 else "Remove",
                         font=(theme.FAMILY, 9),
                         command=lambda: self._remove_items(sel))
        menu.add_separator()
        menu.add_command(label="Indent  →",  font=(theme.FAMILY, 9), command=self._indent)
        menu.add_command(label="Outdent  ←", font=(theme.FAMILY, 9), command=self._outdent)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _preview_item(self, iid):
        path = self.tree.set(iid, "path")
        if os.path.isfile(path):
            os.startfile(path)
        else:
            messagebox.showwarning("File Not Found", f"Cannot find:\n{path}")

    def _replace_item(self, iid):
        path = filedialog.askopenfilename(
            title="Replace with PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
        if not path:
            return
        self.tree.set(iid, "name", os.path.basename(path))
        self.tree.set(iid, "path", path)
        self._renumber()

    def _remove_items(self, iids):
        self.tree.delete(*iids)
        self._renumber()

    def _toggle_column(self, col):
        visible = not self._col_visible[col]
        self._col_visible[col] = visible
        if not visible:
            try:
                self._col_widths[col] = self.tree.column(col, "width")
            except Exception:
                pass
            self.tree.column(col, width=0, minwidth=0, stretch=False)
        else:
            defaults = {"bm":      (30,  30, False, "center"),
                        "bm_name": (160, 60, False, "w"),
                        "path":    (200, 80, True,  "w")}
            w, minw, stretch, anchor = defaults[col]
            self.tree.column(col, width=self._col_widths.get(col, w),
                             minwidth=minw, stretch=stretch, anchor=anchor)

    # ── Row dragging (reorder within the same parent) ────────────────────────

    def _drag_start(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region in ("heading", "separator"):
            self._drag_iid, self._drag_group = None, []
            return
        # a click on the ☑ column toggles instead of dragging
        if region == "cell" and self.tree.identify_column(event.x) == "#2":
            item = self.tree.identify_row(event.y)
            if item:
                self._toggle_bookmark(item)
            self._drag_iid, self._drag_group = None, []
            return
        item = self.tree.identify_row(event.y)
        if not item:
            self._drag_iid, self._drag_group = None, []
            return
        parent = self.tree.parent(item)
        sel = self.tree.selection()
        if item in sel:
            siblings = list(self.tree.get_children(parent))
            self._drag_group = [iid for iid in siblings if iid in set(sel)]
        else:
            self._drag_group = [item]
        self._drag_iid = item
        self._drag_par = parent
        self._drop_idx = None

    def _drag_motion(self, event):
        if not self._drag_iid:
            return
        siblings = list(self.tree.get_children(self._drag_par))
        self._drop_idx = self._insert_index_at(event.y, siblings)
        self._show_insert_line(self._drop_idx, siblings)
        return "break"

    def _drag_end(self, event):
        self._hide_insert_line()
        group, parent, idx = list(self._drag_group), self._drag_par, self._drop_idx
        self._drag_iid, self._drag_group = None, []
        self._drag_par, self._drop_idx = "", None
        if not group or idx is None:
            return
        siblings  = list(self.tree.get_children(parent))
        group_set = set(group)
        group     = [iid for iid in siblings if iid in group_set]
        # shift the target index left by however many dragged rows sit above it
        idx      -= sum(1 for iid in siblings[:idx] if iid in group_set)
        remaining = [iid for iid in siblings if iid not in group_set]
        new_order = remaining[:idx] + group + remaining[idx:]
        if new_order == siblings:
            return
        for i, iid in enumerate(new_order):
            self.tree.move(iid, parent, i)
        self._renumber()
        self.tree.selection_set(*group)
        return "break"

    # ── Drops from File Explorer (always top-level) ──────────────────────────

    def _ext_drag_enter(self, event):
        self._holder.configure(highlightbackground=theme.ACCENT, highlightthickness=2)
        return event.action

    def _ext_drag_leave(self, event):
        self._holder.configure(highlightbackground=theme.BORDER, highlightthickness=1)
        self._hide_insert_line()

    def _ext_drag_motion(self, event):
        y = event.y_root - self.tree.winfo_rooty()
        roots = list(self.tree.get_children(""))
        self._show_insert_line(self._insert_index_at(y, roots), roots)
        return event.action

    def _ext_drop(self, event):
        self._ext_drag_leave(event)
        y = event.y_root - self.tree.winfo_rooty()
        roots = list(self.tree.get_children(""))
        at = self._insert_index_at(y, roots)
        existing = self._all_paths()
        for i, path in enumerate(self._parse_dnd_data(event.data)):
            if path not in existing:
                self.tree.insert("", at + i,
                                 values=(os.path.basename(path), BM_OFF, "", path))
                existing.add(path)
        self._renumber()

    @staticmethod
    def _parse_dnd_data(data):
        # tkdnd hands over "{path with spaces} plain_path ..." — pick both forms
        paths = []
        for m in re.finditer(r'\{([^}]+)\}|(\S+)', data):
            p = (m.group(1) or m.group(2)).strip()
            if p and p.lower().endswith(".pdf") and os.path.isfile(p):
                paths.append(p)
        return paths

    # ── List operations ──────────────────────────────────────────────────────

    def _walk(self, parent=""):
        for iid in self.tree.get_children(parent):
            yield iid
            yield from self._walk(iid)

    def _all_paths(self):
        return {self.tree.set(iid, "path") for iid in self._walk()}

    def _add_files(self):
        paths = filedialog.askopenfilenames(
            title="Select PDF files to merge",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
        existing = self._all_paths()
        for p in paths:
            if p not in existing:
                self.tree.insert("", "end",
                                 values=(os.path.basename(p), BM_OFF, "", p))
                existing.add(p)
        self._renumber()

    def _remove_selected(self):
        sel = self.tree.selection()
        if sel:
            self.tree.delete(*sel)
            self._renumber()

    def _clear_all(self):
        self.tree.delete(*self.tree.get_children(""))
        self._autofit_seq_column()

    def _move_up(self):
        self._move_selected(-1)

    def _move_down(self):
        self._move_selected(+1)

    def _move_selected(self, step):
        sel = self.tree.selection()
        if not sel:
            return
        iid      = sel[0]
        parent   = self.tree.parent(iid)
        siblings = list(self.tree.get_children(parent))
        idx      = siblings.index(iid)
        if 0 <= idx + step < len(siblings):
            self.tree.move(iid, parent, idx + step)
            self._renumber()
            self.tree.selection_set(iid)

    def _indent(self):
        """Nest each selected item under the sibling directly above it."""
        sel = set(self.tree.selection())
        if not sel:
            return
        moved = []
        for iid in self._walk():
            if iid not in sel:
                continue
            parent   = self.tree.parent(iid)
            siblings = list(self.tree.get_children(parent))
            idx      = siblings.index(iid)
            if idx == 0:
                continue  # nothing above to nest under
            target = siblings[idx - 1]
            self.tree.move(iid, target, "end")
            self.tree.item(target, open=True)
            moved.append(iid)
        if moved:
            self._renumber()
            self.tree.selection_set(*moved)

    def _outdent(self):
        """Promote each selected item to its grandparent, right after its parent."""
        sel = set(self.tree.selection())
        by_parent = {}
        for iid in self._walk():
            if iid in sel and self.tree.parent(iid):
                by_parent.setdefault(self.tree.parent(iid), []).append(iid)
        if not by_parent:
            return
        promoted = []
        for parent, children in by_parent.items():
            grandparent = self.tree.parent(parent)
            pos = list(self.tree.get_children(grandparent)).index(parent)
            for i, child in enumerate(children):
                self.tree.move(child, grandparent, pos + 1 + i)
            promoted.extend(children)
        self._renumber()
        self.tree.selection_set(*promoted)

    def _renumber(self):
        """Refresh sequence numbers (1, 1.1, 1.2, 2, …) and name indents."""
        root_start = 0 if self.seq_from_zero.get() else 1

        def walk(parent, prefix, depth):
            start = root_start if depth == 0 else 1
            for i, iid in enumerate(self.tree.get_children(parent), start=start):
                seq = f"{prefix}{i}"
                path = self.tree.set(iid, "path")
                self.tree.item(iid, text=seq)
                self.tree.set(iid, "name", "    " * depth + os.path.basename(path))
                bookmarked = self.tree.set(iid, "bm") == BM_ON
                self.tree.item(iid, tags=("bookmarked",) if bookmarked else ())
                walk(iid, f"{seq}.", depth + 1)

        walk("", "", 0)
        self._autofit_seq_column()

    def _autofit_seq_column(self):
        try:
            f = tkfont.nametofont("TkDefaultFont")
        except Exception:
            f = None

        def widest(parent, depth):
            best = 0
            for iid in self.tree.get_children(parent):
                seq = self.tree.item(iid, "text")
                text_w = f.measure(seq) if f else len(seq) * 8
                needed = depth * TREE_INDENT_PX + text_w + 22  # 22 ≈ expander + padding
                best = max(best, needed, widest(iid, depth + 1))
            return best

        self.tree.column("#0", width=max(30, widest("", 0)))

    def _ordered_items(self, parent="", depth=0):
        result = []
        for iid in self.tree.get_children(parent):
            result.append((iid, depth))
            result.extend(self._ordered_items(iid, depth + 1))
        return result

    # ── Session state ────────────────────────────────────────────────────────

    def get_state(self):
        files = []

        def walk(parent, parent_path):
            for iid in self.tree.get_children(parent):
                path = self.tree.set(iid, "path")
                files.append({"path":    path,
                              "bm":      self.tree.set(iid, "bm") == BM_ON,
                              "bm_name": self.tree.set(iid, "bm_name"),
                              "parent":  parent_path})
                walk(iid, path)

        walk("", None)
        return {"files":         files,
                "output":        self.out_var.get(),
                "seq_from_zero": self.seq_from_zero.get()}

    def set_state(self, s):
        if "files" in s:
            self.tree.delete(*self.tree.get_children(""))
            iid_by_path = {}
            for entry in s["files"]:
                # older project files stored plain path strings
                if isinstance(entry, dict):
                    path    = entry.get("path", "")
                    bm      = BM_ON if entry.get("bm") else BM_OFF
                    bm_name = entry.get("bm_name", "")
                    par     = entry.get("parent")
                else:
                    path, bm, bm_name, par = entry, BM_OFF, "", None
                if not path:
                    continue
                parent_iid = iid_by_path.get(par, "") if par else ""
                iid = self.tree.insert(parent_iid, "end",
                                       values=(os.path.basename(path), bm, bm_name, path))
                iid_by_path[path] = iid
            self._renumber()
        if "seq_from_zero" in s:
            self.seq_from_zero.set(s["seq_from_zero"])
            self._renumber()
        if "output" in s:
            self.out_var.set(s["output"])

    # ── Run ──────────────────────────────────────────────────────────────────

    def start(self):
        """Validate, snapshot the list, and kick off the worker.
        Returns True if it actually started."""
        items  = self._ordered_items()
        output = self.out_var.get().strip()
        if not items:
            messagebox.showwarning("No Files", "Add at least one PDF to merge.")
            return False
        if not output:
            messagebox.showwarning("No Output", "Set an output file path first.")
            return False

        # Snapshot on the main thread — the worker never touches the widget.
        entries = []
        for iid, depth in items:
            path    = self.tree.set(iid, "path")
            bm_name = self.tree.set(iid, "bm_name").strip()
            name    = os.path.basename(path)
            entries.append({
                "seq":      self.tree.item(iid, "text"),
                "path":     path,
                "level":    depth + 1,  # PDF outline levels start at 1
                "bookmark": self.tree.set(iid, "bm") == BM_ON,
                "title":    bm_name or os.path.splitext(name)[0],
            })

        self._cancel = threading.Event()
        threading.Thread(target=self._worker,
                         args=(entries, output, self._cancel), daemon=True).start()
        return True

    def cancel(self):
        if self._cancel:
            self._cancel.set()

    def _worker(self, entries, output, cancel):
        log = lambda tag, msg: self.log_q.put((tag, msg))
        try:
            log("hdr", "── Super Fusion ──")
            log("",    f"  {len(entries)} file(s) queued.")
            bookmarks = fusion.fuse(entries, output, cancel, log)
            if bookmarks is not None:  # not cancelled
                log("ok", f"Done!  Saved to: {os.path.abspath(output)}")
                if bookmarks:
                    log("ok", f"  {bookmarks} bookmark(s) embedded.")
        except Exception as exc:
            log("err", f"Error: {exc}")
        finally:
            self.log_q.put(("__done__", "fusion"))
