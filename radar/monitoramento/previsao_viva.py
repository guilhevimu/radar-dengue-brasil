"""Previsão das próximas quatro semanas, registrada antes do fato e avaliada depois."""
from __future__ import annotations
import numpy as np
import pandas as pd
from ..atributos.series import variaveis
from ..avaliacao.alerta import limite_endemico, prob_acima
from ..avaliacao.metricas import wis
from ..modelos.quantilico import ajustar, aplicar, calibrar
from ..modelos.referencias import Q, persistencia
from ..modelos.sazonal import persistencia_sazonal
from ..nucleo.base import MODELO, MONITOR, QUANTIS, semana_epidemiologica

C = MONITOR["previsao"]
HS = tuple(C["horizontes"])
METODOS = ("radar", "persistencia_sazonal", "persistencia")
COLS = [f"q{q}" for q in QUANTIS]


def matriz_viva(s: pd.DataFrame, cid: pd.DataFrame):
    """Só séries completas entram: uma lacuna viraria variável inventada."""
    y = np.log1p(s[s.doenca == "dengue"].pivot(index="inicio", columns="ibge", values="casos_est"))
    y = y.reindex(pd.date_range(y.index.min(), y.index.max(), freq="7D"))
    y = y.loc[:, y.notna().all()]
    ano, se = semana_epidemiologica(pd.Series(y.index, index=y.index))
    pop = cid.set_index("ibge")["pop"].reindex(y.columns).astype(float)
    uf = cid.set_index("ibge").uf.reindex(y.columns)
    return y, pd.DataFrame({"ano": ano, "se": se}), np.log(pop), uf


def prever(s: pd.DataFrame, cid: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devolve (previsões da última semana, desempenho retroativo recente)."""
    y, cal, logpop, uf = matriz_viva(s, cid)
    v, se, ano, T = y.to_numpy(), cal.se.to_numpy(), cal.ano.to_numpy(), len(y)
    X = variaveis(y, cal, logpop, regiao=uf.to_dict(), inicio=104, horizontes=HS)
    partes, primeira = [], T - 1 - C["retroativo_semanas"]
    for corte in range(primeira, T, MODELO["reajuste_semanas"]):
        b = X[(X.t >= corte) & (X.t < corte + MODELO["reajuste_semanas"])]
        r = b[["uf", "t", "h", "y1"]].reset_index(drop=True)
        r[[f"modelo_{q}" for q in Q]] = aplicar(ajustar(X, corte), b)
        partes.append(r)
    P = pd.concat(partes, ignore_index=True)
    P[[f"radar_{q}" for q in Q]] = calibrar(P, [f"modelo_{q}" for q in Q])
    P = P[P.t >= T - 53].reset_index(drop=True)
    P[[f"persistencia_{q}" for q in Q]] = np.array([persistencia(v, t, u, h) for t, u, h in zip(P.t, P.uf, P.h)])
    S = persistencia_sazonal(v, se, ano, sorted(P.t.unique()), HS)
    P[[f"persistencia_sazonal_{q}" for q in Q]] = np.array([S[t, h][u] for t, u, h in zip(P.t, P.uf, P.h)])
    P["ibge"], P["origem"] = y.columns.to_numpy()[P.uf], y.index[P.t].strftime("%Y-%m-%d")

    linhas, retro = [], []
    for m in METODOS:
        q = P[[f"{m}_{k}" for k in Q]].to_numpy()
        d = P[["ibge", "origem", "h"]].assign(metodo=m); d[COLS] = np.round(np.expm1(q), 1)
        linhas.append(d[P.t == T - 1])
        ok = (P.t + P.h <= T - 1 - C["semanas_para_consolidar"]).to_numpy()
        a = P.y1.to_numpy()[ok]
        retro.append(dict(metodo=m, n=int(ok.sum()), wis=float(wis(q[ok], a).mean()), c80=float(((a >= q[ok, 1]) & (a <= q[ok, 5])).mean())))
    F = pd.concat(linhas, ignore_index=True)

    # Limite endêmico da cidade e chance de estar acima dele em quatro semanas.
    futuro = pd.date_range(y.index[-1] + pd.Timedelta(days=7), periods=max(HS), freq="7D")
    base = pd.DataFrame(np.expm1(v), index=y.index, columns=y.columns).reindex(y.index.append(futuro))
    longo = base.rename_axis("inicio").reset_index().melt("inicio", var_name="uf", value_name="casos")
    longo["ano"], longo["se"] = semana_epidemiologica(longo.inicio)
    lim = limite_endemico(longo, robusto=True).rename(columns={"uf": "ibge"})
    alvo = lim[lim.inicio == futuro[-1]].set_index("ibge").limite
    f4 = F[(F.metodo == "radar") & (F.h == max(HS))].set_index("ibge")
    p = pd.Series(prob_acima(np.log1p(f4[COLS].to_numpy()), np.log1p(alvo.reindex(f4.index).to_numpy())), index=f4.index)
    F["p_acima"] = np.where((F.metodo == "radar") & (F.h == max(HS)), F.ibge.map(p).round(3), np.nan)
    return F, pd.DataFrame(retro), lim


def avaliar_registros(registros: pd.DataFrame, s: pd.DataFrame) -> pd.DataFrame:
    """Nota das previsões já registradas cujo alvo teve tempo de se consolidar."""
    colunas = ["origem", "h", "metodo", "n", "wis", "c80"]
    if registros.empty:
        return pd.DataFrame(columns=colunas)
    d = s[s.doenca == "dengue"]; ultima = d.inicio.max()
    r = registros.copy(); r["alvo"] = pd.to_datetime(r.origem) + pd.to_timedelta(7 * r.h, unit="D")
    r = r[r.alvo <= ultima - pd.Timedelta(days=7 * C["semanas_para_consolidar"])]
    r = r.merge(d[["ibge", "inicio", "casos_est"]].rename(columns={"inicio": "alvo"}), on=["ibge", "alvo"])
    if r.empty:
        return pd.DataFrame(columns=colunas)
    q, a = np.log1p(r[COLS].to_numpy()), np.log1p(r.casos_est.to_numpy())
    r["wis"], r["c80"] = wis(q, a), (a >= q[:, 1]) & (a <= q[:, 5])
    return r.groupby(["origem", "h", "metodo"]).agg(n=("wis", "size"), wis=("wis", "mean"), c80=("c80", "mean")).reset_index()
