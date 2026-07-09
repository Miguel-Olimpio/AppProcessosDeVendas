import textwrap
import tkinter as tk

import ttkbootstrap as ttk

from app.services.sales_process_service import (
    ACTION_FINISH,
    ACTION_FUTURE_CONTACT,
    ACTION_MARK_CONVERTED,
    ACTION_REGISTER_COMPANY,
    ACTION_NEXT_STEP,
    SalesProcessExecutor,
)
from app.ui.components.scrollable_frame import ScrollableFrame
from app.ui.dialogs.company_registration_dialog import CompanyRegistrationDialog
from app.ui.dialogs.tk_message_dialog import show_error, show_info, show_warning
from app.ui.window_icon import apply_window_icon
from app.utils.dataframe import safe_str
from app.utils.debug_log import sales_process_debug


class SalesProcessExecutorDialog(tk.Toplevel):
    def __init__(
        self,
        master,
        service,
        company_data=None,
        process_id=None,
        registration_service=None,
        registered_repository=None,
        converted_repository=None,
        on_registered=None,
        on_convert=None,
    ):
        super().__init__(master)
        self.service = service
        self.company_data = company_data or {}
        self.process_id = process_id
        self.registration_service = registration_service
        self.registered_repository = registered_repository
        self.converted_repository = converted_repository
        self.on_registered = on_registered
        self.on_convert = on_convert
        self.processes = []
        self.process_by_label = {}
        self.process = None
        self.executor = None
        self.response_frame = None
        self.wrap_labels = []
        self.current_contact = self._load_registered_contact()
        self.contact_value_labels = {}

        self.title("Executar Processo de Venda")
        self.geometry(self._initial_geometry())
        self.minsize(960, 640)
        self.resizable(True, True)
        apply_window_icon(self)
        try:
            self.wm_attributes("-toolwindow", False)
        except tk.TclError:
            pass

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.content_scroll = ScrollableFrame(self, padding=(22, 18, 22, 12))
        self.content_scroll.grid(row=0, column=0, sticky="nsew")
        self.content = self.content_scroll.inner
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(1, weight=0)
        self.content.rowconfigure(2, weight=1)
        self.content.rowconfigure(3, weight=1)
        self.content.bind("<Configure>", self._update_wraplengths, add="+")

        self._build_header(self.content)
        self._build_contact_area(self.content)
        self._build_question_area(self.content)
        self._build_footer()
        self._load_processes()

        if process_id:
            self._start_process(process_id)

        self.grab_set()

    def _initial_geometry(self):
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        width = min(1320, max(1120, screen_width - 140))
        height = min(860, max(740, screen_height - 140))
        return f"{width}x{height}"

    def _build_header(self, parent):
        header = ttk.Frame(parent)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)

        ttk.Label(
            header,
            text="Processo de Venda",
            font=("Segoe UI", 15, "bold"),
            bootstyle="primary",
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(header, text="Empresa").grid(row=1, column=0, sticky="w", pady=(12, 4), padx=(0, 8))
        company_label = ttk.Label(
            header,
            text=self._company_summary(),
            wraplength=820,
            justify="left",
        )
        company_label.grid(row=1, column=1, sticky="ew", pady=(12, 4))
        self.wrap_labels.append(company_label)

        ttk.Label(header, text="Roteiro").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        self.process_var = tk.StringVar()
        self.process_combo = ttk.Combobox(header, textvariable=self.process_var, state="readonly")
        self.process_combo.grid(row=2, column=1, sticky="ew", pady=4)
        self.process_combo.bind("<<ComboboxSelected>>", lambda _event: self._select_process())

        if not self.company_data:
            warning_label = ttk.Label(
                header,
                text="Nenhuma empresa selecionada. O fluxo pode ser executado, mas registros de contato/conversao ficarao incompletos.",
                wraplength=820,
                justify="left",
                bootstyle="warning",
            )
            warning_label.grid(row=3, column=1, sticky="ew", pady=(6, 0))
            self.wrap_labels.append(warning_label)

    def _build_question_area(self, parent):
        self._refresh_contact_info()

        area = ttk.Labelframe(parent, text="Pergunta atual", padding=18)
        area.grid(row=2, column=0, sticky="nsew", pady=(18, 12))
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)

        self.question_label = ttk.Label(
            area,
            text="Selecione um roteiro para iniciar.",
            wraplength=880,
            justify="left",
            font=("Segoe UI", 13, "bold"),
        )
        self.question_label.grid(row=0, column=0, sticky="ew")
        self.wrap_labels.append(self.question_label)

        responses_area = ttk.Labelframe(parent, text="Respostas", padding=14)
        responses_area.grid(row=3, column=0, sticky="nsew")
        responses_area.columnconfigure(0, weight=1)
        responses_area.rowconfigure(0, weight=1)

        self.response_frame = ttk.Frame(responses_area)
        self.response_frame.grid(row=0, column=0, sticky="nsew")
        self.response_frame.columnconfigure(0, weight=1)

    def _build_contact_area(self, parent):
        area = ttk.Labelframe(parent, text="Informações do contato", padding=14)
        area.grid(row=1, column=0, sticky="ew", pady=(16, 0))
        area.columnconfigure(1, weight=1)
        area.columnconfigure(3, weight=1)

        fields = (
            ("empresa", "Empresa"),
            ("responsavel", "Responsável"),
            ("telefone", "Telefone do responsável"),
            ("observacoes", "Observações"),
        )
        for index, (key, label) in enumerate(fields):
            row = index // 2
            column = (index % 2) * 2
            ttk.Label(area, text=f"{label}:").grid(row=row, column=column, sticky="w", padx=(0, 8), pady=4)
            value_label = ttk.Label(area, text="", wraplength=380, justify="left")
            value_label.grid(row=row, column=column + 1, sticky="ew", pady=4, padx=(0, 18))
            self.contact_value_labels[key] = value_label

    def _build_footer(self):
        footer = ttk.Frame(self, padding=(18, 8, 18, 16))
        footer.grid(row=1, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)

        self.back_button = ttk.Button(
            footer,
            text="Voltar",
            command=self._back,
            bootstyle="secondary",
            state="disabled",
        )
        self.back_button.grid(row=0, column=1, sticky="e", padx=(0, 8))

        ttk.Button(
            footer,
            text="Cadastrar contato",
            command=self._register_contact,
            bootstyle="primary",
        ).grid(row=0, column=2, sticky="e", padx=(0, 8))

        ttk.Button(
            footer,
            text="Atualizar contato",
            command=self._update_contact,
            bootstyle="secondary",
        ).grid(row=0, column=3, sticky="e", padx=(0, 8))

        ttk.Button(footer, text="Fechar", command=self.destroy, bootstyle="danger").grid(
            row=0, column=4, sticky="e"
        )

    def _load_processes(self):
        self.processes = self.service.list_processes()
        self.process_by_label = {
            process.get("nome", ""): process for process in self.processes
        }
        values = list(self.process_by_label.keys())
        self.process_combo.configure(values=values)
        if not values:
            self.question_label.configure(text="Nenhum processo cadastrado.")

    def _select_process(self):
        process = self.process_by_label.get(self.process_var.get())
        if process:
            self._start_process(process.get("processo_id"))

    def _start_process(self, process_id):
        self.process_id = process_id
        self.process = self.service.get_process(process_id)
        self.executor = SalesProcessExecutor(self.service, process_id)
        flow = self.service.get_full_process(process_id)
        sales_process_debug(
            "executor_dialog_start_process",
            excel_path=getattr(self.service.repository, "file_path", ""),
            process_id=process_id,
            process_name=(self.process or {}).get("nome", ""),
            stages_count=len(flow.get("stages", [])),
            responses_count=sum(len(items) for items in flow.get("responses_by_stage", {}).values()),
            initial_stage_id=(flow.get("initial_stage") or {}).get("etapa_id", ""),
        )
        if self.process:
            self.process_var.set(self.process.get("nome", ""))

        if not self.executor.current_stage:
            self.question_label.configure(text="Este processo ainda nao possui etapa inicial.")
            self._clear_responses()
            return

        self._render_current_stage()

    def _render_current_stage(self):
        stage = self.executor.current_stage
        self.question_label.configure(text=stage.get("texto", ""))
        self._clear_responses()

        responses = self.service.list_responses(stage.get("etapa_id"))
        if not responses:
            ttk.Label(
                self.response_frame,
                text="Nenhuma resposta cadastrada para esta etapa.",
                wraplength=720,
                justify="left",
            ).grid(row=0, column=0, sticky="ew", pady=6)
        else:
            for row, response in enumerate(responses):
                ttk.Button(
                    self.response_frame,
                    text=self._button_text(response.get("texto_resposta", "")),
                    command=lambda item=response: self._handle_response(item),
                    bootstyle="primary-outline",
                ).grid(row=row, column=0, sticky="ew", pady=5)

        self.back_button.configure(state="normal" if self.executor.history else "disabled")
        self.content_scroll.bind_mousewheel_to_children()

    def _handle_response(self, response):
        try:
            result = self.executor.choose_response(response.get("resposta_id"))
        except ValueError as exc:
            show_error("Erro", str(exc))
            return

        action = result.get("action")
        if action == ACTION_NEXT_STEP:
            self._render_current_stage()
            return

        if action == ACTION_FINISH:
            self._show_flow_end()
            return

        if action == ACTION_FUTURE_CONTACT:
            self._save_future_contact()
            return

        if action == ACTION_MARK_CONVERTED:
            self._save_converted()
            return

        if action == ACTION_REGISTER_COMPANY:
            self._save_registered()

    def _save_future_contact(self):
        self._update_contact(default_status="refazer_contato", close_after_save=True)

    def _register_contact(self):
        if self._load_registered_contact():
            show_warning("Aviso", "Esta empresa já está cadastrada. Use Atualizar contato.")
            return
        self._open_company_registration_dialog(update_existing=False)

    def _update_contact(self, default_status=None, close_after_save=False):
        self._open_company_registration_dialog(
            update_existing=True,
            default_status=default_status,
            close_after_save=close_after_save,
        )

    def _open_company_registration_dialog(self, update_existing=True, default_status=None, close_after_save=False):
        if not self.company_data:
            show_warning("Aviso", "Selecione uma empresa para cadastrar automaticamente.")
            return
        if self.registration_service is None or self.registered_repository is None:
            show_warning("Aviso", "Cadastro de empresa indisponível nesta tela.")
            return

        initial_data = self._registration_initial_data(default_status)
        dialog = CompanyRegistrationDialog(
            self,
            initial_data,
            mode="edit" if update_existing else "create",
        )
        self.wait_window(dialog)
        if not dialog.result:
            return

        try:
            result = self.registration_service.register_company(
                dialog.result,
                self.registered_repository,
                update_existing=update_existing,
            )
        except PermissionError:
            show_error("Erro", "Feche a planilha e tente novamente.")
            return
        except Exception as exc:
            show_error("Erro", f"Ocorreu um erro: {exc}")
            return

        if result.code == "duplicate_cnpj":
            show_warning("Aviso", "Esta empresa já está cadastrada. Use Atualizar contato.")
            return
        if result.code == "missing_required_fields":
            show_warning("Aviso", "Informe nome da empresa e CNPJ.")
            return
        if not result.success:
            show_error("Erro", "Não foi possível cadastrar a empresa.")
            return

        message = (
            "Empresa atualizada em Empresas Cadastradas."
            if result.code == "updated"
            else "Contato cadastrado em Empresas Cadastradas."
        )
        self._after_contact_saved(dialog.result)
        show_info("Sucesso", message)
        if self.on_registered:
            self.on_registered()
        if close_after_save:
            self.destroy()

    def _update_registered_follow_up_fields(self, contact):
        if self.registered_repository is None or not hasattr(self.registered_repository, "contains_cnpj"):
            return
        cnpj = contact.get("cnpj") or _company_cnpj(self.company_data)
        if not self.registered_repository.contains_cnpj(cnpj):
            return
        self.registered_repository.update_by_cnpj(
            cnpj,
            {
                "data_refazer_contato": contact.get("data_refazer_contato") or contact.get("data_retorno"),
                "melhor_horario_refazer": contact.get("melhor_horario", ""),
                "motivo_refazer_contato": contact.get("motivo", ""),
            },
        )

    def _after_contact_saved(self, data):
        saved_contact = self._load_registered_contact() or {}
        data = {**data, **saved_contact}
        status = safe_str(data.get("status_contato"))
        if status == "convertida":
            self._save_contact_as_converted(data)
        elif status == "refazer_contato":
            self._save_contact_for_follow_up(data)

        self.current_contact = saved_contact or self._load_registered_contact()
        if self.current_contact:
            self.company_data = {**self.company_data, **self.current_contact}
        self._refresh_contact_info()

    def _save_contact_as_converted(self, data):
        if self.registration_service is None or self.converted_repository is None:
            if self.on_convert and self.company_data:
                self.on_convert(data)
            return
        converted_data = {**data, "status_contato": "convertida"}
        self.registration_service.register_company(
            converted_data,
            self.converted_repository,
            update_existing=True,
        )

    def _save_contact_for_follow_up(self, data):
        empresa_id = safe_str(data.get("empresa_id"))
        if not empresa_id and self.current_contact:
            empresa_id = safe_str(self.current_contact.get("empresa_id"))
        try:
            contact = self.service.create_follow_up_contact(
                empresa_id=empresa_id,
                nome_empresa=data.get("nome_empresa", ""),
                cnpj=data.get("cnpj", ""),
                telefone=data.get("telefone_responsavel", ""),
                responsavel=data.get("nome_responsavel", ""),
                data_refazer_contato=data.get("data_refazer_contato", ""),
                melhor_horario=data.get("melhor_horario_refazer", ""),
                motivo=data.get("motivo_refazer_contato", ""),
                observacoes=data.get("observacoes_retorno", ""),
            )
        except ValueError as exc:
            show_error("Erro", str(exc))
            return
        self._update_registered_follow_up_fields(contact)

    def _registration_initial_data(self, default_status=None):
        existing = self._load_registered_contact() or {}
        initial = {
            **_company_registration_initial_data(self.company_data),
            **existing,
        }
        if default_status:
            initial["status_contato"] = default_status
        return initial

    def _load_registered_contact(self):
        if self.registered_repository is None or not hasattr(self.registered_repository, "get_by_cnpj"):
            return None
        return self.registered_repository.get_by_cnpj(_company_cnpj(self.company_data))

    def _refresh_contact_info(self):
        if not self.contact_value_labels:
            return
        contact = self._load_registered_contact() or self.current_contact or {}
        company_name = _company_name(contact or self.company_data)
        cnpj = _company_cnpj(contact or self.company_data)
        self.contact_value_labels["empresa"].configure(
            text=f"{company_name or 'Não cadastrado'} | CNPJ: {cnpj or 'Não cadastrado'}"
        )
        self.contact_value_labels["responsavel"].configure(
            text=safe_str(contact.get("nome_responsavel")) or "Não cadastrado"
        )
        self.contact_value_labels["telefone"].configure(
            text=safe_str(contact.get("telefone_responsavel")) or "Não cadastrado"
        )
        self.contact_value_labels["observacoes"].configure(
            text=safe_str(contact.get("observacoes")) or "Não cadastrado"
        )

    def _save_converted(self):
        self._update_contact(default_status="convertida", close_after_save=True)

    def _save_registered(self):
        self._register_contact()

    def _back(self):
        if not self.executor:
            return
        self.executor.back()
        self._render_current_stage()

    def _clear_responses(self):
        for child in self.response_frame.winfo_children():
            child.destroy()

    def _show_flow_end(self):
        self.question_label.configure(text="Fim do roteiro.")
        self._clear_responses()
        ttk.Label(
            self.response_frame,
            text="O roteiro chegou ao fim. Use Cadastrar contato, Atualizar contato ou Fechar para continuar.",
            wraplength=880,
            justify="left",
            bootstyle="secondary",
        ).grid(row=0, column=0, sticky="ew", pady=6)
        self.back_button.configure(state="normal" if self.executor and self.executor.history else "disabled")
        self.content_scroll.bind_mousewheel_to_children()

    def _update_wraplengths(self, event=None):
        width = max(360, (event.width if event else self.winfo_width()) - 120)
        for label in self.wrap_labels:
            try:
                label.configure(wraplength=width)
            except tk.TclError:
                pass

    def _button_text(self, text):
        text = safe_str(text)
        if len(text) <= 92:
            return text
        return "\n".join(textwrap.wrap(text, width=92))

    def _company_summary(self):
        name = _company_name(self.company_data)
        cnpj = safe_str(self.company_data.get("CNPJ completo") or self.company_data.get("CNPJ"))
        if not name and not cnpj:
            return "Sem empresa selecionada"
        return f"{name} | CNPJ: {cnpj or 'nao informado'}"


def _company_registration_initial_data(company_data):
    return {
        "nome_empresa": _company_name(company_data),
        "razao_social": _company_razao_social(company_data),
        "nome_fantasia": _company_nome_fantasia(company_data),
        "cnpj": _company_cnpj(company_data),
        "telefone_cadastrado": _company_base_phone(company_data),
        "telefone_responsavel": _company_phone(company_data),
        "nome_responsavel": _company_responsible(company_data),
        "observacoes": safe_str((company_data or {}).get("observacoes") or (company_data or {}).get("Observações")),
    }


def _company_name(company_data):
    for key in ("nome_empresa", "Razao Social", "Razão Social", "RazÃ£o Social", "Nome fantasia", "Nome Fantasia"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_razao_social(company_data):
    for key in ("razao_social", "Razao Social", "Razão Social", "RazÃ£o Social"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return _company_name(company_data)


def _company_nome_fantasia(company_data):
    for key in ("nome_fantasia", "Nome fantasia", "Nome Fantasia"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_cnpj(company_data):
    for key in ("cnpj", "CNPJ completo", "CNPJ"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_phone(company_data):
    for key in ("telefone_responsavel", "telefone_1", "Telefone 1", "telefone", "Telefone"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_base_phone(company_data):
    for key in ("telefone_cadastrado", "telefone_1", "Telefone 1", "telefone_2", "Telefone 2", "Telefone", "telefone"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_responsible(company_data):
    for key in ("nome_responsavel", "responsavel_1", "responsavel", "contato_responsavel", "Sócios", "SÃ³cios", "Nome do empresario"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""
