# Radar Dengue Brasil

Painel e modelo de previsão da dengue nos estados brasileiros, feitos só com dados públicos e auditáveis do arquivo bruto ao gráfico.

- **Painel:** https://guilhevimu.github.io/radar-dengue-brasil/ (código em `docs/index.html`)
- **Dados:** 1,9 milhão de registros por município e semana, de 2014 a 2024 (OpenDengue V1.4)
- **Previsão:** 1 a 8 semanas à frente, por estado, com faixas de incerteza

## Resultado no teste (2022 a 2024)

| Comparação | Redução do erro (WIS) | IC de 95% |
|---|---|---|
| Frente a repetir a última semana | 36% | 31% a 41% |
| Frente à regra que conhece a época do ano (análise posterior) | 11% | 7% a 15% |

A faixa de 80% cobriu 79,4% dos valores observados. Em Amazonas, Amapá e Roraima não há ganho comprovado.

**Fraqueza principal:** das 189 semanas em que um estado estava abaixo do limite endêmico e passou dele quatro semanas depois, o alerta a partir de 50% de chance antecipou 31%.

## Como auditar

| Pergunta | Onde olhar |
|---|---|
| Os dados são os originais? | `config/fontes.json`: commit e SHA-256 de cada fonte. Hash diferente interrompe o processamento |
| O que há de errado na base? | `dados/auditoria/qualidade.csv`: 12 contratos, 4 com alerta |
| O teste foi olhado antes da hora? | `docs/PROTOCOLO.md` e o histórico: o modelo foi congelado no commit `994e17c`, antes do commit com o resultado |
| Há vazamento do futuro? | `tests/test_radar.py`: valores futuros são trocados por lixo e nada muda na origem |
| De onde saiu este arquivo? | `manifesto.json`: etapa, entradas, tamanho e hash de cada saída |

## Refazer

```bash
pip install -r requirements.txt   # Python 3.13
python -m radar tudo              # baixa cerca de 110 MB; alguns minutos
python -m radar verificar         # compara os hashes com o manifesto
pytest
```

Para abrir o painel: `python -m http.server -d docs`.

## Estrutura

```
config/fontes.json     fontes fixadas por commit e hash
radar/                 baixar, tratar, qualidade, previsao, alerta, avaliacao, sensibilidade, publicar, manifesto
dados/marts/           tabelas analíticas
dados/auditoria/       qualidade e métricas
docs/                  painel, protocolo e ficha do modelo
```

## Limites

A base é consolidada, então o desempenho em tempo real seria pior. Os estados vão até 28/12/2024: isto é um estudo retrospectivo, não um alerta em operação. O Espírito Santo fica sem dado desde 2020. Detalhes em `docs/MODELO.md`.

## Fontes e licenças

Código sob licença MIT. Os dados seguem as licenças das fontes:

- Clarke J, Lim A, Gupte P, Pigott DM, van Panhuis WG, Brady OJ. A global dataset of publicly available dengue case count data. *Sci Data* 2024;11:296. doi:10.1038/s41597-024-03120-7
- OpenDengue, versão 1.4. doi:10.6084/m9.figshare.24259573
- IBGE, estimativas de população 2020, tratadas por Álvaro Justen e colaboradores (Brasil.IO, CC BY-SA 4.0)
- Limites estaduais: giuliano-macedo/geodata-br-states (MIT)

Desenvolvido por Guilherme Vieira Muniz com apoio do Claude, da Anthropic.
