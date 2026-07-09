"""Repositorio Excel dos contatos para refazer."""

from datetime import datetime, timedelta
from pathlib import Path
from shutil import copy2

from openpyxl import Workbook, load_workbook

from app.config.paths import BACKUPS_DIR
from app.utils.cnpj import normalize_cnpj
from app.utils.dataframe import safe_str


FOLLOW_UP_CONTACT_HEADERS = [
    "contato_id",
    "empresa_id",
    "nome_empresa",
    "cnpj",
    "telefone_responsavel",
    "nome_responsavel",
    "melhor_horario",
    "data_primeiro_contato",
    "data_refazer_contato",
    "motivo",
    "observacoes",
    "status",
    "data_cadastro",
    "data_atualizacao",
]

SHEET_TITLE = "ContatosRefazer"
BACKUP_TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S_%f"
MAX_BACKUPS_PER_DATABASE = 10
MIN_BACKUP_INTERVAL = timedelta(minutes=10)


class FollowUpContactRepository:
    def __init__(self, file_path, backup_dir=BACKUPS_DIR):
        self.file_path = Path(file_path)
        self.backup_dir = Path(backup_dir)

    def ensure_workbook(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if self.file_path.exists():
            workbook = load_workbook(self.file_path)
            sheet = workbook.active
            changed = False
            if sheet.title != SHEET_TITLE:
                sheet.title = SHEET_TITLE
                changed = True
            headers = self._headers_for(sheet)
            if not headers:
                sheet.append(FOLLOW_UP_CONTACT_HEADERS)
                changed = True
            else:
                for header in FOLLOW_UP_CONTACT_HEADERS:
                    if header not in headers:
                        headers.append(header)
                        sheet.cell(row=1, column=len(headers), value=header)
                        changed = True
            if changed:
                workbook.save(self.file_path)
            workbook.close()
            return

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = SHEET_TITLE
        sheet.append(FOLLOW_UP_CONTACT_HEADERS)
        workbook.save(self.file_path)
        workbook.close()

    def read_rows(self):
        self.ensure_workbook()
        workbook = load_workbook(self.file_path, read_only=True, data_only=True)
        try:
            sheet = workbook.active
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                return []
            headers = [str(header or "") for header in rows[0]]
            result = []
            for values in rows[1:]:
                row = {}
                for index, header in enumerate(headers):
                    if header:
                        row[header] = values[index] if index < len(values) else ""
                if any(safe_str(value) for value in row.values()):
                    result.append(row)
            return result
        finally:
            workbook.close()

    def upsert_pending(self, row):
        self.ensure_workbook()
        existing = self.find_pending(row)
        if existing:
            updates = dict(row)
            updates["contato_id"] = existing.get("contato_id")
            updates["data_cadastro"] = existing.get("data_cadastro")
            self.update_row(existing.get("contato_id"), updates)
            return {**existing, **updates}
        self.append_row(row)
        return row

    def append_row(self, row):
        self.ensure_workbook()
        self.create_backup()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook.active
            headers = self._ensure_headers(sheet)
            sheet.append([row.get(header, "") for header in headers])
            workbook.save(self.file_path)
        finally:
            workbook.close()

    def update_row(self, contato_id, updates):
        self.ensure_workbook()
        self.create_backup()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook.active
            headers = self._ensure_headers(sheet)
            if "contato_id" not in headers:
                return False
            id_index = headers.index("contato_id") + 1
            for row_index in range(2, sheet.max_row + 1):
                if safe_str(sheet.cell(row=row_index, column=id_index).value) != safe_str(contato_id):
                    continue
                for key, value in updates.items():
                    if key not in headers:
                        headers.append(key)
                        sheet.cell(row=1, column=len(headers), value=key)
                    sheet.cell(row=row_index, column=headers.index(key) + 1, value=value)
                workbook.save(self.file_path)
                return True
            return False
        finally:
            workbook.close()

    def delete_row(self, contato_id):
        self.ensure_workbook()
        self.create_backup()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook.active
            headers = self._ensure_headers(sheet)
            if "contato_id" not in headers:
                return False
            id_index = headers.index("contato_id") + 1
            for row_index in range(sheet.max_row, 1, -1):
                if safe_str(sheet.cell(row=row_index, column=id_index).value) == safe_str(contato_id):
                    sheet.delete_rows(row_index, 1)
                    workbook.save(self.file_path)
                    return True
            return False
        finally:
            workbook.close()

    def find_pending(self, row):
        target_date = safe_str(row.get("data_refazer_contato"))
        target_company = _company_key(row)
        if not target_date or not target_company:
            return None
        for existing in self.read_rows():
            if safe_str(existing.get("status")).lower() != "pendente":
                continue
            if safe_str(existing.get("data_refazer_contato")) != target_date:
                continue
            if _company_key(existing) == target_company:
                return existing
        return None

    def reset(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = SHEET_TITLE
        sheet.append(FOLLOW_UP_CONTACT_HEADERS)
        workbook.save(self.file_path)
        workbook.close()

    def create_backup(self):
        if not self.file_path.exists():
            return None
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        backups = self._list_backups()
        if backups and datetime.now() - backups[-1][0] < MIN_BACKUP_INTERVAL:
            return backups[-1][1]
        timestamp = datetime.now().strftime(BACKUP_TIMESTAMP_FORMAT)
        backup_path = self.backup_dir / f"{self.file_path.stem}_{timestamp}{self.file_path.suffix}"
        copy2(self.file_path, backup_path)
        self._cleanup_old_backups()
        return backup_path

    def _ensure_headers(self, sheet):
        headers = self._headers_for(sheet)
        if not headers:
            sheet.append(FOLLOW_UP_CONTACT_HEADERS)
            return list(FOLLOW_UP_CONTACT_HEADERS)
        headers = [str(header) for header in headers]
        for header in FOLLOW_UP_CONTACT_HEADERS:
            if header not in headers:
                headers.append(header)
                sheet.cell(row=1, column=len(headers), value=header)
        return headers

    def _headers_for(self, sheet):
        if sheet.max_row < 1:
            return []
        return [cell.value for cell in sheet[1]]

    def _backup_timestamp(self, backup_path):
        prefix = f"{self.file_path.stem}_"
        timestamp = backup_path.stem
        if not timestamp.startswith(prefix):
            return None
        try:
            return datetime.strptime(timestamp[len(prefix) :], BACKUP_TIMESTAMP_FORMAT)
        except ValueError:
            return None

    def _list_backups(self):
        backups = []
        if not self.backup_dir.exists():
            return backups
        for backup_path in self.backup_dir.glob(f"{self.file_path.stem}_*{self.file_path.suffix}"):
            timestamp = self._backup_timestamp(backup_path)
            if timestamp is not None:
                backups.append((timestamp, backup_path))
        backups.sort(key=lambda item: item[0])
        return backups

    def _cleanup_old_backups(self):
        backups = self._list_backups()
        for _timestamp, backup_path in backups[:-MAX_BACKUPS_PER_DATABASE]:
            try:
                backup_path.unlink()
            except OSError:
                pass


def _company_key(row):
    empresa_id = safe_str(row.get("empresa_id"))
    if empresa_id:
        return f"id:{empresa_id}"
    cnpj = normalize_cnpj(row.get("cnpj"))
    if cnpj:
        return f"cnpj:{cnpj}"
    name = " ".join(safe_str(row.get("nome_empresa")).lower().split())
    return f"nome:{name}" if name else ""
