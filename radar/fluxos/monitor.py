"""Fluxo ao vivo: coletar, resumir, prever, registrar, avaliar e vigiar. Roda sozinho duas vezes por semana."""
from __future__ import annotations
import gzip, json, os, time
import pandas as pd
from ..dados import infodengue
from ..monitoramento import previsao_viva, saude
from ..monitoramento.situacao import situacao
from ..nucleo.base import AO_VIVO, MONITOR, SIGLAS, gravar_csv

COLUNAS = ["ibge", "inicio", "casos", "casos_est", "rt", "p_rt1", "inc", "nivel"]


def _ler(caminho) -> pd.DataFrame:
    return pd.read_csv(caminho, parse_dates=["inicio"]) if caminho.exists() else pd.DataFrame()


def _anterior() -> pd.DataFrame:
    p = [_ler(AO_VIVO / f"serie_{d}.csv").assign(doenca=d) for d in MONITOR["fonte"]["inicio"]]
    return pd.concat(p, ignore_index=True) if any(len(x) for x in p) else pd.DataFrame()


def _versoes() -> pd.DataFrame:
    p = [pd.read_csv(f, parse_dates=["inicio"]).assign(rodada=f.name[:10]) for f in sorted((AO_VIVO / "versoes").glob("*.csv.gz"))]
    return pd.concat(p, ignore_index=True) if p else pd.DataFrame()


def _registros() -> pd.DataFrame:
    p = [pd.read_csv(f) for f in sorted((AO_VIVO / "previsoes").glob("*.csv"))]
    return pd.concat(p, ignore_index=True) if p else pd.DataFrame()


def executar() -> None:
    inicio = time.time(); agora = pd.Timestamp(os.environ.get("RADAR_AGORA", pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%S")))
    AO_VIVO.mkdir(parents=True, exist_ok=True)
    cid = infodengue.cidades(); pedidos = len(cid) * len(MONITOR["fonte"]["inicio"])
    s, falhas = infodengue.coletar(agora); coleta = time.time() - inicio
    print(f"coleta: {pedidos - len(falhas)} de {pedidos} em {coleta:.0f} s"); print(falhas.head(5).to_string() if len(falhas) else "sem falhas")
    if len(falhas) > (1 - MONITOR["limites"]["cidades_respondendo_critico"]) * pedidos:
        raise SystemExit("coleta abaixo do mínimo: nada foi alterado, e o painel mostra a data da última rodada boa")
    ant = _anterior(); mudou = saude.comparar_consolidado(s, ant)
    if len(falhas) and len(ant):  # quem falhou mantém o que tinha
        s = pd.concat([s, ant.merge(falhas[["ibge", "doenca"]], on=["ibge", "doenca"])], ignore_index=True)

    sit = situacao(s, cid)
    F, retro, lim = previsao_viva.prever(s, cid)
    origem = F.origem.iloc[0]; reg = AO_VIVO / "previsoes" / f"{origem}.csv"
    if not reg.exists():  # previsão registrada não se reescreve
        gravar_csv(F.assign(registrada_em=agora.strftime("%Y-%m-%dT%H:%MZ")), reg)
    notas = previsao_viva.avaliar_registros(_registros(), s); gravar_csv(notas, AO_VIVO / "desempenho.csv")

    n = MONITOR["painel"]["semanas"]; corte = s.inicio.max() - pd.Timedelta(days=7 * (n - 1))
    for d, g in s[s.inicio >= corte].groupby("doenca"):
        g = g.sort_values(["ibge", "inicio"]).assign(inicio=lambda x: x.inicio.dt.strftime("%Y-%m-%d"), casos_est=lambda x: x.casos_est.round(1), rt=lambda x: x.rt.round(2), p_rt1=lambda x: x.p_rt1.round(3), inc=lambda x: x.inc.round(2))
        gravar_csv(g[COLUNAS], AO_VIVO / f"serie_{d}.csv")
    v = s[s.inicio > s.inicio.max() - pd.Timedelta(days=7 * MONITOR["painel"]["semanas_por_versao"])].sort_values(["doenca", "ibge", "inicio"])
    (AO_VIVO / "versoes").mkdir(exist_ok=True)
    texto = v.assign(inicio=v.inicio.dt.strftime("%Y-%m-%d"), casos_est=v.casos_est.round(1))[["doenca", "ibge", "inicio", "casos", "casos_est"]].to_csv(index=False, lineterminator="\n")
    (AO_VIVO / "versoes" / f"{agora:%Y-%m-%d}.csv.gz").write_bytes(gzip.compress(texto.encode(), mtime=0))

    checks = saude.verificar(s, falhas, pedidos, agora, mudou, retro, notas)
    comp = saude.completude(_versoes(), s)
    lim = lim[lim.inicio >= corte].assign(inicio=lambda x: x.inicio.dt.strftime("%Y-%m-%d"), esperado=lambda x: x.esperado.round(1), limite=lambda x: x.limite.round(1))
    gravar_csv(lim[["ibge", "inicio", "esperado", "limite"]].sort_values(["ibge", "inicio"]), AO_VIVO / "limite_dengue.csv")
    p4 = F[(F.metodo == "radar")].pivot(index="ibge", columns="h", values="q0.5")
    sit = sit.merge(F[F.p_acima.notna()][["ibge", "p_acima"]].assign(doenca="dengue"), on=["doenca", "ibge"], how="left")
    sit = sit.merge(p4.sum(axis=1).rename("previsto4").reset_index().assign(doenca="dengue"), on=["doenca", "ibge"], how="left")

    log = AO_VIVO / "execucoes.csv"; hist = pd.read_csv(log) if log.exists() else pd.DataFrame()
    ult = s[s.doenca == "dengue"].inicio.max()
    linha = dict(rodada=agora.strftime("%Y-%m-%dT%H:%MZ"), versao=os.environ.get("GITHUB_SHA", "local")[:7], consultas=pedidos, falhas=len(falhas), ultima_semana=ult.strftime("%Y-%m-%d"),
                 origem_previsao=origem, segundos=round(time.time() - inicio), ok=int((checks.situacao == "ok").sum()), alertas=int((checks.situacao == "alerta").sum()), falhas_criticas=int((checks.situacao == "falha").sum()))
    hist = pd.concat([hist, pd.DataFrame([linha])], ignore_index=True); gravar_csv(hist, log)

    j = lambda d: json.loads(d.to_json(orient="records", force_ascii=False, double_precision=4))
    J = {"rodada": linha, "fonte": MONITOR["fonte"]["nome"], "limites": MONITOR["limites"], "situacao": j(sit.drop(columns=["capital"])), "verificacoes": j(checks),
         "retroativo": j(retro), "desempenho": j(notas), "completude": j(comp), "execucoes": j(hist.tail(30)), "falhas": j(falhas), "ufs": {k: v[2] for k, v in SIGLAS.items()}}
    (AO_VIVO / "atual.json").write_text(json.dumps(J, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    print(checks[["id", "situacao", "medida"]].to_string(index=False)); print(retro.round(4).to_string(index=False)); print({p.name: p.stat().st_size for p in AO_VIVO.iterdir() if p.is_file()})
