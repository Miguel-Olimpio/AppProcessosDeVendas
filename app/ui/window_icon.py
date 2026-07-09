import ctypes
import os
import tkinter as tk

from app.config.paths import get_icon_path

APP_USER_MODEL_ID = "MiguelOlimpio.ConsultaEmpresas.App"


def set_windows_app_id():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def set_app_user_model_id():
    set_windows_app_id()


def apply_window_icon(window: tk.Misc):
    icon_path = get_icon_path()
    if not icon_path.is_file():
        return

    icon_text = str(icon_path)
    _apply_iconbitmap(window, icon_text)

    try:
        window.after(50, lambda: _apply_iconbitmap(window, icon_text))
    except Exception:
        pass


def _apply_iconbitmap(window: tk.Misc, icon_text: str):
    for kwargs in ({"default": icon_text}, {}):
        try:
            if kwargs:
                window.iconbitmap(**kwargs)
            else:
                window.iconbitmap(icon_text)
        except Exception:
            pass

    try:
        window.tk.call("wm", "iconbitmap", window._w, icon_text)
    except Exception:
        pass
