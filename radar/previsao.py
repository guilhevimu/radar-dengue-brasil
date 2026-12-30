"""Previsão probabilística por estado, com origem móvel e sem vazamento temporal."""
from __future__ import annotations
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from .base import AUDITORIA, HORIZONTES, MARTS, QUANTIS, RAIZ, SEMENTE, SIGLAS, gravar_csv

FASES = {"desenvolvimento": (2018, 2021), "teste": (2022, 2024)}
REAJUSTE = 26
JANELA_CALIBRACAO = 52
MODELOS = ("persistencia", "sazonal", "modelo", "calibrado", "combinacao")
Q = np.array(QUANTIS)


def matriz() -> tuple[pd.DataFrame, pd.DatetimeIndex, pd.DataFrame, pd.Series]:
    us = pd.read_csv(MARTS / "uf_semana.csv", parse_dates=["inicio"])
    y = np.log1p(us.pivot(index="inicio", columns="uf", values="casos"))
    cal = us.drop_duplicates("inicio").set_index("inicio")[["ano", "se"]].sort_index()
    return y, y.index, cal, np.log(us.groupby("uf")["pop"].first())


def climatologia(y: np.ndarray, se: np.ndarray, ano: np.ndarray, corte: int, janela: int = 2) -> np.ndarray:
    """Valores de y até `corte` (inclusive) na mesma época de cada semana 1..53. Saída [53, k, uf]."""
    saida = []
    for s in range(1, 54):
        d = np.abs(se[: corte + 1] - s); d = np.minimum(d, 52 - np.minimum(d, 52))
        saida.append(y[: corte + 1][d <= janela])
    return saida


def variaveis(y: pd.DataFrame, cal: pd.DataFrame, logpop: pd.Series) -> pd.DataFrame:
    """Uma linha por estado, origem e horizonte. Só usa informação até a origem."""
    v, T = y.to_numpy(), len(y)
    se, ano = cal.se.to_numpy(), cal.ano.to_numpy()
    taxa = v - logpop[y.columns].to_numpy()
    regioes = np.array([SIGLAS[u][3] for u in y.columns])
    br = np.nanmean(taxa, axis=1)
    linhas = []
    for t in range(52, T):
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
        for h in HORIZONTES:
            alvo_se = se[t + h] if t + h < T else (se[t] + h - 1) % 52 + 1
            d = pd.DataFrame(base)
            d["h"] = h
            d["passo_clim"] = med[alvo_se - 1] - med[se[t] - 1]
            d["sen"], d["cos"] = np.sin(2 * np.pi * alvo_se / 52), np.cos(2 * np.pi * alvo_se / 52)
            d["uf"] = np.arange(v.shape[1]); d["t"] = t; d["y0"] = v[t]
            d["y1"] = v[t + h] if t + h < T else np.nan
            linhas.append(d)
    return pd.concat(linhas, ignore_index=True)


NAO_VARIAVEL = ["uf", "t", "y0", "y1"]


def ajustar(X: pd.DataFrame, corte: int) -> list:
    tr = X[(X.t + X.h <= corte) & X.y1.notna() & X.y0.notna()]
    A, b = tr.drop(columns=NAO_VARIAVEL).to_numpy(), (tr.y1 - tr.y0).to_numpy()
    return [HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=250, learning_rate=0.05, max_leaf_nodes=15,
                                          min_samples_leaf=150, l2_regularization=1.0, random_state=SEMENTE).fit(A, b) for q in Q]


def persistencia(v: np.ndarray, t: int, u: int, h: int) -> np.ndarray:
    ini = max(0, t - 156)
    e = v[ini + h: t + 1, u] - v[ini: t + 1 - h, u]
    e = np.concatenate([e, -e])                       # simétrica: mediana igual ao último valor
    return np.maximum(v[t, u] + np.quantile(e, Q), 0)


def calibrar(P: pd.DataFrame, col_q: list[str]) -> np.ndarray:
    """Desloca cada quantil pelo erro que ele teve nas 52 origens anteriores já observadas, por horizonte."""
    saida = P[col_q].to_numpy().copy()
    for h, g in P.groupby("h"):
        t, erro = g.t.to_numpy(), g.y1.to_numpy()[:, None] - g[col_q].to_numpy()
        for origem in np.unique(t):
            passado = (t + h <= origem) & (t + h > origem - JANELA_CALIBRACAO) & ~np.isnan(erro[:, 0])
            if passado.sum() >= 26 * 13:
                ajuste = np.array([np.quantile(erro[passado, j], q) for j, q in enumerate(Q)])
                idx = g.index[t == origem]
                saida[P.index.get_indexer(idx)] += ajuste
    return np.maximum(np.sort(saida, axis=1), 0)


def wis(q: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Weighted Interval Score (Bracher et al., 2021), igual a duas vezes a perda quantílica média ponderada."""
    k = len(Q) // 2
    total = 0.5 * np.abs(y - q[:, k])
    for j in range(k):
        a = 2 * Q[j]; l, u = q[:, j], q[:, -1 - j]
        total += a / 2 * ((u - l) + 2 / a * np.maximum(l - y, 0) + 2 / a * np.maximum(y - u, 0))
    return total / (k + 0.5)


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
        A = bloco.drop(columns=NAO_VARIAVEL).to_numpy()
        G = np.sort(np.column_stack([m.predict(A) for m in mods]), axis=1) + bloco.y0.to_numpy()[:, None]
        r = bloco[["uf", "t", "h", "y0", "y1"]].reset_index(drop=True)
        r[[f"modelo_{q}" for q in Q]] = np.maximum(G, 0)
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


def executar(fase: str) -> None:
    a, b = FASES[fase]
    P = prever(b, a); S = pontuar(P)
    P.to_pickle(RAIZ / "dados" / "brutos" / f"previsoes_{fase}.pkl"); S.to_pickle(RAIZ / "dados" / "brutos" / f"pontos_{fase}.pkl")
    r = S.groupby("modelo")[["wis", "wis_casos", "erro_abs", "c50", "c80", "c95"]].mean().reindex(MODELOS)
    r.insert(0, "n", S.groupby("modelo").size()); r["reducao_wis"] = 1 - r.wis / r.wis["persistencia"]
    gravar_csv(r.reset_index(), AUDITORIA / f"resultado_{fase}.csv")
    h = S.groupby(["modelo", "h"])[["wis", "wis_casos", "c50", "c80", "c95"]].mean().reset_index()
    gravar_csv(h, AUDITORIA / f"resultado_{fase}_horizonte.csv")
    print(r.round(4).to_string()); print(h.pivot(index="h", columns="modelo", values="wis").round(3).to_string())


if __name__ == "__main__":
    executar(sys.argv[1])
