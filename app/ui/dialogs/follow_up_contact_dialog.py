import tkinter as tk

import ttkbootstrap as ttk

from app.ui.components.date_entry import DateEntry
from app.ui.dialogs.tk_message_dialog import show_warning
from app.ui.window_icon import apply_window_icon
from app.utils.dataframe import safe_str


class FollowUpContactDialog(tk.Toplevel):
    def __init__(self, master, initial_data=None):
        super().__init__(master)
        self.result = None
        initial_data = initial_data or {}

        self.title("Refazer contato")
        self.geometry("640x520")
        self.minsize(520, 420)
        self.resizable(True, True)
        apply_window_icon(self)
        self.transient(master.winfo_toplevel())

        self.columnconfigure(1, weight=1)
        self.rowconfigure(8, weight=1)

        self.name_var = tk.StringVar(value=safe_str(initial_data.get("nome_empresa")))
        self.cnpj_var = tk.StringVar(value=safe_str(initial_data.get("cnpj")))
        self.phone_var = tk.StringVar(value=safe_str(initial_data.get("telefone")))
        self.contact_var = tk.StringVar(
            value=safe_str(initial_data.get("responsavel") or initial_data.get("contato_responsavel"))
        )
        self.best_time_var = tk.StringVar(value=safe_str(initial_data.get("melhor_horario")))
        self.reason_var = tk.StringVar(value=safe_str(initial_data.get("motivo") or initial_data.get("motivo_retorno")))

        row = 0
        self._entry("Nome da empresa *", self.name_var, row)
        row += 1
        self._entry("CNPJ", self.cnpj_var, row)
        row += 1
        self._entry("Telefone", self.phone_var, row)
        row += 1
        self._entry("Responsável", self.contact_var, row)
        row += 1
        self._entry("Melhor horário", self.best_time_var, row)
        row += 1
        self.first_contact_entry = self._date_entry(
            "Data do primeiro contato",
            safe_str(initial_data.get("data_primeiro_contato")),
            row,
            required=False,
        )
        row += 1
        self.return_date_entry = self._date_entry(
            "Data para refazer contato *",
            safe_str(initial_data.get("data_refazer_contato") or initial_data.get("data_retorno")),
            row,
            required=True,
        )
        row += 1

        self._entry("Motivo", self.reason_var, row)
        row += 1

        ttk.Label(self, text="Observações").grid(row=row, column=0, sticky="nw", padx=16, pady=6)
        self.notes_text = tk.Text(self, height=8, wrap="word", font=("Segoe UI", 10))
        self.notes_text.grid(row=row, column=1, sticky="nsew", padx=(0, 16), pady=6)
        self.notes_text.insert("1.0", safe_str(initial_data.get("observacoes")))

        footer = ttk.Frame(self, padding=16)
        footer.grid(row=row + 1, column=0, columnspan=2, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Button(footer, text="Salvar", command=self._save, bootstyle="primary").grid(
            row=0, column=1, sticky="e", padx=(0, 8)
        )
        ttk.Button(footer, text="Cancelar", command=self.destroy, bootstyle="secondary").grid(
            row=0, column=2, sticky="e"
        )

        self.grab_set()

    def _entry(self, label, variable, row):
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=16, pady=6)
        ttk.Entry(self, textvariable=variable).grid(
            row=row,
            column=1,
            sticky="ew",
            padx=(0, 16),
            pady=6,
        )

    def _date_entry(self, label, value, row, required=False):
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=16, pady=6)
        entry = DateEntry(self, value=value, required=required)
        entry.grid(
            row=row,
            column=1,
            sticky="ew",
            padx=(0, 16),
            pady=6,
        )
        return entry

    def _save(self):
        if not safe_str(self.name_var.get()):
            show_warning("Aviso", "Informe o nome da empresa.")
            return
        if not self.first_contact_entry.validate() or not self.return_date_entry.validate():
            show_warning("Aviso", "Corrija as datas antes de salvar. Use dd/mm/aaaa.")
            return

        self.result = {
            "nome_empresa": safe_str(self.name_var.get()),
            "cnpj": safe_str(self.cnpj_var.get()),
            "telefone": safe_str(self.phone_var.get()),
            "responsavel": safe_str(self.contact_var.get()),
            "contato_responsavel": safe_str(self.contact_var.get()),
            "melhor_horario": safe_str(self.best_time_var.get()),
            "data_primeiro_contato": self.first_contact_entry.get(),
            "data_refazer_contato": self.return_date_entry.get(),
            "data_retorno": self.return_date_entry.get(),
            "motivo": safe_str(self.reason_var.get()),
            "observacoes": safe_str(self.notes_text.get("1.0", "end")),
        }
        self.destroy()
