"""Modelo principal: uma árvore com reforço de gradiente por quantil, com calibração pelos erros recentes."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from ..atributos.series import NAO_VARIAVEL
from ..nucleo.base import MODELO, QUANTIS, SEMENTE

Q = np.array(QUANTIS)
JANELA_CALIBRACAO = MODELO["janela_calibracao_semanas"]
MINIMO_ERROS = 26 * 13


def ajustar(X: pd.DataFrame, corte: int) -> list:
    tr = X[(X.t + X.h <= corte) & X.y1.notna() & X.y0.notna()]
    A, b = tr.drop(columns=NAO_VARIAVEL).to_numpy(), (tr.y1 - tr.y0).to_numpy()
    return [HistGradientBoostingRegressor(loss="quantile", quantile=q, random_state=SEMENTE, **MODELO["gradiente"]).fit(A, b) for q in Q]


def aplicar(modelos: list, linhas: pd.DataFrame) -> np.ndarray:
    """Quantis em log(1 + casos), ordenados e sem valor negativo."""
    A = linhas.drop(columns=NAO_VARIAVEL).to_numpy()
    G = np.sort(np.column_stack([m.predict(A) for m in modelos]), axis=1) + linhas.y0.to_numpy()[:, None]
    return np.maximum(G, 0)


def calibrar(P: pd.DataFrame, col_q: list[str]) -> np.ndarray:
    """Desloca cada quantil pelo erro que ele teve nas 52 origens anteriores já observadas, por horizonte."""
    saida = P[col_q].to_numpy().copy()
    for h, g in P.groupby("h"):
        t, erro = g.t.to_numpy(), g.y1.to_numpy()[:, None] - g[col_q].to_numpy()
        for origem in np.unique(t):
            passado = (t + h <= origem) & (t + h > origem - JANELA_CALIBRACAO) & ~np.isnan(erro[:, 0])
            if passado.sum() >= MINIMO_ERROS:
                ajuste = np.array([np.quantile(erro[passado, j], q) for j, q in enumerate(Q)])
                idx = g.index[t == origem]
                saida[P.index.get_indexer(idx)] += ajuste
    return np.maximum(np.sort(saida, axis=1), 0)
