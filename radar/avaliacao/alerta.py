"""Limite endêmico, probabilidade de ultrapassagem e valor para a decisão."""
from __future__ import annotations
import sys
import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata
from ..nucleo.base import AUDITORIA, MARTS, MODELO, QUANTIS, RAIZ, gravar_csv

Z = norm.ppf(QUANTIS)
PAR = MODELO["alerta"]
MIN_CASOS = PAR["minimo_casos"]
LIMIARES = np.round(np.arange(0.05, 0.65, 0.05), 2)


def limite_endemico(us: pd.DataFrame, robusto: bool = False) -> pd.DataFrame:
    """Teto do esperado para a época. `robusto` troca média e desvio por mediana e desvio absoluto mediano,
    para que uma semana quase sem registro não infle o limite. O estudo congelado usa a versão original.
    """
    linhas = []
    for uf, g in us.groupby("uf"):
        y, ano, se = np.log1p(g.casos.to_numpy()), g.ano.to_numpy(), g.se.to_numpy()
        for a, s, ini in zip(ano, se, g.inicio):
            d = np.abs(se - s); d = np.minimum(d, 52 - np.minimum(d, 52))
            ok = (ano < a) & (ano >= a - PAR["anos_anteriores"]) & (d <= 2) & ~np.isnan(y)
            if len(np.unique(ano[ok])) < PAR["minimo_anos"]:
                linhas.append((uf, ini, np.nan, np.nan)); continue
            m, dp = y[ok].mean(), y[ok].std(ddof=1)
            if robusto:
                m = np.median(y[ok]); dp = 1.4826 * np.median(np.abs(y[ok] - m))
            linhas.append((uf, ini, np.expm1(m), max(np.expm1(m + PAR["desvios"] * dp), MIN_CASOS)))
    return pd.DataFrame(linhas, columns=["uf", "inicio", "esperado", "limite"])


def prob_acima(q: np.ndarray, limiar: np.ndarray) -> np.ndarray:
    """1 - F(limiar), interpolando os quantis em escala normal e prolongando as pontas."""
    p = np.empty(len(q))
    for i, (qi, l) in enumerate(zip(q, limiar)):
        qi = np.maximum.accumulate(qi + np.arange(len(qi)) * 1e-6)
        if l <= qi[0]:
            z = Z[0] + (l - qi[0]) * (Z[1] - Z[0]) / max(qi[1] - qi[0], 1e-3)
        elif l >= qi[-1]:
            z = Z[-1] + (l - qi[-1]) * (Z[-1] - Z[-2]) / max(qi[-1] - qi[-2], 1e-3)
        else:
            z = np.interp(l, qi, Z)
        p[i] = 1 - norm.cdf(z)
    return p


def auc(p: np.ndarray, e: np.ndarray) -> float:
    n1, n0 = e.sum(), (~e).sum()
    return float((rankdata(p)[e].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")


def tabela(P: pd.DataFrame, h: int = PAR["horizonte"], modelo: str = "calibrado") -> pd.DataFrame:
    us = pd.read_csv(MARTS / "uf_semana.csv", parse_dates=["inicio"])
    lim = pd.read_csv(MARTS / "limite_endemico.csv", parse_dates=["inicio"]).set_index(["uf", "inicio"]).limite
    d = P[(P.h == h) & P.y1.notna()].copy()
    d["origem"] = pd.to_datetime(d.origem); d["alvo"] = d.origem + pd.Timedelta(days=7 * h)
    d["lim_alvo"] = lim.reindex(pd.MultiIndex.from_arrays([d.sigla, d.alvo])).to_numpy()
    d["lim_origem"] = lim.reindex(pd.MultiIndex.from_arrays([d.sigla, d.origem])).to_numpy()
    d = d[d.lim_alvo.notna() & d.lim_origem.notna()]
    d["evento"] = np.expm1(d.y1) > d.lim_alvo; d["ja_acima"] = np.expm1(d.y0) > d.lim_origem
    for m, nome in ((modelo, "p_modelo"), ("persistencia", "p_persistencia")):
        d[nome] = prob_acima(d[[f"{m}_{q}" for q in QUANTIS]].to_numpy(), np.log1p(d.lim_alvo.to_numpy()))
    d["p_regra"] = d.ja_acima.astype(float)
    return d[["sigla", "origem", "alvo", "ano", "evento", "ja_acima", "p_modelo", "p_persistencia", "p_regra"]]


def executar(fase: str) -> None:
    us = pd.read_csv(MARTS / "uf_semana.csv")
    gravar_csv(limite_endemico(us), MARTS / "limite_endemico.csv")
    d = tabela(pd.read_pickle(RAIZ / "dados" / "brutos" / f"previsoes_{fase}.pkl"))
    d.to_pickle(RAIZ / "dados" / "brutos" / f"alerta_{fase}.pkl")
    r = []
    for recorte, g in (("todas", d), ("abaixo_do_limite", d[~d.ja_acima])):
        e = g.evento.to_numpy(); ref = ((e - e.mean()) ** 2).mean()
        for m in ("p_modelo", "p_persistencia", "p_regra"):
            p = g[m].to_numpy(); a = p >= 0.5; b = ((p - e) ** 2).mean()
            r.append(dict(recorte=recorte, metodo=m[2:], n=len(g), eventos=int(e.sum()), brier=b, ganho_brier=1 - b / ref, auc=auc(p, e),
                          sensibilidade=(a & e).sum() / e.sum(), vpp=(a & e).sum() / a.sum() if a.sum() else np.nan, alertas=int(a.sum())))
    r = pd.DataFrame(r); gravar_csv(r, AUDITORIA / f"alerta_{fase}.csv")
    e = d.evento.to_numpy(); dec = []
    for t in LIMIARES:
        w = t / (1 - t); f = lambda a: (a & e).mean() - w * (a & ~e).mean()
        dec.append(dict(limiar=t, modelo=f(d.p_modelo.to_numpy() >= t), persistencia=f(d.p_persistencia.to_numpy() >= t), regra=f(d.ja_acima.to_numpy()), sempre=f(np.ones(len(e), bool)), nunca=0.0))
    gravar_csv(pd.DataFrame(dec), AUDITORIA / f"decisao_{fase}.csv")
    c = d.assign(faixa=np.minimum((d.p_modelo * 10).astype(int), 9)).groupby("faixa").agg(n=("evento", "size"), previsto=("p_modelo", "mean"), observado=("evento", "mean")).reset_index()
    gravar_csv(c, AUDITORIA / f"calibracao_{fase}.csv")
    print(r.round(3).to_string()); print(pd.DataFrame(dec).round(3).to_string()); print(c.round(3).to_string())


if __name__ == "__main__":
    executar(sys.argv[1])
