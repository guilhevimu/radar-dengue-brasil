"""Referências simples. Todo modelo precisa vencê-las para merecer uso."""
from __future__ import annotations
import numpy as np
from ..nucleo.base import MODELO, QUANTIS

Q = np.array(QUANTIS)
MEMORIA = MODELO["persistencia"]["memoria_semanas"]


def persistencia(v: np.ndarray, t: int, u: int, h: int) -> np.ndarray:
    ini = max(0, t - MEMORIA)
    e = v[ini + h: t + 1, u] - v[ini: t + 1 - h, u]
    e = np.concatenate([e, -e])                       # simétrica: mediana igual ao último valor
    return np.maximum(v[t, u] + np.quantile(e, Q), 0)
