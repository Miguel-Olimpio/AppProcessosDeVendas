"""Repositorio de gravacao das listas Excel."""

from datetime import datetime, timedelta
from pathlib import Path
from shutil import copy2

from openpyxl import Workbook, load_workbook

from app.config.paths import BACKUPS_DIR
from app.utils.cnpj import normalize_cnpj


REGISTERED_COMPANY_HEADERS = [
    "empresa_id",
    "nome_empresa",
    "razao_social",
    "nome_fantasia",
    "cnpj",
    "telefone_cadastrado",
    "nome_responsavel",
    "telefone_responsavel",
    "status_contato",
    "data_refazer_contato",
    "melhor_horario_refazer",
    "motivo_refazer_contato",
    "observacoes_retorno",
    "data_cadastro",
    "observacoes",
    "active",
]

CONVERTED_COMPANY_HEADERS = [
    "conversao_id",
    "nome_empresa",
    "razao_social",
    "nome_fantasia",
    "cnpj",
    "telefone_cadastrado",
    "nome_responsavel",
    "telefone_responsavel",
    "status_contato",
    "data_conversao",
    "observacoes",
    "active",
]


BACKUP_TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S_%f"
MAX_BACKUPS_PER_DATABASE = 10
MIN_BACKUP_INTERVAL = timedelta(minutes=10)


class ExcelListRepository:
    def __init__(self, file_path, backup_dir=BACKUPS_DIR, default_headers=None, sheet_title=None):
        self.file_path = Path(file_path)
        self.backup_dir = Path(backup_dir)
        self.default_headers = list(default_headers or [])
        self.sheet_title = sheet_title

    def append_row(self, row):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        if self.file_path.exists():
            self.backup_existing_file()
            workbook = load_workbook(self.file_path)
            sheet = workbook.active
            headers = self._ensure_headers(sheet, row)
        else:
            workbook = Workbook()
            sheet = workbook.active
            if self.sheet_title:
                sheet.title = self.sheet_title
            headers = self.default_headers or list(row.keys())
            for key in row.keys():
                if key not in headers:
                    headers.append(key)
            sheet.append(headers)

        sheet.append([row.get(header, "") for header in headers])
        workbook.save(self.file_path)
        workbook.close()

    def update_by_cnpj(self, cnpj, updates):
        target = normalize_cnpj(cnpj)
        if not target or not self.file_path.exists():
            return False

        self.backup_existing_file()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook.active
            headers = self._ensure_headers(sheet, updates)
            cnpj_header = _find_header(headers, {"CNPJ", "cnpj"})
            if cnpj_header is None:
                return False

            cnpj_index = headers.index(cnpj_header) + 1
            for row_index in range(2, sheet.max_row + 1):
                if normalize_cnpj(sheet.cell(row=row_index, column=cnpj_index).value) != target:
                    continue
                for key, value in updates.items():
                    if key not in headers:
                        headers.append(key)
                        sheet.cell(row=1, column=len(headers), value=key)
                    column_index = headers.index(key) + 1
                    sheet.cell(row=row_index, column=column_index, value=value)
                workbook.save(self.file_path)
                return True
            return False
        finally:
            workbook.close()

    def get_by_cnpj(self, cnpj):
        target = normalize_cnpj(cnpj)
        if not target:
            return None
        for row in self.read_rows():
            if normalize_cnpj(row.get("cnpj") or row.get("CNPJ")) == target:
                return row
        return None

    def ensure_workbook(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        if self.file_path.exists():
            workbook = load_workbook(self.file_path)
            sheet = workbook.active
            changed = False
            if self.sheet_title and sheet.title != self.sheet_title:
                sheet.title = self.sheet_title
                changed = True
            before_headers = self._headers_for(sheet)
            self._ensure_headers(sheet, {})
            changed = changed or before_headers != self._headers_for(sheet)
        else:
            workbook = Workbook()
            sheet = workbook.active
            if self.sheet_title:
                sheet.title = self.sheet_title
            headers = self.default_headers or []
            if headers:
                sheet.append(headers)
            changed = True

        if changed:
            workbook.save(self.file_path)
        workbook.close()

    def read_rows(self):
        if not self.file_path.exists():
            self.ensure_workbook()
            return []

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
                    if not header:
                        continue
                    row[header] = values[index] if index < len(values) else ""
                if any(str(value or "").strip() for value in row.values()):
                    result.append(row)
            return result
        finally:
            workbook.close()

    def reset(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        workbook = Workbook()
        sheet = workbook.active
        if self.sheet_title:
            sheet.title = self.sheet_title
        if self.default_headers:
            sheet.append(self.default_headers)
        workbook.save(self.file_path)
        workbook.close()

    def contains_cnpj(self, cnpj):
        if not self.file_path.exists():
            return False

        workbook = load_workbook(self.file_path, read_only=True, data_only=True)
        try:
            sheet = workbook.active
            try:
                headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
            except StopIteration:
                return False
            cnpj_header = _find_header(headers, {"CNPJ", "cnpj"})
            if cnpj_header is None:
                return False

            cnpj_index = headers.index(cnpj_header)
            target = normalize_cnpj(cnpj)
            if not target:
                return False

            for row in sheet.iter_rows(min_row=2, values_only=True):
                if cnpj_index < len(row) and normalize_cnpj(row[cnpj_index]) == target:
                    return True
            return False
        finally:
            workbook.close()

    def delete_by_cnpj(self, cnpj):
        target = normalize_cnpj(cnpj)
        if not target or not self.file_path.exists():
            return False

        self.backup_existing_file()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook.active
            headers = self._headers_for(sheet)
            cnpj_header = _find_header(headers, {"CNPJ", "cnpj"})
            if cnpj_header is None:
                return False

            cnpj_index = headers.index(cnpj_header) + 1
            for row_index in range(sheet.max_row, 1, -1):
                if normalize_cnpj(sheet.cell(row=row_index, column=cnpj_index).value) == target:
                    sheet.delete_rows(row_index, 1)
                    workbook.save(self.file_path)
                    return True
            return False
        finally:
            workbook.close()

    def backup_existing_file(self):
        if not self.file_path.exists():
            return None

        self.backup_dir.mkdir(parents=True, exist_ok=True)

        backups = self._list_backups()
        if backups and datetime.now() - backups[-1][0] < MIN_BACKUP_INTERVAL:
            return backups[-1][1]

        timestamp = datetime.now().strftime(BACKUP_TIMESTAMP_FORMAT)
        backup_path = self.backup_dir / (
            f"{self.file_path.stem}_{timestamp}{self.file_path.suffix}"
        )
        copy2(self.file_path, backup_path)
        self._cleanup_old_backups()

        return backup_path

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

    def _ensure_headers(self, sheet, row):
        headers = self._headers_for(sheet)
        if not headers or all(header is None for header in headers):
            headers = self.default_headers or list(row.keys())
            for column_index, header in enumerate(headers, start=1):
                sheet.cell(row=1, column=column_index, value=header)
            return headers

        headers = [str(header) for header in headers]
        for key in self.default_headers:
            if key not in headers:
                headers.append(key)
                sheet.cell(row=1, column=len(headers), value=key)
        for key in row.keys():
            if key not in headers:
                headers.append(key)
                sheet.cell(row=1, column=len(headers), value=key)
        return headers

    def _headers_for(self, sheet):
        if sheet.max_row < 1:
            return []
        return [cell.value for cell in sheet[1]]


def _find_header(headers, names):
    for header in headers:
        if header in names:
            return header
    return None
