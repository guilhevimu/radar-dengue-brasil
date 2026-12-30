# Dicionário de dados

## `dados/marts/uf_semana.csv`
Uma linha por estado e semana, de 29/12/2013 a 28/12/2024.

| Coluna | Significado |
|---|---|
| `uf` | Sigla do estado |
| `inicio` | Domingo que inicia a semana epidemiológica |
| `ano`, `se` | Ano e número da semana epidemiológica |
| `casos` | Casos prováveis. Vazio significa sem dado, nunca zero |
| `pop` | População estimada pelo IBGE para 2020, igual em todos os anos |
| `incidencia` | Casos por 100 mil habitantes |

## `dados/marts/limite_endemico.csv`
| Coluna | Significado |
|---|---|
| `esperado` | Valor típico da época nos cinco anos anteriores |
| `limite` | Média mais 1,96 desvio-padrão, em logaritmo, com mínimo de 10 casos |

## `dados/marts/municipio_ano_top.csv`
Os oito municípios de maior incidência por estado e ano, entre os que têm 50 mil habitantes ou mais.

## `dados/benchmark/referencias.csv`
Uma linha por previsão do teste: `uf`, `origem`, `h`, `observado` e o WIS de cada referência em escala `log(1 + casos)`.

## Armadilhas da fonte
1. **Duas contagens.** A série nacional do OpenDengue traz casos notificados; a municipal, casos prováveis. Em 2024 a segunda equivale a 63% da primeira. Não some nem compare.
2. **Espírito Santo.** Sem registros desde 2020, por mudança de sistema.
3. **Zeros.** A partir de 2022 a fonte omite semanas sem caso. Aqui viram zero.
4. **Fim da série.** A última semana de 2024 cai 41%, possivelmente por atraso de registro.
