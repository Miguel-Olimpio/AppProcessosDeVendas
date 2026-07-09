import tkinter as tk

import ttkbootstrap as ttk


class DataTable(ttk.Frame):
    def __init__(self, master, columns, on_row_activate=None):
        super().__init__(master, padding=(0, 4, 0, 0))
        self.columns = columns
        self.on_row_activate = on_row_activate
        self._rows_by_item = {}
        self._wheel_bound = False

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            self,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.tree.grid(row=0, column=0, sticky="nsew")

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        y_scroll.grid(row=0, column=1, sticky="ns")

        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        for column in columns:
            self.tree.heading(column, text=column, anchor="center")
            self.tree.column(
                column,
                width=self._column_width(column),
                minwidth=120,
                anchor="center",
                stretch=True,
            )

        self.tree.tag_configure("even", background="#ffffff")
        self.tree.tag_configure("odd", background="#f3f8ff")
        self.tree.tag_configure("due", background="#d8f5d0")
        self.tree.tag_configure("registered", background="#fff4bf")
        self.tree.tag_configure("converted", background="#d8f5d0")
        self.tree.tag_configure("negative", background="#ffd6d6")
        self.tree.bind("<Enter>", self._bind_mousewheel)
        self.tree.bind("<Leave>", self._unbind_mousewheel)
        self.tree.bind("<MouseWheel>", self._on_mousewheel)
        self.tree.bind("<Shift-MouseWheel>", self._on_shift_mousewheel)
        self.tree.bind("<Double-1>", self._handle_row_activate)
        self.tree.bind("<Return>", self._handle_row_activate)

    def set_rows(self, rows):
        self.clear()
        for index, row in enumerate(rows):
            values = [row.get(column, "") for column in self.columns]
            tag = row.get("_tag") or ("even" if index % 2 == 0 else "odd")
            item = self.tree.insert("", tk.END, values=values, tags=(tag,))
            self._rows_by_item[item] = row

    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._rows_by_item = {}

    def get_selected_row(self):
        selected = self.tree.selection()
        if not selected:
            return None
        return self._rows_by_item.get(selected[0])

    def _on_mousewheel(self, event):
        self.tree.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_shift_mousewheel(self, event):
        self.tree.xview_scroll(int(-1 * (event.delta / 120)), "units")

    def _bind_mousewheel(self, _event=None):
        if self._wheel_bound:
            return
        self.tree.bind_all("<MouseWheel>", self._on_mousewheel)
        self.tree.bind_all("<Shift-MouseWheel>", self._on_shift_mousewheel)
        self._wheel_bound = True

    def _unbind_mousewheel(self, _event=None):
        if not self._wheel_bound:
            return
        self.tree.unbind_all("<MouseWheel>")
        self.tree.unbind_all("<Shift-MouseWheel>")
        self._wheel_bound = False

    def _column_width(self, column):
        normalized = str(column).lower()
        if "raz" in normalized or "nome" in normalized:
            return 320
        if "cnpj" in normalized:
            return 170
        if "cidade" in normalized or "endere" in normalized:
            return 220
        return 160

    def _handle_row_activate(self, event=None):
        if self.on_row_activate is None:
            return

        selected = self.tree.selection()
        if not selected:
            return

        row = self._rows_by_item.get(selected[0])
        if row is not None:
            self.on_row_activate(row)
