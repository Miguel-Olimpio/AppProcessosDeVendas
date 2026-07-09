import ttkbootstrap as ttk
from tkinter import messagebox

from app.services.sales_process_service import FOLLOW_UP_CANCELED, FOLLOW_UP_DONE
from app.ui.components.data_table import DataTable
from app.ui.dialogs.follow_up_contact_dialog import FollowUpContactDialog
from app.ui.dialogs.sales_process_executor_dialog import SalesProcessExecutorDialog
from app.ui.dialogs.tk_message_dialog import show_error, show_info, show_warning


class DashboardPage(ttk.Frame):
    def __init__(
        self,
        master,
        sales_process_service=None,
        registration_service=None,
        registered_repository=None,
        converted_repository=None,
        on_company_registered=None,
    ):
        super().__init__(master, padding=24, style="App.TFrame")
        self.sales_process_service = sales_process_service
        self.registration_service = registration_service
        self.registered_repository = registered_repository
        self.converted_repository = converted_repository
        self.on_company_registered = on_company_registered

        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        title = ttk.Label(
            self,
            text="Consulta de Empresas",
            font=("Segoe UI", 16, "bold"),
            style="Primary.TLabel",
            wraplength=760,
            justify="left",
        )
        title.grid(row=0, column=0, sticky="w", pady=(0, 10))

        subtitle = ttk.Label(
            self,
            text="Base local, filtros por CNPJ, endereço, CEP e CNAE.",
            font=("Segoe UI", 10),
            style="Muted.TLabel",
            wraplength=760,
            justify="left",
        )
        subtitle.grid(row=1, column=0, sticky="w")

        card = ttk.Frame(self, padding=18, style="Card.TFrame")
        card.grid(row=2, column=0, sticky="ew", pady=(22, 14))
        card.columnconfigure(0, weight=1)

        ttk.Label(
            card,
            text="Use Localizar Empresas para pesquisar a base e abrir os detalhes de cada empresa.",
            font=("Segoe UI", 10),
            style="Card.TLabel",
            wraplength=820,
            justify="left",
        ).grid(row=0, column=0, sticky="w")

        ttk.Label(
            card,
            text="Use o painel de contatos para organizar retornos, evitar duplicidade e manter a rotina comercial no mesmo lugar.",
            font=("Segoe UI", 10),
            style="Card.TLabel",
            wraplength=820,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))

        self._build_follow_up_area()
        self.refresh()

    def _build_follow_up_area(self):
        follow_card = ttk.Labelframe(
            self,
            text="Contatos para refazer",
            padding=14,
        )
        follow_card.grid(row=3, column=0, sticky="nsew")
        follow_card.columnconfigure(0, weight=1)
        follow_card.rowconfigure(2, weight=1)

        ttk.Label(
            follow_card,
            text="Contatos em verde devem ser feitos hoje. Contatos em vermelho estão atrasados.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        controls = ttk.Frame(follow_card, style="App.TFrame")
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        controls.columnconfigure(0, weight=1)

        primary_actions = ttk.Frame(controls, style="App.TFrame")
        primary_actions.grid(row=0, column=0, sticky="w")
        secondary_actions = ttk.Frame(controls, style="App.TFrame")
        secondary_actions.grid(row=1, column=0, sticky="w", pady=(8, 0))

        ttk.Button(
            primary_actions,
            text="Cadastrar contato",
            command=self._new_contact,
            bootstyle="primary",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            primary_actions,
            text="Abrir/editar contato",
            command=self._edit_selected_contact,
            bootstyle="secondary",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            primary_actions,
            text="Marcar como realizado",
            command=self._mark_selected_done,
            bootstyle="success",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            primary_actions,
            text="Apagar",
            command=self._delete_selected_contact,
            bootstyle="danger-outline",
        ).pack(side="left")
        ttk.Button(
            secondary_actions,
            text="Executar processo de venda",
            command=self._start_sales_process,
            bootstyle="primary-outline",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            secondary_actions,
            text="Cancelar",
            command=self._cancel_selected_contact,
            bootstyle="danger",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            secondary_actions,
            text="Atualizar",
            command=self.refresh,
            bootstyle="secondary",
        ).pack(side="left")

        self.follow_table = DataTable(
            follow_card,
            columns=("Empresa", "Telefone", "Responsável", "Data para refazer", "Melhor horário", "Motivo"),
            on_row_activate=lambda _row: self._edit_selected_contact(),
        )
        self.follow_table.grid(row=2, column=0, sticky="nsew")

    def refresh(self):
        if not hasattr(self, "follow_table"):
            return

        if self.sales_process_service is None:
            self.follow_table.set_rows([])
            return

        self._sync_registered_follow_up_contacts()

        rows = []
        for contact in self.sales_process_service.list_pending_follow_up_contacts():
            rows.append(
                {
                    "Empresa": contact.get("nome_empresa", ""),
                    "Telefone": contact.get("telefone_responsavel") or contact.get("telefone", ""),
                    "Responsável": contact.get("nome_responsavel") or contact.get("responsavel", ""),
                    "Data para refazer": contact.get("data_refazer_contato") or contact.get("data_retorno", ""),
                    "Melhor horário": contact.get("melhor_horario", ""),
                    "Motivo": contact.get("motivo", ""),
                    "_source": contact,
                    "_tag": _timing_tag(self.sales_process_service.follow_up_timing_status(contact)),
                }
            )
        self.follow_table.set_rows(rows)

    def _sync_registered_follow_up_contacts(self):
        if self.registered_repository is None or not hasattr(self.registered_repository, "read_rows"):
            return
        existing_keys = {
            _follow_up_key(contact)
            for contact in self.sales_process_service.list_follow_up_contacts()
        }
        for company in self.registered_repository.read_rows():
            date_value = company.get("data_refazer_contato")
            if not date_value:
                continue
            company_key = _follow_up_key(
                {
                    "empresa_id": company.get("empresa_id", ""),
                    "cnpj": company.get("cnpj", ""),
                    "nome_empresa": company.get("nome_empresa", ""),
                    "data_refazer_contato": date_value,
                }
            )
            if company_key in existing_keys:
                continue
            try:
                self.sales_process_service.create_follow_up_contact(
                    empresa_id=company.get("empresa_id", ""),
                    nome_empresa=company.get("nome_empresa", ""),
                    cnpj=company.get("cnpj", ""),
                    telefone=company.get("telefone_responsavel", ""),
                    responsavel=company.get("nome_responsavel", ""),
                    data_refazer_contato=date_value,
                    melhor_horario=company.get("melhor_horario_refazer", ""),
                    motivo=company.get("motivo_refazer_contato", ""),
                    observacoes=company.get("observacoes", ""),
                )
            except ValueError:
                continue

    def _selected_follow_contact(self):
        selected = self.follow_table.get_selected_row()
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

        show_info("Sucesso", "Contato cadastrado.")
        self.refresh()

    def _mark_selected_done(self):
        contact = self._selected_follow_contact()
        if not contact:
            return
        self.sales_process_service.mark_follow_up_contact(
            contact.get("contato_id"),
            FOLLOW_UP_DONE,
        )
        show_info("Sucesso", "Contato marcado como realizado.")
        self.refresh()

    def _cancel_selected_contact(self):
        contact = self._selected_follow_contact()
        if not contact:
            return
        self.sales_process_service.mark_follow_up_contact(
            contact.get("contato_id"),
            FOLLOW_UP_CANCELED,
        )
        show_info("Sucesso", "Contato cancelado.")
        self.refresh()

    def _delete_selected_contact(self):
        contact = self._selected_follow_contact()
        if not contact:
            return

        confirmed = messagebox.askyesno(
            "Apagar contato",
            f"Deseja apagar o contato para refazer de {contact.get('nome_empresa', 'esta empresa')}?",
        )
        if not confirmed:
            return

        deleted = self.sales_process_service.delete_follow_up_contact(contact.get("contato_id"))
        if not deleted:
            show_error("Erro", "Não foi possível apagar o contato selecionado.")
            return

        show_info("Sucesso", "Contato apagado.")
        self.refresh()

    def _edit_selected_contact(self):
        contact = self._selected_follow_contact()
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

    def _start_sales_process(self):
        contact = self._selected_follow_contact()
        if not contact or self.sales_process_service is None:
            return

        SalesProcessExecutorDialog(
            self,
            self.sales_process_service,
            company_data={
                "empresa_id": contact.get("empresa_id", ""),
                "nome_empresa": contact.get("nome_empresa", ""),
                "cnpj": contact.get("cnpj", ""),
                "telefone_responsavel": contact.get("telefone_responsavel") or contact.get("telefone", ""),
                "nome_responsavel": contact.get("nome_responsavel") or contact.get("responsavel", ""),
            },
            registration_service=self.registration_service,
            registered_repository=self.registered_repository,
            converted_repository=self.converted_repository,
            on_registered=self.on_company_registered,
        )


def _timing_tag(status):
    if status == "overdue":
        return "negative"
    if status == "today":
        return "due"
    return ""


def _follow_up_key(contact):
    date_value = contact.get("data_refazer_contato") or contact.get("data_retorno", "")
    company = contact.get("empresa_id") or contact.get("cnpj") or contact.get("nome_empresa", "")
    return f"{str(company).strip().lower()}|{str(date_value).strip()}"
