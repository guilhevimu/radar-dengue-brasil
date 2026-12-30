"""Contratos de qualidade. 'falha' interrompe o pipeline; 'alerta' segue e aparece no painel."""
from __future__ import annotations
import pandas as pd
from ..nucleo.base import AUDITORIA, ES_SEM_DADO_DESDE, FONTES, MARTS, UFS, gravar_csv, sha256
from .baixar import caminho
from .tratar import ler_brasil, municipios, populacao

# Painel de Monitoramento de Arboviroses, Ministério da Saúde, até 28/12/2024,
# conforme noticiado pela Agência Brasil em 03/01/2025.
REFERENCIA_2024 = 6_484_890


def verificar() -> pd.DataFrame:
    r = []
    def reg(id_, regra, situacao, medida, detalhe):
        r.append(dict(id=id_, regra=regra, situacao=situacao, medida=medida, detalhe=detalhe))
    def exige(id_, regra, ok, medida, detalhe):
        reg(id_, regra, "ok" if ok else "falha", medida, detalhe)

    difs = [k for k, f in FONTES.items() if sha256(caminho(k)) != f["sha256"]]
    exige("Q01", "Arquivos de origem idênticos aos registrados", not difs, f"{len(FONTES) - len(difs)} de {len(FONTES)}", "SHA-256 de cada arquivo comparado ao valor fixado no repositório")
    m, pop = municipios(), populacao()
    dup = int(m.duplicated(["ibge", "inicio"]).sum())
    exige("Q02", "Um só registro por município e semana", dup == 0, f"{dup} duplicados", f"{len(m)} registros verificados")
    ruins = int((m.dengue_total.isna() | (m.dengue_total < 0) | (m.dengue_total % 1 != 0)).sum())
    exige("Q03", "Contagens inteiras, sem negativo ou vazio", ruins == 0, f"{ruins} inválidos", "Coluna dengue_total")
    fora = int(((m.inicio.dt.dayofweek != 6) | ((m.fim - m.inicio).dt.days != 6)).sum())
    exige("Q04", "Semanas de domingo a sábado", fora == 0, f"{fora} fora do padrão", "Início no domingo e sete dias de duração")
    sem = pd.Series(sorted(m.inicio.unique())); buracos = int((sem.diff().dropna().dt.days != 7).sum())
    exige("Q05", "Calendário semanal sem buracos", buracos == 0, f"{len(sem)} semanas seguidas", f"De {sem.iloc[0]:%d/%m/%Y} a {sem.iloc[-1] + pd.Timedelta(days=6):%d/%m/%Y}")
    cod = m.adm_1_name.map(lambda n: UFS[n][1]); inc = int((cod != m.ibge // 100_000).sum())
    exige("Q06", "Código do IBGE coerente com o estado", inc == 0, f"{inc} divergentes", "Dois primeiros dígitos do código contra o nome do estado")
    sem_pop = m[~m.ibge.isin(pop.ibge)]; prop = sem_pop.casos.sum() / m.casos.sum()
    exige("Q07", "Município encontrado na base de população", prop < 0.001, f"{sem_pop.ibge.nunique()} sem par", f"{int(sem_pop.casos.sum())} casos ficariam sem denominador")

    us = pd.read_csv(MARTS / "uf_semana.csv"); br = pd.read_csv(MARTS / "brasil_semana.csv")
    es = m[(m.uf == "ES")]
    reg("Q08", "Todos os estados presentes em todo o período", "alerta", f"ES ausente desde {ES_SEM_DADO_DESDE}", f"Base tem {int(es[es.ano == 2019].casos.sum())} casos do ES em 2019 e {int(es[es.ano >= 2021].casos.sum())} depois de 2020. O estado passou a usar sistema próprio; aqui fica sem dado, nunca zero")
    tot = us[us.ano == 2024].casos.sum(); d = tot / REFERENCIA_2024 - 1
    exige("Q09", "Total de 2024 próximo do publicado pelo Ministério da Saúde", abs(d) < 0.05, f"{d:+.1%}".replace(".", ","), f"{int(tot)} casos aqui contra {REFERENCIA_2024} prováveis no painel oficial, até 28/12/2024. A base não inclui o ES")
    a = br[br.ano == 2024]; raz = a.provaveis.sum() / a.notificados.sum()
    reg("Q10", "As duas séries nacionais medem a mesma coisa", "alerta", f"{raz:.0%} em 2024", "A série nacional conta casos notificados e a municipal conta casos prováveis. Nunca são somadas nem comparadas diretamente")
    z = m.groupby("ano").casos.apply(lambda x: (x == 0).mean()); mudou = int(z[z.eq(0)].index.min())
    reg("Q11", "Zeros registrados do mesmo jeito em todo o período", "alerta", f"mudou em {mudou}", "A partir desse ano a fonte omite semanas sem caso. O pipeline trata a ausência como zero")
    s = us.groupby("inicio").casos.sum(); q = s.iloc[-1] / s.iloc[-2] - 1
    reg("Q12", "Últimas semanas completas", "alerta" if q < -0.25 else "ok", f"{q:+.0%} na última", "Queda na semana final pode ser atraso de registro e festas de fim de ano")
    return pd.DataFrame(r)


def executar() -> None:
    q = verificar()
    gravar_csv(q, AUDITORIA / "qualidade.csv")
    print(q[["id", "situacao", "medida"]].to_string(index=False))
    if (q.situacao == "falha").any():
        raise SystemExit("contrato de qualidade violado")
