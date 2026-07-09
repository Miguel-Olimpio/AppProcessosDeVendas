import tkinter as tk

import ttkbootstrap as ttk

from app.ui.components.date_entry import DateEntry
from app.ui.components.scrollable_frame import ScrollableFrame
from app.ui.dialogs.tk_message_dialog import show_warning
from app.ui.window_icon import apply_window_icon
from app.utils.dataframe import safe_str


STATUS_OPTIONS = {
    "Cadastrada": "cadastrada",
    "Convertida": "convertida",
    "Refazer contato": "refazer_contato",
    "Negativa": "negativa",
}
STATUS_LABELS = {value: label for label, value in STATUS_OPTIONS.items()}


class CompanyRegistrationDialog(tk.Toplevel):
    def __init__(self, master, initial_data=None, mode="create"):
        super().__init__(master)
        self.result = None
        self.mode = mode
        initial_data = initial_data or {}

        self.title("Atualizar contato" if mode == "edit" else "Cadastrar contato")
        self.geometry(self._initial_geometry())
        self.minsize(760, 560)
        self.resizable(True, True)
        apply_window_icon(self)
        self.transient(master.winfo_toplevel())

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.scroll = ScrollableFrame(self, padding=22)
        self.scroll.grid(row=0, column=0, sticky="nsew")
        self.form = self.scroll.inner
        self.form.columnconfigure(0, minsize=210)
        self.form.columnconfigure(1, weight=1)

        self.name_var = tk.StringVar(value=_first_value(initial_data, "nome_empresa", "Nome da empresa"))
        self.razao_var = tk.StringVar(value=_first_value(initial_data, "razao_social", "Razão Social", "Razao Social"))
        self.fantasia_var = tk.StringVar(value=_first_value(initial_data, "nome_fantasia", "Nome fantasia", "Nome Fantasia"))
        self.cnpj_var = tk.StringVar(value=_first_value(initial_data, "cnpj", "CNPJ completo", "CNPJ"))
        self.base_phone_var = tk.StringVar(
            value=_first_value(initial_data, "telefone_cadastrado", "telefone_1", "telefone", "Telefone", "Telefone 1")
        )
        self.responsible_var = tk.StringVar(
            value=_first_value(initial_data, "nome_responsavel", "responsavel_1", "responsavel", "Responsável", "Responsavel")
        )
        self.responsible_phone_var = tk.StringVar(
            value=_first_value(initial_data, "telefone_responsavel", "telefone_1", "telefone", "Telefone", "Telefone 1")
        )
        status = _normalize_status(_first_value(initial_data, "status_contato", "status") or "cadastrada")
        self.status_var = tk.StringVar(value=STATUS_LABELS.get(status, "Cadastrada"))
        self.return_time_var = tk.StringVar(value=_first_value(initial_data, "melhor_horario_refazer", "melhor_horario"))
        self.return_reason_var = tk.StringVar(value=_first_value(initial_data, "motivo_refazer_contato", "motivo"))

        row = 0
        self._entry("Nome da empresa", self.name_var, row)
        row += 1
        self._entry("Razão social", self.razao_var, row)
        row += 1
        self._entry("Nome fantasia", self.fantasia_var, row)
        row += 1
        self._entry("CNPJ", self.cnpj_var, row)
        row += 1
        self._entry("Telefone cadastrado", self.base_phone_var, row)
        row += 1
        self._entry("Nome do responsável *", self.responsible_var, row)
        row += 1
        self._entry("Telefone do responsável *", self.responsible_phone_var, row)
        row += 1

        ttk.Label(self.form, text="Status do contato *").grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)
        self.status_combo = ttk.Combobox(
            self.form,
            textvariable=self.status_var,
            values=list(STATUS_OPTIONS.keys()),
            state="readonly",
        )
        self.status_combo.grid(row=row, column=1, sticky="ew", pady=6)
        self.status_combo.bind("<<ComboboxSelected>>", lambda _event: self._toggle_return_fields())
        row += 1

        ttk.Label(self.form, text="Observações").grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=6)
        self.notes_text = tk.Text(self.form, height=5, wrap="word", font=("Segoe UI", 10))
        self.notes_text.grid(row=row, column=1, sticky="nsew", pady=6)
        self.notes_text.insert("1.0", safe_str(initial_data.get("observacoes")))
        self.form.rowconfigure(row, weight=1)
        row += 1

        self.return_frame = ttk.Labelframe(self.form, text="Refazer contato", padding=12)
        self.return_frame.columnconfigure(1, weight=1)
        self.return_frame.rowconfigure(3, weight=1)
        self.return_date_entry = self._date_entry(
            self.return_frame,
            "Data para refazer contato *",
            _first_value(initial_data, "data_refazer_contato", "data_retorno"),
            0,
        )
        self._entry("Melhor horário", self.return_time_var, 1, master=self.return_frame)
        self._entry("Motivo", self.return_reason_var, 2, master=self.return_frame)
        ttk.Label(self.return_frame, text="Observações do retorno").grid(row=3, column=0, sticky="nw", padx=(0, 12), pady=6)
        self.return_notes_text = tk.Text(self.return_frame, height=4, wrap="word", font=("Segoe UI", 10))
        self.return_notes_text.grid(row=3, column=1, sticky="nsew", pady=6)
        self.return_notes_text.insert(
            "1.0",
            _first_value(initial_data, "observacoes_retorno", "observacoes_refazer"),
        )
        self.return_frame_row = row

        footer = ttk.Frame(self, padding=16)
        footer.grid(row=1, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Button(footer, text="Salvar", command=self._save_company, bootstyle="primary").grid(
            row=0, column=1, sticky="e", padx=(0, 8)
        )
        ttk.Button(footer, text="Cancelar", command=self.destroy, bootstyle="secondary").grid(
            row=0, column=2, sticky="e"
        )

        self._toggle_return_fields()
        self.scroll.bind_mousewheel_to_children()
        self.grab_set()

    def _initial_geometry(self):
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        width = min(1040, max(900, screen_width - 140))
        height = min(860, max(660, screen_height - 120))
        x = max(0, int((screen_width - width) / 2))
        y = max(0, int((screen_height - height) / 2))
        return f"{width}x{height}+{x}+{y}"

    def _entry(self, label, variable, row, master=None):
        master = master or self.form
        ttk.Label(master, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)
        ttk.Entry(master, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=6)

    def _date_entry(self, master, label, value, row):
        ttk.Label(master, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)
        entry = DateEntry(master, value=value, required=True)
        entry.grid(row=row, column=1, sticky="ew", pady=6)
        return entry

    def _toggle_return_fields(self):
        if self._selected_status() == "refazer_contato":
            self.return_frame.grid(row=self.return_frame_row, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        else:
            self.return_frame.grid_remove()

    def _selected_status(self):
        return STATUS_OPTIONS.get(self.status_var.get(), "cadastrada")

    def _save_company(self):
        if not safe_str(self.name_var.get()):
            show_warning("Aviso", "Informe o nome da empresa.")
            return
        if not safe_str(self.cnpj_var.get()):
            show_warning("Aviso", "Informe o CNPJ.")
            return
        if not safe_str(self.responsible_var.get()):
            show_warning("Aviso", "Informe o nome do responsável.")
            return
        if not safe_str(self.responsible_phone_var.get()):
            show_warning("Aviso", "Informe o telefone do responsável.")
            return

        status = self._selected_status()
        if status == "refazer_contato" and not self.return_date_entry.validate():
            show_warning("Aviso", "Informe a data para refazer contato no formato dd/mm/aaaa.")
            return

        self.result = {
            "nome_empresa": safe_str(self.name_var.get()),
            "razao_social": safe_str(self.razao_var.get()),
            "nome_fantasia": safe_str(self.fantasia_var.get()),
            "cnpj": safe_str(self.cnpj_var.get()),
            "telefone_cadastrado": safe_str(self.base_phone_var.get()),
            "nome_responsavel": safe_str(self.responsible_var.get()),
            "telefone_responsavel": safe_str(self.responsible_phone_var.get()),
            "status_contato": status,
            "observacoes": safe_str(self.notes_text.get("1.0", "end")),
            "data_refazer_contato": self.return_date_entry.get() if status == "refazer_contato" else "",
            "melhor_horario_refazer": safe_str(self.return_time_var.get()) if status == "refazer_contato" else "",
            "motivo_refazer_contato": safe_str(self.return_reason_var.get()) if status == "refazer_contato" else "",
            "observacoes_retorno": safe_str(self.return_notes_text.get("1.0", "end")) if status == "refazer_contato" else "",
        }
        self.destroy()


def _first_value(row, *keys):
    for key in keys:
        value = safe_str(row.get(key, ""))
        if value:
            return value
    return ""


def _normalize_status(value):
    status = safe_str(value).strip().lower().replace(" ", "_")
    aliases = {
        "negou_servico": "negativa",
        "ja_possui_servico": "negativa",
        "negou_serviço": "negativa",
        "negativa": "negativa",
        "refazer": "refazer_contato",
        "refazer_contato": "refazer_contato",
        "convertida": "convertida",
        "cadastrada": "cadastrada",
    }
    return aliases.get(status, "cadastrada")
