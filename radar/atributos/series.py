"""Atributos: transforma séries semanais em variáveis. Regra única: nada depois da origem."""
from __future__ import annotations
import numpy as np
import pandas as pd
from ..nucleo.base import HORIZONTES, MARTS, SIGLAS

NAO_VARIAVEL = ["uf", "t", "y0", "y1"]


def matriz() -> tuple[pd.DataFrame, pd.DatetimeIndex, pd.DataFrame, pd.Series]:
    us = pd.read_csv(MARTS / "uf_semana.csv", parse_dates=["inicio"])
    y = np.log1p(us.pivot(index="inicio", columns="uf", values="casos"))
    cal = us.drop_duplicates("inicio").set_index("inicio")[["ano", "se"]].sort_index()
    return y, y.index, cal, np.log(us.groupby("uf")["pop"].first())


def climatologia(y: np.ndarray, se: np.ndarray, ano: np.ndarray, corte: int, janela: int = 2) -> np.ndarray:
    """Valores de y até `corte` (inclusive) na mesma época de cada semana 1..53. Lista de 53 matrizes [k, uf]."""
    saida = []
    for s in range(1, 54):
        d = np.abs(se[: corte + 1] - s); d = np.minimum(d, 52 - np.minimum(d, 52))
        saida.append(y[: corte + 1][d <= janela])
    return saida


def variaveis(y: pd.DataFrame, cal: pd.DataFrame, logpop: pd.Series, regiao=None, inicio: int = 52, horizontes=HORIZONTES) -> pd.DataFrame:
    """Uma linha por série, origem e horizonte. Só usa informação até a origem.

    `regiao` diz o grupo de cada coluna; por padrão, a região do estado.
    """
    v, T = y.to_numpy(), len(y)
    se, ano = cal.se.to_numpy(), cal.ano.to_numpy()
    taxa = v - logpop[y.columns].to_numpy()
    regioes = np.array([SIGLAS[u][3] for u in y.columns] if regiao is None else [regiao[u] for u in y.columns])
    br = np.nanmean(taxa, axis=1)
    linhas = []
    for t in range(inicio, T):
        clim = climatologia(v, se, ano, t)
        med = np.array([np.nanmean(c, axis=0) if len(c) else np.full(v.shape[1], np.nan) for c in clim])
        base = {
            "nivel": taxa[t], "d1": v[t] - v[t - 1], "d2": v[t] - v[t - 2], "d4": v[t] - v[t - 4], "d8": v[t] - v[t - 8],
            "d1ant": v[t - 1] - v[t - 2], "m4": v[t] - v[t - 3: t + 1].mean(0), "m13": v[t] - v[t - 12: t + 1].mean(0),
            "dp8": v[t - 7: t + 1].std(0), "max52": v[t] - v[t - 51: t + 1].max(0), "ano_antes": v[t] - v[t - 52],
            "br4": np.full(v.shape[1], br[t] - br[t - 4]), "br_nivel": np.full(v.shape[1], br[t]),
            "reg4": np.array([np.nanmean((v[t] - v[t - 4])[regioes == r]) for r in regioes]),
            "logpop": logpop[y.columns].to_numpy(),
            "anomalia": v[t] - med[se[t] - 1],
        }
        for h in horizontes:
            alvo_se = se[t + h] if t + h < T else (se[t] + h - 1) % 52 + 1
            d = pd.DataFrame(base)
            d["h"] = h
            d["passo_clim"] = med[alvo_se - 1] - med[se[t] - 1]
            d["sen"], d["cos"] = np.sin(2 * np.pi * alvo_se / 52), np.cos(2 * np.pi * alvo_se / 52)
            d["uf"] = np.arange(v.shape[1]); d["t"] = t; d["y0"] = v[t]
            d["y1"] = v[t + h] if t + h < T else np.nan
            linhas.append(d)
    return pd.concat(linhas, ignore_index=True)
