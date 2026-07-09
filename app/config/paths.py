"""Resolucao centralizada de caminhos.

Em desenvolvimento, a base e a raiz do projeto. No executavel gerado pelo
PyInstaller, a base passa a ser a pasta onde o executavel esta localizado.
"""

from pathlib import Path
import sys

from app.config import settings


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parents[2]


def get_app_base_path() -> Path:
    return get_base_dir()


def get_data_dir() -> Path:
    return get_app_base_path() / settings.DATA_DIR_NAME


def get_pdfs_dir() -> Path:
    return get_app_base_path() / settings.PDFS_DIR_NAME


def get_backups_dir() -> Path:
    return get_app_base_path() / settings.BACKUPS_DIR_NAME


def get_icon_dir() -> Path:
    return get_app_base_path() / settings.ICON_DIR_NAME


def get_logs_dir() -> Path:
    return get_app_base_path() / settings.LOGS_DIR_NAME


def ensure_runtime_dirs() -> None:
    for folder in (DATA_DIR, PDFS_DIR, BACKUPS_DIR, ICON_DIR, LOGS_DIR):
        folder.mkdir(parents=True, exist_ok=True)


BASE_DIR = get_app_base_path()

DATA_DIR = get_data_dir()
PDFS_DIR = get_pdfs_dir()
BACKUPS_DIR = get_backups_dir()
ICON_DIR = get_icon_dir()
LOGS_DIR = get_logs_dir()
ICON_FILE_PATH = ICON_DIR / "icon.ico"

CSV_FILE_PATH = DATA_DIR / settings.CSV_FILENAME
CONVERTED_COMPANIES_FILE_PATH = DATA_DIR / settings.CONVERTED_COMPANIES_FILENAME
REGISTERED_COMPANIES_FILE_PATH = DATA_DIR / settings.REGISTERED_COMPANIES_FILENAME
CNAE_STRUCTURE_FILE_PATH = DATA_DIR / settings.CNAE_STRUCTURE_FILENAME
SALES_PROCESSES_FILE_PATH = DATA_DIR / settings.SALES_PROCESSES_FILENAME
FOLLOW_UP_CONTACTS_FILE_PATH = DATA_DIR / settings.FOLLOW_UP_CONTACTS_FILENAME


def get_sales_process_db_path() -> Path:
    return get_data_dir() / settings.SALES_PROCESSES_FILENAME


def get_icon_path() -> Path:
    """Retorna icon/icon.ico em desenvolvimento ou no bundle do PyInstaller."""
    candidates = []

    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        candidates.append(Path(bundle_dir) / settings.ICON_DIR_NAME / "icon.ico")

    candidates.append(get_base_dir() / settings.ICON_DIR_NAME / "icon.ico")

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return candidates[0]
