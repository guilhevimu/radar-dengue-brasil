"""Manifesto: cada arquivo publicado, seu hash, a etapa que o gerou e de onde veio."""
from __future__ import annotations
import json, platform, sys
from importlib.metadata import version
from ..nucleo.base import FONTES, RAIZ, sha256

ETAPAS = [
    ("dados/tratar", "dados/marts", ["opendengue_espacial", "opendengue_temporal", "populacao"], ["uf_semana.csv", "uf_ano.csv", "municipio_ano_top.csv", "brasil_semana.csv"]),
    ("avaliacao/alerta", "dados/marts", ["dados/marts/uf_semana.csv"], ["limite_endemico.csv"]),
    ("dados/qualidade", "dados/auditoria", ["opendengue_espacial", "opendengue_temporal", "populacao"], ["qualidade.csv"]),
    ("fluxos/estudo", "dados/auditoria", ["dados/marts/uf_semana.csv"], [f"resultado_{f}{s}.csv" for f in ("desenvolvimento", "teste") for s in ("", "_horizonte")]),
    ("avaliacao/alerta", "dados/auditoria", ["dados/marts/uf_semana.csv", "dados/marts/limite_endemico.csv"], [f"{a}_{f}.csv" for f in ("desenvolvimento", "teste") for a in ("alerta", "decisao", "calibracao")]),
    ("avaliacao/intervalos", "dados/auditoria", ["dados/marts/uf_semana.csv"], ["ganho_teste.csv", "uf_teste.csv"]),
    ("avaliacao/sensibilidade", "dados/auditoria", ["dados/marts/uf_semana.csv"], ["sensibilidade_teste.csv"]),
    ("avaliacao/sensibilidade", "dados/benchmark", ["dados/marts/uf_semana.csv"], ["referencias.csv"]),
    ("entrega/publicar", "docs/dados", ["dados/marts", "dados/auditoria", "malha"], ["semana.csv", "previsao.csv", "painel.json", "mapa.json"]),
]


def montar() -> dict:
    arq = {}
    for etapa, pasta, entradas, nomes in ETAPAS:
        for n in nomes:
            p = RAIZ / pasta / n
            arq[f"{pasta}/{n}"] = {"etapa": f"radar/{etapa}.py", "entradas": entradas, "bytes": p.stat().st_size, "sha256": sha256(p)}
    return {
        "fontes": {k: {"repositorio": f["repositorio"], "commit": f["commit"], "caminho": f["caminho"], "sha256": f["sha256"]} for k, f in FONTES.items()},
        "codigo": {str(p.relative_to(RAIZ)): sha256(p) for p in sorted([*(RAIZ / "radar").rglob("*.py"), *(RAIZ / "dengue_br").rglob("*.py"), *(RAIZ / "config").glob("*.json")])},
        "ambiente": {"python": platform.python_version(), **{b: version(b) for b in ("numpy", "pandas", "scipy", "scikit-learn")}},
        "arquivos": arq,
    }


def executar() -> None:
    (RAIZ / "manifesto.json").write_text(json.dumps(montar(), ensure_ascii=False, indent=1) + "\n", encoding="utf8"); print("manifesto gravado")


def verificar() -> None:
    a, b = json.loads((RAIZ / "manifesto.json").read_text(encoding="utf8")), montar()
    dif = [k for k in b["arquivos"] if a["arquivos"].get(k, {}).get("sha256") != b["arquivos"][k]["sha256"]] + [k for k in b["codigo"] if a["codigo"].get(k) != b["codigo"][k]]
    print("manifesto confere" if not dif else "divergem: " + ", ".join(dif)); sys.exit(bool(dif))
