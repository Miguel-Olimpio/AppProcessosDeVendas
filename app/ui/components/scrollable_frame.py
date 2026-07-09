import tkinter as tk

import ttkbootstrap as ttk


class ScrollableFrame(ttk.Frame):
    def __init__(self, master, padding=0):
        super().__init__(master)
        self._wheel_bound = False

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollbar.grid(row=0, column=1, sticky="ns", padx=(6, 0))

        self.inner = ttk.Frame(self.canvas, padding=padding)
        self._window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.inner.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind("<Configure>", self._resize_inner)
        self.canvas.bind("<Enter>", self._bind_mousewheel)
        self.canvas.bind("<Leave>", self._unbind_mousewheel)
        self.inner.bind("<Enter>", self._bind_mousewheel)
        self.inner.bind("<Leave>", self._unbind_mousewheel)

    def _update_scroll_region(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_inner(self, event):
        requested_height = self.inner.winfo_reqheight()
        self.canvas.itemconfigure(
            self._window_id,
            width=event.width,
            height=max(event.height, requested_height),
        )
        self._update_scroll_region()

    def _bind_mousewheel(self, _event=None):
        if self._wheel_bound:
            return
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_linux_scroll_up)
        self.canvas.bind_all("<Button-5>", self._on_linux_scroll_down)
        self._wheel_bound = True

    def _unbind_mousewheel(self, _event=None):
        if not self._wheel_bound:
            return
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")
        self._wheel_bound = False

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_linux_scroll_up(self, _event):
        self.canvas.yview_scroll(-1, "units")

    def _on_linux_scroll_down(self, _event):
        self.canvas.yview_scroll(1, "units")

    def bind_mousewheel_to_children(self, widget=None):
        widget = widget or self.inner
        for child in widget.winfo_children():
            child.bind("<MouseWheel>", self._on_mousewheel, add="+")
            child.bind("<Button-4>", self._on_linux_scroll_up, add="+")
            child.bind("<Button-5>", self._on_linux_scroll_down, add="+")
            child.bind("<Enter>", self._bind_mousewheel, add="+")
            child.bind("<Leave>", self._unbind_mousewheel, add="+")
            self.bind_mousewheel_to_children(child)
