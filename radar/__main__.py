"""python -m radar <etapa>. `tudo` refaz o estudo; `verificar` confere os hashes; `monitorar` atualiza o painel ao vivo."""
import sys, warnings
from .avaliacao import alerta, intervalos, sensibilidade
from .dados import baixar, qualidade, tratar
from .entrega import manifesto, publicar
from .fluxos import estudo

warnings.filterwarnings("ignore", category=RuntimeWarning)  # médias de fatias vazias do ES depois de 2020
ESTUDO = {
    "baixar": baixar.executar, "tratar": tratar.executar, "qualidade": qualidade.executar,
    "prever": lambda: [estudo.executar(f) for f in estudo.FASES],
    "alertar": lambda: [alerta.executar(f) for f in estudo.FASES],
    "avaliar": intervalos.executar, "sensibilidade": sensibilidade.executar, "publicar": publicar.executar, "manifesto": manifesto.executar,
}


def monitorar() -> None:
    from .fluxos import monitor
    monitor.executar()


AVULSAS = {"verificar": manifesto.verificar, "monitorar": monitorar}
if __name__ == "__main__":
    alvo = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    if alvo != "tudo" and alvo not in ESTUDO | AVULSAS:
        raise SystemExit("etapas: tudo, " + ", ".join(ESTUDO | AVULSAS))
    for nome in (ESTUDO if alvo == "tudo" else [alvo]):
        print(f"== {nome}", flush=True); (ESTUDO | AVULSAS)[nome]()
