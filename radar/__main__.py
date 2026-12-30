"""python -m radar <etapa>. `tudo` refaz do arquivo bruto ao painel; `verificar` confere os hashes."""
import sys, warnings
from . import alerta, avaliacao, baixar, manifesto, previsao, publicar, qualidade, sensibilidade, tratar

warnings.filterwarnings("ignore", category=RuntimeWarning)  # médias de fatias vazias do ES depois de 2020
ETAPAS = {
    "baixar": baixar.executar, "tratar": tratar.executar, "qualidade": qualidade.executar,
    "prever": lambda: [previsao.executar(f) for f in ("desenvolvimento", "teste")],
    "alertar": lambda: [alerta.executar(f) for f in ("desenvolvimento", "teste")],
    "avaliar": avaliacao.executar, "sensibilidade": sensibilidade.executar, "publicar": publicar.executar, "manifesto": manifesto.executar, "verificar": manifesto.verificar,
}
if __name__ == "__main__":
    alvo = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    if alvo != "tudo" and alvo not in ETAPAS:
        raise SystemExit("etapas: tudo, " + ", ".join(ETAPAS))
    for nome in ([k for k in ETAPAS if k != "verificar"] if alvo == "tudo" else [alvo]):
        print(f"== {nome}", flush=True); ETAPAS[nome]()
