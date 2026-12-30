"""Gera os arquivos que o painel lê. O painel não calcula métrica: só mostra o que está aqui."""
from __future__ import annotations
import json, math
import numpy as np
import pandas as pd
from ..avaliacao.alerta import prob_acima
from ..dados.baixar import caminho
from ..nucleo.base import AUDITORIA, FONTES, MARTS, QUANTIS, RAIZ, SIGLAS, gravar_csv

DESTINO = RAIZ / "docs" / "dados"


def simplificar(p: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker iterativo."""
    fica = np.zeros(len(p), bool); fica[[0, -1]] = True; pilha = [(0, len(p) - 1)]
    while pilha:
        a, b = pilha.pop()
        if b - a < 2: continue
        s = p[a + 1: b]; d = p[b] - p[a]; n = np.hypot(*d)
        dist = np.hypot(*(s - p[a]).T) if n == 0 else np.abs(d[0] * (s[:, 1] - p[a, 1]) - d[1] * (s[:, 0] - p[a, 0])) / n
        i = int(dist.argmax())
        if dist[i] > tol:
            fica[a + 1 + i] = True; pilha += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[fica]


def mapa() -> dict:
    g = json.loads(caminho("malha").read_text(encoding="utf8")); k = math.cos(math.radians(14)); saida = {}
    for f in g["features"]:
        geo = f["geometry"]; polis = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        partes, maior, area_max = [], None, 0
        for pol in polis:
            q = np.array(pol[0])[:, :2]; q = q[q[:, 0] > -36] if (q[:, 0] > -34).all() else q  # sem ilhas oceânicas
            if len(q) < 4: continue
            xy = np.column_stack([(q[:, 0] + 74.2) * k * 13, (5.6 - q[:, 1]) * 13])
            area = abs(np.dot(xy[:-1, 0], xy[1:, 1]) - np.dot(xy[1:, 0], xy[:-1, 1])) / 2
            if area < 2 and len(polis) > 1: continue
            s = simplificar(xy, 0.7)
            if len(s) > 3: partes.append("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in s) + "Z")
            if area > area_max: area_max, maior = area, xy
        x, y = maior[:, 0], maior[:, 1]; cr = x[:-1] * y[1:] - x[1:] * y[:-1]; A = cr.sum() / 2
        c = [round(float(((x[:-1] + x[1:]) * cr).sum() / (6 * A)), 1), round(float(((y[:-1] + y[1:]) * cr).sum() / (6 * A)), 1)]
        saida[f["id"]] = {"d": "".join(partes), "c": c, "a": round(float(area_max))}
    return saida


def executar() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    us, lim = pd.read_csv(MARTS / "uf_semana.csv"), pd.read_csv(MARTS / "limite_endemico.csv")
    s = us.merge(lim, on=["uf", "inicio"])[["uf", "inicio", "ano", "se", "casos", "esperado", "limite"]]
    for c in ("casos", "esperado", "limite"): s[c] = s[c].round().astype("Int64")
    gravar_csv(s, DESTINO / "semana.csv")

    P = pd.read_pickle(RAIZ / "dados" / "brutos" / "previsoes_teste.pkl")
    P = P[(P.t - P.t.min()) % 2 == 0]
    f = pd.DataFrame({"uf": P.sigla, "origem": P.origem, "h": P.h})
    for q in QUANTIS: f[f"q{q}"] = np.expm1(P[f"calibrado_{q}"]).round().astype(int)
    f["persistencia"] = np.expm1(P["persistencia_0.5"]).round().astype(int)
    alvo = (pd.to_datetime(P.origem) + pd.to_timedelta(7 * P.h, unit="D")).dt.strftime("%Y-%m-%d")
    l = lim.set_index(["uf", "inicio"]).limite.reindex(pd.MultiIndex.from_arrays([P.sigla, alvo])).to_numpy()
    pr = np.full(len(P), np.nan); ok = ~np.isnan(l)
    pr[ok] = prob_acima(P[[f"calibrado_{q}" for q in QUANTIS]].to_numpy()[ok], np.log1p(l[ok]))
    f["p_acima"] = np.round(pr, 3)
    gravar_csv(f.sort_values(["uf", "origem", "h"]), DESTINO / "previsao.csv")

    ler = lambda p: json.loads(pd.read_csv(p).to_json(orient="records", force_ascii=False))
    br = pd.read_csv(MARTS / "brasil_semana.csv"); br = br[br.ano.between(2014, 2025)]
    nac = br.groupby("ano").agg(notificados=("notificados", "sum"), provaveis=("provaveis", lambda x: x.sum(min_count=1))).reset_index()
    J = {
        "ufs": {k: {"nome": v[2], "regiao": v[3]} for k, v in SIGLAS.items()}, "mapa": mapa(),
        "uf_ano": ler(MARTS / "uf_ano.csv"), "municipios": ler(MARTS / "municipio_ano_top.csv"),
        "nacional": json.loads(nac.to_json(orient="records")), "qualidade": ler(AUDITORIA / "qualidade.csv"),
        "resultado": ler(AUDITORIA / "resultado_teste.csv"), "horizonte": ler(AUDITORIA / "resultado_teste_horizonte.csv"),
        "ganho": ler(AUDITORIA / "ganho_teste.csv"), "uf_teste": ler(AUDITORIA / "uf_teste.csv"),
        "alerta": ler(AUDITORIA / "alerta_teste.csv"), "decisao": ler(AUDITORIA / "decisao_teste.csv"), "calibracao": ler(AUDITORIA / "calibracao_teste.csv"), "sensibilidade": ler(AUDITORIA / "sensibilidade_teste.csv"),
        "fontes": [{"titulo": f["titulo"], "uso": f["uso"], "commit": f["commit"], "sha256": f["sha256"], "citacao": f["citacao"], "repositorio": f["repositorio"],
                    "url": f"https://github.com/{f['repositorio']}/blob/{f['commit']}/{f['caminho']}"} for f in FONTES.values()],
    }
    (DESTINO / "mapa.json").write_text(json.dumps({k: v["d"] for k, v in J["mapa"].items()}, separators=(",", ":")) + "\n", encoding="utf8")
    (DESTINO / "painel.json").write_text(json.dumps(J, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    print({p.name: p.stat().st_size for p in sorted(DESTINO.iterdir()) if p.is_file()})
