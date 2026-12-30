"""Análises exploratórias feitas DEPOIS de abrir o teste. Não entram na escolha do modelo."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .intervalos import reducao
from ..nucleo.base import AUDITORIA, RAIZ, gravar_csv
from ..atributos.series import climatologia, matriz
from .metricas import Q, wis


def executar() -> None:
    P = pd.read_pickle(RAIZ / "dados" / "brutos" / "previsoes_teste.pkl").reset_index(drop=True)
    y, _, cal, _ = matriz(); v, se, ano = y.to_numpy(), cal.se.to_numpy(), cal.ano.to_numpy()
    # Persistência com passo sazonal: último valor mais a variação típica da época, com erros passados da própria regra.
    T0, K = int(P.t.min()) - 164, len(y)
    med = {t: np.array([np.nanmedian(c, axis=0) for c in climatologia(v, se, ano, t)]) for t in range(T0, int(P.t.max()) + 1)}
    alvo = lambda t, h: se[t + h] if t + h < K else (se[t] + h - 1) % 52 + 1
    centro = lambda t, h: v[t] + med[t][alvo(t, h) - 1] - med[t][se[t] - 1]
    q = np.empty((len(P), len(Q)))
    for h, g in P.groupby("h"):
        C = {t: centro(t, h) for t in med}
        for t, gt in g.groupby("t"):
            e = np.array([v[s + h] - C[s] for s in range(t - 156, t - h + 1)])
            q[gt.index] = np.maximum(C[t][:, None] + np.quantile(e, Q, axis=0).T, 0)[gt.uf]
    ok = P.y1.notna().to_numpy()
    base = P.loc[ok, ["t", "h", "sigla"]]; a = base.assign(modelo="calibrado", wis=wis(P.loc[ok, [f"calibrado_{k}" for k in Q]].to_numpy(), P.y1[ok].to_numpy()))
    b = base.assign(modelo="sazonal_dura", wis=wis(q[ok], P.y1[ok].to_numpy())); S = pd.concat([a, b])
    p = pd.read_pickle(RAIZ / "dados" / "brutos" / "pontos_teste.pkl"); L = []
    # Arquivo da régua pública (pacote dengue_br): valor observado e erro de cada referência, linha a linha.
    ref = pd.DataFrame({"uf": P.sigla[ok], "origem": P.origem[ok], "h": P.h[ok], "observado": np.expm1(P.y1[ok]).round(),
                        "wis_persistencia": p.loc[p.modelo == "persistencia", "wis"].to_numpy(), "wis_persistencia_sazonal": b.wis.to_numpy(), "wis_radar": a.wis.to_numpy()})
    gravar_csv(ref.sort_values(["uf", "origem", "h"]), RAIZ / "dados" / "benchmark" / "referencias.csv")
    L.append(("Frente à persistência com passo sazonal", *reducao(S, ref="sazonal_dura")))
    L.append(("Idem, só 4 semanas à frente", *reducao(S[S.h == 4], ref="sazonal_dura")))
    L.append(("Sem as duas últimas semanas da base", *reducao(p[p.t + p.h < K - 2])))
    peq = p.groupby("sigla").wis_casos.mean().nsmallest(6).index
    L.append(("Sem os seis estados com menos casos", *reducao(p[~p.sigla.isin(peq)])))
    r = pd.DataFrame(L, columns=["analise", "reducao", "ic_inf", "ic_sup"]); gravar_csv(r, AUDITORIA / "sensibilidade_teste.csv")
    print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    executar()
