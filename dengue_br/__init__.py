"""Dados de dengue por estado prontos para uso e régua comum para comparar previsões.

    import dengue_br as db
    casos = db.casos("PB")
    placar = db.avaliar(minha_previsao)
"""
from .dados import FONTE, casos, referencias
from .regua import NIVEIS, avaliar, conferir, perda_quantilica, wis

__version__ = "1.1.0"
__all__ = ["casos", "referencias", "avaliar", "conferir", "wis", "perda_quantilica", "NIVEIS", "FONTE"]
