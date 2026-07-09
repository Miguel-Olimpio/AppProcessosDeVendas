import pandas as pd

from app.services.company_search_service import CompanySearchService
from app.utils.normalization import only_digits


def _sample_companies():
    return pd.DataFrame(
        [
            {
                "CNPJ completo": "12345678/0001-90",
                "Endere\u00e7o completo": "Rua A, Centro, Juiz de Fora - MG",
                "CEP": "36000000",
                "CNAE principal": "6201500",
                "Descri\u00e7\u00e3o CNAE principal": "Desenvolvimento de programas",
                "Telefone 1": "",
                "Telefone 2": "3232-0000",
                "Raz\u00e3o Social": "Empresa Software",
            },
            {
                "CNPJ completo": "98765432/0001-10",
                "Endere\u00e7o completo": "Avenida B, Centro, Cataguases - MG",
                "CEP": "36770000",
                "CNAE principal": "4711302",
                "Descri\u00e7\u00e3o CNAE principal": "Comercio varejista",
                "Telefone 1": "",
                "Telefone 2": "",
                "Raz\u00e3o Social": "Mercado Central",
            },
        ]
    )


def test_filter_by_partial_cnpj():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"CNPJ completo": "12345678"},
    )

    assert warnings == []
    assert result["CNPJ completo"].tolist() == ["12345678/0001-90"]


def test_filter_by_cnpj_without_punctuation():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"CNPJ completo": "12345678000190"},
    )

    assert warnings == []
    assert result["CNPJ completo"].tolist() == ["12345678/0001-90"]


def test_filter_by_masked_cnpj():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"CNPJ completo": "12.345.678/0001-90"},
    )

    assert warnings == []
    assert result["CNPJ completo"].tolist() == ["12345678/0001-90"]


def test_filter_by_cnpj_with_spaces():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"CNPJ completo": "12 345 678 0001 90"},
    )

    assert warnings == []
    assert result["CNPJ completo"].tolist() == ["12345678/0001-90"]


def test_filter_compares_masked_input_with_unmasked_dataframe_cnpj():
    df = pd.DataFrame(
        [
            {"CNPJ completo": "12345678000190", "Raz\u00e3o Social": "Empresa A"},
            {"CNPJ completo": "98765432000110", "Raz\u00e3o Social": "Empresa B"},
        ]
    )

    result, warnings = CompanySearchService().filter_dataframe(
        df,
        {"CNPJ completo": "12.345.678/0001-90"},
    )

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa A"]


def test_filter_by_address_and_cep():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {
            "Endere\u00e7o completo": "cataguases",
            "CEP": "3677",
        },
    )

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Mercado Central"]


def test_only_digits_removes_masks_from_cep_and_cnae():
    assert only_digits("36140-000") == "36140000"
    assert only_digits("9430-8/00") == "9430800"
    assert only_digits("94.30-8/00") == "9430800"


def test_filter_by_masked_cep_matches_unmasked_dataframe_value():
    df = pd.DataFrame(
        [
            {"CEP": "36140000", "Raz\u00e3o Social": "Empresa A"},
            {"CEP": "36770000", "Raz\u00e3o Social": "Empresa B"},
        ]
    )

    result, warnings = CompanySearchService().filter_dataframe(df, {"CEP": "36140-000"})

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa A"]


def test_filter_by_cep_with_spaces_dots_and_dash_is_normalized():
    df = pd.DataFrame(
        [
            {"CEP": "36140000", "Raz\u00e3o Social": "Empresa A"},
            {"CEP": "36770000", "Raz\u00e3o Social": "Empresa B"},
        ]
    )

    result, warnings = CompanySearchService().filter_dataframe(df, {"CEP": "36.140 - 000"})

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa A"]


def test_filter_cnae_by_code():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"CNAE principal": "6201500"},
    )

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Software"]


def test_filter_by_masked_cnae_matches_unmasked_dataframe_value():
    df = pd.DataFrame(
        [
            {"CNAE principal": "9430800", "Raz\u00e3o Social": "Empresa A"},
            {"CNAE principal": "4711302", "Raz\u00e3o Social": "Empresa B"},
        ]
    )

    result, warnings = CompanySearchService().filter_dataframe(df, {"CNAE principal": "9430-8/00"})

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa A"]


def test_filter_by_cnae_with_dots_slashes_and_spaces_is_normalized():
    df = pd.DataFrame(
        [
            {"CNAE principal": "9430800", "Raz\u00e3o Social": "Empresa A"},
            {"CNAE principal": "4711302", "Raz\u00e3o Social": "Empresa B"},
        ]
    )

    result, warnings = CompanySearchService().filter_dataframe(df, {"CNAE principal": "94.30 - 8/00"})

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa A"]


def test_filter_combined_masked_cep_and_cnae_uses_and_with_normalization():
    df = pd.DataFrame(
        [
            {
                "CEP": "36140000",
                "CNAE principal": "9430800",
                "Raz\u00e3o Social": "Empresa Certa",
            },
            {
                "CEP": "36140000",
                "CNAE principal": "4711302",
                "Raz\u00e3o Social": "Mesmo CEP CNAE Errado",
            },
            {
                "CEP": "36770000",
                "CNAE principal": "9430800",
                "Raz\u00e3o Social": "Mesmo CNAE CEP Errado",
            },
        ]
    )

    result, warnings = CompanySearchService().filter_dataframe(
        df,
        {"CEP": "36140-000", "CNAE principal": "9430-8/00"},
    )

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Certa"]


def test_filter_cnae_by_description():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"CNAE principal": "desenvolvimento"},
    )

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Software"]


def test_filter_requires_any_phone():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"Telefone Obrigat\u00f3rio": True},
    )

    assert warnings == []
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Software"]


def test_missing_filter_column_returns_warning_and_keeps_current_rows():
    result, warnings = CompanySearchService().filter_dataframe(
        _sample_companies(),
        {"Coluna inexistente": "valor"},
    )

    assert len(result) == 2
    assert warnings == ["Coluna 'Coluna inexistente' n\u00e3o encontrada no CSV."]


def test_missing_cnae_columns_returns_warning_and_keeps_current_rows():
    df = _sample_companies().drop(
        columns=["CNAE principal", "Descri\u00e7\u00e3o CNAE principal"]
    )

    result, warnings = CompanySearchService().filter_dataframe(
        df,
        {"CNAE principal": "6201500"},
    )

    assert len(result) == 2
    assert warnings == ["Nenhuma coluna de CNAE principal encontrada no CSV."]


def test_missing_phone_column_returns_warning_when_phone_is_required():
    df = _sample_companies().drop(columns=["Telefone 1"])

    result, warnings = CompanySearchService().filter_dataframe(
        df,
        {"Telefone Obrigat\u00f3rio": True},
    )

    assert len(result) == 2
    assert warnings == ["Coluna 'Telefone 1' n\u00e3o encontrada no CSV."]


def test_filter_chunks_returns_limited_rows_and_full_total():
    df = _sample_companies()
    chunks = [df.iloc[[0]], df.iloc[[1]]]

    result, warnings, total = CompanySearchService().filter_chunks(
        chunks,
        {"CNPJ completo": "0001"},
        limit=1,
    )

    assert warnings == []
    assert total == 2
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Software"]


def test_filter_chunks_can_stop_after_limit_for_fast_ui_search():
    df = _sample_companies()
    chunks = [df.iloc[[0]], df.iloc[[1]]]

    result, warnings, total = CompanySearchService().filter_chunks(
        chunks,
        {"CNPJ completo": "0001"},
        limit=1,
        stop_after_limit=True,
    )

    assert warnings == []
    assert total == 1
    assert result.attrs["stopped_early"] is True
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Software"]


def test_filter_chunks_excludes_registered_cnpj_and_fills_limit_with_next_result():
    df = pd.DataFrame(
        [
            {"CNPJ completo": "00.000.000/0001-01", "Raz\u00e3o Social": "Empresa 1"},
            {"CNPJ completo": "00.000.000/0001-02", "Raz\u00e3o Social": "Empresa 2"},
            {"CNPJ completo": "00.000.000/0001-03", "Raz\u00e3o Social": "Empresa 3"},
        ]
    )

    result, warnings, total = CompanySearchService().filter_chunks(
        [df.iloc[[0, 1]], df.iloc[[2]]],
        {"CNPJ completo": "0001"},
        limit=2,
        stop_after_limit=True,
        excluded_cnpjs={"00000000000101"},
    )

    assert warnings == []
    assert total == 3
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa 2", "Empresa 3"]
    assert result.attrs["excluded_count"] == 1


def test_filter_chunks_excludes_first_ten_and_completes_with_next_ten():
    rows = [
        {"CNPJ completo": f"00.000.000/0001-{index:02d}", "Raz\u00e3o Social": f"Empresa {index}"}
        for index in range(1, 21)
    ]
    df = pd.DataFrame(rows)
    excluded = {f"000000000001{index:02d}" for index in range(1, 11)}

    result, warnings, total = CompanySearchService().filter_chunks(
        [df.iloc[:10], df.iloc[10:]],
        {"CNPJ completo": "0001"},
        limit=10,
        stop_after_limit=True,
        excluded_cnpjs=excluded,
    )

    assert warnings == []
    assert total == 20
    assert result["Raz\u00e3o Social"].tolist() == [f"Empresa {index}" for index in range(11, 21)]
    assert result.attrs["excluded_count"] == 10


def test_filter_chunks_excluded_cnpj_accepts_masked_and_unmasked_as_same():
    df = pd.DataFrame(
        [
            {"CNPJ completo": "12.345.678/0001-99", "Raz\u00e3o Social": "Empresa Cadastrada"},
            {"CNPJ completo": "98.765.432/0001-10", "Raz\u00e3o Social": "Empresa Nova"},
        ]
    )

    result, warnings, total = CompanySearchService().filter_chunks(
        [df],
        {"CNPJ completo": "0001"},
        limit=500,
        excluded_cnpjs={"12345678000199"},
    )

    assert warnings == []
    assert total == 2
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Nova"]


def test_filter_chunks_normalizes_masked_excluded_cnpj():
    df = pd.DataFrame(
        [
            {"CNPJ completo": "12345678000199", "Raz\u00e3o Social": "Empresa Cadastrada"},
            {"CNPJ completo": "98765432000110", "Raz\u00e3o Social": "Empresa Nova"},
        ]
    )

    result, warnings, total = CompanySearchService().filter_chunks(
        [df],
        {"CNPJ completo": "0001"},
        limit=500,
        excluded_cnpjs={"12.345.678/0001-99"},
    )

    assert warnings == []
    assert total == 2
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Nova"]


class FakeListRepository:
    def __init__(self, rows):
        self.rows = rows

    def read_rows(self):
        return self.rows


def test_get_excluded_cnpjs_reads_registered_and_converted_repositories():
    service = CompanySearchService()

    excluded = service.get_excluded_cnpjs(
        [
            FakeListRepository([{"cnpj": "12.345.678/0001-99"}, {"cnpj": ""}]),
            FakeListRepository([{"CNPJ": "98.765.432/0001-10"}]),
        ]
    )

    assert excluded == {"12345678000199", "98765432000110"}


def test_filter_chunks_keeps_warning_once():
    df = _sample_companies()
    chunks = [df.iloc[[0]], df.iloc[[1]]]

    result, warnings, total = CompanySearchService().filter_chunks(
        chunks,
        {"Coluna inexistente": "valor"},
        limit=500,
    )

    assert total == 2
    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Software", "Mercado Central"]
    assert warnings == ["Coluna 'Coluna inexistente' n\u00e3o encontrada no CSV."]


def test_exclude_known_companies_uses_normalized_cnpj():
    service = CompanySearchService()
    result = service.exclude_known_companies(
        _sample_companies(),
        [{"cnpj": "12345678000190"}],
    )

    assert result["Raz\u00e3o Social"].tolist() == ["Mercado Central"]


def test_exclude_known_companies_uses_name_when_cnpj_is_missing():
    service = CompanySearchService()
    df = pd.DataFrame(
        [
            {"Raz\u00e3o Social": "Empresa Sem CNPJ", "CNPJ completo": ""},
            {"Raz\u00e3o Social": "Empresa Nova", "CNPJ completo": ""},
        ]
    )

    result = service.exclude_known_companies(
        df,
        [{"nome_empresa": "empresa sem cnpj"}],
    )

    assert result["Raz\u00e3o Social"].tolist() == ["Empresa Nova"]
