import tkinter as tk
from queue import Empty, Queue
from threading import Thread

import ttkbootstrap as ttk

from app.ui.components.data_table import DataTable
from app.ui.dialogs.company_details_dialog import CompanyDetailsDialog
from app.ui.dialogs.sales_process_executor_dialog import SalesProcessExecutorDialog
from app.ui.dialogs.tk_message_dialog import show_error, show_info, show_warning
from app.utils.cnpj import normalize_cnpj
from app.utils.dataframe import safe_str


PLACEHOLDER_ENTRY_STYLE = "Placeholder.TEntry"
NORMAL_ENTRY_STYLE = "TEntry"


class SearchPage(ttk.Frame):
    def __init__(
        self,
        master,
        company_repository,
        search_service,
        registration_service=None,
        registered_repository=None,
        converted_repository=None,
        sales_process_service=None,
        on_company_registered=None,
    ):
        super().__init__(master, padding=24, style="App.TFrame")
        self.company_repository = company_repository
        self.search_service = search_service
        self.registration_service = registration_service
        self.registered_repository = registered_repository
        self.converted_repository = converted_repository
        self.sales_process_service = sales_process_service
        self.on_company_registered = on_company_registered
        self._is_searching = False
        self._loading_dots = 0
        self._loading_after_id = None
        self._search_queue = Queue()
        self._entry_placeholders = {}
        self._last_filters = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        form = ttk.Labelframe(self, text="Filtros", padding=16)
        form.grid(row=0, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        self.cnpj_entry = self._add_entry(form, "CNPJ", 0, 0, "Ex.: 12.345.678/0001-90")
        self.address_entry = self._add_entry(form, "Endereço", 0, 2, "Ex.: Centro, Juiz de Fora")
        self.cep_entry = self._add_entry(form, "CEP", 1, 0, "Ex.: 36140-000 ou 36140000")
        self.cnae_entry = self._add_entry(
            form,
            "CNAE principal",
            1,
            2,
            "Ex.: restaurante ou 5611-2/01",
        )

        self.phone_required = tk.BooleanVar(value=False)
        phone_check = ttk.Checkbutton(
            form,
            text="Telefone cadastrado",
            variable=self.phone_required,
            bootstyle="primary-round-toggle",
        )
        phone_check.grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 0))

        self.search_button = ttk.Button(
            form,
            text="Buscar",
            bootstyle="primary",
            command=self.search,
            width=16,
        )
        self.search_button.grid(row=2, column=3, sticky="e", pady=(12, 0))

        ttk.Label(
            form,
            text=(
                "Dica: CNAE pode ser pesquisado por texto ou número. "
                "Ex.: restaurante ou 5611-2/01."
            ),
            wraplength=780,
            justify="left",
            bootstyle="secondary",
        ).grid(row=3, column=0, columnspan=4, sticky="ew", pady=(10, 0))

        for entry in (self.cnpj_entry, self.address_entry, self.cep_entry, self.cnae_entry):
            entry.bind("<Return>", lambda _event: self.search())

        self.status_label = ttk.Label(
            self,
            text="",
            bootstyle="secondary",
            wraplength=760,
            justify="left",
        )
        self.status_label.grid(row=1, column=0, sticky="w", pady=(12, 8))

        self.table = DataTable(
            self,
            columns=("Razão Social", "CNPJ", "Status"),
            on_row_activate=self._show_company_details,
        )
        self.table.grid(row=2, column=0, sticky="nsew")

    def _add_entry(self, master, label, row, column, placeholder=""):
        ttk.Label(master, text=label).grid(
            row=row,
            column=column,
            sticky="w",
            padx=(0, 8),
            pady=6,
        )
        entry = ttk.Entry(master)
        entry.grid(row=row, column=column + 1, sticky="ew", pady=6, padx=(0, 16))
        if placeholder:
            self._entry_placeholders[entry] = placeholder
            self._show_placeholder(entry)
            entry.bind("<FocusIn>", lambda _event, widget=entry: self._hide_placeholder(widget), add="+")
            entry.bind("<FocusOut>", lambda _event, widget=entry: self._show_placeholder(widget), add="+")
        return entry

    def search(self):
        if self._is_searching:
            return

        filtros = self._build_filters()
        self._last_filters = filtros
        excluded_cnpjs = self.search_service.get_excluded_cnpjs(
            (self.registered_repository, self.converted_repository)
        )
        self.table.clear()
        self._start_loading()

        thread = Thread(target=self._search_in_background, args=(filtros, excluded_cnpjs), daemon=True)
        thread.start()
        self.after(100, self._poll_search_queue)

    def _build_filters(self):
        filtros = {}

        cnpj = self._entry_value(self.cnpj_entry)
        if cnpj:
            filtros["CNPJ completo"] = normalize_cnpj(cnpj) or cnpj.lower()

        address = self._entry_value(self.address_entry)
        if address:
            filtros["Endereço completo"] = address.lower()

        cep = self._entry_value(self.cep_entry)
        if cep:
            filtros["CEP"] = cep.lower()

        cnae = self._entry_value(self.cnae_entry)
        if cnae:
            filtros["CNAE principal"] = cnae.lower()

        filtros["Telefone Obrigatório"] = self.phone_required.get()
        return filtros

    def _entry_value(self, entry):
        value = entry.get().strip()
        if value == self._entry_placeholders.get(entry, ""):
            return ""
        return value

    def _show_placeholder(self, entry):
        placeholder = self._entry_placeholders.get(entry)
        if placeholder and not entry.get().strip():
            entry.insert(0, placeholder)
            entry.configure(style=PLACEHOLDER_ENTRY_STYLE)

    def _hide_placeholder(self, entry):
        placeholder = self._entry_placeholders.get(entry)
        if placeholder and entry.get().strip() == placeholder:
            entry.delete(0, "end")
        entry.configure(style=NORMAL_ENTRY_STYLE)

    def _search_in_background(self, filtros, excluded_cnpjs):
        try:
            result = self.search_service.filter_chunks(
                self.company_repository.iter_chunks(),
                filtros,
                limit=500,
                stop_after_limit=True,
                excluded_cnpjs=excluded_cnpjs,
            )
        except Exception as exc:
            self._search_queue.put(("error", str(exc)))
            return

        self._search_queue.put(("success", result))

    def _poll_search_queue(self):
        try:
            kind, payload = self._search_queue.get_nowait()
        except Empty:
            if self._is_searching:
                self.after(100, self._poll_search_queue)
            return

        if kind == "error":
            self._finish_with_error(payload)
        else:
            self._finish_with_success(payload)

    def _start_loading(self):
        self._is_searching = True
        self._loading_dots = 0
        self.search_button.configure(state="disabled", text="Carregando")
        self.status_label.configure(text="Carregando")
        self._set_form_state("disabled")
        self._animate_loading()

    def _stop_loading(self):
        self._is_searching = False
        if self._loading_after_id is not None:
            self.after_cancel(self._loading_after_id)
            self._loading_after_id = None

        self.search_button.configure(state="normal", text="Buscar")
        self._set_form_state("normal")

    def _animate_loading(self):
        if not self._is_searching:
            return

        self._loading_dots = (self._loading_dots + 1) % 4
        text = "Carregando" + ("." * self._loading_dots)
        self.search_button.configure(text=text)
        self.status_label.configure(text=text)
        self._loading_after_id = self.after(450, self._animate_loading)

    def _set_form_state(self, state):
        for entry in (
            self.cnpj_entry,
            self.address_entry,
            self.cep_entry,
            self.cnae_entry,
        ):
            entry.configure(state=state)

    def _finish_with_error(self, message):
        self._stop_loading()
        self.status_label.configure(text="Erro ao carregar o arquivo.")
        show_error("Erro", f"Não foi possível abrir a base de empresas: {message}")

    def _finish_with_success(self, result):
        self._stop_loading()
        df_exibir, avisos, total = result
        status_lookup = self._company_status_lookup()
        excluded_count = int(getattr(df_exibir, "attrs", {}).get("excluded_count") or 0)

        stopped_early = bool(getattr(df_exibir, "attrs", {}).get("stopped_early"))
        if total == 0:
            self.status_label.configure(text=self._no_results_message())
            if avisos:
                show_warning("Aviso", "\n".join(avisos))
            return
        if df_exibir.empty:
            message = "Nenhuma empresa disponível para exibir com esses filtros."
            if excluded_count:
                message = (
                    f"{message} {excluded_count} empresas já cadastradas foram ocultadas. "
                    "Ajuste os filtros para encontrar novas empresas."
                )
            self.status_label.configure(text=message)
            if avisos:
                show_warning("Aviso", "\n".join(avisos))
            return
        if stopped_early:
            message = "Exibindo 500 empresas disponíveis. Refine os filtros para localizar mais rapidamente."
        elif total > 500:
            message = f"Foram encontrados {total} registros. Exibindo até 500 empresas disponíveis."
        else:
            message = f"{len(df_exibir)} registro(s) exibido(s)."

        if excluded_count:
            message = f"{message} {excluded_count} empresas já cadastradas foram ocultadas dos resultados."
        self.status_label.configure(text=message)

        if avisos:
            show_warning("Aviso", "\n".join(avisos))

        rows = []
        for _, source_row in df_exibir.iterrows():
            source = source_row.to_dict()
            status = self._status_for_source(source, status_lookup)
            rows.append(
                {
                    "Razão Social": safe_str(source_row.get("Razão Social", "")),
                    "CNPJ": safe_str(source_row.get("CNPJ completo", "")),
                    "Status": _status_label(status),
                    "_tag": _status_tag(status),
                    "_source": source,
                }
            )

        self.table.set_rows(rows)

    def _no_results_message(self):
        return (
            "Nenhum resultado encontrado. Confira os filtros e tente novamente: "
            "CEP pode ser digitado como 36140-000 ou 36140000; "
            "CNAE pode ser texto ou número, como restaurante ou 5611-2/01; "
            "CNPJ aceita com ou sem pontuação."
        )

    def _company_status_lookup(self):
        by_cnpj = {}
        by_name = {}
        for repository in (self.registered_repository, self.converted_repository):
            if repository is None or not hasattr(repository, "read_rows"):
                continue
            for row in repository.read_rows():
                status = safe_str(row.get("status_contato")) or (
                    "convertida" if repository is self.converted_repository else "cadastrada"
                )
                cnpj = normalize_cnpj(row.get("cnpj") or row.get("CNPJ"))
                name = _normalize_name(row.get("nome_empresa") or row.get("Razão Social") or row.get("Razao Social"))
                if cnpj:
                    by_cnpj[cnpj] = status
                if name:
                    by_name[name] = status
        return by_cnpj, by_name

    def _status_for_source(self, source, status_lookup):
        by_cnpj, by_name = status_lookup
        cnpj = normalize_cnpj(source.get("CNPJ completo") or source.get("CNPJ"))
        if cnpj and cnpj in by_cnpj:
            return by_cnpj[cnpj]
        name = _normalize_name(source.get("Razão Social") or source.get("Razao Social") or source.get("Nome fantasia"))
        return by_name.get(name, "")

    def _show_company_details(self, row):
        source = row.get("_source", row)
        CompanyDetailsDialog(
            self,
            source,
            on_start_process=self._start_sales_process if self.sales_process_service else None,
        )

    def _register_company(self, company_data):
        self._mark_company(company_data, self.registered_repository, "Empresas Cadastradas")

    def _mark_as_converted(self, company_data):
        converted_data = {**company_data, "status_contato": "convertida"}
        self._mark_company(converted_data, self.converted_repository, "Empresas Convertidas", update_existing=True)
        cnpj = company_data.get("cnpj") or company_data.get("CNPJ") or company_data.get("CNPJ completo")
        if self.registered_repository and self.registered_repository.contains_cnpj(cnpj):
            self.registration_service.set_company_status(converted_data, self.registered_repository, "convertida")
            if self.on_company_registered:
                self.on_company_registered()

    def _mark_company(self, company_data, list_repository, list_name, update_existing=False):
        if self.registration_service is None or list_repository is None:
            return

        cnpj = safe_str(company_data.get("CNPJ completo") or company_data.get("CNPJ") or company_data.get("cnpj"))
        if not cnpj:
            show_error("Erro", "Empresa sem CNPJ para cadastro.")
            return

        try:
            result = self.registration_service.register_company(
                company_data,
                list_repository,
                update_existing=update_existing,
            )
        except PermissionError:
            show_error("Erro", "Feche a planilha e tente novamente.")
            return
        except Exception as exc:
            show_error("Erro", f"Ocorreu um erro: {exc}")
            return

        if result.code == "duplicate_cnpj":
            if list_name == "Empresas Cadastradas":
                show_warning("Aviso", "Esta empresa já está cadastrada.")
            else:
                show_warning("Aviso", f"Empresa já está cadastrada em {list_name}.")
            return
        if result.code == "missing_required_fields":
            show_error("Erro", "Informe nome da empresa e CNPJ.")
            return
        if result.code == "company_not_found":
            show_error("Erro", "Empresa com esse CNPJ não encontrada.")
            return
        if result.code == "missing_cnpj_column":
            show_error("Erro", "Coluna 'CNPJ completo' não encontrada no CSV.")
            return

        show_info("Sucesso", f"Empresa adicionada em {list_name}.")
        if list_name == "Empresas Cadastradas" and self.on_company_registered:
            self.on_company_registered()

    def _start_sales_process(self, company_data):
        SalesProcessExecutorDialog(
            self,
            self.sales_process_service,
            company_data=company_data,
            registration_service=self.registration_service,
            registered_repository=self.registered_repository,
            converted_repository=self.converted_repository,
            on_registered=self.on_company_registered,
            on_convert=self._mark_as_converted if self.registration_service else None,
        )


def _normalize_name(value):
    return " ".join(safe_str(value).lower().split())


def _status_label(status):
    return {
        "cadastrada": "Cadastrada",
        "convertida": "Convertida",
        "refazer_contato": "Refazer contato",
        "negativa": "Negativa",
        "negou_servico": "Negativa",
        "ja_possui_servico": "Negativa",
    }.get(safe_str(status), "")


def _status_tag(status):
    status = safe_str(status)
    if status == "convertida":
        return "converted"
    if status in {"negativa", "negou_servico", "ja_possui_servico"}:
        return "negative"
    if status in {"cadastrada", "refazer_contato"}:
        return "registered"
    return ""
