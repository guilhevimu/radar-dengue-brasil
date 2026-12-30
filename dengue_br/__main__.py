"""python -m dengue_br avaliar previsao.csv [--por h|uf|ano]"""
import argparse
import pandas as pd
from . import avaliar


def principal() -> None:
    a = argparse.ArgumentParser(prog="dengue_br"); s = a.add_subparsers(dest="acao", required=True)
    v = s.add_parser("avaliar", help="compara um CSV de previsões com as referências"); v.add_argument("arquivo"); v.add_argument("--por", choices=["h", "uf", "ano"])
    x = a.parse_args()
    try:
        r = avaliar(pd.read_csv(x.arquivo), por=x.por)
    except (ValueError, FileNotFoundError) as e:
        raise SystemExit(f"erro: {e}")
    print(r.round(3).to_string(index=False, na_rep=""))


if __name__ == "__main__":
    principal()
