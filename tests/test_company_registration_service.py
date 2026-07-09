import re

import pandas as pd

from app.services.company_registration_service import CompanyRegistrationService
from app.utils.cnpj import normalize_cnpj


class FakeCompanyRepository:
    def __init__(self, df):
        self.df = df

    def load(self):
        return self.df


class FakeListRepository:
    def __init__(self, existing_cnpjs=None):
        self.rows = []
        self.existing_cnpjs = {normalize_cnpj(cnpj) for cnpj in (existing_cnpjs or [])}

    def append_row(self, row):
        self.rows.append(row)
        self.existing_cnpjs.add(normalize_cnpj(row.get("cnpj") or row.get("CNPJ")))

    def contains_cnpj(self, cnpj):
        return normalize_cnpj(cnpj) in self.existing_cnpjs

    def get_by_cnpj(self, cnpj):
        target = normalize_cnpj(cnpj)
        for row in self.rows:
            if normalize_cnpj(row.get("cnpj") or row.get("CNPJ")) == target:
                return row
        return None

    def update_by_cnpj(self, cnpj, updates):
        target = normalize_cnpj(cnpj)
        for index, row in enumerate(self.rows):
            if normalize_cnpj(row.get("cnpj") or row.get("CNPJ")) == target:
                self.rows[index] = {**row, **updates}
                self.existing_cnpjs.add(target)
                return True
        return False


class FakeChunkedCompanyRepository:
    def __init__(self, row=None, column_exists=True):
        self.row = row
        self.column_exists = column_exists
        self.load_called = False

    def find_first_by_exact_column_value(self, column, value):
        return self.row, self.column_exists

    def load(self):
        self.load_called = True
        raise AssertionError("load should not be called when chunk lookup exists")


def _company_df():
    return pd.DataFrame(
        [
            {
                "CNPJ completo": "12345678/0001-90",
                "Endere\u00e7o completo": "Rua A, Centro, Juiz de Fora - MG",
                "Telefone 1": "",
                "Telefone 2": "3232-0000",
                "Raz\u00e3o Social": "Empresa Software",
                "S\u00f3cios": "Maria Silva",
            }
        ]
    )


def test_add_company_to_list_when_cnpj_exists():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.add_company_to_list("12345678/0001-90", list_repository)

    assert result.success is True
    assert result.code == "added"
    assert len(list_repository.rows) == 1

    saved_row = list_repository.rows[0]
    assert saved_row["empresa_id"].startswith("emp_")
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4}", saved_row["data_cadastro"])
    assert saved_row["nome_empresa"] == "Empresa Software"
    assert saved_row["cnpj"] == "12345678/0001-90"
    assert saved_row["nome_responsavel"] == "Maria Silva"
    assert saved_row["telefone_cadastrado"] == "3232-0000"
    assert saved_row["status_contato"] == "cadastrada"


def test_add_company_to_list_accepts_cnpj_without_punctuation():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.add_company_to_list("12345678000190", list_repository)

    assert result.success is True
    assert list_repository.rows[0]["cnpj"] == "12345678/0001-90"


def test_add_company_to_list_when_cnpj_is_not_found():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.add_company_to_list("00000000/0000-00", list_repository)

    assert result.success is False
    assert result.code == "company_not_found"
    assert list_repository.rows == []


def test_add_company_to_list_when_cnpj_column_is_missing():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(
        FakeCompanyRepository(pd.DataFrame([{"Raz\u00e3o Social": "Empresa"}]))
    )

    result = service.add_company_to_list("12345678/0001-90", list_repository)

    assert result.success is False
    assert result.code == "missing_cnpj_column"
    assert list_repository.rows == []


def test_add_company_leaves_contact_fields_empty_when_source_has_no_phone_or_responsible():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(
        FakeCompanyRepository(
            pd.DataFrame(
                [
                    {
                        "CNPJ completo": "12345678/0001-90",
                        "Endere\u00e7o completo": "",
                        "Telefone 1": "",
                        "Telefone 2": "",
                        "Raz\u00e3o Social": "Empresa Sem Telefone",
                        "S\u00f3cios": "",
                    }
                ]
            )
        )
    )

    result = service.add_company_to_list("12345678/0001-90", list_repository)

    assert result.success is True
    saved_row = list_repository.rows[0]
    assert saved_row["telefone_cadastrado"] == ""
    assert saved_row["nome_responsavel"] == ""
    assert saved_row["telefone_responsavel"] == ""


def test_add_company_uses_repository_direct_lookup_when_available():
    row = _company_df().iloc[0]
    company_repository = FakeChunkedCompanyRepository(row=row)
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(company_repository)

    result = service.add_company_to_list("12345678/0001-90", list_repository)

    assert result.success is True
    assert company_repository.load_called is False
    assert list_repository.rows[0]["cnpj"] == "12345678/0001-90"


def test_add_company_to_list_when_cnpj_already_exists_in_target_list():
    list_repository = FakeListRepository(existing_cnpjs={"12345678/0001-90"})
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.add_company_to_list("12345678/0001-90", list_repository)

    assert result.success is False
    assert result.code == "duplicate_cnpj"
    assert list_repository.rows == []


def test_register_company_from_form_data():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.register_company(
        {
            "nome_empresa": "Empresa Formulario",
            "razao_social": "Empresa Formulario LTDA",
            "nome_fantasia": "Empresa Formulario",
            "cnpj": "12.345.678/0001-99",
            "telefone_cadastrado": "32988888888",
            "nome_responsavel": "Joao",
            "telefone_responsavel": "32999999999",
            "status_contato": "cadastrada",
            "observacoes": "Cadastro feito no processo",
        },
        list_repository,
    )

    assert result.success is True
    assert list_repository.rows[0]["nome_empresa"] == "Empresa Formulario"
    assert list_repository.rows[0]["razao_social"] == "Empresa Formulario LTDA"
    assert list_repository.rows[0]["nome_fantasia"] == "Empresa Formulario"
    assert list_repository.rows[0]["cnpj"] == "12.345.678/0001-99"
    assert list_repository.rows[0]["telefone_cadastrado"] == "32988888888"
    assert list_repository.rows[0]["nome_responsavel"] == "Joao"
    assert list_repository.rows[0]["telefone_responsavel"] == "32999999999"
    assert list_repository.rows[0]["status_contato"] == "cadastrada"
    assert list_repository.rows[0]["observacoes"] == "Cadastro feito no processo"


def test_register_company_blocks_duplicate_cnpj():
    list_repository = FakeListRepository(existing_cnpjs={"12.345.678/0001-99"})
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.register_company(
        {"nome_empresa": "Empresa Duplicada", "cnpj": "12.345.678/0001-99"},
        list_repository,
    )

    assert result.success is False
    assert result.code == "duplicate_cnpj"
    assert list_repository.rows == []


def test_register_company_updates_existing_cnpj_without_duplicate():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))
    service.register_company(
        {
            "nome_empresa": "Empresa Antiga",
            "cnpj": "12.345.678/0001-99",
            "telefone_responsavel": "3211111111",
        },
        list_repository,
    )

    result = service.register_company(
        {
            "nome_empresa": "Empresa Atualizada",
            "cnpj": "12345678000199",
            "telefone_responsavel": "3299999999",
            "nome_responsavel": "Carlos",
            "status_contato": "ja_possui_servico",
        },
        list_repository,
        update_existing=True,
    )

    assert result.success is True
    assert result.code == "updated"
    assert len(list_repository.rows) == 1
    assert list_repository.rows[0]["nome_empresa"] == "Empresa Atualizada"
    assert list_repository.rows[0]["telefone_responsavel"] == "3299999999"
    assert list_repository.rows[0]["nome_responsavel"] == "Carlos"
    assert list_repository.rows[0]["status_contato"] == "negativa"


def test_set_company_status_registers_negative_status():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    result = service.set_company_status(
        {"nome_empresa": "Empresa Negativa", "cnpj": "12.345.678/0001-99"},
        list_repository,
        "negou_servico",
    )

    assert result.success is True
    assert list_repository.rows[0]["status_contato"] == "negativa"


def test_register_company_maps_legacy_contact_fields():
    list_repository = FakeListRepository()
    service = CompanyRegistrationService(FakeCompanyRepository(_company_df()))

    service.register_company(
        {
            "nome_empresa": "Empresa Legada",
            "cnpj": "12.345.678/0001-99",
            "telefone_1": "32911111111",
            "responsavel_1": "Ana",
            "telefone_cadastrado": "32922222222",
            "status_contato": "refazer_contato",
            "data_refazer_contato": "10/05/2026",
            "melhor_horario_refazer": "09h",
            "motivo_refazer_contato": "Retornar proposta",
            "observacoes_retorno": "Ligar de manha",
        },
        list_repository,
    )

    saved_row = list_repository.rows[0]
    assert saved_row["telefone_cadastrado"] == "32922222222"
    assert saved_row["telefone_responsavel"] == "32911111111"
    assert saved_row["nome_responsavel"] == "Ana"
    assert saved_row["status_contato"] == "refazer_contato"
    assert saved_row["data_refazer_contato"] == "10/05/2026"
    assert saved_row["melhor_horario_refazer"] == "09h"
    assert saved_row["motivo_refazer_contato"] == "Retornar proposta"
    assert saved_row["observacoes_retorno"] == "Ligar de manha"
