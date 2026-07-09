"""Regras de cadastro de empresas em listas Excel."""

from datetime import datetime
from uuid import uuid4

from app.models.registration_result import RegistrationResult
from app.utils.cnpj import normalize_cnpj
from app.utils.dataframe import safe_str


STATUS_REGISTERED = "cadastrada"
STATUS_CONVERTED = "convertida"
STATUS_FOLLOW_UP = "refazer_contato"
STATUS_NEGATIVE = "negativa"
VALID_CONTACT_STATUS = {
    STATUS_REGISTERED,
    STATUS_CONVERTED,
    STATUS_FOLLOW_UP,
    STATUS_NEGATIVE,
}


class CompanyRegistrationService:
    def __init__(self, company_repository):
        self.company_repository = company_repository

    def add_company_to_list(self, cnpj, list_repository):
        row, column_exists = self._find_company_by_cnpj(cnpj)

        if not column_exists:
            return RegistrationResult(success=False, code="missing_cnpj_column")

        if row is None:
            return RegistrationResult(success=False, code="company_not_found")

        return self.register_company(row, list_repository)

    def register_company(self, company_data, list_repository, update_existing=False):
        output_row = self._build_output_row(company_data, list_repository)
        if not safe_str(output_row.get("nome_empresa")) or not safe_str(output_row.get("cnpj")):
            return RegistrationResult(success=False, code="missing_required_fields")

        if self._already_registered(output_row["cnpj"], list_repository):
            if update_existing and hasattr(list_repository, "update_by_cnpj"):
                existing = (
                    list_repository.get_by_cnpj(output_row["cnpj"])
                    if hasattr(list_repository, "get_by_cnpj")
                    else {}
                )
                output_row = _preserve_existing_identity(existing or {}, output_row)
                list_repository.update_by_cnpj(output_row["cnpj"], output_row)
                return RegistrationResult(success=True, code="updated")
            return RegistrationResult(success=False, code="duplicate_cnpj")

        list_repository.append_row(output_row)
        return RegistrationResult(success=True, code="added")

    def set_company_status(self, company_data, list_repository, status):
        payload = dict(company_data or {})
        payload["status_contato"] = _normalize_status(status)
        return self.register_company(payload, list_repository, update_existing=True)

    def _already_registered(self, cnpj, list_repository):
        if hasattr(list_repository, "contains_cnpj"):
            return list_repository.contains_cnpj(cnpj)

        return False

    def _find_company_by_cnpj(self, cnpj):
        if hasattr(self.company_repository, "find_first_by_exact_column_value"):
            return self.company_repository.find_first_by_exact_column_value(
                "CNPJ completo",
                cnpj,
            )

        df = self.company_repository.load()
        if "CNPJ completo" not in df.columns:
            return None, False

        target_cnpj = normalize_cnpj(cnpj)
        filtered_df = df[df["CNPJ completo"].astype(str).map(normalize_cnpj) == target_cnpj]
        if filtered_df.empty:
            return None, True

        return filtered_df.iloc[0], True

    def _build_output_row(self, row, list_repository=None):
        today = datetime.today().strftime("%d/%m/%Y")

        headers = set(getattr(list_repository, "default_headers", []) or [])
        is_converted_list = "conversao_id" in headers
        id_column = "conversao_id" if is_converted_list else "empresa_id"
        date_column = "data_conversao" if is_converted_list else "data_cadastro"
        status = _normalize_status(
            _first_value(row, "status_contato", "Status", "status")
            or (STATUS_CONVERTED if is_converted_list else STATUS_REGISTERED)
        )

        return {
            id_column: _new_id("conv" if is_converted_list else "emp"),
            "nome_empresa": _first_value(
                row,
                "nome_empresa",
                "Nome da empresa",
                "Razão Social",
                "Razao Social",
                "Nome fantasia",
                "Nome Fantasia",
            ),
            "razao_social": _first_value(row, "razao_social", "Razão Social", "Razao Social"),
            "nome_fantasia": _first_value(row, "nome_fantasia", "Nome fantasia", "Nome Fantasia"),
            "cnpj": _first_value(row, "cnpj", "CNPJ completo", "CNPJ"),
            "telefone_cadastrado": _first_value(
                row,
                "telefone_cadastrado",
                "Telefone",
                "Telefone 1",
                "Telefone 2",
                "telefone",
                "telefone_1",
                "telefone_2",
            ),
            "nome_responsavel": _first_value(
                row,
                "nome_responsavel",
                "responsavel_1",
                "responsavel",
                "contato_responsavel",
                "Responsável",
                "Responsavel",
                "Sócios",
                "Socios",
                "Nome do empresario",
            ),
            "telefone_responsavel": _first_value(
                row,
                "telefone_responsavel",
                "telefone_1",
                "telefone",
                "Telefone",
                "Telefone 1",
                "Telefone 2",
                "telefone_2",
            ),
            "status_contato": status,
            "data_refazer_contato": _first_value(row, "data_refazer_contato", "data_retorno"),
            "melhor_horario_refazer": _first_value(row, "melhor_horario_refazer", "melhor_horario"),
            "motivo_refazer_contato": _first_value(row, "motivo_refazer_contato", "motivo"),
            "observacoes_retorno": _first_value(row, "observacoes_retorno", "observacoes_refazer"),
            date_column: today,
            "observacoes": _first_value(row, "observacoes", "Observações", "Observacoes"),
            "active": True,
        }


def _new_id(prefix):
    return f"{prefix}_{uuid4().hex[:12]}"


def _first_value(row, *keys):
    for key in keys:
        value = safe_str(row.get(key, ""))
        if value:
            return value
    return ""


def _normalize_status(value):
    status = safe_str(value).strip().lower().replace(" ", "_")
    aliases = {
        "cadastrado": STATUS_REGISTERED,
        "cadastrada": STATUS_REGISTERED,
        "convertido": STATUS_CONVERTED,
        "convertida": STATUS_CONVERTED,
        "refazer": STATUS_FOLLOW_UP,
        "refazer_contato": STATUS_FOLLOW_UP,
        "negou": STATUS_NEGATIVE,
        "negou_servico": STATUS_NEGATIVE,
        "negou_serviço": STATUS_NEGATIVE,
        "ja_possui_servico": STATUS_NEGATIVE,
        "já_possui_serviço": STATUS_NEGATIVE,
        "ja_possui": STATUS_NEGATIVE,
        "negativa": STATUS_NEGATIVE,
    }
    normalized = aliases.get(status, status)
    return normalized if normalized in VALID_CONTACT_STATUS else STATUS_REGISTERED


def _preserve_existing_identity(existing, row):
    result = dict(row)
    for key in ("empresa_id", "conversao_id", "data_cadastro", "data_conversao"):
        if safe_str(existing.get(key)):
            result[key] = existing.get(key)
    return result
