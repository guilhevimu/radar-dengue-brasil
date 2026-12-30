"""Saúde do sistema: coleta, dado, modelo. Cada verificação tem medida, limite e situação."""
from __future__ import annotations
import pandas as pd
from ..nucleo.base import MONITOR

L, P = MONITOR["limites"], MONITOR["previsao"]
pct = lambda x: f"{x:.1%}".replace(".", ",")


NOMES = {"persistencia": "repetir o último valor", "persistencia_sazonal": "último valor e época"}


def ganho(w: pd.Series) -> tuple[float, str]:
    """Redução do erro contra a referência que estiver melhor. Escolher a mais fraca enganaria."""
    ref = w[list(NOMES)].idxmin()
    return float(1 - w["radar"] / w[ref]), NOMES[ref]


def comparar_consolidado(s: pd.DataFrame, anterior: pd.DataFrame) -> float | None:
    """Quanto mudou, desde a rodada anterior, o total das semanas que já deviam estar estáveis."""
    if anterior.empty:
        return None
    a = anterior[anterior.doenca == "dengue"].merge(s, on=["doenca", "ibge", "inicio"], suffixes=("_a", ""))
    a = a[a.inicio <= s.inicio.max() - pd.Timedelta(days=7 * P["semanas_para_consolidar"])]
    return None if a.casos_a.sum() == 0 else float(a.casos.sum() / a.casos_a.sum() - 1)


def completude(versoes: pd.DataFrame, s: pd.DataFrame) -> pd.DataFrame:
    """Parte dos casos já registrada quando a semana tinha k semanas de idade. Mede o atraso de notificação."""
    if versoes.empty:
        return pd.DataFrame(columns=["idade", "versoes", "completude"])
    v = versoes[versoes.doenca == "dengue"].copy()
    v["idade"] = ((v.groupby("rodada").inicio.transform("max") - v.inicio).dt.days // 7)
    v = v[v.inicio <= s.inicio.max() - pd.Timedelta(days=7 * P["semanas_para_consolidar"])]
    v = v.merge(s[["doenca", "ibge", "inicio", "casos"]], on=["doenca", "ibge", "inicio"], suffixes=("_v", ""))
    g = v.groupby("idade").agg(versoes=("rodada", "nunique"), a=("casos_v", "sum"), b=("casos", "sum")).reset_index()
    g["completude"] = g.a / g.b.where(g.b > 0)
    return g[["idade", "versoes", "completude"]]


def verificar(s, falhas, pedidos: int, hoje: pd.Timestamp, mudou: float | None, retro: pd.DataFrame, notas: pd.DataFrame) -> pd.DataFrame:
    r = []
    def reg(id_, camada, regra, sit, medida, limite, acao):
        r.append(dict(id=id_, camada=camada, regra=regra, situacao=sit, medida=medida, limite=limite, acao=acao))
    ok = 1 - len(falhas) / pedidos
    reg("M01", "coleta", "Consultas respondidas", "ok" if ok >= L["cidades_respondendo_minimo"] else "alerta" if ok >= L["cidades_respondendo_critico"] else "falha",
        f"{pedidos - len(falhas)} de {pedidos}", f"mínimo de {pct(L['cidades_respondendo_minimo'])}", "Cidade que falha mantém o dado da rodada anterior")
    idades = (hoje - s.groupby("doenca").inicio.max()).dt.days; pior = idades.idxmax()
    reg("M02", "coleta", "Semana mais recente disponível", "ok" if idades.max() <= L["idade_maxima_dias"] else "alerta", f"{pior}: começou há {idades.max()} dias", f"máximo de {L['idade_maxima_dias']} dias, em cada doença", "Atraso é da fonte: conferir o site do InfoDengue")
    formato = int(falhas.erro.str.contains("FormatoInesperado").sum()) if len(falhas) else 0
    reg("M03", "dado", "Formato igual ao contrato", "ok" if not formato else "alerta", f"{formato} respostas fora do formato", "nenhuma", "Comparar as colunas com radar/dados/infodengue.py")
    d = s[s.doenca == "dengue"]; ultimas = d.groupby("ibge").inicio.max(); atr = int((ultimas < ultimas.max()).sum())
    reg("M04", "dado", "Cidades na mesma semana", "ok" if atr <= 0.05 * len(ultimas) else "alerta", f"{atr} atrasadas", "até 5% das cidades", "Ver quais cidades não atualizaram na fonte")
    if mudou is None:
        reg("M05", "dado", "Passado estável entre rodadas", "aguardando", "primeira rodada", f"variação até {pct(L['variacao_maxima_consolidado'])}", "Precisa de duas rodadas")
    else:
        reg("M05", "dado", "Passado estável entre rodadas", "ok" if abs(mudou) <= L["variacao_maxima_consolidado"] else "alerta", f"variou {pct(mudou)}", f"até {pct(L['variacao_maxima_consolidado'])}", "Revisão grande na fonte: conferir antes de comparar com meses anteriores")
    a, b = L["cobertura_80"]
    m = retro.set_index("metodo")
    c = m.c80["radar"]
    reg("M06", "modelo", "Faixa de 80% no último ano, em simulação", "ok" if a <= c <= b else "alerta", f"cobriu {pct(c)}", f"entre {pct(a)} e {pct(b)}", "Recalibrar ou alargar a janela")
    g, ref = ganho(m.wis)
    reg("M07", "modelo", "Vence a melhor regra simples, em simulação", "ok" if g > 0 else "alerta", f"erro {pct(abs(g))} {'menor' if g > 0 else 'maior'}", f"erro menor que o de {ref}", "Se perder, o painel deve preferir a regra simples")
    n = notas.origem.nunique()
    if n < P["minimo_origens"]:
        reg("M08", "modelo", "Vence a melhor regra simples, em previsões registradas", "aguardando", f"{n} de {P['minimo_origens']} semanas avaliadas", "erro menor", "Precisa de tempo: a nota sai oito semanas depois do alvo")
    else:
        w = notas.assign(t=notas.wis * notas.n).groupby("metodo")[["t", "n"]].sum(); g, ref = ganho(w.t / w.n)
        reg("M08", "modelo", "Vence a melhor regra simples, em previsões registradas", "ok" if g > 0 else "alerta", f"erro {pct(abs(g))} {'menor' if g > 0 else 'maior'}", f"erro menor que o de {ref}", "Se perder, rever o modelo")
    return pd.DataFrame(r)
