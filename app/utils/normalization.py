import re


def only_digits(value) -> str:
    return re.sub(r"\D", "", str(value or ""))
