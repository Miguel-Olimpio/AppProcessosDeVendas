"""Helpers para abrir arquivos gerados e suas pastas."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from tkinter import messagebox


def _normalized_path(path: str | Path) -> Path:
    return Path(path).expanduser().resolve()


def open_path(path: str | Path) -> bool:
    target = _normalized_path(path)
    if not target.exists():
        return False

    try:
        if os.name == "nt":
            os.startfile(str(target))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
        return True
    except Exception:
        return False


def reveal_file_in_explorer(path: str | Path) -> bool:
    target = _normalized_path(path)
    if not target.exists():
        return False

    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(target)])
        else:
            open_path(target.parent)
        return True
    except Exception:
        return False


def prompt_open_generated_file(
    parent,
    path: str | Path,
    title: str = "Arquivo gerado",
    message_prefix: str = "Arquivo salvo em:",
) -> None:
    target = _normalized_path(path)
    answer = messagebox.askyesnocancel(
        title,
        f"{message_prefix}\n{target}\n\nDeseja abrir o arquivo agora?",
        parent=parent,
    )

    if answer is True:
        open_path(target)
    elif answer is False:
        reveal_file_in_explorer(target)
