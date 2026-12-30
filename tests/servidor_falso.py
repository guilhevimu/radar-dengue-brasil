"""Imita a API do InfoDengue com dados do OpenDengue, para ensaiar o fluxo ao vivo sem internet.

    python tests/servidor_falso.py 8765 2024-12-22 [falhar=2507507]
"""
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import numpy as np
import pandas as pd
from radar.dados.tratar import municipios


def tabela(ultima: str) -> dict[int, pd.DataFrame]:
    cid = pd.read_csv("config/cidades.csv").set_index("ibge"); m = municipios(); m = m[m.ibge.isin(cid.index) & (m.inicio <= ultima)]
    w = m.pivot_table(index="inicio", columns="ibge", values="casos", aggfunc="sum").reindex(columns=cid.index).fillna(0)
    w = w.reindex(pd.date_range(w.index.min(), ultima, freq="7D"), fill_value=0)
    saida = {}
    for i in cid.index:
        c = w[i]; atraso = np.ones(len(c)); atraso[-3:] = [0.9, 0.7, 0.4]
        r = (c.rolling(3).sum() + 1) / (c.shift(3).rolling(3).sum() + 1)
        saida[i] = pd.DataFrame({"data_iniSE": w.index.strftime("%Y-%m-%d"), "SE": 0, "casos_est": c.to_numpy(float), "casos": np.floor(c.to_numpy() * atraso).astype(int), "p_rt1": (r > 1).astype(float).to_numpy(),
                                 "p_inc100k": c.to_numpy() / cid["pop"][i] * 1e5, "nivel": np.select([r > 2, r > 1.3, r > 1], [4, 3, 2], 1), "Rt": r.fillna(0).to_numpy(), "pop": float(cid["pop"][i])})
    return saida


if __name__ == "__main__":
    T = tabela(sys.argv[2]); falhar = {int(a.split("=")[1]) for a in sys.argv[3:]}
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}; i = int(q["geocode"])
            if i in falhar:
                self.send_response(500); self.end_headers(); return
            d = T[i]; d = d[d.data_iniSE >= f"{q['ey_start']}-01-01"]; b = d.to_csv(index=False).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(b)
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
