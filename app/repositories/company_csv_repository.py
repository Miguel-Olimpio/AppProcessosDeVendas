"""Repositorio de leitura da base CSV de empresas."""

from pathlib import Path

import pandas as pd

from app.config.paths import CSV_FILE_PATH
from app.config.settings import CSV_CHUNK_SIZE, CSV_ENCODING, CSV_SEPARATOR
from app.utils.cnpj import normalize_cnpj


class CompanyCsvRepository:
    def __init__(
        self,
        file_path=CSV_FILE_PATH,
        separator=CSV_SEPARATOR,
        encoding=CSV_ENCODING,
    ):
        self.file_path = Path(file_path)
        self.separator = separator
        self.encoding = encoding
        self._columns_cache = None

    def _read_csv_kwargs(self):
        return {
            "sep": self.separator,
            "dtype": str,
            "encoding": self.encoding,
            "na_filter": False,
            "memory_map": True,
        }

    def load(self):
        return pd.read_csv(
            str(self.file_path),
            **self._read_csv_kwargs(),
        )

    def iter_chunks(self, chunksize=CSV_CHUNK_SIZE):
        return pd.read_csv(
            str(self.file_path),
            chunksize=chunksize,
            **self._read_csv_kwargs(),
        )

    def columns(self):
        if self._columns_cache is None:
            self._columns_cache = pd.read_csv(
                str(self.file_path),
                **self._read_csv_kwargs(),
                nrows=0,
            ).columns
        return self._columns_cache

    def find_first_by_exact_column_value(self, column, value):
        if column not in self.columns():
            return None, False

        normalized_value = normalize_cnpj(value) if column == "CNPJ completo" else str(value).strip()
        for chunk in self.iter_chunks():
            if column == "CNPJ completo":
                mask = chunk[column].astype(str).map(normalize_cnpj) == normalized_value
            else:
                mask = chunk[column].astype(str).str.strip() == normalized_value
            filtered_chunk = chunk[mask]
            if not filtered_chunk.empty:
                return filtered_chunk.iloc[0], True

        return None, True
