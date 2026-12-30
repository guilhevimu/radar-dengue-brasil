"""O fluxo ao vivo: contrato da fonte, registro que não se reescreve e saúde do sistema."""
import numpy as np
import pandas as pd
import pytest
from radar.dados import infodengue
from radar.monitoramento import previsao_viva as pv, saude
from radar.monitoramento.situacao import situacao
from radar.nucleo.base import MONITOR

CAB = "data_iniSE,SE,casos_est,casos,p_rt1,p_inc100k,nivel,Rt,pop\n"


def serie(n=30, valor=20.0, doenca="dengue", ibge=1100205):
    ini = pd.date_range("2026-01-04", periods=n, freq="7D")
    return pd.DataFrame(dict(inicio=ini, casos=valor, casos_est=valor, rt=1.0, p_rt1=0.5, inc=1.0, nivel=1, pop=1e5, ibge=ibge, doenca=doenca))


def test_contrato_aceita_resposta_valida():
    d = infodengue.interpretar(CAB + "2026-01-11,202602,5,4,0.9,1,2,1.1,1000\n2026-01-04,202601,3,3,0.4,1,1,0.9,1000\n", 1, "dengue")
    assert list(d.casos) == [3, 4] and d.inicio.is_monotonic_increasing


@pytest.mark.parametrize("texto", ["", "erro interno", "a,b\n1,2\n", CAB, CAB + "2026-01-05,202601,3,3,0.4,1,1,0.9,1000\n", CAB + "2026-01-04,202601,3,3,0.4,1,9,0.9,1000\n", CAB + "2026-01-04,202601,3,-3,0.4,1,1,0.9,1000\n"])
def test_contrato_recusa_resposta_estranha(texto):
    with pytest.raises(infodengue.FormatoInesperado):
        infodengue.interpretar(texto, 1, "dengue")


def test_uma_cidade_fora_do_ar_nao_derruba_as_outras(monkeypatch):
    def falsa(ibge, doenca, ano):
        if ibge == 2507507: raise RuntimeError("fora do ar")
        return serie(3, ibge=ibge, doenca=doenca)
    monkeypatch.setattr(infodengue, "buscar", falsa)
    s, f = infodengue.coletar(pd.Timestamp("2026-06-01"))
    assert len(f) == len(MONITOR["fonte"]["inicio"]) and set(f.ibge) == {2507507} and s.ibge.nunique() == len(infodengue.cidades()) - 1


def test_so_avalia_alvo_consolidado():
    s = serie(30); espera = MONITOR["previsao"]["semanas_para_consolidar"]
    linha = lambda o: dict(ibge=1100205, origem=s.inicio[o].strftime("%Y-%m-%d"), h=1, metodo="radar", **{c: 20.0 for c in pv.COLS})
    n = pv.avaliar_registros(pd.DataFrame([linha(29 - espera - 1), linha(29 - espera), linha(28)]), s)
    assert list(n.origem) == [s.inicio[29 - espera - 1].strftime("%Y-%m-%d")] and n.wis[0] == pytest.approx(0) and n.c80[0] == 1


def test_completude_mede_o_atraso():
    s = serie(30); v = s[s.inicio <= s.inicio[15]].tail(4).assign(rodada="2026-05-01"); v["casos"] = [20, 20, 10, 5]
    c = saude.completude(v, s).set_index("idade").completude
    assert c[0] == 0.25 and c[1] == 0.5 and c[3] == 1


def test_situacao_compara_quatro_com_quatro():
    s = serie(8); s["casos_est"] = [10.0] * 4 + [15.0] * 4
    d = situacao(s, infodengue.cidades()); assert d.variacao[0] == pytest.approx(0.5) and d.casos4[0] == 60


def test_saude_avisa_quando_perde_da_regra_simples():
    s = serie(30); retro = pd.DataFrame(dict(metodo=pv.METODOS, n=9, wis=[0.5, 0.4, 0.6], c80=[0.5, 0.8, 0.8])); f = pd.DataFrame(columns=["ibge", "doenca", "erro"])
    q = saude.verificar(s, f, 10, s.inicio.max() + pd.Timedelta(days=40), 0.3, retro, pd.DataFrame(columns=["origem"])).set_index("id").situacao
    assert q["M01"] == "ok" and (q[["M02", "M05", "M06", "M07"]] == "alerta").all() and q["M08"] == "aguardando"


def test_saude_ve_doenca_que_parou_de_atualizar():
    """Aconteceu de verdade com zika: dengue em dia, a outra doença parada havia quase três anos."""
    s = pd.concat([serie(30), serie(10, doenca="chikungunya")]); retro = pd.DataFrame(dict(metodo=pv.METODOS, n=9, wis=[0.3, 0.4, 0.6], c80=[0.8] * 3))
    q = saude.verificar(s, pd.DataFrame(columns=["ibge", "doenca", "erro"]), 10, s.inicio.max() + pd.Timedelta(days=14), None, retro, pd.DataFrame(columns=["origem"])).set_index("id")
    assert q.situacao["M02"] == "alerta" and "chikungunya" in q.medida["M02"]


def test_ganho_compara_com_a_melhor_referencia():
    g, nome = saude.ganho(pd.Series({"radar": 0.18, "persistencia": 0.20, "persistencia_sazonal": 0.24}))
    assert g == pytest.approx(0.1) and nome == "repetir o último valor"


def test_limite_robusto_resiste_a_semana_sem_registro():
    from radar.avaliacao.alerta import limite_endemico
    d = pd.DataFrame([("X", f"{a}-{s:02d}", a, s, 200.0 + 10 * (a % 3)) for a in range(2020, 2026) for s in range(1, 53)], columns=["uf", "inicio", "ano", "se", "casos"])
    f = d.copy(); f.loc[(f.ano == 2021) & f.se.between(30, 32), "casos"] = 2.0
    alvo = lambda x, r: limite_endemico(x, robusto=r).query("inicio == '2025-31'").limite.iloc[0]
    assert alvo(f, False) > 3 * alvo(d, False) and alvo(f, True) == pytest.approx(alvo(d, True), rel=0.15)
