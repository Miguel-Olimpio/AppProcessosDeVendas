"""Utilitarios para valores e DataFrames."""

import pandas as pd


def safe_str(valor):
    if pd.isna(valor):
        return ""
    return str(valor).strip()


def obter_coluna_existente(df, nomes):
    for nome in nomes:
        if nome in df.columns:
            return nome
    return None


def filtrar_por_multiplas_colunas(df, colunas, valor):
    colunas_validas = [c for c in colunas if c in df.columns]
    if not colunas_validas:
        return df.iloc[0:0]

    mask = pd.Series(False, index=df.index)
    for col in colunas_validas:
        mask = mask | df[col].astype(str).str.lower().str.contains(valor, na=False, regex=False)

    return df[mask]
