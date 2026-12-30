"""Situação atual de cada cidade: o que um gestor precisa ver primeiro."""
from __future__ import annotations
import numpy as np
import pandas as pd
from ..nucleo.base import SIGLAS


def situacao(s: pd.DataFrame, cid: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por cidade e doença. Compara as últimas quatro semanas com as quatro anteriores, em casos estimados."""
    L = []
    for (doenca, ibge), g in s.groupby(["doenca", "ibge"]):
        g = g.sort_values("inicio"); e = g.casos_est.to_numpy(float); u = g.iloc[-1]
        agora, antes = np.nansum(e[-4:]), np.nansum(e[-8:-4])
        L.append(dict(doenca=doenca, ibge=ibge, semana=u.inicio.strftime("%Y-%m-%d"), nivel=int(u.nivel), rt=u.rt, p_rt1=u.p_rt1,
                      casos4=agora, antes4=antes, variacao=(agora / antes - 1) if antes >= 10 else np.nan))
    d = pd.DataFrame(L).merge(cid, on="ibge")
    d["inc4"] = d.casos4 / d["pop"] * 1e5
    d["regiao"] = d.uf.map(lambda u: SIGLAS[u][3])
    return d.sort_values(["doenca", "nivel", "inc4"], ascending=[True, False, False]).reset_index(drop=True)
