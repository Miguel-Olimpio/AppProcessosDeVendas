import ttkbootstrap as ttk

from app.services.sales_process_service import (
    FOLLOW_UP_CANCELED,
    FOLLOW_UP_DONE,
    FOLLOW_UP_PENDING,
)
from app.ui.components.data_table import DataTable
from app.ui.dialogs.follow_up_contact_dialog import FollowUpContactDialog
from app.ui.dialogs.tk_message_dialog import show_error, show_info, show_warning


class FollowUpPage(ttk.Frame):
    def __init__(self, master, sales_process_service):
        super().__init__(master, padding=24, style="App.TFrame")
        self.sales_process_service = sales_process_service

        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        ttk.Label(
            self,
            text="Refazer Contato",
            font=("Segoe UI", 16, "bold"),
            style="Primary.TLabel",
        ).grid(row=0, column=0, sticky="w")

        ttk.Label(
            self,
            text="Controle empresas que pediram retorno em outra data.",
            style="Muted.TLabel",
            wraplength=760,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(6, 14))

        controls = ttk.Frame(self, style="App.TFrame")
        controls.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        controls.columnconfigure(0, weight=1)

        primary_actions = ttk.Frame(controls, style="App.TFrame")
        primary_actions.grid(row=0, column=0, sticky="w")

        ttk.Button(primary_actions, text="Novo contato", command=self._new_contact, bootstyle="primary").pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(primary_actions, text="Editar", command=self._edit_selected, bootstyle="secondary").pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(
            primary_actions,
            text="Marcar realizado",
            command=lambda: self._mark_selected(FOLLOW_UP_DONE),
            bootstyle="success",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            primary_actions,
            text="Cancelar",
            command=lambda: self._mark_selected(FOLLOW_UP_CANCELED),
            bootstyle="danger",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(primary_actions, text="Atualizar", command=self.refresh, bootstyle="secondary").pack(side="left")

        self.table = DataTable(
            self,
            columns=("Empresa", "Telefone", "Data para refazer", "Melhor horário", "Status", "Observações"),
            on_row_activate=lambda _row: self._edit_selected(),
        )
        self.table.grid(row=3, column=0, sticky="nsew")

        self.refresh()

    def refresh(self):
        rows = []
        for contact in self.sales_process_service.list_follow_up_contacts():
            rows.append(self._row_for(contact))
        self.table.set_rows(rows)

    def _row_for(self, contact):
        return {
            "Empresa": contact.get("nome_empresa", ""),
            "Telefone": contact.get("telefone", ""),
            "Data para refazer": contact.get("data_refazer_contato") or contact.get("data_retorno", ""),
            "Melhor horário": contact.get("melhor_horario", ""),
            "Status": contact.get("status", ""),
            "Observações": contact.get("observacoes", ""),
            "_source": contact,
            "_tag": _timing_tag(self.sales_process_service.follow_up_timing_status(contact)),
        }

    def _selected_contact(self):
        selected = self.table.get_selected_row()
        if not selected:
            show_warning("Aviso", "Selecione um contato.")
            return None
        return selected.get("_source")

    def _new_contact(self):
        dialog = FollowUpContactDialog(self)
        self.wait_window(dialog)
        if not dialog.result:
            return
        try:
            self.sales_process_service.create_follow_up_contact(**dialog.result)
        except ValueError as exc:
            show_error("Erro", str(exc))
            return
        show_info("Sucesso", "Contato futuro cadastrado.")
        self.refresh()

    def _edit_selected(self):
        contact = self._selected_contact()
        if not contact:
            return
        dialog = FollowUpContactDialog(self, contact)
        self.wait_window(dialog)
        if not dialog.result:
            return
        try:
            self.sales_process_service.update_follow_up_contact(
                contact.get("contato_id"),
                dialog.result,
            )
        except ValueError as exc:
            show_error("Erro", str(exc))
            return
        show_info("Sucesso", "Contato atualizado.")
        self.refresh()

    def _mark_selected(self, status):
        contact = self._selected_contact()
        if not contact:
            return
        self.sales_process_service.mark_follow_up_contact(contact.get("contato_id"), status)
        self.refresh()


def _timing_tag(status):
    if status == "overdue":
        return "negative"
    if status == "today":
        return "due"
    return ""
