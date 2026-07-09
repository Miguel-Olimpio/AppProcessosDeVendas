import tkinter as tk

import ttkbootstrap as ttk

from app.utils.dates import DATE_PLACEHOLDER, format_date_input, validate_date


PLACEHOLDER_ENTRY_STYLE = "Placeholder.TEntry"
NORMAL_ENTRY_STYLE = "TEntry"


class DateEntry(ttk.Frame):
    def __init__(self, master, value="", required=False, width=None):
        super().__init__(master)
        self.required = required
        self.variable = tk.StringVar(value=format_date_input(value) if value else "")
        self._placeholder_visible = False

        self.columnconfigure(0, weight=1)
        self.entry = ttk.Entry(self, textvariable=self.variable, width=width)
        self.entry.grid(row=0, column=0, sticky="ew")

        self.error_label = ttk.Label(
            self,
            text="",
            bootstyle="danger",
            font=("Segoe UI", 8),
            wraplength=320,
            justify="left",
        )
        self.error_label.grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.entry.bind("<KeyRelease>", self._on_key_release)
        self.entry.bind("<<Paste>>", self._on_paste)

        self._show_placeholder_if_empty()

    def get(self):
        if self._placeholder_visible:
            return ""
        return self.variable.get().strip()

    def set(self, value):
        self._placeholder_visible = False
        self.variable.set(format_date_input(value) if value else "")
        self._show_placeholder_if_empty()
        self.validate()

    def validate(self):
        value = self.get()
        if not value:
            if self.required:
                self._show_error("Data obrigatoria. Use dd/mm/aaaa")
                return False
            self._clear_error()
            return True

        if not validate_date(value):
            self._show_error("Data invalida. Use dd/mm/aaaa")
            return False

        self.variable.set(format_date_input(value))
        self._clear_error()
        return True

    def focus_set(self):
        self.entry.focus_set()

    def _on_focus_in(self, _event=None):
        if self._placeholder_visible:
            self._placeholder_visible = False
            self.variable.set("")
            self.entry.configure(style=NORMAL_ENTRY_STYLE)

    def _on_focus_out(self, _event=None):
        if not self.get():
            self._show_placeholder_if_empty()
            self._clear_error()
            return
        self._format_current()
        self.validate()

    def _on_key_release(self, event=None):
        if self._placeholder_visible:
            return
        if event and event.keysym in {"Left", "Right", "Home", "End", "Tab", "Shift_L", "Shift_R"}:
            return

        eager = not (event and event.keysym in {"BackSpace", "Delete"})
        self._format_current(eager=eager)
        if self.get():
            self._clear_error()

    def _on_paste(self, _event=None):
        self.after_idle(self._format_current)

    def _format_current(self, eager=True):
        value = self.variable.get()
        formatted = format_date_input(value)
        if not eager and formatted.endswith("/"):
            formatted = formatted[:-1]
        if formatted != value:
            self.variable.set(formatted)
            self.entry.icursor(tk.END)

    def _show_placeholder_if_empty(self):
        if self.variable.get().strip():
            self.entry.configure(style=NORMAL_ENTRY_STYLE)
            return
        self._placeholder_visible = True
        self.variable.set(DATE_PLACEHOLDER)
        self.entry.configure(style=PLACEHOLDER_ENTRY_STYLE)

    def _show_error(self, message):
        self.error_label.configure(text=message)
        self.entry.configure(bootstyle="danger")

    def _clear_error(self):
        self.error_label.configure(text="")
        self.entry.configure(bootstyle="default")
        if self._placeholder_visible:
            self.entry.configure(style=PLACEHOLDER_ENTRY_STYLE)
        else:
            self.entry.configure(style=NORMAL_ENTRY_STYLE)
