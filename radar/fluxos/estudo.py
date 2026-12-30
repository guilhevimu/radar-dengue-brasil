"""Fluxo do estudo: junta atributos, modelos e métricas em origem móvel, sem vazamento temporal."""
from __future__ import annotations
import numpy as np
import pandas as pd
from ..atributos.series import climatologia, matriz, variaveis
from ..avaliacao.metricas import MODELOS, pontuar
from ..modelos.quantilico import ajustar, aplicar, calibrar
from ..modelos.referencias import persistencia
from ..nucleo.base import AUDITORIA, BRUTOS, MODELO, QUANTIS, gravar_csv

FASES = {k: tuple(v) for k, v in MODELO["fases"].items()}
REAJUSTE = MODELO["reajuste_semanas"]
Q = np.array(QUANTIS)


def prever(fim_ano: int, inicio_ano: int) -> pd.DataFrame:
    y, semanas, cal, logpop = matriz()
    v = y.to_numpy(); se, ano = cal.se.to_numpy(), cal.ano.to_numpy()
    # Nada depois do último ano pedido entra na memória do modelo.
    limite = int(np.where(ano <= fim_ano)[0].max()) + 1
    y, cal, v, se, ano = y.iloc[:limite], cal.iloc[:limite], v[:limite], se[:limite], ano[:limite]
    X = variaveis(y, cal, logpop)
    # Um ano extra de origens, só para alimentar a calibração.
    primeira = int(np.where(ano >= inicio_ano - 1)[0].min())
    partes = []
    for corte in range(primeira, limite, REAJUSTE):
        mods = ajustar(X, corte)
        bloco = X[(X.t >= corte) & (X.t < corte + REAJUSTE) & X.y0.notna()].copy()
        r = bloco[["uf", "t", "h", "y0", "y1"]].reset_index(drop=True)
        r[[f"modelo_{q}" for q in Q]] = aplicar(mods, bloco)
        partes.append(r)
        print(f"  ajuste em {semanas[corte]:%Y-%m-%d}: {len(r)} previsões", flush=True)
    P = pd.concat(partes, ignore_index=True)
    P[[f"calibrado_{q}" for q in Q]] = calibrar(P, [f"modelo_{q}" for q in Q])
    P = P[ano[P.t] >= inicio_ano].reset_index(drop=True)
    P[[f"persistencia_{q}" for q in Q]] = np.array([persistencia(v, t, u, h) for t, u, h in zip(P.t, P.uf, P.h)])
    saz = np.empty((len(P), len(Q)))
    for t, g in P.groupby("t"):
        clim = climatologia(v, se, ano, t)
        for h, gh in g.groupby("h"):
            alvo = se[t + h] if t + h < limite else (se[t] + h - 1) % 52 + 1
            c = np.nanquantile(clim[alvo - 1], Q, axis=0)
            saz[gh.index] = c[:, gh.uf].T
    P[[f"sazonal_{q}" for q in Q]] = saz
    P[[f"combinacao_{q}" for q in Q]] = (P[[f"calibrado_{q}" for q in Q]].to_numpy() + P[[f"persistencia_{q}" for q in Q]].to_numpy()) / 2
    P["origem"] = semanas[P.t].strftime("%Y-%m-%d"); P["sigla"] = y.columns.to_numpy()[P.uf]
    P["ano"], P["se"] = ano[P.t], se[P.t]
    return P


def executar(fase: str) -> None:
    a, b = FASES[fase]
    P = prever(b, a); S = pontuar(P)
    P.to_pickle(BRUTOS / f"previsoes_{fase}.pkl"); S.to_pickle(BRUTOS / f"pontos_{fase}.pkl")
    r = S.groupby("modelo")[["wis", "wis_casos", "erro_abs", "c50", "c80", "c95"]].mean().reindex(MODELOS)
    r.insert(0, "n", S.groupby("modelo").size()); r["reducao_wis"] = 1 - r.wis / r.wis["persistencia"]
    gravar_csv(r.reset_index(), AUDITORIA / f"resultado_{fase}.csv")
    h = S.groupby(["modelo", "h"])[["wis", "wis_casos", "c50", "c80", "c95"]].mean().reset_index()
    gravar_csv(h, AUDITORIA / f"resultado_{fase}_horizonte.csv")
    print(r.round(4).to_string()); print(h.pivot(index="h", columns="modelo", values="wis").round(3).to_string())
