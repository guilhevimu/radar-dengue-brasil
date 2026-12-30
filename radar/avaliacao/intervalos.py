"""Intervalos de confiança do ganho por reamostragem de blocos de semanas."""
from __future__ import annotations
import numpy as np
import pandas as pd
from ..nucleo.base import AUDITORIA, MODELO, RAIZ, SEMENTE, gravar_csv

BLOCO, REPETICOES = MODELO["reamostragem"]["bloco_semanas"], MODELO["reamostragem"]["repeticoes"]


def reducao(S: pd.DataFrame, modelo: str = "calibrado", ref: str = "persistencia", metrica: str = "wis") -> tuple[float, float, float]:
    """1 - WIS(modelo)/WIS(ref). Sorteia blocos de semanas de origem, com todos os estados juntos."""
    g = S[S.modelo.isin([modelo, ref])].groupby(["t", "modelo"])[metrica].sum().unstack()
    a, b, n = g[modelo].to_numpy(), g[ref].to_numpy(), len(g)
    rng = np.random.default_rng(SEMENTE)
    ini = rng.integers(0, n, size=(REPETICOES, int(np.ceil(n / BLOCO))))
    idx = ((ini[:, :, None] + np.arange(BLOCO)) % n).reshape(REPETICOES, -1)[:, :n]
    r = 1 - a[idx].sum(1) / b[idx].sum(1)
    return 1 - a.sum() / b.sum(), *np.quantile(r, [0.025, 0.975])


def executar(fase: str = "teste") -> None:
    S = pd.read_pickle(RAIZ / "dados" / "brutos" / f"pontos_{fase}.pkl")
    L = []
    for m in ("wis", "wis_casos"):
        L.append(("geral", "todos", m, *reducao(S, metrica=m)))
    for h, g in S.groupby("h"):
        L.append(("horizonte", h, "wis", *reducao(g)))
    for u, g in S.groupby("sigla"):
        L.append(("uf", u, "wis", *reducao(g)))
    for a, g in S.groupby("ano"):
        L.append(("ano", a, "wis", *reducao(g)))
    r = pd.DataFrame(L, columns=["recorte", "valor", "metrica", "reducao", "ic_inf", "ic_sup"])
    gravar_csv(r, AUDITORIA / f"ganho_{fase}.csv")
    c = S[S.modelo == "calibrado"].groupby("sigla")[["wis", "c80"]].mean().reset_index()
    gravar_csv(c, AUDITORIA / f"uf_{fase}.csv")
    print(r.round(3).to_string(index=False))
