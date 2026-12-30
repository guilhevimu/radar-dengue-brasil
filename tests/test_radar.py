"""Testes do método. Não dependem do download: usam os marts versionados e dados sintéticos."""
import numpy as np
import pandas as pd
import pytest
from radar.atributos import series
from radar.avaliacao import alerta, intervalos, metricas
from radar.modelos import quantilico
from radar.nucleo.base import MARTS, QUANTIS, RAIZ, AUDITORIA
from radar.dados.tratar import semana_epidemiologica

pytestmark = pytest.mark.filterwarnings("ignore::RuntimeWarning")


def test_semana_epidemiologica_datas_conhecidas():
    a, s = semana_epidemiologica(pd.Series(pd.to_datetime(["2013-12-29", "2020-12-27", "2021-01-03", "2023-12-31"])))
    assert list(zip(a, s)) == [(2014, 1), (2020, 53), (2021, 1), (2024, 1)]


def test_wis_igual_a_perda_quantilica():
    r = np.random.default_rng(1); q = np.sort(r.normal(size=(500, 7)), axis=1); y = r.normal(size=500); t = np.array(QUANTIS)
    perda = 2 * np.where(y[:, None] >= q, t * (y[:, None] - q), (1 - t) * (q - y[:, None])).mean(1)
    assert np.allclose(metricas.wis(q, y), perda)


def test_variaveis_nao_enxergam_o_futuro():
    """Troca todo valor depois da origem por lixo; as variáveis da origem têm de ficar iguais."""
    y, _, cal, lp = series.matriz(); y, cal = y.iloc[:260], cal.iloc[:260]; t = 200
    z = y.copy(); z.iloc[t + 1:] = 99.0
    A, B = series.variaveis(y, cal, lp), series.variaveis(z, cal, lp)
    cols = [c for c in A if c != "y1"]
    pd.testing.assert_frame_equal(A.loc[A.t <= t, cols], B.loc[B.t <= t, cols])


def test_treino_so_usa_alvos_ja_observados(monkeypatch):
    y, _, cal, lp = series.matriz(); y, cal = y.iloc[:200], cal.iloc[:200]
    visto = {}
    class Falso:
        def __init__(self, **k): pass
        def fit(self, A, b): visto["n"], visto["max"] = len(b), np.nanmax(np.abs(b)); return self
    monkeypatch.setattr(quantilico, "HistGradientBoostingRegressor", Falso)
    y.iloc[151:] = 1e6
    quantilico.ajustar(series.variaveis(y, cal, lp), corte=150)
    assert visto["n"] > 0 and visto["max"] < 1e3


def test_calibracao_nao_usa_erro_futuro():
    P = pd.read_pickle(p) if (p := RAIZ / "dados" / "brutos" / "previsoes_teste.pkl").exists() else pytest.skip("requer `python -m radar prever`")
    P = P[P.t < P.t.min() + 70].reset_index(drop=True); c = [f"modelo_{q}" for q in quantilico.Q]; corte = P.t.min() + 60
    R = P.copy(); R.loc[R.t + R.h > corte, "y1"] = 99.0
    a, b = quantilico.calibrar(P, c), quantilico.calibrar(R, c); m = (P.t <= corte).to_numpy()
    assert np.array_equal(a[m], b[m])


def test_limite_endemico_so_usa_anos_anteriores():
    us = pd.read_csv(MARTS / "uf_semana.csv"); us = us[us.uf == "PB"]; z = us.copy(); z.loc[z.ano >= 2020, "casos"] = 1e6
    a, b = alerta.limite_endemico(us), alerta.limite_endemico(z); m = (us.ano <= 2020).to_numpy()
    pd.testing.assert_frame_equal(a[m], b[m])


def test_probabilidade_acima():
    q = np.array([alerta.Z]); assert alerta.prob_acima(q, np.array([0.0]))[0] == pytest.approx(0.5, abs=1e-4)
    p = [alerta.prob_acima(q, np.array([l]))[0] for l in (-4, -1, 0, 1, 4)]
    assert p == sorted(p, reverse=True) and 0 <= p[-1] < 0.001


def test_reducao_nula_quando_modelos_sao_iguais():
    d = pd.DataFrame({"t": np.repeat(np.arange(60), 2), "modelo": ["calibrado", "persistencia"] * 60, "wis": np.repeat(np.arange(1, 61), 2)})
    assert intervalos.reducao(d) == (0, 0, 0)


def test_espirito_santo_fica_sem_dado_e_nao_zero():
    us = pd.read_csv(MARTS / "uf_semana.csv"); es = us[(us.uf == "ES") & (us.ano >= 2020)]
    assert len(es) > 200 and es.casos.isna().all()


def test_totais_do_painel_batem_com_o_mart():
    us, ua = pd.read_csv(MARTS / "uf_semana.csv"), pd.read_csv(MARTS / "uf_ano.csv")
    assert us.casos.sum() == ua.casos.sum()
    a = us.groupby(["uf", "ano"]).casos.sum(min_count=1); b = ua.set_index(["uf", "ano"]).casos
    assert (a.dropna() == b.dropna()).all() and int(b["SP", 2024]) == 2_179_498


def test_contratos_sem_falha():
    assert (pd.read_csv(AUDITORIA / "qualidade.csv").situacao != "falha").all()


def test_calculadora_usa_os_acertos_da_auditoria():
    d = pd.read_csv(AUDITORIA / "alerta_teste.csv").query("recorte == 'abaixo_do_limite'").set_index("metodo"); h = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")
    c = [f"{round(d.vpp[m] * d.alertas[m])}/{d.alertas[m]}" for m in ("modelo", "persistencia")]
    assert f"ACERTO=[{c[0]},{c[1]}]" in h and round(d.sensibilidade["modelo"] * d.eventos["modelo"]) == 58
