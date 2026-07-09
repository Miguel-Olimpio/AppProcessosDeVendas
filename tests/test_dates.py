from app.utils.dates import (
    format_date_input,
    normalize_date_input,
    parse_br_date,
    validate_date,
)


def test_format_date_input_progressive_typing():
    assert format_date_input("0") == "0"
    assert format_date_input("01") == "01/"
    assert format_date_input("0105") == "01/05/"
    assert format_date_input("01052026") == "01/05/2026"


def test_normalize_date_input_from_pasted_digits():
    assert normalize_date_input("01052026") == "01/05/2026"


def test_normalize_date_input_from_mixed_characters():
    assert normalize_date_input("01-05-2026") == "01/05/2026"
    assert normalize_date_input("01.05.2026") == "01/05/2026"


def test_validate_date_rejects_invalid_and_incomplete_dates():
    assert validate_date("32/15/2026") is False
    assert validate_date("99/99/9999") is False
    assert validate_date("31/02/2026") is False
    assert validate_date("01/0") is False
    assert validate_date("01/05") is False
    assert validate_date("01/05/20") is False


def test_validate_date_accepts_valid_date():
    assert validate_date("01/05/2026") is True
    assert parse_br_date("01.05.2026").strftime("%d/%m/%Y") == "01/05/2026"
