"""Régua: mesmo período, mesmas linhas e mesma métrica para todo mundo."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .dados import referencias

NIVEIS = (0.025, 0.1, 0.25, 0.5, 0.75, 0.9, 0.975)
CHAVE = ["uf", "origem", "h"]


def perda_quantilica(q, y, nivel):
    q, y = np.asarray(q, float), np.asarray(y, float)
    return np.maximum(nivel * (y - q), (nivel - 1) * (y - q))


def wis(quantis, y, niveis=NIVEIS) -> np.ndarray:
    """Weighted Interval Score (Bracher et al., 2021). `quantis`: [n, k]; níveis simétricos, com a mediana."""
    n = np.asarray(niveis, float)
    if not (np.allclose(n + n[::-1], 1) and np.isclose(n, 0.5).any() and (np.diff(n) > 0).all()):
        raise ValueError("níveis precisam ser crescentes, simétricos e incluir 0,5")
    return 2 * perda_quantilica(np.asarray(quantis, float), np.asarray(y, float)[:, None], n).mean(axis=1)


def conferir(previsao: pd.DataFrame) -> pd.DataFrame:
    """Valida o formato e devolve uma linha por previsão, com os quantis em colunas."""
    falta = {"uf", "origem", "h", "quantil", "casos"} - set(previsao.columns)
    if falta:
        raise ValueError(f"faltam colunas: {', '.join(sorted(falta))}")
    p = previsao[["uf", "origem", "h", "quantil", "casos"]].copy()
    p["origem"] = pd.to_datetime(p.origem).dt.strftime("%Y-%m-%d"); p["quantil"] = p.quantil.astype(float).round(3)
    if p.duplicated([*CHAVE, "quantil"]).any():
        raise ValueError("há linhas repetidas para o mesmo estado, origem, horizonte e quantil")
    if not np.isfinite(p.casos.to_numpy(float)).all() or (p.casos < 0).any():
        raise ValueError("casos precisa ser um número maior ou igual a zero")
    if fora := set(NIVEIS) - set(p.quantil):
        raise ValueError(f"faltam quantis: {sorted(fora)}")
    w = p[p.quantil.isin(NIVEIS)].pivot(index=CHAVE, columns="quantil", values="casos")
    if w.isna().any().any():
        raise ValueError("alguma previsão não tem os sete quantis")
    if (np.diff(w.to_numpy(), axis=1) < -1e-9).any():
        raise ValueError("quantis precisam crescer: há cruzamento")
    return w.reset_index()


def avaliar(previsao: pd.DataFrame, por: str | None = None, exigir_tudo: bool = False) -> pd.DataFrame:
    """Compara a previsão com as referências nas mesmas linhas.

    `por`: None, "h", "uf" ou "ano". A coluna `ganho` é 1 - WIS / WIS da persistência: acima de zero, venceu.
    `cobertura_do_teste` mostra que parte do teste foi respondida; compare só placares com a mesma parte.
    """
    if por not in (None, "h", "uf", "ano"):
        raise ValueError('por: None, "h", "uf" ou "ano"')
    w, r = conferir(previsao), referencias()
    d = r.merge(w, on=CHAVE, how="inner")
    if d.empty:
        raise ValueError("nenhuma linha coincide com o teste (origens de 2022 a 2024, h de 1 a 8)")
    if exigir_tudo and len(d) < len(r):
        raise ValueError(f"faltam {len(r) - len(d)} das {len(r)} previsões do teste")
    q, y = np.log1p(d[list(NIVEIS)].to_numpy()), np.log1p(d.observado.to_numpy())
    d["sua"] = wis(q, y); d["c50"] = (y >= q[:, 2]) & (y <= q[:, 4]); d["c80"] = (y >= q[:, 1]) & (y <= q[:, 5]); d["c95"] = (y >= q[:, 0]) & (y <= q[:, 6])
    d["ano"] = pd.to_datetime(d.origem).dt.year
    def placar(g):
        base = g.wis_persistencia.mean()
        L = [dict(metodo=n, wis=g[c].mean(), ganho=1 - g[c].mean() / base) for n, c in
             (("sua previsão", "sua"), ("radar", "wis_radar"), ("persistência sazonal", "wis_persistencia_sazonal"), ("persistência", "wis_persistencia"))]
        L[0].update(cobertura_50=g.c50.mean(), cobertura_80=g.c80.mean(), cobertura_95=g.c95.mean())
        return pd.DataFrame(L).assign(n=len(g))
    if por is None:
        s = placar(d); s["cobertura_do_teste"] = len(d) / len(r); return s
    return pd.concat([placar(g).assign(**{por: k}) for k, g in d.groupby(por)], ignore_index=True)[[por, "metodo", "n", "wis", "ganho", "cobertura_50", "cobertura_80", "cobertura_95"]]
