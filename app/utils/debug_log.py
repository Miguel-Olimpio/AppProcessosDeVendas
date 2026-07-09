"""Debug leve para diagnosticar fluxos em ambiente empacotado."""

from datetime import datetime

from app.config.paths import LOGS_DIR


def sales_process_debug(event, **data):
    """Registra diagnostico do fluxo de processos sem interromper o app."""
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        payload = " | ".join(
            f"{key}={_format_value(value)}" for key, value in sorted(data.items())
        )
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} | {event}"
        if payload:
            line = f"{line} | {payload}"
        with (LOGS_DIR / "sales_process_debug.log").open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    except Exception:
        pass


def _format_value(value):
    if isinstance(value, (list, tuple, set)):
        return "[" + ", ".join(_format_value(item) for item in value) + "]"
    return repr(value)
