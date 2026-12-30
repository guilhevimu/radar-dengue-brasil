"""Caminhos, constantes e utilidades comuns."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
BRUTOS = RAIZ / "dados" / "brutos"
MARTS = RAIZ / "dados" / "marts"
AUDITORIA = RAIZ / "dados" / "auditoria"
FONTES = json.loads((RAIZ / "config" / "fontes.json").read_text(encoding="utf8"))

MONITOR = json.loads((RAIZ / "config" / "monitor.json").read_text(encoding="utf8"))
AO_VIVO = RAIZ / "docs" / "dados" / "monitor"
MODELO = json.loads((RAIZ / "config" / "modelo.json").read_text(encoding="utf8"))

QUANTIS = tuple(MODELO["quantis"])
HORIZONTES = tuple(MODELO["horizontes"])
SEMENTE = MODELO["semente"]
# Espírito Santo adotou sistema próprio (e-SUS VS) em 2020 e sai da base.
ES_SEM_DADO_DESDE = 2020

UFS = {  # nome na base: (sigla, código IBGE, nome, região)
    "RONDONIA": ("RO", 11, "Rondônia", "Norte"), "ACRE": ("AC", 12, "Acre", "Norte"),
    "AMAZONAS": ("AM", 13, "Amazonas", "Norte"), "RORAIMA": ("RR", 14, "Roraima", "Norte"),
    "PARA": ("PA", 15, "Pará", "Norte"), "AMAPA": ("AP", 16, "Amapá", "Norte"),
    "TOCANTINS": ("TO", 17, "Tocantins", "Norte"), "MARANHAO": ("MA", 21, "Maranhão", "Nordeste"),
    "PIAUI": ("PI", 22, "Piauí", "Nordeste"), "CEARA": ("CE", 23, "Ceará", "Nordeste"),
    "RIO GRANDE DO NORTE": ("RN", 24, "Rio Grande do Norte", "Nordeste"),
    "PARAIBA": ("PB", 25, "Paraíba", "Nordeste"), "PERNAMBUCO": ("PE", 26, "Pernambuco", "Nordeste"),
    "ALAGOAS": ("AL", 27, "Alagoas", "Nordeste"), "SERGIPE": ("SE", 28, "Sergipe", "Nordeste"),
    "BAHIA": ("BA", 29, "Bahia", "Nordeste"), "MINAS GERAIS": ("MG", 31, "Minas Gerais", "Sudeste"),
    "ESPIRITO SANTO": ("ES", 32, "Espírito Santo", "Sudeste"),
    "RIO DE JANEIRO": ("RJ", 33, "Rio de Janeiro", "Sudeste"), "SAO PAULO": ("SP", 35, "São Paulo", "Sudeste"),
    "PARANA": ("PR", 41, "Paraná", "Sul"), "SANTA CATARINA": ("SC", 42, "Santa Catarina", "Sul"),
    "RIO GRANDE DO SUL": ("RS", 43, "Rio Grande do Sul", "Sul"),
    "MATO GROSSO DO SUL": ("MS", 50, "Mato Grosso do Sul", "Centro-Oeste"),
    "MATO GROSSO": ("MT", 51, "Mato Grosso", "Centro-Oeste"), "GOIAS": ("GO", 52, "Goiás", "Centro-Oeste"),
    "DISTRITO FEDERAL": ("DF", 53, "Distrito Federal", "Centro-Oeste"),
}
SIGLAS = {v[0]: v for v in UFS.values()}


def semana_epidemiologica(inicio: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Semana de domingo a sábado; pertence ao ano que contém a quarta-feira."""
    quarta = inicio + pd.Timedelta(days=3)
    return quarta.dt.year, (quarta.dt.dayofyear - 1) // 7 + 1


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def gravar_csv(df, caminho: Path) -> None:
    """CSV com formato fixo, para que a mesma entrada gere o mesmo hash."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    df = df.copy()
    for c in df.select_dtypes("float"):  # contagens saem inteiras: %.6g arredondaria a partir de 1 milhão
        if (df[c].dropna() % 1 == 0).all():
            df[c] = df[c].astype("Int64")
    df.to_csv(caminho, index=False, float_format="%.6g", lineterminator="\n")
