"""Coleta ao vivo na API pública do InfoDengue, com contrato de formato e novas tentativas."""
from __future__ import annotations
import io, os, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
from ..nucleo.base import MONITOR, RAIZ

F = MONITOR["fonte"]
OBRIGATORIAS = {"data_iniSE", "SE", "casos", "casos_est", "p_rt1", "p_inc100k", "nivel", "Rt", "pop"}
NOMES = {"data_iniSE": "inicio", "SE": "semana", "p_inc100k": "inc", "Rt": "rt"}
AGENTE = "radar-dengue-brasil (+https://github.com/guilhevimu/radar-dengue-brasil)"


class FormatoInesperado(ValueError):
    pass


def cidades() -> pd.DataFrame:
    return pd.read_csv(RAIZ / "config" / "cidades.csv")


def endereco(ibge: int, doenca: str, ano_fim: int) -> str:
    base = os.environ.get("RADAR_FONTE_URL", F["url"])
    return base + "?" + urllib.parse.urlencode(dict(geocode=ibge, disease=doenca, format="csv", ew_start=1, ew_end=53, ey_start=F["inicio"][doenca], ey_end=ano_fim))


def interpretar(texto: str, ibge: int, doenca: str) -> pd.DataFrame:
    """Confere o contrato e devolve só o que o projeto usa."""
    try:
        d = pd.read_csv(io.StringIO(texto))
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise FormatoInesperado(f"resposta ilegível: {e}") from e
    if falta := OBRIGATORIAS - set(d.columns):
        raise FormatoInesperado(f"faltam colunas {sorted(falta)}")
    d = d.rename(columns=NOMES)[["inicio", "semana", "casos", "casos_est", "rt", "p_rt1", "inc", "nivel", "pop"]].copy()
    d["inicio"] = pd.to_datetime(d.inicio)
    if d.empty or d.inicio.duplicated().any() or (d.inicio.dt.dayofweek != 6).any():
        raise FormatoInesperado("semanas vazias, repetidas ou fora do domingo")
    if not d.nivel.isin([1, 2, 3, 4]).all() or (d.casos.dropna() < 0).any() or (d.casos_est.dropna() < 0).any():
        raise FormatoInesperado("nível ou contagem fora do domínio")
    return d.sort_values("inicio").assign(ibge=ibge, doenca=doenca).reset_index(drop=True)


def buscar(ibge: int, doenca: str, ano_fim: int) -> pd.DataFrame:
    erro = None
    for i in range(F["tentativas"]):
        if i:
            time.sleep(F["espera_segundos"] * 2 ** (i - 1))
        try:
            pedido = urllib.request.Request(endereco(ibge, doenca, ano_fim), headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(pedido, timeout=F["tempo_limite_segundos"]) as r:
                return interpretar(r.read().decode("utf8"), ibge, doenca)
        except (urllib.error.URLError, TimeoutError, ConnectionError, FormatoInesperado) as e:
            erro = e
    raise RuntimeError(f"{type(erro).__name__}: {str(erro)[:140]}")


def coletar(hoje: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Todas as cidades e doenças. Uma falha não derruba as outras: volta na lista de falhas."""
    def uma(p):
        try:
            return p, buscar(*p, hoje.year), None
        except RuntimeError as e:
            return p, None, str(e)
    pedidos = [(int(i), d) for d in F["inicio"] for i in cidades().ibge]
    with ThreadPoolExecutor(F["paralelo"]) as ex:
        r = list(ex.map(uma, pedidos))
    boas = [d for _, d, _ in r if d is not None]
    falhas = pd.DataFrame([(p[0], p[1], e) for p, d, e in r if d is None], columns=["ibge", "doenca", "erro"])
    return (pd.concat(boas, ignore_index=True) if boas else pd.DataFrame()), falhas
