"""Persistência com passo sazonal: o último valor mais a variação típica da época."""
from __future__ import annotations
import numpy as np
from ..atributos.series import climatologia
from .referencias import MEMORIA, Q


def persistencia_sazonal(v: np.ndarray, se: np.ndarray, ano: np.ndarray, origens, horizontes) -> dict[tuple[int, int], np.ndarray]:
    """Quantis [série, k] por (origem, horizonte), em log(1 + casos), com os erros passados da própria regra."""
    ini = max(52, min(origens) - MEMORIA)
    med = {t: np.array([np.nanmedian(c, axis=0) if len(c) else np.full(v.shape[1], np.nan) for c in climatologia(v, se, ano, t)]) for t in range(ini, max(origens) + 1)}
    saida = {}
    for h in horizontes:
        def centro(t):
            alvo = se[t + h] if t + h < len(se) else (se[t] + h - 1) % 52 + 1
            return v[t] + med[t][alvo - 1] - med[t][se[t] - 1]
        C = {t: centro(t) for t in med}
        for t in origens:
            erros = np.array([v[s + h] - C[s] for s in range(max(ini, t - MEMORIA), t - h + 1)])
            saida[t, h] = np.maximum(C[t][:, None] + np.nanquantile(erros, Q, axis=0).T, 0)
    return saida
