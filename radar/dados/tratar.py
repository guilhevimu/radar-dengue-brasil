"""Transforma os extratos brutos em tabelas analíticas (marts)."""
from __future__ import annotations
import zipfile
import numpy as np
import pandas as pd
from .baixar import caminho
from ..nucleo.base import BRUTOS, ES_SEM_DADO_DESDE, MARTS, UFS, gravar_csv

COLUNAS = ["adm_1_name", "adm_2_name", "ISO_A0", "IBGE_code", "calendar_start_date", "calendar_end_date",
           "Year", "dengue_total", "case_definition_standardised", "S_res", "T_res", "UUID"]


def ler_brasil(chave: str) -> pd.DataFrame:
    """Lê o zip em blocos e guarda só o Brasil (o arquivo aberto passa de 500 MB)."""
    cache = BRUTOS / f"{chave}_bra.pkl"
    if cache.exists() and cache.stat().st_mtime > caminho(chave).stat().st_mtime:
        return pd.read_pickle(cache)
    z = zipfile.ZipFile(caminho(chave))
    nome = next(n for n in z.namelist() if n.endswith(".csv") and "MACOSX" not in n)
    partes = [b[b["ISO_A0"].eq("BRA")] for b in pd.read_csv(z.open(nome), usecols=COLUNAS, chunksize=400_000, low_memory=False)]
    d = pd.concat(partes, ignore_index=True)
    d["inicio"] = pd.to_datetime(d["calendar_start_date"])
    d["fim"] = pd.to_datetime(d["calendar_end_date"])
    d.to_pickle(cache)
    return d


def semana_epidemiologica(inicio: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Semana de domingo a sábado; pertence ao ano que contém a quarta-feira."""
    quarta = inicio + pd.Timedelta(days=3)
    return quarta.dt.year, (quarta.dt.dayofyear - 1) // 7 + 1


def municipios() -> pd.DataFrame:
    d = ler_brasil("opendengue_espacial")
    d = d[(d.S_res == "Admin2") & (d["T_res"] == "Week")].copy()
    d["ibge"] = d["IBGE_code"].astype(int)
    d["uf"] = d["adm_1_name"].map(lambda n: UFS[n][0])
    d["casos"] = d["dengue_total"].astype(int)
    d["ano"], d["se"] = semana_epidemiologica(d["inicio"])
    return d


def populacao() -> pd.DataFrame:
    p = pd.read_csv(caminho("populacao"))
    return p.rename(columns={"state": "uf", "city_ibge_code": "ibge", "city": "municipio", "estimated_population": "pop"})[["uf", "ibge", "municipio", "pop"]]


def uf_semana(m: pd.DataFrame, pop: pd.DataFrame) -> pd.DataFrame:
    semanas = pd.date_range(m.inicio.min(), m.inicio.max(), freq="7D")
    siglas = [v[0] for v in UFS.values()]
    g = m.groupby(["uf", "inicio"]).casos.sum().reindex(pd.MultiIndex.from_product([siglas, semanas], names=["uf", "inicio"]), fill_value=0).reset_index()
    g["ano"], g["se"] = semana_epidemiologica(g["inicio"])
    g["pop"] = g.uf.map(pop.groupby("uf")["pop"].sum())
    g["casos"] = g["casos"].astype(float)
    g.loc[(g.uf == "ES") & (g.ano >= ES_SEM_DADO_DESDE), "casos"] = np.nan
    g["incidencia"] = g.casos / g["pop"] * 1e5
    return g[["uf", "inicio", "ano", "se", "casos", "pop", "incidencia"]]


def executar() -> None:
    m, pop = municipios(), populacao()
    us = uf_semana(m, pop)
    gravar_csv(us.assign(inicio=us.inicio.dt.strftime("%Y-%m-%d")), MARTS / "uf_semana.csv")

    ua = us.groupby(["uf", "ano"]).agg(casos=("casos", lambda x: x.sum(min_count=1)), pop=("pop", "first")).reset_index()
    ua["incidencia"] = ua.casos / ua["pop"] * 1e5
    gravar_csv(ua, MARTS / "uf_ano.csv")

    mm = m[~((m.uf == "ES") & (m.ano >= ES_SEM_DADO_DESDE))]
    ma = mm.groupby(["ibge", "ano"]).casos.sum().reset_index().merge(pop, on="ibge", how="inner")
    ma["incidencia"] = ma.casos / ma["pop"] * 1e5
    ma = ma[ma["pop"] >= 50_000].sort_values(["uf", "ano", "incidencia"], ascending=[True, True, False])
    gravar_csv(ma.groupby(["uf", "ano"]).head(8)[["uf", "ano", "ibge", "municipio", "pop", "casos", "incidencia"]], MARTS / "municipio_ano_top.csv")

    t = ler_brasil("opendengue_temporal")
    n = t[(t.S_res == "Admin0") & (t["T_res"] == "Week")].sort_values("inicio")
    prov = us.groupby("inicio").casos.sum()
    br = pd.DataFrame({"inicio": n.inicio.values, "notificados": n.dengue_total.astype(int).values})
    br["provaveis"] = br.inicio.map(prov)
    br["ano"], br["se"] = semana_epidemiologica(br["inicio"])
    gravar_csv(br.assign(inicio=br.inicio.dt.strftime("%Y-%m-%d"))[["inicio", "ano", "se", "notificados", "provaveis"]], MARTS / "brasil_semana.csv")
    print(f"marts: {len(us)} linhas UF-semana, {len(br)} semanas nacionais")
