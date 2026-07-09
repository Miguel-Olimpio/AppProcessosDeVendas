from tkinter import messagebox

import ttkbootstrap as ttk

from app.ui.components.data_table import DataTable
from app.ui.dialogs.sales_process_editor_dialog import SalesProcessEditorDialog
from app.ui.dialogs.sales_process_executor_dialog import SalesProcessExecutorDialog
from app.ui.dialogs.tk_message_dialog import show_info, show_warning
from app.utils.debug_log import sales_process_debug


class SalesProcessPage(ttk.Frame):
    def __init__(self, master, sales_process_service):
        super().__init__(master, padding=24, style="App.TFrame")
        self.sales_process_service = sales_process_service

        self.columnconfigure(0, weight=1)

        title = ttk.Label(
            self,
            text="Processos de Venda",
            font=("Segoe UI", 16, "bold"),
            bootstyle="primary",
        )
        title.grid(row=0, column=0, sticky="w")

        description = ttk.Label(
            self,
            text=(
                "Crie roteiros de venda com perguntas e respostas clicaveis. "
                "Use esses fluxos para guiar o contato com empresas pesquisadas."
            ),
            wraplength=860,
            justify="left",
            bootstyle="secondary",
        )
        description.grid(row=1, column=0, sticky="ew", pady=(6, 14))

        controls = ttk.Frame(self, style="App.TFrame")
        controls.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        controls.columnconfigure(0, weight=1)

        actions = ttk.Frame(controls, style="App.TFrame")
        actions.grid(row=0, column=0, sticky="w")

        ttk.Button(
            actions,
            text="Criar processo",
            command=self._create_process,
            bootstyle="primary",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            actions,
            text="Editar processo",
            command=self._edit_process,
            bootstyle="secondary",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            actions,
            text="Executar processo",
            command=self._execute_process,
            bootstyle="success",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            actions,
            text="Inativar",
            command=self._deactivate_process,
            bootstyle="danger",
        ).pack(side="left")

        self.table = DataTable(
            self,
            columns=("Nome", "Descricao", "Etapas"),
            on_row_activate=lambda row: self._edit_process(row.get("_source")),
        )
        self.table.grid(row=3, column=0, sticky="nsew")
        self.rowconfigure(3, weight=1)

        self.refresh()

    def refresh(self):
        rows = []
        for process in self.sales_process_service.list_processes():
            stages = self.sales_process_service.list_stages(process.get("processo_id"))
            rows.append(
                {
                    "Nome": process.get("nome", ""),
                    "Descricao": process.get("descricao", ""),
                    "Etapas": len(stages),
                    "_source": process,
                }
            )
        self.table.set_rows(rows)

    def _selected_process(self):
        selected = self.table.get_selected_row()
        if not selected:
            show_warning("Aviso", "Selecione um processo.")
            return None
        return selected.get("_source")

    def _create_process(self):
        SalesProcessEditorDialog(self, self.sales_process_service, on_saved=self.refresh)

    def _edit_process(self, process=None):
        process = process or self._selected_process()
        if not process:
            return
        self._debug_selected_process("page_edit_process", process)
        SalesProcessEditorDialog(
            self,
            self.sales_process_service,
            process=process,
            on_saved=self.refresh,
        )

    def _execute_process(self):
        process = self._selected_process()
        if not process:
            return
        self._debug_selected_process("page_execute_process", process)
        SalesProcessExecutorDialog(
            self,
            self.sales_process_service,
            process_id=process.get("processo_id"),
        )

    def _deactivate_process(self):
        process = self._selected_process()
        if not process:
            return

        confirmed = messagebox.askyesno(
            "Inativar processo",
            "Deseja inativar este processo de venda?",
        )
        if not confirmed:
            return

        self.sales_process_service.deactivate_process(process.get("processo_id"))
        self.refresh()
        show_info("Sucesso", "Processo inativado.")

    def _debug_selected_process(self, event, process):
        process = (process or {}).get("_source") or process or {}
        process_id = process.get("processo_id")
        try:
            flow = self.sales_process_service.get_full_process(process_id)
            stages_count = len(flow.get("stages", []))
            responses_count = sum(len(items) for items in flow.get("responses_by_stage", {}).values())
            initial_stage_id = (flow.get("initial_stage") or {}).get("etapa_id", "")
        except Exception as exc:
            stages_count = "erro"
            responses_count = "erro"
            initial_stage_id = f"erro: {exc}"

        sales_process_debug(
            event,
            excel_path=getattr(self.sales_process_service.repository, "file_path", ""),
            process_id=process_id,
            process_name=process.get("nome", ""),
            stages_count=stages_count,
            responses_count=responses_count,
            initial_stage_id=initial_stage_id,
        )
