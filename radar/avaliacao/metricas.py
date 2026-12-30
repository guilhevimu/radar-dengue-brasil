"""Métricas de previsão probabilística."""
from __future__ import annotations
import numpy as np
import pandas as pd
from ..nucleo.base import QUANTIS

MODELOS = ("persistencia", "sazonal", "modelo", "calibrado", "combinacao")
Q = np.array(QUANTIS)


def wis(q: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Weighted Interval Score (Bracher et al., 2021), igual a duas vezes a perda quantílica média ponderada."""
    k = len(Q) // 2
    total = 0.5 * np.abs(y - q[:, k])
    for j in range(k):
        a = 2 * Q[j]; l, u = q[:, j], q[:, -1 - j]
        total += a / 2 * ((u - l) + 2 / a * np.maximum(l - y, 0) + 2 / a * np.maximum(y - u, 0))
    return total / (k + 0.5)


def pontuar(P: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por previsão verificada e modelo."""
    P = P[P.y1.notna()]; saida = []
    for m in MODELOS:
        q = P[[f"{m}_{k}" for k in Q]].to_numpy(); y = P.y1.to_numpy()
        d = P[["sigla", "origem", "t", "h", "ano"]].copy()
        d["modelo"] = m; d["wis"] = wis(q, y); d["wis_casos"] = wis(np.expm1(q), np.expm1(y))
        d["erro_abs"] = np.abs(q[:, 3] - y)
        for nome, j in (("c95", 0), ("c80", 1), ("c50", 2)):
            d[nome] = (y >= q[:, j]) & (y <= q[:, -1 - j])
        saida.append(d)
    return pd.concat(saida, ignore_index=True)
