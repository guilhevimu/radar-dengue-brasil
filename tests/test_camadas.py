"""A arquitetura é testada: uma camada só importa as que estão abaixo dela."""
import ast
from pathlib import Path
import radar

PERMITE = {
    "nucleo": set(), "dados": {"nucleo"}, "atributos": {"nucleo"}, "modelos": {"nucleo", "atributos"},
    "avaliacao": {"nucleo", "atributos"}, "monitoramento": {"nucleo", "atributos", "modelos", "avaliacao"},
    "entrega": {"nucleo", "dados", "avaliacao"}, "fluxos": {"nucleo", "dados", "atributos", "modelos", "avaliacao", "monitoramento", "entrega"},
}


def test_dependencias_seguem_as_camadas():
    raiz = Path(radar.__file__).parent; erros = []
    for camada, pode in PERMITE.items():
        for f in (raiz / camada).glob("*.py"):
            for n in ast.walk(ast.parse(f.read_text(encoding="utf8"))):
                if isinstance(n, ast.ImportFrom) and n.level == 2:
                    alvo = (n.module or n.names[0].name).split(".")[0]
                    if alvo not in pode | {camada}:
                        erros.append(f"{camada}/{f.name} importa {alvo}")
    assert not erros, erros
