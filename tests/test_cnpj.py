import pytest

from app.utils.cnpj import normalize_cnpj


@pytest.mark.parametrize(
    ("input_value", "expected"),
    [
        ("12.345.678/0001-99", "12345678000199"),
        ("12345678/0001-99", "12345678000199"),
        ("12345678000199", "12345678000199"),
        ("12 345 678 0001 99", "12345678000199"),
        (" 12.345.678 / 0001 - 99 ", "12345678000199"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_cnpj_removes_everything_except_digits(input_value, expected):
    assert normalize_cnpj(input_value) == expected
