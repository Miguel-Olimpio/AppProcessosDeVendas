import re
from datetime import date, datetime


DATE_PLACEHOLDER = "dd/mm/aaaa"


def parse_br_date(value):
    text = str(value or "").strip()
    if not text:
        return None

    normalized = normalize_date_input(text)
    for candidate, fmt in (
        (normalized or text, "%d/%m/%Y"),
        (text, "%Y-%m-%d"),
        (text, "%d-%m-%Y"),
    ):
        try:
            parsed = datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
        if fmt == "%d/%m/%Y" and candidate != parsed.strftime("%d/%m/%Y"):
            continue
        return parsed
    return None


def today_br():
    return date.today()


def format_br_date(value):
    parsed = parse_br_date(value)
    if parsed is None:
        return str(value or "").strip()
    return parsed.strftime("%d/%m/%Y")


def date_digits(value):
    return re.sub(r"\D", "", str(value or ""))[:8]


def format_date_input(value):
    digits = date_digits(value)
    if len(digits) <= 2:
        return f"{digits}/" if len(digits) == 2 else digits
    if len(digits) <= 4:
        return f"{digits[:2]}/{digits[2:]}/" if len(digits) == 4 else f"{digits[:2]}/{digits[2:]}"
    return f"{digits[:2]}/{digits[2:4]}/{digits[4:8]}"


def normalize_date_input(value):
    digits = date_digits(value)
    if len(digits) != 8:
        return ""
    return f"{digits[:2]}/{digits[2:4]}/{digits[4:8]}"


def validate_date(value):
    normalized = normalize_date_input(value)
    if not normalized:
        return False
    try:
        parsed = datetime.strptime(normalized, "%d/%m/%Y").date()
    except ValueError:
        return False
    return parsed.strftime("%d/%m/%Y") == normalized
