"""Regras de filtro da base de empresas."""

import pandas as pd

from app.utils.cnpj import normalize_cnpj
from app.utils.dataframe import filtrar_por_multiplas_colunas, obter_coluna_existente
from app.utils.dataframe import safe_str
from app.utils.normalization import only_digits


class CompanySearchService:
    def filter_dataframe(self, df, filtros):
        filtered_df = df
        avisos = []

        col_desc_cnae_principal = obter_coluna_existente(
            filtered_df,
            ["Descrição CNAE principal", "CNAE principal (descrição)"],
        )

        for coluna, valor in filtros.items():
            valor_normalizado = str(valor or "").strip().lower()
            if coluna == "Telefone Obrigatório":
                continue

            if coluna == "CNAE principal":
                colunas_busca = ["CNAE principal"]
                if col_desc_cnae_principal:
                    colunas_busca.append(col_desc_cnae_principal)

                existem = [c for c in colunas_busca if c in filtered_df.columns]
                if existem:
                    cnae_digits = only_digits(valor)
                    if cnae_digits and "CNAE principal" in filtered_df.columns:
                        mask = filtered_df["CNAE principal"].astype(str).map(only_digits).str.contains(
                            cnae_digits,
                            na=False,
                            regex=False,
                        )
                        filtered_df = filtered_df[mask]
                    elif cnae_digits:
                        avisos.append("Coluna 'CNAE principal' não encontrada no CSV.")
                    else:
                        filtered_df = filtrar_por_multiplas_colunas(
                            filtered_df,
                            existem,
                            valor_normalizado,
                        )
                else:
                    avisos.append("Nenhuma coluna de CNAE principal encontrada no CSV.")
                continue

            if coluna == "CNPJ completo" and coluna in filtered_df.columns:
                cnpj_busca = normalize_cnpj(valor_normalizado)
                if cnpj_busca:
                    mask = (
                        filtered_df[coluna]
                        .astype(str)
                        .map(normalize_cnpj)
                        .str.contains(cnpj_busca, na=False, regex=False)
                    )
                    filtered_df = filtered_df[mask]
                continue

            if coluna == "CEP" and coluna in filtered_df.columns:
                cep_busca = only_digits(valor)
                if cep_busca:
                    mask = filtered_df[coluna].astype(str).map(only_digits).str.contains(
                        cep_busca,
                        na=False,
                        regex=False,
                    )
                    filtered_df = filtered_df[mask]
                continue

            if coluna in filtered_df.columns:
                mask = (
                    filtered_df[coluna]
                    .astype(str)
                    .str.lower()
                    .str.contains(valor_normalizado, na=False, regex=False)
                )
                filtered_df = filtered_df[mask]
            else:
                avisos.append(f"Coluna '{coluna}' não encontrada no CSV.")

        if filtros.get("Telefone Obrigatório", False):
            if "Telefone 1" in filtered_df.columns:
                telefone_1 = filtered_df["Telefone 1"].fillna("").astype(str).str.strip()

                if "Telefone 2" in filtered_df.columns:
                    telefone_2 = filtered_df["Telefone 2"].fillna("").astype(str).str.strip()
                    filtered_df = filtered_df[(telefone_1 != "") | (telefone_2 != "")]
                else:
                    filtered_df = filtered_df[telefone_1 != ""]
            else:
                avisos.append("Coluna 'Telefone 1' não encontrada no CSV.")

        return filtered_df, avisos

    def filter_chunks(self, chunks, filtros, limit=None, stop_after_limit=False, excluded_cnpjs=None):
        total = 0
        avisos = None
        result_chunks = []
        result_columns = None
        collected = 0
        excluded_count = 0
        excluded_cnpjs = {normalize_cnpj(cnpj) for cnpj in (excluded_cnpjs or []) if normalize_cnpj(cnpj)}

        for chunk in chunks:
            filtered_chunk, chunk_warnings = self.filter_dataframe(chunk, filtros)

            if avisos is None:
                avisos = chunk_warnings

            if result_columns is None:
                result_columns = filtered_chunk.columns

            total += len(filtered_chunk)
            if excluded_cnpjs and not filtered_chunk.empty:
                before_exclusion = len(filtered_chunk)
                filtered_chunk = self._exclude_cnpjs(filtered_chunk, excluded_cnpjs)
                excluded_count += before_exclusion - len(filtered_chunk)

            if limit is None:
                if not filtered_chunk.empty:
                    result_chunks.append(filtered_chunk)
                continue

            remaining = limit - collected
            if remaining > 0 and not filtered_chunk.empty:
                limited_chunk = filtered_chunk.head(remaining)
                result_chunks.append(limited_chunk)
                collected += len(limited_chunk)

            if stop_after_limit and collected >= limit:
                break

        if result_chunks:
            result_df = pd.concat(result_chunks, ignore_index=True)
        else:
            result_df = pd.DataFrame(columns=result_columns)

        result_df.attrs["stopped_early"] = bool(stop_after_limit and limit and collected >= limit)
        result_df.attrs["excluded_count"] = excluded_count

        return result_df, avisos or [], total

    def get_excluded_cnpjs(self, repositories):
        excluded = set()
        for repository in repositories or []:
            if repository is None or not hasattr(repository, "read_rows"):
                continue
            for row in repository.read_rows():
                cnpj = normalize_cnpj(row.get("cnpj") or row.get("CNPJ") or row.get("CNPJ completo"))
                if cnpj:
                    excluded.add(cnpj)
        return excluded

    def exclude_known_companies(self, df, known_rows):
        """Remove empresas ja cadastradas/convertidas sem alterar a busca principal."""
        if df is None or df.empty:
            return df

        known_cnpjs, known_names = self._build_known_company_keys(known_rows)
        if not known_cnpjs and not known_names:
            return df

        def should_keep(row):
            cnpj = normalize_cnpj(row.get("CNPJ completo") or row.get("CNPJ"))
            if cnpj and cnpj in known_cnpjs:
                return False

            name = _normalize_name(
                row.get("Razão Social")
                or row.get("Razao Social")
                or row.get("RazÃ£o Social")
                or row.get("Nome fantasia")
                or row.get("Nome Fantasia")
            )
            if not cnpj and name and name in known_names:
                return False
            return True

        mask = df.apply(should_keep, axis=1)
        return df[mask].copy()

    def _exclude_cnpjs(self, df, excluded_cnpjs):
        cnpj_column = _first_existing_column(df, ("CNPJ completo", "CNPJ", "cnpj"))
        if not cnpj_column:
            return df
        mask = ~df[cnpj_column].astype(str).map(normalize_cnpj).isin(excluded_cnpjs)
        return df[mask].copy()

    def _build_known_company_keys(self, rows):
        cnpjs = set()
        names = set()
        for row in rows or []:
            cnpj = normalize_cnpj(row.get("cnpj") or row.get("CNPJ") or row.get("CNPJ completo"))
            if cnpj:
                cnpjs.add(cnpj)
                continue

            name = _normalize_name(
                row.get("nome_empresa")
                or row.get("Nome da empresa")
                or row.get("Razão social")
                or row.get("Razão Social")
                or row.get("Razao Social")
            )
            if name:
                names.add(name)
        return cnpjs, names


def _normalize_name(value):
    return " ".join(safe_str(value).lower().split())


def _first_existing_column(df, columns):
    for column in columns:
        if column in df.columns:
            return column
    return None
