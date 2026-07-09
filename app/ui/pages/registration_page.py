from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import messagebox
import unicodedata

import ttkbootstrap as ttk

from app.ui.components.data_table import DataTable
from app.ui.dialogs.company_registration_dialog import CompanyRegistrationDialog
from app.ui.dialogs.sales_process_executor_dialog import SalesProcessExecutorDialog
from app.ui.dialogs.tk_message_dialog import show_error, show_info, show_warning
from app.utils.dataframe import safe_str
from app.utils.normalization import only_digits


class RegistrationPage(ttk.Frame):
    def __init__(
        self,
        master,
        title,
        registration_service,
        list_repository,
        sales_process_service=None,
        converted_repository=None,
        on_company_registered=None,
    ):
        super().__init__(master, padding=24, style="App.TFrame")
        self.title = title
        self.registration_service = registration_service
        self.list_repository = list_repository
        self.sales_process_service = sales_process_service
        self.converted_repository = converted_repository
        self.on_company_registered = on_company_registered
        self._is_registering = False
        self._loading_dots = 0
        self._loading_after_id = None
        self._registration_queue = Queue()
        self._button_text = f"Adicionar em {title}"
        self._rows = []
        self.search_var = tk.StringVar()

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        form = ttk.Labelframe(self, text=title, padding=16)
        form.grid(row=0, column=0, sticky="ew")
        form.columnconfigure(0, weight=1)

        if self._is_registered_page or self._is_converted_page:
            filter_row = ttk.Frame(form, style="App.TFrame")
            filter_row.grid(row=0, column=0, sticky="ew")
            filter_row.columnconfigure(1, weight=1)

            ttk.Label(filter_row, text="Pesquisa:").grid(row=0, column=0, sticky="w", padx=(0, 10))
            self.search_entry = ttk.Entry(filter_row, textvariable=self.search_var)
            self.search_entry.grid(row=0, column=1, sticky="ew", pady=4)
            self.search_entry.bind("<KeyRelease>", self._on_search_changed)
            ttk.Button(
                filter_row,
                text="Limpar pesquisa",
                bootstyle="secondary",
                command=self._clear_search,
            ).grid(row=0, column=2, sticky="e", padx=(10, 0), pady=4)
            ttk.Label(
                form,
                text=(
                    "Digite qualquer informação da empresa, como nome, fantasia, responsável, "
                    "telefone, observações ou números do documento."
                ),
                bootstyle="secondary",
                wraplength=760,
                justify="left",
            ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

            actions = ttk.Frame(form, style="App.TFrame")
            actions.grid(row=2, column=0, sticky="ew", pady=(14, 0))
            actions.columnconfigure(0, weight=1)

            left_actions = ttk.Frame(actions, style="App.TFrame")
            left_actions.grid(row=0, column=0, sticky="w")
            right_actions = ttk.Frame(actions, style="App.TFrame")
            right_actions.grid(row=0, column=1, sticky="e")

            ttk.Button(
                left_actions,
                text="Atualizar lista",
                bootstyle="secondary",
                command=self.refresh,
            ).pack(side="left", padx=(0, 8))
            if self._is_registered_page:
                ttk.Button(
                    left_actions,
                    text="Editar",
                    bootstyle="secondary",
                    command=self._edit_selected,
                ).pack(side="left", padx=(0, 8))
                ttk.Button(
                    left_actions,
                    text="Executar processo de venda",
                    bootstyle="primary-outline",
                    command=self._start_sales_process,
                ).pack(side="left")
            ttk.Button(
                right_actions,
                text="Apagar",
                bootstyle="danger",
                command=self._delete_selected,
            ).pack(side="left")
        else:
            input_row = ttk.Frame(form, style="App.TFrame")
            input_row.grid(row=0, column=0, sticky="ew")
            input_row.columnconfigure(1, weight=1)

            ttk.Label(input_row, text="CNPJ").grid(row=0, column=0, sticky="w", padx=(0, 10))
            self.cnpj_entry = ttk.Entry(input_row)
            self.cnpj_entry.grid(row=0, column=1, sticky="ew")

            actions = ttk.Frame(form, style="App.TFrame")
            actions.grid(row=1, column=0, sticky="ew", pady=(14, 0))
            actions.columnconfigure(0, weight=1)

            left_actions = ttk.Frame(actions, style="App.TFrame")
            left_actions.grid(row=0, column=0, sticky="w")
            right_actions = ttk.Frame(actions, style="App.TFrame")
            right_actions.grid(row=0, column=1, sticky="e")

            ttk.Button(
                left_actions,
                text="Atualizar lista",
                bootstyle="secondary",
                command=self.refresh,
            ).pack(side="left", padx=(0, 8))

            if self._is_registered_page:
                ttk.Button(
                    left_actions,
                    text="Editar",
                    bootstyle="secondary",
                    command=self._edit_selected,
                ).pack(side="left", padx=(0, 8))
                ttk.Button(
                    left_actions,
                    text="Executar processo de venda",
                    bootstyle="primary-outline",
                    command=self._start_sales_process,
                ).pack(side="left")

            self.add_button = ttk.Button(
                right_actions,
                text=self._button_text,
                bootstyle="primary",
                command=self.register,
                width=24,
            )
            self.add_button.pack(side="left", padx=(0, 8))

            ttk.Button(
                right_actions,
                text="Apagar",
                bootstyle="danger",
                command=self._delete_selected,
            ).pack(side="left")

        if hasattr(self, "cnpj_entry"):
            self.cnpj_entry.bind("<Return>", lambda _event: self.register())

        self.status_label = ttk.Label(
            self,
            text="",
            bootstyle="secondary",
            wraplength=760,
            justify="left",
        )
        self.status_label.grid(row=1, column=0, sticky="w", pady=(12, 0))

        self.table = DataTable(
            self,
            columns=self._display_columns(),
            on_row_activate=lambda _row: self._edit_selected() if self._is_registered_page else None,
        )
        self.table.grid(row=2, column=0, sticky="nsew", pady=(12, 0))
        self.refresh()

    @property
    def _is_registered_page(self):
        return "Cadastradas" in self.title

    @property
    def _is_converted_page(self):
        return "Convertidas" in self.title

    def register(self):
        if self._is_registering:
            return

        cnpj = self.cnpj_entry.get().strip()
        if not cnpj:
            show_error("Erro", "CNPJ não informado.")
            return

        self._start_loading()
        thread = Thread(target=self._register_in_background, args=(cnpj,), daemon=True)
        thread.start()
        self.after(100, self._poll_registration_queue)

    def _register_in_background(self, cnpj):
        try:
            result = self.registration_service.add_company_to_list(
                cnpj,
                self.list_repository,
            )
        except PermissionError:
            self._registration_queue.put(
                ("error", "Feche a planilha e tente novamente.")
            )
            return
        except Exception as exc:
            self._registration_queue.put(("error", str(exc)))
            return

        self._registration_queue.put(("success", result))

    def _poll_registration_queue(self):
        try:
            kind, payload = self._registration_queue.get_nowait()
        except Empty:
            if self._is_registering:
                self.after(100, self._poll_registration_queue)
            return

        if kind == "error":
            self._finish_with_error(payload)
        else:
            self._finish_with_result(payload)

    def _start_loading(self):
        self._is_registering = True
        self._loading_dots = 0
        self.cnpj_entry.configure(state="disabled")
        self.add_button.configure(state="disabled", text="Carregando")
        self.status_label.configure(text="Carregando")
        self._animate_loading()

    def _stop_loading(self):
        self._is_registering = False
        if self._loading_after_id is not None:
            self.after_cancel(self._loading_after_id)
            self._loading_after_id = None

        self.cnpj_entry.configure(state="normal")
        self.add_button.configure(state="normal", text=self._button_text)

    def _animate_loading(self):
        if not self._is_registering:
            return

        self._loading_dots = (self._loading_dots + 1) % 4
        text = "Carregando" + ("." * self._loading_dots)
        self.add_button.configure(text=text)
        self.status_label.configure(text=text)
        self._loading_after_id = self.after(450, self._animate_loading)

    def _finish_with_error(self, message):
        self._stop_loading()
        self.status_label.configure(text="Erro ao cadastrar empresa.")
        show_error("Erro", f"Ocorreu um erro: {message}")

    def _finish_with_result(self, result):
        self._stop_loading()

        if result.code == "missing_cnpj_column":
            self.status_label.configure(text="Coluna de CNPJ não encontrada.")
            show_error("Erro", "Coluna 'CNPJ completo' não encontrada no CSV.")
            return

        if result.code == "company_not_found":
            self.status_label.configure(text="Empresa não encontrada.")
            show_error("Erro", "Empresa com esse CNPJ não encontrada.")
            return

        if result.code == "duplicate_cnpj":
            self.status_label.configure(text="CNPJ já cadastrado nesta lista.")
            show_warning(
                "Aviso",
                "Empresa com esse CNPJ já está cadastrada nesta lista.",
            )
            return

        self.status_label.configure(text=f"Empresa adicionada em {self.title}.")
        self.cnpj_entry.delete(0, "end")
        show_info("Sucesso", f"Empresa adicionada em '{self.title}'.")
        self.refresh()
        if self.on_company_registered:
            self.on_company_registered()

    def _delete_selected(self):
        selected = self.table.get_selected_row()
        if not selected:
            show_warning("Aviso", "Selecione uma empresa.")
            return

        source = selected.get("_source", selected)
        name = _first_value(source, "nome_empresa", "Nome da empresa", "Razão Social", "Razao Social")
        cnpj = _first_value(source, "cnpj", "CNPJ", "CNPJ completo")
        if not cnpj:
            show_error("Erro", "Empresa sem CNPJ para apagar.")
            return

        confirmed = messagebox.askyesno(
            "Apagar empresa",
            f"Deseja apagar {name or 'esta empresa'} de {self.title}?",
        )
        if not confirmed:
            return

        if not hasattr(self.list_repository, "delete_by_cnpj"):
            show_error("Erro", "Exclusão indisponível nesta lista.")
            return
        try:
            deleted = self.list_repository.delete_by_cnpj(cnpj)
        except PermissionError:
            show_error("Erro", "Feche a planilha e tente novamente.")
            return
        except Exception as exc:
            show_error("Erro", f"Ocorreu um erro: {exc}")
            return

        if not deleted:
            show_error("Erro", "Não foi possível apagar a empresa selecionada.")
            return

        show_info("Sucesso", "Empresa apagada.")
        self.refresh()
        if self.on_company_registered:
            self.on_company_registered()

    def _edit_selected(self):
        selected = self.table.get_selected_row()
        if not selected:
            show_warning("Aviso", "Selecione uma empresa.")
            return
        source = selected.get("_source", selected)
        dialog = CompanyRegistrationDialog(self, source, mode="edit")
        self.wait_window(dialog)
        if not dialog.result:
            return
        try:
            result = self.registration_service.register_company(
                dialog.result,
                self.list_repository,
                update_existing=True,
            )
        except PermissionError:
            show_error("Erro", "Feche a planilha e tente novamente.")
            return
        except Exception as exc:
            show_error("Erro", f"Ocorreu um erro: {exc}")
            return

        if result.code == "missing_required_fields":
            show_error("Erro", "Informe nome da empresa e CNPJ.")
            return
        if not result.success:
            show_error("Erro", "Não foi possível salvar a empresa.")
            return
        saved_contact = (
            self.list_repository.get_by_cnpj(dialog.result.get("cnpj"))
            if hasattr(self.list_repository, "get_by_cnpj")
            else {}
        )
        self._apply_contact_status({**dialog.result, **(saved_contact or {})})
        show_info("Sucesso", "Empresa atualizada.")
        self.refresh()
        if self.on_company_registered:
            self.on_company_registered()

    def _apply_contact_status(self, data):
        status = safe_str((data or {}).get("status_contato"))
        if status == "convertida" and self.converted_repository is not None:
            self.registration_service.register_company(
                {**data, "status_contato": "convertida"},
                self.converted_repository,
                update_existing=True,
            )
        elif status == "refazer_contato" and self.sales_process_service is not None:
            self.sales_process_service.create_follow_up_contact(
                empresa_id=data.get("empresa_id", ""),
                nome_empresa=data.get("nome_empresa", ""),
                cnpj=data.get("cnpj", ""),
                telefone=data.get("telefone_responsavel", ""),
                responsavel=data.get("nome_responsavel", ""),
                data_refazer_contato=data.get("data_refazer_contato", ""),
                melhor_horario=data.get("melhor_horario_refazer", ""),
                motivo=data.get("motivo_refazer_contato", ""),
                observacoes=data.get("observacoes_retorno", ""),
            )

    def _start_sales_process(self):
        if not self._is_registered_page:
            return
        selected = self.table.get_selected_row()
        if not selected:
            show_warning("Aviso", "Selecione uma empresa.")
            return
        if self.sales_process_service is None:
            show_warning("Aviso", "Processo de venda indisponível nesta tela.")
            return
        source = selected.get("_source", selected)
        SalesProcessExecutorDialog(
            self,
            self.sales_process_service,
            company_data=source,
            registration_service=self.registration_service,
            registered_repository=self.list_repository,
            converted_repository=self.converted_repository,
            on_registered=self.on_company_registered or self.refresh,
        )

    def refresh(self):
        if not hasattr(self, "table"):
            return
        rows = []
        if hasattr(self.list_repository, "read_rows"):
            rows = self.list_repository.read_rows()
        self._rows = rows
        self._render_rows()

    def _render_rows(self):
        filtered_rows = self._filtered_rows()
        self.table.set_rows([self._display_row(row) for row in filtered_rows])
        if self._search_query():
            self.status_label.configure(
                text=f"{len(filtered_rows)} de {len(self._rows)} empresa(s) em {self.title}."
            )
        else:
            self.status_label.configure(text=f"{len(self._rows)} empresa(s) em {self.title}.")

    def _on_search_changed(self, _event=None):
        if not hasattr(self, "table"):
            return
        self._render_rows()

    def _clear_search(self):
        self.search_var.set("")
        self.refresh()

    def _search_query(self):
        return safe_str(self.search_var.get()).strip()

    def _filtered_rows(self):
        query = self._search_query()
        if not query:
            return list(self._rows)
        return [row for row in self._rows if _row_matches_query(row, query)]

    def _display_columns(self):
        if "Convertidas" in self.title:
            return (
                "Nome da empresa",
                "CNPJ",
                "Status",
                "Telefone responsável",
                "Responsável",
                "Data de conversão",
                "Observações",
            )
        return (
            "Nome da empresa",
            "CNPJ",
            "Status",
            "Telefone responsável",
            "Responsável",
            "Data de cadastro",
            "Observações",
        )

    def _display_row(self, row):
        data_column = "Data de conversão" if "Convertidas" in self.title else "Data de cadastro"
        status = _first_value(row, "status_contato") or ("convertida" if "Convertidas" in self.title else "cadastrada")
        return {
            "Nome da empresa": _first_value(row, "nome_empresa", "Nome da empresa", "Razão social", "Razão Social"),
            "CNPJ": _first_value(row, "cnpj", "CNPJ", "CNPJ completo"),
            "Status": _status_label(status),
            "Telefone responsável": _first_value(row, "telefone_responsavel", "telefone_cadastrado", "telefone_1", "telefone", "Telefone"),
            "Responsável": _first_value(
                row,
                "nome_responsavel",
                "responsavel_1",
                "responsavel",
                "contato_responsavel",
                "Nome do empresario",
                "Nome do empresário",
            ),
            data_column: _first_value(row, "data_cadastro", "data_conversao", "Data"),
            "Observações": _first_value(row, "observacoes", "Observações", "Observacoes"),
            "_tag": _status_tag(status),
            "_source": row,
        }


def _first_value(row, *keys):
    for key in keys:
        value = safe_str(row.get(key, ""))
        if value:
            return value
    return ""


def _row_matches_query(row, query):
    query_text = _normalize_search_text(query)
    query_digits = only_digits(query)
    for value in (row or {}).values():
        value_text = _normalize_search_text(value)
        if query_text and query_text in value_text:
            return True
        if query_digits and query_digits in only_digits(value):
            return True
    return False


def _normalize_search_text(value):
    text = safe_str(value).lower()
    normalized = unicodedata.normalize("NFD", text)
    return "".join(char for char in normalized if unicodedata.category(char) != "Mn")


def _status_label(status):
    return {
        "cadastrada": "Cadastrada",
        "convertida": "Convertida",
        "refazer_contato": "Refazer contato",
        "negativa": "Negativa",
        "negou_servico": "Negativa",
        "ja_possui_servico": "Negativa",
    }.get(safe_str(status), safe_str(status))


def _status_tag(status):
    status = safe_str(status)
    if status == "convertida":
        return "converted"
    if status in {"negativa", "negou_servico", "ja_possui_servico"}:
        return "negative"
    if status in {"cadastrada", "refazer_contato"}:
        return "registered"
    return ""
