import re


def normalize_cnpj(value) -> str:
    return re.sub(r"\D", "", str(value or ""))
