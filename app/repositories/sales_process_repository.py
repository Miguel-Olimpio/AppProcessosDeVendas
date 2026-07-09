"""Repositorio Excel dos processos de venda."""

from datetime import datetime, timedelta
from pathlib import Path
from shutil import copy2

from openpyxl import Workbook, load_workbook

from app.config.paths import BACKUPS_DIR


SALES_PROCESS_SHEETS = {
    "Processos": [
        "processo_id",
        "nome",
        "descricao",
        "active",
        "data_criacao",
        "data_atualizacao",
    ],
    "Etapas": [
        "etapa_id",
        "processo_id",
        "ordem",
        "texto",
        "is_inicial",
        "active",
    ],
    "Respostas": [
        "resposta_id",
        "etapa_id",
        "texto_resposta",
        "tipo_acao",
        "proxima_etapa_id",
        "active",
    ],
    "FuturosContatos": [
        "contato_id",
        "nome_empresa",
        "cnpj",
        "processo",
        "data_primeiro_contato",
        "data_retorno",
        "motivo_retorno",
        "observacoes",
        "data_cadastro",
    ],
    "EmpresasConvertidas": [
        "conversao_id",
        "nome_empresa",
        "razao_social",
        "nome_fantasia",
        "cnpj",
        "telefone_cadastrado",
        "nome_responsavel",
        "telefone_responsavel",
        "status_contato",
        "processo",
        "data_conversao",
        "observacoes",
        "active",
    ],
    "EmpresasCadastradas": [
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
        "processo",
        "data_cadastro",
        "observacoes",
        "active",
    ],
    "EmpresasRefazerContato": [
        "contato_id",
        "nome_empresa",
        "cnpj",
        "telefone",
        "contato_responsavel",
        "melhor_horario",
        "data_primeiro_contato",
        "data_retorno",
        "observacoes",
        "status",
        "data_cadastro",
        "data_atualizacao",
    ],
}

BACKUP_TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S_%f"
MAX_BACKUPS_PER_DATABASE = 10
MIN_BACKUP_INTERVAL = timedelta(minutes=10)


class SalesProcessRepository:
    def __init__(self, file_path, backup_dir=BACKUPS_DIR):
        self.file_path = Path(file_path)
        self.backup_dir = Path(backup_dir)

    def ensure_workbook(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        file_existed = self.file_path.exists()
        if file_existed:
            workbook = load_workbook(self.file_path)
        else:
            workbook = Workbook()
            default_sheet = workbook.active
            workbook.remove(default_sheet)

        schema_changed = self._ensure_schema(workbook)
        if not file_existed or schema_changed:
            if file_existed:
                self.create_backup()
            workbook.save(self.file_path)
        workbook.close()

    def read_sheet(self, sheet_name):
        self.ensure_workbook()
        workbook = load_workbook(self.file_path, read_only=True, data_only=True)
        try:
            sheet = workbook[sheet_name]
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
                result.append(row)
            return result
        finally:
            workbook.close()

    def append_row(self, sheet_name, row):
        file_existed = self.file_path.exists()
        self.ensure_workbook()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook[sheet_name]
            headers = self._headers_for(sheet)
            sheet.append([row.get(header, "") for header in headers])
            if file_existed:
                self.create_backup()
            workbook.save(self.file_path)
        finally:
            workbook.close()

    def update_row(self, sheet_name, key_column, key_value, updates):
        file_existed = self.file_path.exists()
        self.ensure_workbook()
        workbook = load_workbook(self.file_path)
        try:
            sheet = workbook[sheet_name]
            headers = self._headers_for(sheet)
            if key_column not in headers:
                return False

            key_index = headers.index(key_column) + 1
            updated = False
            expected_key = _normalize_key(key_value)
            for row_index in range(2, sheet.max_row + 1):
                current_key = _normalize_key(sheet.cell(row=row_index, column=key_index).value)
                if current_key == expected_key:
                    for column_name, value in updates.items():
                        if column_name not in headers:
                            headers.append(column_name)
                            sheet.cell(row=1, column=len(headers), value=column_name)
                        column_index = headers.index(column_name) + 1
                        sheet.cell(row=row_index, column=column_index, value=value)
                    updated = True
                    break

            if updated:
                if file_existed:
                    self.create_backup()
                workbook.save(self.file_path)
            return updated
        finally:
            workbook.close()

    def _ensure_schema(self, workbook):
        schema_changed = False
        for sheet_name, headers in SALES_PROCESS_SHEETS.items():
            if sheet_name not in workbook.sheetnames:
                sheet = workbook.create_sheet(sheet_name)
                sheet.append(headers)
                schema_changed = True
                continue

            sheet = workbook[sheet_name]
            current_headers = self._headers_for(sheet)
            if not current_headers:
                for column_index, header in enumerate(headers, start=1):
                    sheet.cell(row=1, column=column_index, value=header)
                schema_changed = True
                continue

            for header in headers:
                if header not in current_headers:
                    current_headers.append(header)
                    sheet.cell(row=1, column=len(current_headers), value=header)
                    schema_changed = True

        return schema_changed

    def create_backup(self):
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

    def _headers_for(self, sheet):
        if sheet.max_row < 1:
            return []
        return [str(cell.value or "") for cell in sheet[1]]


def _normalize_key(value):
    text = str(value or "").strip()
    if text.endswith(".0"):
        numeric = text[:-2]
        if numeric.replace("-", "", 1).isdigit():
            return numeric
    return text
