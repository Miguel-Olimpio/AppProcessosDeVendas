"""Regras dos roteiros interativos de venda."""

from datetime import date, datetime
from uuid import uuid4

from app.utils.cnpj import normalize_cnpj
from app.utils.dataframe import safe_str
from app.utils.dates import format_br_date, parse_br_date, today_br
from app.utils.debug_log import sales_process_debug


ACTION_NEXT_STEP = "next_step"
ACTION_FINISH = "finish"
ACTION_FUTURE_CONTACT = "future_contact"
ACTION_MARK_CONVERTED = "mark_converted"
ACTION_REGISTER_COMPANY = "register_company"
LEGACY_REGISTER_COMPANY_ACTION = "mark_" + "pro" + "spected"
FOLLOW_UP_PENDING = "pendente"
FOLLOW_UP_DONE = "realizado"
FOLLOW_UP_CANCELED = "cancelado"

ACTION_LABELS = {
    ACTION_NEXT_STEP: "Ir para proxima etapa",
    ACTION_FINISH: "Finalizar fluxo",
    ACTION_FUTURE_CONTACT: "Direcionar para futuro contato",
    ACTION_MARK_CONVERTED: "Marcar como convertida",
    ACTION_REGISTER_COMPANY: "Cadastrar contato",
}
LEGACY_ACTION_ALIASES = {LEGACY_REGISTER_COMPANY_ACTION: ACTION_REGISTER_COMPANY}


class SalesProcessService:
    def __init__(self, repository, follow_up_repository=None):
        self.repository = repository
        self.repository.ensure_workbook()
        self.follow_up_repository = follow_up_repository
        if self.follow_up_repository is not None:
            self.follow_up_repository.ensure_workbook()

    def create_process(self, name, description=""):
        name = safe_str(name)
        if not name:
            raise ValueError("Nome do processo e obrigatorio.")

        now = _now()
        process = {
            "processo_id": _new_id("proc"),
            "nome": name,
            "descricao": safe_str(description),
            "active": True,
            "data_criacao": now,
            "data_atualizacao": now,
        }
        self.repository.append_row("Processos", process)
        return process

    def update_process(self, process_id, name, description=""):
        name = safe_str(name)
        if not name:
            raise ValueError("Nome do processo e obrigatorio.")

        return self.repository.update_row(
            "Processos",
            "processo_id",
            process_id,
            {
                "nome": name,
                "descricao": safe_str(description),
                "data_atualizacao": _now(),
            },
        )

    def deactivate_process(self, process_id):
        return self.repository.update_row(
            "Processos",
            "processo_id",
            process_id,
            {"active": False, "data_atualizacao": _now()},
        )

    def list_processes(self, active_only=True):
        processes = self.repository.read_sheet("Processos")
        if active_only:
            processes = [process for process in processes if _is_active(process.get("active"))]
        return processes

    def get_process(self, process_id):
        process_id = normalize_id(process_id)
        for process in self.repository.read_sheet("Processos"):
            if normalize_id(process.get("processo_id")) == process_id:
                return process
        return None

    def get_process_flow(self, process_id):
        """Return the same process graph used by execution, grouped for UI editing."""
        normalized_process_id = normalize_id(process_id)
        process = self.get_process(normalized_process_id)
        stages = self.list_stages(normalized_process_id)
        stages_by_id = {normalize_id(stage.get("etapa_id")): stage for stage in stages}
        responses_by_stage = {}
        response_count = 0

        for stage in stages:
            stage_id = normalize_id(stage.get("etapa_id"))
            responses_by_stage[stage_id] = self.list_responses(stage_id)
            response_count += len(responses_by_stage[stage_id])

        initial_stage = self.get_initial_stage(normalized_process_id)
        sales_process_debug(
            "service_get_process_flow",
            excel_path=getattr(self.repository, "file_path", ""),
            process_id=process_id,
            normalized_process_id=normalized_process_id,
            process_name=(process or {}).get("nome", ""),
            stages_count=len(stages),
            responses_count=response_count,
            stage_ids=list(stages_by_id.keys()),
            initial_stage_id=normalize_id((initial_stage or {}).get("etapa_id")),
        )

        return {
            "process": process,
            "initial_stage": initial_stage,
            "stages": stages,
            "stages_by_id": stages_by_id,
            "responses_by_stage": responses_by_stage,
        }

    def get_full_process(self, process_id):
        return self.get_process_flow(process_id)

    def create_stage(self, process_id, text, is_initial=False, order=None):
        text = safe_str(text)
        if not text:
            raise ValueError("Texto da etapa e obrigatorio.")

        stages = self.list_stages(process_id)
        initial = bool(is_initial or not stages)
        if initial:
            self._clear_initial_stage(process_id)

        stage = {
            "etapa_id": _new_id("step"),
            "processo_id": process_id,
            "ordem": order if order not in (None, "") else len(stages) + 1,
            "texto": text,
            "is_inicial": initial,
            "active": True,
        }
        self.repository.append_row("Etapas", stage)
        return stage

    def update_stage(self, stage_id, text, is_initial=False, order=None):
        text = safe_str(text)
        if not text:
            raise ValueError("Texto da etapa e obrigatorio.")

        stage = self.get_stage(stage_id)
        if not stage:
            return False

        if is_initial:
            self._clear_initial_stage(stage.get("processo_id"))

        updates = {
            "texto": text,
            "is_inicial": bool(is_initial),
            "active": True,
        }
        if order not in (None, ""):
            updates["ordem"] = order

        return self.repository.update_row("Etapas", "etapa_id", stage_id, updates)

    def deactivate_stage(self, stage_id):
        return self.repository.update_row("Etapas", "etapa_id", stage_id, {"active": False})

    def list_stages(self, process_id, active_only=True):
        process_id = normalize_id(process_id)
        stages = [
            stage
            for stage in self.repository.read_sheet("Etapas")
            if normalize_id(stage.get("processo_id")) == process_id
        ]
        if active_only:
            stages = [stage for stage in stages if _is_active(stage.get("active"))]
        return sorted(stages, key=lambda stage: _to_number(stage.get("ordem")))

    def get_stage(self, stage_id):
        stage_id = normalize_id(stage_id)
        for stage in self.repository.read_sheet("Etapas"):
            if normalize_id(stage.get("etapa_id")) == stage_id:
                return stage
        return None

    def get_initial_stage(self, process_id):
        stages = self.list_stages(process_id)
        for stage in stages:
            if _is_true(stage.get("is_inicial")):
                return stage
        return stages[0] if stages else None

    def create_response(self, stage_id, text, action_type, next_stage_id=""):
        text = safe_str(text)
        if not text:
            raise ValueError("Texto da resposta e obrigatorio.")
        self._validate_action(action_type, next_stage_id)
        action_type = LEGACY_ACTION_ALIASES.get(action_type, action_type)

        response = {
            "resposta_id": _new_id("resp"),
            "etapa_id": stage_id,
            "texto_resposta": text,
            "tipo_acao": action_type,
            "proxima_etapa_id": safe_str(next_stage_id),
            "active": True,
        }
        self.repository.append_row("Respostas", response)
        return response

    def create_response_with_new_stage(self, stage_id, response_text, next_stage_text):
        stage = self.get_stage(stage_id)
        if not stage:
            raise ValueError("Pergunta atual nao encontrada.")

        next_stage = self.create_stage(
            stage.get("processo_id"),
            next_stage_text,
            is_initial=False,
        )
        response = self.create_response(
            stage_id,
            response_text,
            ACTION_NEXT_STEP,
            next_stage.get("etapa_id"),
        )
        return response, next_stage

    def update_response(self, response_id, text, action_type, next_stage_id=""):
        text = safe_str(text)
        if not text:
            raise ValueError("Texto da resposta e obrigatorio.")
        self._validate_action(action_type, next_stage_id)
        action_type = LEGACY_ACTION_ALIASES.get(action_type, action_type)

        return self.repository.update_row(
            "Respostas",
            "resposta_id",
            response_id,
            {
                "texto_resposta": text,
                "tipo_acao": action_type,
                "proxima_etapa_id": safe_str(next_stage_id),
                "active": True,
            },
        )

    def update_response_with_new_stage(self, response_id, response_text, next_stage_text):
        response = self.get_response(response_id)
        if not response:
            raise ValueError("Resposta nao encontrada.")

        stage = self.get_stage(response.get("etapa_id"))
        if not stage:
            raise ValueError("Pergunta atual nao encontrada.")

        next_stage = self.create_stage(
            stage.get("processo_id"),
            next_stage_text,
            is_initial=False,
        )
        self.update_response(
            response_id,
            response_text,
            ACTION_NEXT_STEP,
            next_stage.get("etapa_id"),
        )
        return next_stage

    def set_response_next_stage(self, response_id, response_text, next_stage_text):
        response = self.get_response(response_id)
        if not response:
            raise ValueError("Resposta nao encontrada.")

        response_text = safe_str(response_text)
        if not response_text:
            raise ValueError("Texto da resposta e obrigatorio.")

        next_stage_text = safe_str(next_stage_text)
        if not next_stage_text:
            self.update_response(response_id, response_text, ACTION_FINISH, "")
            return None

        next_stage = self.get_stage(response.get("proxima_etapa_id"))
        if next_stage:
            self.update_stage(
                next_stage.get("etapa_id"),
                next_stage_text,
                _is_true(next_stage.get("is_inicial")),
                next_stage.get("ordem"),
            )
        else:
            parent_stage = self.get_stage(response.get("etapa_id"))
            if not parent_stage:
                raise ValueError("Pergunta atual nao encontrada.")
            next_stage = self.create_stage(
                parent_stage.get("processo_id"),
                next_stage_text,
                is_initial=False,
            )

        self.update_response(
            response_id,
            response_text,
            ACTION_NEXT_STEP,
            next_stage.get("etapa_id"),
        )
        return next_stage

    def deactivate_response(self, response_id):
        return self.repository.update_row(
            "Respostas", "resposta_id", response_id, {"active": False}
        )

    def list_responses(self, stage_id, active_only=True):
        stage_id = normalize_id(stage_id)
        responses = [
            response
            for response in self.repository.read_sheet("Respostas")
            if normalize_id(response.get("etapa_id")) == stage_id
        ]
        if active_only:
            responses = [response for response in responses if _is_active(response.get("active"))]
        return responses

    def get_response(self, response_id):
        response_id = normalize_id(response_id)
        for response in self.repository.read_sheet("Respostas"):
            if normalize_id(response.get("resposta_id")) == response_id:
                return response
        return None

    def save_future_contact(
        self,
        company_data,
        process,
        return_date,
        reason,
        notes="",
        first_contact_date=None,
    ):
        reason = safe_str(reason)
        if not reason:
            raise ValueError("Motivo do retorno e obrigatorio.")

        row = self._company_row(company_data, process)
        row.update(
            {
                "contato_id": _new_id("cont"),
                "data_primeiro_contato": _normalize_optional_br_date(first_contact_date) or _today(),
                "data_retorno": _normalize_required_br_date(
                    return_date,
                    "Data de retorno e obrigatoria.",
                ),
                "motivo_retorno": reason,
                "observacoes": safe_str(notes),
                "data_cadastro": _now(),
            }
        )
        self.repository.append_row("FuturosContatos", row)
        return row

    def save_converted_company(self, company_data, process, notes=""):
        row = self._company_row(company_data, process)
        row.update(
            {
                "conversao_id": _new_id("conv"),
                "status_contato": "convertida",
                "data_conversao": _now(),
                "observacoes": safe_str(notes),
                "active": True,
            }
        )
        self.repository.append_row("EmpresasConvertidas", row)
        return row

    def save_registered_company(self, company_data, process, notes=""):
        row = self._company_row(company_data, process)
        row.update(
            {
                "empresa_id": _new_id("emp"),
                "status_contato": "cadastrada",
                "data_cadastro": _now(),
                "observacoes": safe_str(notes),
                "active": True,
            }
        )
        self.repository.append_row("EmpresasCadastradas", row)
        return row

    def create_follow_up_contact(
        self,
        nome_empresa,
        telefone="",
        data_retorno="",
        cnpj="",
        contato_responsavel="",
        responsavel="",
        melhor_horario="",
        data_primeiro_contato="",
        data_refazer_contato="",
        motivo="",
        observacoes="",
        status=FOLLOW_UP_PENDING,
        empresa_id="",
    ):
        nome_empresa = safe_str(nome_empresa)
        telefone = safe_str(telefone)
        data_retorno = safe_str(data_refazer_contato) or safe_str(data_retorno)
        responsavel = safe_str(responsavel) or safe_str(contato_responsavel)

        if not nome_empresa:
            raise ValueError("Nome da empresa e obrigatorio.")

        data_retorno = _normalize_required_br_date(
            data_retorno,
            "Data para refazer contato e obrigatoria.",
        )
        data_primeiro_contato = _normalize_optional_br_date(data_primeiro_contato)

        now = _now()
        row = {
            "contato_id": _new_id("ret"),
            "empresa_id": safe_str(empresa_id),
            "nome_empresa": nome_empresa,
            "cnpj": safe_str(cnpj),
            "telefone": telefone,
            "telefone_responsavel": telefone,
            "nome_responsavel": responsavel,
            "responsavel": responsavel,
            "contato_responsavel": responsavel,
            "melhor_horario": safe_str(melhor_horario),
            "data_primeiro_contato": data_primeiro_contato or _today(),
            "data_refazer_contato": data_retorno,
            "data_retorno": data_retorno,
            "motivo": safe_str(motivo),
            "observacoes": safe_str(observacoes),
            "status": _normalize_follow_up_status(status),
            "data_cadastro": now,
            "data_atualizacao": now,
        }
        if self.follow_up_repository is not None:
            row = self.follow_up_repository.upsert_pending(_contact_excel_row(row))
            row = _normalize_contact_row(row)
        else:
            self.repository.append_row("EmpresasRefazerContato", row)
        return row

    def create_follow_up_from_company(
        self,
        company_data,
        data_retorno,
        telefone="",
        contato_responsavel="",
        melhor_horario="",
        observacoes="",
        data_primeiro_contato="",
    ):
        return self.create_follow_up_contact(
            nome_empresa=_company_name(company_data),
            empresa_id=safe_str((company_data or {}).get("empresa_id")),
            cnpj=_company_cnpj(company_data),
            telefone=telefone or _company_phone(company_data),
            responsavel=contato_responsavel or _company_responsible(company_data),
            melhor_horario=melhor_horario,
            data_primeiro_contato=data_primeiro_contato,
            data_refazer_contato=data_retorno,
            observacoes=observacoes,
        )

    def update_follow_up_contact(self, contato_id, updates):
        clean_updates = dict(updates)
        if "nome_empresa" in clean_updates and not safe_str(clean_updates["nome_empresa"]):
            raise ValueError("Nome da empresa e obrigatorio.")
        if "responsavel" in clean_updates:
            clean_updates["contato_responsavel"] = clean_updates["responsavel"]
        elif "contato_responsavel" in clean_updates:
            clean_updates["responsavel"] = clean_updates["contato_responsavel"]
        if "data_refazer_contato" in clean_updates and "data_retorno" not in clean_updates:
            clean_updates["data_retorno"] = clean_updates["data_refazer_contato"]
        if "data_retorno" in clean_updates:
            clean_updates["data_retorno"] = _normalize_required_br_date(
                clean_updates["data_retorno"],
                "Data para refazer contato e obrigatoria.",
            )
            clean_updates["data_refazer_contato"] = clean_updates["data_retorno"]
        if "data_primeiro_contato" in clean_updates:
            clean_updates["data_primeiro_contato"] = _normalize_optional_br_date(
                clean_updates["data_primeiro_contato"]
            )
        if "status" in clean_updates:
            clean_updates["status"] = _normalize_follow_up_status(clean_updates["status"])

        clean_updates["data_atualizacao"] = _now()
        if self.follow_up_repository is not None:
            return self.follow_up_repository.update_row(contato_id, _contact_excel_row(clean_updates, partial=True))
        return self.repository.update_row(
            "EmpresasRefazerContato",
            "contato_id",
            contato_id,
            clean_updates,
        )

    def mark_follow_up_contact(self, contato_id, status):
        return self.update_follow_up_contact(
            contato_id,
            {"status": _normalize_follow_up_status(status)},
        )

    def delete_follow_up_contact(self, contato_id):
        if self.follow_up_repository is not None and hasattr(self.follow_up_repository, "delete_row"):
            return self.follow_up_repository.delete_row(contato_id)
        return self.repository.update_row(
            "EmpresasRefazerContato",
            "contato_id",
            contato_id,
            {"status": FOLLOW_UP_CANCELED, "data_atualizacao": _now()},
        )

    def list_follow_up_contacts(self, status=None):
        if self.follow_up_repository is not None:
            contacts = [_normalize_contact_row(contact) for contact in self.follow_up_repository.read_rows()]
        else:
            contacts = [_normalize_contact_row(contact) for contact in self.repository.read_sheet("EmpresasRefazerContato")]
        if status:
            expected = _normalize_follow_up_status(status)
            contacts = [
                contact
                for contact in contacts
                if _normalize_follow_up_status(contact.get("status")) == expected
            ]
        return sorted(contacts, key=_follow_up_sort_key)

    def list_pending_follow_up_contacts(self):
        return self.list_follow_up_contacts(FOLLOW_UP_PENDING)

    def is_follow_up_due(self, contact, reference_date=None):
        return is_follow_up_due(contact, reference_date)

    def follow_up_timing_status(self, contact, reference_date=None):
        return follow_up_timing_status(contact, reference_date)

    def _clear_initial_stage(self, process_id):
        for stage in self.list_stages(process_id, active_only=False):
            self.repository.update_row(
                "Etapas", "etapa_id", stage.get("etapa_id"), {"is_inicial": False}
            )

    def _validate_action(self, action_type, next_stage_id=""):
        action_type = LEGACY_ACTION_ALIASES.get(action_type, action_type)
        if action_type not in ACTION_LABELS:
            raise ValueError("Acao de resposta invalida.")
        if action_type == ACTION_NEXT_STEP and not safe_str(next_stage_id):
            raise ValueError("Selecione a proxima etapa.")

    def _company_row(self, company_data, process):
        return {
            "nome_empresa": _company_name(company_data),
            "razao_social": _company_razao_social(company_data),
            "nome_fantasia": _company_nome_fantasia(company_data),
            "cnpj": _company_cnpj(company_data),
            "telefone_cadastrado": _company_base_phone(company_data),
            "nome_responsavel": _company_responsible(company_data),
            "telefone_responsavel": _company_phone(company_data),
            "data_refazer_contato": safe_str((company_data or {}).get("data_refazer_contato")),
            "melhor_horario_refazer": safe_str((company_data or {}).get("melhor_horario_refazer")),
            "motivo_refazer_contato": safe_str((company_data or {}).get("motivo_refazer_contato")),
            "observacoes_retorno": safe_str((company_data or {}).get("observacoes_retorno")),
            "processo": safe_str((process or {}).get("nome")),
        }


class SalesProcessExecutor:
    def __init__(self, service, process_id):
        self.service = service
        self.process_id = normalize_id(process_id)
        flow = service.get_full_process(self.process_id)
        self.current_stage = flow.get("initial_stage")
        self.history = []
        sales_process_debug(
            "executor_init",
            excel_path=getattr(service.repository, "file_path", ""),
            process_id=process_id,
            normalized_process_id=self.process_id,
            stages_count=len(flow.get("stages", [])),
            responses_count=sum(len(items) for items in flow.get("responses_by_stage", {}).values()),
            initial_stage_id=normalize_id((self.current_stage or {}).get("etapa_id")),
        )

    def choose_response(self, response_id):
        if not self.current_stage:
            raise ValueError("Processo sem etapa inicial.")

        response = self.service.get_response(response_id)
        if not response:
            raise ValueError("Resposta nao encontrada.")

        if normalize_id(response.get("etapa_id")) != normalize_id(self.current_stage.get("etapa_id")):
            raise ValueError("Resposta nao pertence a etapa atual.")

        action = response.get("tipo_acao")
        action = LEGACY_ACTION_ALIASES.get(action, action)
        if action == ACTION_NEXT_STEP:
            next_stage = self.service.get_stage(response.get("proxima_etapa_id"))
            if not next_stage:
                raise ValueError("Proxima etapa nao encontrada.")
            self.history.append(self.current_stage)
            self.current_stage = next_stage

        return {"action": action, "response": response, "stage": self.current_stage}

    def back(self):
        if not self.history:
            return self.current_stage
        self.current_stage = self.history.pop()
        return self.current_stage


def normalize_id(value):
    text = safe_str(value).strip()
    if text.endswith(".0"):
        numeric = text[:-2]
        if numeric.replace("-", "", 1).isdigit():
            return numeric
    return text


def _new_id(prefix):
    return f"{prefix}_{uuid4().hex[:12]}"


def _now():
    return datetime.now().strftime("%d/%m/%Y %H:%M")


def _today():
    return datetime.now().strftime("%d/%m/%Y")


def _is_true(value):
    return str(value).strip().lower() in {"true", "1", "sim", "yes"}


def _is_active(value):
    text = str(value).strip().lower()
    return text not in {"false", "0", "nao", "não", "no", "inativo"}


def _to_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0


def _company_name(company_data):
    for key in (
        "nome_empresa",
        "Razao Social",
        "Razão Social",
        "RazÃ£o Social",
        "Nome fantasia",
        "Nome Fantasia",
        "Nome",
    ):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return "Empresa nao informada"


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
    return normalize_cnpj("")


def _company_phone(company_data):
    for key in ("telefone_responsavel", "telefone_1", "telefone", "Telefone", "Telefone 1"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_base_phone(company_data):
    for key in ("telefone_cadastrado", "telefone_1", "Telefone 1", "Telefone", "telefone"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _company_responsible(company_data):
    for key in ("nome_responsavel", "responsavel_1", "Sócios", "SÃ³cios", "Nome do empresario", "responsavel", "contato_responsavel"):
        value = safe_str((company_data or {}).get(key))
        if value:
            return value
    return ""


def _normalize_follow_up_status(status):
    text = safe_str(status).lower()
    if text in {FOLLOW_UP_DONE, "feito", "concluido", "concluído"}:
        return FOLLOW_UP_DONE
    if text in {FOLLOW_UP_CANCELED, "cancelada", "cancelado"}:
        return FOLLOW_UP_CANCELED
    return FOLLOW_UP_PENDING


def _contact_excel_row(row, partial=False):
    row = row or {}
    field_map = {
        "contato_id": ("contato_id",),
        "empresa_id": ("empresa_id",),
        "nome_empresa": ("nome_empresa",),
        "cnpj": ("cnpj",),
        "telefone_responsavel": ("telefone_responsavel", "telefone"),
        "nome_responsavel": ("nome_responsavel", "responsavel", "contato_responsavel"),
        "melhor_horario": ("melhor_horario",),
        "data_primeiro_contato": ("data_primeiro_contato",),
        "data_refazer_contato": ("data_refazer_contato", "data_retorno"),
        "motivo": ("motivo", "motivo_retorno"),
        "observacoes": ("observacoes",),
        "status": ("status",),
        "data_cadastro": ("data_cadastro",),
        "data_atualizacao": ("data_atualizacao",),
    }
    result = {}
    for target, keys in field_map.items():
        if partial and not any(key in row for key in keys):
            continue
        value = _first_existing_value(row, keys)
        result[target] = _normalize_follow_up_status(value) if target == "status" else safe_str(value)
    if not partial and "status" not in result:
        result["status"] = FOLLOW_UP_PENDING
    return result


def _first_existing_value(row, keys):
    for key in keys:
        if key in row:
            return row.get(key)
    return ""


def _normalize_contact_row(row):
    normalized = dict(row or {})
    data_refazer = safe_str(normalized.get("data_refazer_contato") or normalized.get("data_retorno"))
    telefone = safe_str(normalized.get("telefone_responsavel") or normalized.get("telefone"))
    responsavel = safe_str(normalized.get("nome_responsavel") or normalized.get("responsavel") or normalized.get("contato_responsavel"))
    motivo = safe_str(normalized.get("motivo") or normalized.get("motivo_retorno"))
    normalized["data_refazer_contato"] = data_refazer
    normalized["data_retorno"] = data_refazer
    normalized["telefone"] = telefone
    normalized["telefone_responsavel"] = telefone
    normalized["nome_responsavel"] = responsavel
    normalized["responsavel"] = responsavel
    normalized["contato_responsavel"] = responsavel
    normalized["motivo"] = motivo
    normalized["motivo_retorno"] = motivo
    normalized["status"] = _normalize_follow_up_status(normalized.get("status"))
    return normalized


def _normalize_required_br_date(value, required_message):
    text = safe_str(value)
    if not text:
        raise ValueError(required_message)
    if parse_br_date(text) is None:
        raise ValueError("Informe a data no formato dd/mm/aaaa.")
    return format_br_date(text)


def _normalize_optional_br_date(value):
    text = safe_str(value)
    if not text:
        return ""
    if parse_br_date(text) is None:
        raise ValueError("Informe a data no formato dd/mm/aaaa.")
    return format_br_date(text)


def _follow_up_sort_key(contact):
    parsed = parse_br_date(contact.get("data_refazer_contato") or contact.get("data_retorno"))
    return (parsed or date_max(), safe_str(contact.get("melhor_horario")).lower())


def date_max():
    return date(9999, 12, 31)


def is_follow_up_due(contact, reference_date=None):
    parsed = parse_br_date(contact.get("data_refazer_contato") or contact.get("data_retorno"))
    if parsed is None:
        return False
    return parsed <= (reference_date or today_br())


def follow_up_timing_status(contact, reference_date=None):
    parsed = parse_br_date(contact.get("data_refazer_contato") or contact.get("data_retorno"))
    if parsed is None:
        return "future"
    reference = reference_date or today_br()
    if parsed < reference:
        return "overdue"
    if parsed == reference:
        return "today"
    return "future"
