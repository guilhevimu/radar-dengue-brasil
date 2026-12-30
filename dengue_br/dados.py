"""Acesso aos dados. Usa a cópia local do repositório, se houver; senão baixa do GitHub e confere o hash."""
from __future__ import annotations
import hashlib, io, json, urllib.request
from functools import lru_cache
from pathlib import Path
import pandas as pd

RAMO = "main"
FONTE = f"https://raw.githubusercontent.com/guilhevimu/radar-dengue-brasil/{RAMO}"
LOCAL = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=None)
def _bytes(caminho: str) -> bytes:
    if (LOCAL / "manifesto.json").exists() and (LOCAL / caminho).exists():
        return (LOCAL / caminho).read_bytes()
    with urllib.request.urlopen(f"{FONTE}/{caminho}", timeout=60) as r:
        return r.read()


def _csv(caminho: str) -> pd.DataFrame:
    b = _bytes(caminho)
    esperado = json.loads(_bytes("manifesto.json"))["arquivos"][caminho]["sha256"]
    if hashlib.sha256(b).hexdigest() != esperado:
        raise ValueError(f"{caminho}: conteúdo difere do hash no manifesto")
    return pd.read_csv(io.BytesIO(b))


def casos(uf: str | list[str] | None = None) -> pd.DataFrame:
    """Casos prováveis por estado e semana, 2014 a 2024, com taxa, valor esperado e limite endêmico.

    Espírito Santo vem vazio (NaN) desde 2020: a fonte não tem o dado, e zero seria falso.
    """
    d = _csv("dados/marts/uf_semana.csv").merge(_csv("dados/marts/limite_endemico.csv"), on=["uf", "inicio"], how="left")
    d["inicio"] = pd.to_datetime(d["inicio"])
    if uf is not None:
        pedidos = [uf] if isinstance(uf, str) else list(uf)
        if fora := set(pedidos) - set(d.uf):
            raise ValueError(f"sigla desconhecida: {', '.join(sorted(fora))}")
        d = d[d.uf.isin(pedidos)]
    return d.reset_index(drop=True)


def referencias() -> pd.DataFrame:
    """Valor observado e erro (WIS) das regras de referência em cada previsão do teste, 2022 a 2024."""
    return _csv("dados/benchmark/referencias.csv")
