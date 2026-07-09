import tkinter as tk

import ttkbootstrap as ttk

from app.services.sales_process_service import ACTION_FINISH, ACTION_NEXT_STEP, normalize_id
from app.ui.components.scrollable_frame import ScrollableFrame
from app.ui.dialogs.tk_message_dialog import show_error, show_info, show_warning
from app.ui.window_icon import apply_window_icon
from app.utils.dataframe import safe_str
from app.utils.debug_log import sales_process_debug


class SalesProcessEditorDialog(tk.Toplevel):
    def __init__(self, master, service, process=None, on_saved=None):
        super().__init__(master)
        self.service = service
        self.process = process
        self.on_saved = on_saved
        self.selected_stage_id = None
        self.selected_response_id = None
        self.tree_items = {}
        self.feedback_var = tk.StringVar()

        self.title("Cadastro de Processo de Venda")
        self.geometry(self._initial_geometry())
        self.minsize(1020, 680)
        self.resizable(True, True)
        apply_window_icon(self)
        try:
            self.wm_attributes("-toolwindow", False)
        except tk.TclError:
            pass

        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self._build_process_fields(self)
        self._build_workspace(self)

        footer = ttk.Frame(self, padding=(18, 8, 18, 14))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(
            footer,
            textvariable=self.feedback_var,
            bootstyle="secondary",
        ).grid(row=0, column=0, sticky="w")
        ttk.Button(footer, text="Fechar", command=self._close, bootstyle="secondary").grid(
            row=0, column=1, sticky="e"
        )

        self._load_process()
        self.form_scroll.bind_mousewheel_to_children()
        self.grab_set()

    def _initial_geometry(self):
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        width = min(1360, max(1180, screen_width - 120))
        height = min(900, max(760, screen_height - 120))
        return f"{width}x{height}"

    def _build_process_fields(self, parent):
        frame = ttk.Labelframe(parent, text="Processo", padding=14)
        frame.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Nome do processo").grid(
            row=0, column=0, sticky="w", padx=(0, 10), pady=5
        )
        self.name_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.name_var).grid(row=0, column=1, sticky="ew", pady=5)

        ttk.Label(frame, text="Descricao opcional").grid(
            row=1, column=0, sticky="nw", padx=(0, 10), pady=5
        )
        self.description_text = tk.Text(frame, height=3, wrap="word", font=("Segoe UI", 10))
        self.description_text.grid(row=1, column=1, sticky="ew", pady=5)

        ttk.Label(
            frame,
            text=(
                "Use o mapa para navegar. Selecione uma fala para cadastrar respostas. "
                "Selecione uma resposta para criar ou editar a proxima fala daquele caminho."
            ),
            wraplength=820,
            justify="left",
            bootstyle="secondary",
        ).grid(row=2, column=1, sticky="ew", pady=(4, 8))

        ttk.Button(
            frame,
            text="Salvar processo",
            command=self._save_process,
            bootstyle="primary",
        ).grid(row=3, column=1, sticky="e")

    def _build_workspace(self, parent):
        workspace = tk.PanedWindow(
            parent,
            orient=tk.HORIZONTAL,
            sashwidth=8,
            sashrelief=tk.RAISED,
            bg="#d6e4f2",
            bd=0,
        )
        workspace.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 8))

        map_frame = ttk.Labelframe(workspace, text="Mapa de dialogo", padding=12)
        map_frame.columnconfigure(0, weight=1)
        map_frame.rowconfigure(1, weight=1)

        ttk.Label(
            map_frame,
            text="Pergunta -> resposta do cliente -> proxima pergunta especifica.",
            wraplength=330,
            justify="left",
            bootstyle="secondary",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self.flow_tree = ttk.Treeview(map_frame, show="tree", height=22, selectmode="browse")
        self.flow_tree.column("#0", width=420, minwidth=320, stretch=True, anchor="w")
        self.flow_tree.grid(row=1, column=0, sticky="nsew")
        self.flow_tree.bind("<<TreeviewSelect>>", lambda _event: self._select_tree_item())

        y_scroll = ttk.Scrollbar(map_frame, orient="vertical", command=self.flow_tree.yview)
        y_scroll.grid(row=1, column=1, sticky="ns")
        self.flow_tree.configure(yscrollcommand=y_scroll.set)

        form_outer = ttk.Labelframe(workspace, text="Formulario do item selecionado", padding=0)
        form_outer.columnconfigure(0, weight=1)
        form_outer.rowconfigure(0, weight=1)

        self.form_scroll = ScrollableFrame(form_outer, padding=14)
        self.form_scroll.grid(row=0, column=0, sticky="nsew")
        self.form_scroll.inner.columnconfigure(0, weight=1)
        self.form_scroll.inner.rowconfigure(0, weight=1)

        self.form_frame = ttk.Frame(self.form_scroll.inner)
        self.form_frame.grid(row=0, column=0, sticky="nsew")
        self.form_frame.columnconfigure(0, weight=1)
        self.form_frame.rowconfigure(2, weight=1)

        workspace.add(map_frame, minsize=360, stretch="always")
        workspace.add(form_outer, minsize=560, stretch="always")

    def _load_process(self):
        if self.process:
            self.process = self._resolve_process(self.process)
            sales_process_debug(
                "editor_load_process",
                excel_path=getattr(self.service.repository, "file_path", ""),
                process_id=self._current_process_id(),
                process_name=_text(self.process.get("nome", "")),
            )
            self.name_var.set(_text(self.process.get("nome", "")))
            self.description_text.delete("1.0", "end")
            self.description_text.insert("1.0", _text(self.process.get("descricao", "")))
        self._refresh_tree()
        initial_stage = self.service.get_initial_stage(self._current_process_id()) if self._current_process_id() else None
        if initial_stage:
            self._render_stage_form(initial_stage.get("etapa_id"))
        else:
            self._render_empty_form()

    def _current_process_id(self):
        return (self.process or {}).get("processo_id")

    def _resolve_process(self, process):
        process = (process or {}).get("_source") or process or {}
        process_id = _text(process.get("processo_id"))
        if process_id:
            return self.service.get_process(process_id) or process

        process_name = _text(process.get("nome") or process.get("Nome"))
        if process_name:
            for item in self.service.list_processes():
                if _text(item.get("nome")) == process_name:
                    return item
        return process

    def _save_process(self):
        try:
            self._ensure_process_saved()
            show_info("Sucesso", "Processo salvo.")
            self._refresh_tree()
        except ValueError as exc:
            show_error("Erro", str(exc))

    def _ensure_process_saved(self):
        description = self.description_text.get("1.0", "end").strip()
        if self.process:
            self.service.update_process(
                self.process.get("processo_id"),
                self.name_var.get(),
                description,
            )
            self.process = self.service.get_process(self.process.get("processo_id")) or self.process
        else:
            self.process = self.service.create_process(self.name_var.get(), description)
        self._notify_saved()
        return self.process

    def _clear_form(self):
        for child in self.form_frame.winfo_children():
            child.destroy()

    def _render_empty_form(self):
        self._clear_form()
        ttk.Label(
            self.form_frame,
            text="Comece cadastrando a primeira fala/pergunta do vendedor.",
            font=("Segoe UI", 12, "bold"),
            wraplength=520,
            justify="left",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(
            self.form_frame,
            text="Cadastrar primeira fala",
            command=self._start_new_stage,
            bootstyle="primary",
        ).grid(row=1, column=0, sticky="w")

    def _start_new_stage(self):
        self.selected_stage_id = None
        self.selected_response_id = None
        self._render_stage_form()

    def _render_stage_form(self, stage_id=None):
        self._clear_form()
        self.form_frame.rowconfigure(2, weight=1)
        self.form_frame.rowconfigure(3, weight=0)
        stage = self.service.get_stage(stage_id) if stage_id else None
        self.selected_stage_id = stage_id
        self.selected_response_id = None

        ttk.Label(
            self.form_frame,
            text="Fala/pergunta do vendedor",
            font=("Segoe UI", 13, "bold"),
            bootstyle="primary",
        ).grid(row=0, column=0, sticky="ew")

        help_text = (
            "Cadastre aqui o que o vendedor deve falar. Depois adicione as respostas "
            "possiveis do cliente para esta fala."
        )
        ttk.Label(
            self.form_frame,
            text=help_text,
            wraplength=560,
            justify="left",
            bootstyle="secondary",
        ).grid(row=1, column=0, sticky="ew", pady=(4, 10))

        editor = ttk.Frame(self.form_frame)
        editor.grid(row=2, column=0, sticky="nsew")
        editor.columnconfigure(1, weight=1)
        editor.rowconfigure(2, weight=1)

        ttk.Label(editor, text="Ordem visual").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=5)
        order_var = tk.StringVar(value=_text((stage or {}).get("ordem", "")))
        ttk.Entry(editor, textvariable=order_var, width=8).grid(row=0, column=1, sticky="w", pady=5)

        initial_var = tk.BooleanVar(value=_truthy((stage or {}).get("is_inicial")))
        ttk.Checkbutton(editor, text="Esta e a fala inicial", variable=initial_var).grid(
            row=1, column=1, sticky="w", pady=5
        )

        ttk.Label(editor, text="Texto da fala").grid(row=2, column=0, sticky="nw", padx=(0, 8), pady=5)
        text_box = tk.Text(editor, height=8, wrap="word", font=("Segoe UI", 10))
        text_box.grid(row=2, column=1, sticky="nsew", pady=5)
        text_box.insert("1.0", _text((stage or {}).get("texto", "")))

        buttons = ttk.Frame(editor)
        buttons.grid(row=3, column=1, sticky="ew", pady=(8, 0))
        ttk.Button(
            buttons,
            text="Salvar fala",
            command=lambda: self._save_stage_form(stage, text_box, order_var, initial_var),
            bootstyle="primary",
        ).pack(side="left")
        ttk.Button(
            buttons,
            text="Nova fala solta",
            command=self._start_new_stage,
            bootstyle="secondary",
        ).pack(side="left", padx=6)
        if stage:
            ttk.Button(
                buttons,
                text="Inativar fala",
                command=lambda: self._deactivate_stage(stage.get("etapa_id")),
                bootstyle="danger",
            ).pack(side="left")

        if stage:
            self._build_responses_for_stage(self.form_frame, stage.get("etapa_id"), start_row=3)

    def _save_stage_form(self, stage, text_box, order_var, initial_var):
        try:
            text = text_box.get("1.0", "end").strip()
            order = order_var.get().strip()
            is_initial = initial_var.get()
            if not self._current_process_id():
                self._ensure_process_saved()
                if not self._current_process_id():
                    return

            if stage:
                self.service.update_stage(
                    stage.get("etapa_id"),
                    text,
                    is_initial,
                    order,
                )
                stage_id = stage.get("etapa_id")
            else:
                created = self.service.create_stage(
                    self._current_process_id(),
                    text,
                    is_initial,
                    order,
                )
                stage_id = created.get("etapa_id")

            self._set_feedback("Fala salva.")
            self._refresh_tree(select_stage_id=stage_id)
            self._render_stage_form(stage_id)
        except ValueError as exc:
            show_error("Erro", str(exc))

    def _deactivate_stage(self, stage_id):
        self.service.deactivate_stage(stage_id)
        self.selected_stage_id = None
        self.selected_response_id = None
        self._refresh_tree()
        self._render_empty_form()

    def _build_responses_for_stage(self, parent, stage_id, start_row):
        section = ttk.Labelframe(parent, text="Respostas do cliente para esta fala", padding=12)
        section.grid(row=start_row, column=0, sticky="ew", pady=(16, 0))
        section.columnconfigure(0, weight=1)

        ttk.Label(
            section,
            text=(
                "Cadastre as respostas possiveis. Para criar a proxima fala de uma resposta, "
                "salve a resposta e selecione ela no mapa."
            ),
            wraplength=540,
            justify="left",
            bootstyle="secondary",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 8))

        responses = self.service.list_responses(stage_id)
        for row_index, response in enumerate(responses, start=1):
            self._build_response_row(section, row_index, response)

        new_row = len(responses) + 1
        self._build_response_row(section, new_row, None, stage_id=stage_id)

    def _build_response_row(self, parent, row_index, response=None, stage_id=None):
        frame = ttk.Frame(parent)
        frame.grid(row=row_index, column=0, sticky="ew", pady=4)
        frame.columnconfigure(0, weight=1)

        text_var = tk.StringVar(value=_text((response or {}).get("texto_resposta", "")))
        ttk.Entry(frame, textvariable=text_var).grid(row=0, column=0, sticky="ew", padx=(0, 6))

        response_id = (response or {}).get("resposta_id")
        ttk.Button(
            frame,
            text="Salvar",
            command=lambda: self._save_response_text(response_id, stage_id, text_var),
            bootstyle="primary",
        ).grid(row=0, column=1, padx=(0, 6))

        if response_id:
            ttk.Button(
                frame,
                text="Editar caminho",
                command=lambda: self._render_response_form(response_id),
                bootstyle="secondary",
            ).grid(row=0, column=2, padx=(0, 6))
            ttk.Button(
                frame,
                text="Remover",
                command=lambda: self._deactivate_response(response_id),
                bootstyle="danger",
            ).grid(row=0, column=3)

            ttk.Label(
                frame,
                text=self._response_next_preview(response),
                wraplength=440,
                justify="left",
                bootstyle="secondary",
            ).grid(row=1, column=0, columnspan=4, sticky="ew", pady=(2, 0))

    def _save_response_text(self, response_id, stage_id, text_var):
        text = text_var.get().strip()
        try:
            if response_id:
                response = self.service.get_response(response_id)
                action = response.get("tipo_acao", ACTION_FINISH)
                next_stage_id = response.get("proxima_etapa_id", "")
                self.service.update_response(response_id, text, action, next_stage_id)
                selected_stage = response.get("etapa_id")
            else:
                response = self.service.create_response(stage_id, text, ACTION_FINISH, "")
                response_id = response.get("resposta_id")
                selected_stage = stage_id

            self._set_feedback("Resposta salva.")
            self._refresh_tree(select_response_id=response_id)
            self._render_stage_form(selected_stage)
        except ValueError as exc:
            show_error("Erro", str(exc))

    def _render_response_form(self, response_id):
        response = self.service.get_response(response_id)
        if not response:
            return

        self._clear_form()
        self.form_frame.rowconfigure(2, weight=1)
        self.form_frame.rowconfigure(3, weight=0)
        self.selected_response_id = response_id
        self.selected_stage_id = response.get("etapa_id")

        parent_stage = self.service.get_stage(response.get("etapa_id"))
        next_stage = self.service.get_stage(response.get("proxima_etapa_id"))

        ttk.Label(
            self.form_frame,
            text="Resposta selecionada",
            font=("Segoe UI", 13, "bold"),
            bootstyle="primary",
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(
            self.form_frame,
            text=f"Fala de origem: {_text((parent_stage or {}).get('texto', ''))}",
            wraplength=560,
            justify="left",
            bootstyle="secondary",
        ).grid(row=1, column=0, sticky="ew", pady=(4, 10))

        form = ttk.Frame(self.form_frame)
        form.grid(row=2, column=0, sticky="nsew")
        form.columnconfigure(1, weight=1)
        form.rowconfigure(1, weight=1)

        ttk.Label(form, text="Resposta do cliente").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=5)
        response_var = tk.StringVar(value=_text(response.get("texto_resposta", "")))
        ttk.Entry(form, textvariable=response_var).grid(row=0, column=1, sticky="ew", pady=5)

        ttk.Label(form, text="Proxima pergunta associada a esta resposta").grid(
            row=1, column=0, sticky="nw", padx=(0, 8), pady=5
        )
        next_text = tk.Text(form, height=9, wrap="word", font=("Segoe UI", 10))
        next_text.grid(row=1, column=1, sticky="nsew", pady=5)
        if next_stage:
            next_text.insert("1.0", _text(next_stage.get("texto", "")))

        ttk.Label(
            form,
            text=(
                "Se deixar a proxima pergunta vazia, esta resposta sera tratada como ponto final do dialogo."
            ),
            wraplength=500,
            justify="left",
            bootstyle="secondary",
        ).grid(row=2, column=1, sticky="ew", pady=(0, 8))

        buttons = ttk.Frame(form)
        buttons.grid(row=3, column=1, sticky="ew")
        ttk.Button(
            buttons,
            text="Salvar resposta e proxima pergunta",
            command=lambda: self._save_response_path(response_id, response_var, next_text),
            bootstyle="primary",
        ).pack(side="left")
        ttk.Button(
            buttons,
            text="Voltar para fala de origem",
            command=lambda: self._render_stage_form(response.get("etapa_id")),
            bootstyle="secondary",
        ).pack(side="left", padx=6)

        if next_stage:
            self._build_responses_for_stage(self.form_frame, next_stage.get("etapa_id"), start_row=3)

    def _save_response_path(self, response_id, response_var, next_text):
        try:
            next_stage = self.service.set_response_next_stage(
                response_id,
                response_var.get(),
                next_text.get("1.0", "end"),
            )
            self._set_feedback("Caminho da resposta salvo.")
            self._refresh_tree(select_response_id=response_id)
            self._render_response_form(response_id)
            if next_stage:
                self.selected_stage_id = next_stage.get("etapa_id")
        except ValueError as exc:
            show_error("Erro", str(exc))

    def _deactivate_response(self, response_id):
        response = self.service.get_response(response_id)
        stage_id = (response or {}).get("etapa_id")
        self.service.deactivate_response(response_id)
        self._refresh_tree(select_stage_id=stage_id)
        self._render_stage_form(stage_id)

    def _response_next_preview(self, response):
        next_stage = self.service.get_stage(response.get("proxima_etapa_id"))
        if next_stage:
            return f"Proxima pergunta: {_text(next_stage.get('texto', ''))}"
        return "Sem proxima pergunta: ponto final do dialogo."

    def _select_tree_item(self):
        selection = self.flow_tree.selection()
        if not selection:
            return

        kind, item_id, _parent_stage_id = self.tree_items.get(selection[0], ("", "", ""))
        if kind == "stage":
            self._render_stage_form(item_id)
        elif kind == "response":
            self._render_response_form(item_id)

    def _refresh_tree(self, select_stage_id=None, select_response_id=None):
        for item in self.flow_tree.get_children():
            self.flow_tree.delete(item)
        self.tree_items = {}

        if not self._current_process_id():
            sales_process_debug(
                "editor_refresh_tree_without_process",
                excel_path=getattr(self.service.repository, "file_path", ""),
            )
            return

        flow = self.service.get_full_process(self._current_process_id())
        stages = flow.get("stages", [])
        if not stages:
            sales_process_debug(
                "editor_refresh_tree_no_stages",
                excel_path=getattr(self.service.repository, "file_path", ""),
                process_id=self._current_process_id(),
                process_name=(flow.get("process") or {}).get("nome", ""),
            )
            return

        stages_by_id = flow.get("stages_by_id", {})
        responses_by_stage = flow.get("responses_by_stage", {})
        inserted = set()
        selected_item = None
        inserted_nodes = 0

        def insert_stage(stage, parent="", visited=None):
            nonlocal selected_item, inserted_nodes
            visited = set(visited or set())
            stage_id = normalize_id(stage.get("etapa_id"))
            if stage_id in visited:
                return
            visited.add(stage_id)
            inserted.add(stage_id)

            prefix = "Pergunta inicial" if _truthy(stage.get("is_inicial")) else "Pergunta"
            item = self.flow_tree.insert(
                parent,
                "end",
                text=f"{prefix}: {_text(stage.get('texto', ''))[:90]}",
                open=True,
            )
            inserted_nodes += 1
            self.tree_items[item] = ("stage", stage_id, "")
            if safe_str(select_stage_id) == stage_id:
                selected_item = item
            elif selected_item is None and not select_stage_id and not select_response_id:
                selected_item = item

            for response in responses_by_stage.get(stage_id, []):
                response_id = normalize_id(response.get("resposta_id"))
                response_item = self.flow_tree.insert(
                    item,
                    "end",
                    text=self._response_tree_label(response, stages_by_id),
                    open=True,
                )
                inserted_nodes += 1
                self.tree_items[response_item] = ("response", response_id, stage_id)
                if safe_str(select_response_id) == response_id:
                    selected_item = response_item
                next_stage_id = normalize_id(response.get("proxima_etapa_id"))
                if safe_str(response.get("tipo_acao")) == ACTION_NEXT_STEP and next_stage_id:
                    next_stage = stages_by_id.get(next_stage_id)
                    if next_stage:
                        insert_stage(next_stage, response_item, visited)

        initial = flow.get("initial_stage")
        if initial:
            insert_stage(initial)

        for stage in stages:
            if normalize_id(stage.get("etapa_id")) not in inserted:
                insert_stage(stage)

        if selected_item:
            self.flow_tree.selection_set(selected_item)
            self.flow_tree.see(selected_item)

        sales_process_debug(
            "editor_refresh_tree_done",
            excel_path=getattr(self.service.repository, "file_path", ""),
            process_id=self._current_process_id(),
            process_name=(flow.get("process") or {}).get("nome", ""),
            stages_count=len(stages),
            responses_count=sum(len(items) for items in responses_by_stage.values()),
            tree_nodes_inserted=inserted_nodes,
            tree_root_children=len(self.flow_tree.get_children()),
            inserted_stage_ids=list(inserted),
            initial_stage_id=normalize_id((flow.get("initial_stage") or {}).get("etapa_id")),
        )

    def _response_tree_label(self, response, stages_by_id):
        text = _text(response.get("texto_resposta", ""))
        next_stage_id = normalize_id(response.get("proxima_etapa_id"))
        if safe_str(response.get("tipo_acao")) == ACTION_NEXT_STEP and next_stage_id:
            next_stage = stages_by_id.get(next_stage_id)
            target = _text(next_stage.get("texto", ""))[:56] if next_stage else "pergunta nao encontrada"
            return f"Resposta: {text} -> Proxima pergunta: {target}"
        return f"Resposta: {text} -> Ponto final"

    def _notify_saved(self):
        if self.on_saved:
            self.on_saved()

    def _set_feedback(self, message):
        self.feedback_var.set(message)

    def _close(self):
        self._notify_saved()
        self.destroy()


def _truthy(value):
    return str(value).strip().lower() in {"true", "1", "sim", "yes"}


def _text(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        parts = []
        for item in value:
            text = _text(item)
            if text:
                parts.append(text)
        return " ".join(parts)
    try:
        return safe_str(value)
    except Exception:
        return str(value).strip()
