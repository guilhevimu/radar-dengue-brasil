"""A régua pública precisa dar os mesmos números do pipeline e recusar entrada ruim."""
import sys
import numpy as np
import pandas as pd
import pytest
import dengue_br as db
from radar.avaliacao import metricas
from radar.nucleo.base import AUDITORIA, RAIZ

sys.path.insert(0, str(RAIZ / "exemplos"))
import primeira_previsao as ex


def test_wis_igual_ao_do_pipeline():
    r = np.random.default_rng(3); q, y = np.sort(r.normal(size=(400, 7)), axis=1), r.normal(size=400)
    assert np.allclose(db.wis(q, y), metricas.wis(q, y))


def test_referencias_batem_com_o_resultado_publicado():
    r = db.referencias(); o = pd.read_csv(AUDITORIA / "resultado_teste.csv").set_index("modelo")
    assert len(r) == o.n["calibrado"] and not r.duplicated(["uf", "origem", "h"]).any()
    assert r.wis_radar.mean() == pytest.approx(o.wis["calibrado"], rel=1e-4)
    assert r.wis_persistencia.mean() == pytest.approx(o.wis["persistencia"], rel=1e-4)


def test_observado_e_o_caso_da_semana_alvo():
    r = db.referencias(); c = db.casos().set_index(["uf", "inicio"]).casos
    alvo = pd.to_datetime(r.origem) + pd.to_timedelta(7 * r.h, unit="D")
    assert (c.reindex(pd.MultiIndex.from_arrays([r.uf, alvo])).to_numpy() == r.observado.to_numpy()).all()


def test_exemplo_roda_e_previsao_perfeita_zera():
    p = ex.gerar(["PB"]); s = db.avaliar(p); assert s.n[0] == len(db.referencias().query("uf == 'PB'")) and s.wis[0] > 0
    r = db.referencias().query("uf == 'PB'")
    perfeita = pd.concat([r[["uf", "origem", "h"]].assign(quantil=n, casos=r.observado) for n in db.NIVEIS])
    s = db.avaliar(perfeita); assert s.wis[0] == pytest.approx(0) and s.ganho[0] == pytest.approx(1) and s.cobertura_50[0] == 1
    assert set(db.avaliar(p, por="h").h) == set(range(1, 9))


@pytest.mark.parametrize("estrago, mensagem", [
    (lambda p: p.drop(columns="quantil"), "faltam colunas"),
    (lambda p: pd.concat([p, p.head(1)]), "repetidas"),
    (lambda p: p.assign(casos=-1.0), "maior ou igual a zero"),
    (lambda p: p[p.quantil != 0.5], "faltam quantis"),
    (lambda p: p.assign(casos=1 - p.quantil), "crescer"),
    (lambda p: p.assign(origem="2015-01-04"), "nenhuma linha"),
])
def test_recusa_entrada_ruim(estrago, mensagem):
    p = pd.DataFrame([("PB", "2023-01-01", 1, n, 10 * n) for n in db.NIVEIS], columns=["uf", "origem", "h", "quantil", "casos"])
    db.conferir(p)
    with pytest.raises(ValueError, match=mensagem):
        db.avaliar(estrago(p))


def test_sigla_errada_avisa():
    with pytest.raises(ValueError, match="XX"):
        db.casos("XX")
