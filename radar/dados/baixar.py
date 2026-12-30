"""Baixa cada fonte no commit fixado e recusa qualquer arquivo com hash diferente."""
from __future__ import annotations
import urllib.request
from ..nucleo.base import BRUTOS, FONTES, sha256


def url(f: dict) -> str:
    return f"https://raw.githubusercontent.com/{f['repositorio']}/{f['commit']}/{f['caminho']}"


def caminho(chave: str):
    return BRUTOS / f"{chave}{'.' + FONTES[chave]['caminho'].rsplit('.', 1)[1]}"


def executar() -> None:
    BRUTOS.mkdir(parents=True, exist_ok=True)
    for chave, f in FONTES.items():
        destino = caminho(chave)
        if not destino.exists():
            parcial = destino.with_suffix(".parcial")
            urllib.request.urlretrieve(url(f), parcial)
            parcial.rename(destino)
        obtido = sha256(destino)
        if obtido != f["sha256"]:
            raise SystemExit(f"{chave}: hash {obtido} difere do registrado {f['sha256']}")
        print(f"ok {chave} {obtido[:12]}")
