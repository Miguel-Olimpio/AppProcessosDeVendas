import pandas as pd

from app.repositories.excel_list_repository import ExcelListRepository


def test_append_row_creates_excel_file(tmp_path):
    file_path = tmp_path / "empresas.xlsx"
    backup_dir = tmp_path / "backups"

    ExcelListRepository(file_path, backup_dir).append_row(
        {"CNPJ": "123", "Nome": "Empresa A"}
    )

    saved_df = pd.read_excel(file_path, dtype=str)
    assert saved_df.to_dict(orient="records") == [{"CNPJ": "123", "Nome": "Empresa A"}]
    assert not backup_dir.exists()


def test_append_row_preserves_existing_excel_rows(tmp_path):
    file_path = tmp_path / "empresas.xlsx"
    backup_dir = tmp_path / "backups"
    repository = ExcelListRepository(file_path, backup_dir)

    repository.append_row({"CNPJ": "123", "Nome": "Empresa A"})
    repository.append_row({"CNPJ": "456", "Nome": "Empresa B"})

    saved_df = pd.read_excel(file_path, dtype=str)
    assert saved_df.to_dict(orient="records") == [
        {"CNPJ": "123", "Nome": "Empresa A"},
        {"CNPJ": "456", "Nome": "Empresa B"},
    ]


def test_append_row_creates_backup_before_overwriting_existing_excel(tmp_path):
    file_path = tmp_path / "empresas.xlsx"
    backup_dir = tmp_path / "backups"
    repository = ExcelListRepository(file_path, backup_dir)

    repository.append_row({"CNPJ": "123", "Nome": "Empresa A"})
    repository.append_row({"CNPJ": "456", "Nome": "Empresa B"})

    backups = list(backup_dir.glob("empresas_*.xlsx"))
    assert len(backups) == 1

    backup_df = pd.read_excel(backups[0], dtype=str)
    assert backup_df.to_dict(orient="records") == [
        {"CNPJ": "123", "Nome": "Empresa A"}
    ]


def test_contains_cnpj_detects_existing_cnpj(tmp_path):
    file_path = tmp_path / "empresas.xlsx"
    repository = ExcelListRepository(file_path, tmp_path / "backups")
    repository.append_row({"CNPJ": "123", "Nome": "Empresa A"})

    assert repository.contains_cnpj("123") is True
    assert repository.contains_cnpj("456") is False


def test_contains_cnpj_normalizes_input_and_excel_value(tmp_path):
    file_path = tmp_path / "empresas.xlsx"
    repository = ExcelListRepository(file_path, tmp_path / "backups")
    repository.append_row({"CNPJ": "12.345.678/0001-99", "Nome": "Empresa A"})

    assert repository.contains_cnpj("12345678000199") is True
    assert repository.contains_cnpj("12 345 678 0001 99") is True
    assert repository.contains_cnpj("98.765.432/0001-99") is False


def test_contains_cnpj_returns_false_when_file_or_column_is_missing(tmp_path):
    missing_file = tmp_path / "missing.xlsx"
    assert ExcelListRepository(missing_file, tmp_path / "backups").contains_cnpj("123") is False

    file_without_cnpj = tmp_path / "sem_cnpj.xlsx"
    pd.DataFrame([{"Nome": "Empresa A"}]).to_excel(file_without_cnpj, index=False)
    assert ExcelListRepository(file_without_cnpj, tmp_path / "backups").contains_cnpj("123") is False


def test_repository_creates_workbook_with_default_headers_and_reads_rows(tmp_path):
    file_path = tmp_path / "empresas_cadastradas.xlsx"
    repository = ExcelListRepository(
        file_path,
        tmp_path / "backups",
        default_headers=["empresa_id", "nome_empresa", "cnpj"],
        sheet_title="EmpresasCadastradas",
    )

    repository.ensure_workbook()
    assert repository.read_rows() == []

    repository.append_row({"empresa_id": "emp_1", "nome_empresa": "Empresa A", "cnpj": "123"})

    assert repository.read_rows() == [
        {"empresa_id": "emp_1", "nome_empresa": "Empresa A", "cnpj": "123"}
    ]


def test_update_by_cnpj_updates_existing_row_without_duplicate(tmp_path):
    file_path = tmp_path / "empresas_cadastradas.xlsx"
    repository = ExcelListRepository(
        file_path,
        tmp_path / "backups",
        default_headers=["empresa_id", "nome_empresa", "cnpj", "status_contato"],
        sheet_title="EmpresasCadastradas",
    )
    repository.append_row(
        {
            "empresa_id": "emp_1",
            "nome_empresa": "Empresa A",
            "cnpj": "12.345.678/0001-99",
            "status_contato": "cadastrada",
        }
    )

    updated = repository.update_by_cnpj(
        "12345678000199",
        {
            "empresa_id": "emp_1",
            "nome_empresa": "Empresa A",
            "cnpj": "12.345.678/0001-99",
            "status_contato": "convertida",
            "telefone_1": "3299999999",
        },
    )

    assert updated is True
    rows = repository.read_rows()
    assert len(rows) == 1
    assert rows[0]["status_contato"] == "convertida"
    assert rows[0]["telefone_1"] == "3299999999"


def test_delete_by_cnpj_removes_selected_company(tmp_path):
    file_path = tmp_path / "empresas_cadastradas.xlsx"
    repository = ExcelListRepository(
        file_path,
        tmp_path / "backups",
        default_headers=["empresa_id", "nome_empresa", "cnpj"],
        sheet_title="EmpresasCadastradas",
    )
    repository.append_row(
        {"empresa_id": "emp_1", "nome_empresa": "Empresa A", "cnpj": "12.345.678/0001-99"}
    )
    repository.append_row(
        {"empresa_id": "emp_2", "nome_empresa": "Empresa B", "cnpj": "98.765.432/0001-10"}
    )

    deleted = repository.delete_by_cnpj("12345678000199")

    assert deleted is True
    rows = repository.read_rows()
    assert len(rows) == 1
    assert rows[0]["nome_empresa"] == "Empresa B"
    assert repository.contains_cnpj("12.345.678/0001-99") is False
