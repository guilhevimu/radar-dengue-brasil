"""Sua primeira previsão: o último valor, com incerteza tirada das variações passadas do estado.

Troque a função `prever` pelo seu modelo. Regra única: em cada origem, use só dados até aquela semana.
"""
import sys
import numpy as np
import pandas as pd
import dengue_br as db


def prever(historico: np.ndarray, h: int) -> np.ndarray:
    """Recebe os casos até a origem e devolve os sete quantis para h semanas depois."""
    y = np.log1p(historico[-157:])
    variacao = y[h:] - y[:-h]
    return np.maximum(np.expm1(y[-1] + np.quantile(variacao, db.NIVEIS)), 0)


def gerar(ufs=None) -> pd.DataFrame:
    linhas = []
    for uf, g in db.casos(ufs).dropna(subset=["casos"]).groupby("uf"):
        c = g.casos.to_numpy()
        for t in np.where(g.ano >= 2022)[0]:
            for h in range(1, 9):
                linhas += [(uf, g.inicio.iloc[t], h, n, q) for n, q in zip(db.NIVEIS, prever(c[: t + 1], h))]
    return pd.DataFrame(linhas, columns=["uf", "origem", "h", "quantil", "casos"])


if __name__ == "__main__":
    p = gerar()
    if len(sys.argv) > 1:
        p.to_csv(sys.argv[1], index=False)
    print(db.avaliar(p).round(3).to_string(index=False, na_rep=""))
