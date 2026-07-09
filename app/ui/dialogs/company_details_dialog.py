import tkinter as tk

import ttkbootstrap as ttk

from app.ui.components.scrollable_frame import ScrollableFrame
from app.ui.window_icon import apply_window_icon
from app.utils.dataframe import safe_str


class CompanyDetailsDialog(tk.Toplevel):
    def __init__(
        self,
        master,
        company_data,
        on_start_process=None,
    ):
        super().__init__(master)
        self.company_data = company_data
        self.on_start_process = on_start_process
        self.title("Detalhes da Empresa")
        self.geometry("840x620")
        self.minsize(640, 440)
        self.resizable(True, True)
        apply_window_icon(self)
        self.transient(master.winfo_toplevel())

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        scroll = ScrollableFrame(self, padding=16)
        scroll.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        content = scroll.inner

        content.columnconfigure(1, weight=1)
        for row_index, (column, value) in enumerate(company_data.items()):
            ttk.Label(
                content,
                text=f"{column}:",
                font=("Segoe UI", 9, "bold"),
            ).grid(row=row_index, column=0, sticky="nw", padx=(0, 10), pady=4)

            ttk.Label(
                content,
                text=safe_str(value),
                wraplength=540,
                justify="left",
            ).grid(row=row_index, column=1, sticky="ew", pady=4)

        footer = ttk.Frame(self, padding=(16, 8, 16, 14))
        footer.grid(row=1, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        button_column = 1
        if self.on_start_process is not None:
            ttk.Button(
                footer,
                text="Executar Processo",
                command=self._start_process,
            ).grid(row=0, column=button_column, sticky="e", padx=(0, 8))
            button_column += 1
        close_button = ttk.Button(footer, text="Fechar", command=self.destroy, bootstyle="secondary")
        close_button.grid(row=0, column=button_column, sticky="e")
        scroll.bind_mousewheel_to_children()

        self.grab_set()

    def _start_process(self):
        self.on_start_process(self.company_data)
