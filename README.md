<img src="docs/capa.svg" width="100%" alt="Radar Dengue Brasil: 6 em cada 10 alertas certos, contra 2,5 repetindo a última semana.">

# Radar Dengue Brasil

[English](README.en.md) · [Painel ao vivo](https://guilhevimu.github.io/radar-dengue-brasil/) · [Documentação](https://guilhevimu.github.io/radar-dengue-brasil/documentacao.html) · [Como contribuir](CONTRIBUTING.md)

![auditoria](https://github.com/guilhevimu/radar-dengue-brasil/actions/workflows/auditoria.yml/badge.svg) ![monitor](https://github.com/guilhevimu/radar-dengue-brasil/actions/workflows/monitor.yml/badge.svg)

Monitoramento de dengue e chikungunya em 155 cidades, atualizado duas vezes por semana, com previsão registrada antes de o dado sair. Junto vêm os dados por estado e uma régua comum para saber se a sua previsão é boa. Sem cadastro e sem chave de acesso.

| Página | Responde |
|---|---|
| [Agora](https://guilhevimu.github.io/radar-dengue-brasil/) | Onde olhar primeiro? O que vem nas próximas quatro semanas? O sistema está saudável? |
| [Histórico](https://guilhevimu.github.io/radar-dengue-brasil/historico.html) | O modelo funciona? De onde vem cada número? |
| [Documentação](https://guilhevimu.github.io/radar-dengue-brasil/documentacao.html) | Como é feito, como operar, por que foi feito assim? |

**Na sala de vigilância:** o botão "Modo mural" ocupa a tela inteira e percorre as 12 cidades mais urgentes. **Para compartilhar:** cada cidade tem endereço próprio, como [João Pessoa](https://guilhevimu.github.io/radar-dengue-brasil/#cidade-2507507).


## O que isso rende

| Decisão | Radar | Repetir a última semana |
|---|---|---|
| Alertas seguidos de passagem do limite endêmico | 58 de 97 (60%) | 69 de 278 (25%) |
| Alertas perdidos para cada um certo | 0,7 | 3,0 |
| Passagens antecipadas, de 189 | 58 | 69 |

Menos ação desperdiçada, com um preço claro: ele antecipa um pouco menos. O painel tem uma [calculadora de retorno](https://guilhevimu.github.io/radar-dengue-brasil/#valor) que junta esses acertos ao custo por caso e mostra quantos casos uma ação precisa evitar para se pagar. É cenário, não resultado obtido em campo.

## Para que serve

| Você quer | Use |
|---|---|
| Dengue por estado e semana, limpa e com avisos sobre as falhas da fonte | `db.casos("PB")` ou o [CSV direto](https://raw.githubusercontent.com/guilhevimu/radar-dengue-brasil/main/dados/marts/uf_semana.csv) |
| Saber se um modelo vence regras simples | `db.avaliar(previsao)` |
| Ensinar previsão com incerteza e avaliação sem vazamento | [`exemplos/primeira_previsao.py`](exemplos/primeira_previsao.py) e o [protocolo](docs/PROTOCOLO.md) |
| Um limite endêmico por estado, já calculado | coluna `limite` de `db.casos()` |

## Começar

```bash
pip install git+https://github.com/guilhevimu/radar-dengue-brasil
```

```python
import dengue_br as db

casos = db.casos("PB")          # casos, taxa por 100 mil, valor esperado e limite endêmico
placar = db.avaliar(previsao)   # sua previsão contra três referências, nas mesmas linhas
```

Em R, sem instalar nada:

```r
casos <- read.csv("https://raw.githubusercontent.com/guilhevimu/radar-dengue-brasil/main/dados/marts/uf_semana.csv")
```

## Avaliar a sua previsão

Um CSV com uma linha por quantil:

```
uf,origem,h,quantil,casos
PB,2023-01-01,1,0.025,41
PB,2023-01-01,1,0.1,55
```

`origem` é o domingo que inicia a última semana conhecida, `h` vai de 1 a 8 semanas à frente e os quantis são 0,025, 0,1, 0,25, 0,5, 0,75, 0,9 e 0,975.

```bash
python -m dengue_br avaliar previsao.csv
```

Placar do teste completo, 31.512 previsões de 2022 a 2024. Menor WIS é melhor:

| Método | WIS | Ganho sobre a persistência |
|---|---|---|
| Radar | 0,203 | 36% |
| Persistência sazonal | 0,229 | 28% |
| Persistência | 0,317 | 0% |

**Use com honestidade.** O teste é público, então dá para ajustar um modelo a ele sem querer. Escolha tudo com dados até 2021, rode o teste uma vez e conte quantas vezes rodou.

## Já existe coisa maior

Este projeto é pequeno de propósito. Se você precisa de mais, vá direto a:

- [Mosqlimate](https://mosqlimate.org) e [InfoDengue](https://info.dengue.mat.br), da Fiocruz e da FGV: dados por município com clima, registro de modelos e um desafio anual de previsão para a temporada inteira
- [PySUS](https://github.com/AlertaDengue/PySUS) e [microdatasus](https://github.com/rfsaldanha/microdatasus): microdados do DATASUS

O que há aqui de diferente: horizonte curto (1 a 8 semanas), avaliação que roda no seu computador e as falhas da fonte documentadas.

## Resultado do modelo Radar no teste (2022 a 2024)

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

## Refazer o estudo

```bash
pip install -r requirements.txt   # Python 3.13
python -m radar tudo              # baixa cerca de 110 MB; alguns minutos
python -m radar verificar         # compara os hashes com o manifesto
pytest
```

Para abrir o painel: `python -m http.server -d docs`.

## Estrutura

```
config/            fontes, modelo, cidades e limites de alerta, fora do código
radar/             oito camadas: nucleo, dados, atributos, modelos, avaliacao, monitoramento, entrega, fluxos
dengue_br/         pacote instalável: dados e régua
exemplos/          primeira previsão, para adaptar
dados/             tabelas analíticas, auditoria e referências do teste
docs/              páginas do painel e documentação
docs/dados/monitor/  dado ao vivo, versões, previsões registradas e histórico de rodadas
docs/decisoes/     o que foi decidido e por quê
tests/             método, camadas, contrato da fonte e monitor
```

Comece por [ARQUITETURA](docs/ARQUITETURA.md) e [OPERACAO](docs/OPERACAO.md).

## Limites

A base é consolidada, então o desempenho em tempo real seria pior. O estudo por estado vai até 28/12/2024 e é retrospectivo; o monitor por cidade é atual, mas suas últimas semanas são estimativas da fonte. O Espírito Santo fica sem dado desde 2020. Detalhes em `docs/MODELO.md`.

## Fontes e licenças

Código sob licença MIT. Os dados seguem as licenças das fontes:

- Clarke J, Lim A, Gupte P, Pigott DM, van Panhuis WG, Brady OJ. A global dataset of publicly available dengue case count data. *Sci Data* 2024;11:296. doi:10.1038/s41597-024-03120-7
- OpenDengue, versão 1.4. doi:10.6084/m9.figshare.24259573
- InfoDengue, Fiocruz e FGV, dados por município consultados pela API pública (info.dengue.mat.br)
- Coordenadas dos municípios: kelvins/municipios-brasileiros (MIT)
- IBGE, estimativas de população 2020, tratadas por Álvaro Justen e colaboradores (Brasil.IO, CC BY-SA 4.0)
- Limites estaduais: giuliano-macedo/geodata-br-states (MIT)

Desenvolvido por Guilherme Vieira Muniz com apoio do Claude, da Anthropic.
