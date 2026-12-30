# Protocolo de avaliação

Escrito e registrado no histórico antes de qualquer resultado do período de teste.

## Pergunta
Quanto um modelo aprende sobre os próximos 1 a 8 semanas de dengue em cada estado, além do que já dão duas regras simples?

## Dados
Casos prováveis por estado e semana (OpenDengue V1.4). Desfecho: `log(1 + casos)`.

## Separação no tempo
| Fase | Origens da previsão | Uso |
|---|---|---|
| Aprendizado | 2014 em diante | Ajuste, só com alvos já observados na data do ajuste |
| Desenvolvimento | 2018 a 2021 | Escolha de variáveis, calibração e combinação |
| Teste | 2022 a 2024 | Uma execução, com tudo congelado |

O modelo é reajustado a cada 26 semanas. Nenhuma linha de treino tem alvo posterior à data do ajuste.

## Candidatos
- **Persistência**: repete a última semana, com incerteza tirada dos erros passados do próprio estado.
- **Sazonal**: distribuição histórica do estado na mesma época do ano.
- **Modelo**: árvores com reforço de gradiente, uma por quantil, treinadas com todos os estados juntos.
- **Modelo calibrado**: o anterior, com os quantis corrigidos pelos erros das últimas 52 semanas já observadas.
- **Combinação**: média dos quantis do modelo calibrado com os da persistência.

## Regra de escolha
Menor WIS médio em escala logarítmica no desenvolvimento, com cobertura do intervalo de 80% entre 70% e 90%.

## Métricas do teste
- Principal: redução relativa do WIS frente à persistência, com intervalo de 95% por reamostragem de blocos de 13 semanas.
- Secundárias: WIS em casos, cobertura de 50%, 80% e 95%, resultado por estado e por horizonte.
- Alerta: probabilidade de passar do limite endêmico em 4 semanas, avaliada por Brier, calibração e benefício líquido.

## O que este desenho não prova
A base é consolidada. Em tempo real, os últimos números chegam incompletos e o desempenho seria pior. O teste é retrospectivo.

## Emenda 1, antes de abrir o teste
No desenvolvimento inteiro (2018 a 2021) o modelo sem calibração teve WIS de 0,2305 e o calibrado 0,2316. A calibração precisa de 52 semanas de erros anteriores, que faltam em parte de 2018. De 2019 a 2021, com histórico completo, a ordem se inverte: 0,2339 para o calibrado e 0,2354 para o modelo cru, com cobertura do intervalo de 80% de 79% contra 71%.

Decisão: o modelo principal do teste é o **calibrado**. Isso altera a regra de escolha original, que usava o período inteiro e apontaria o modelo cru. Duas variantes de calibração por largura também foram tentadas no desenvolvimento; a diferença foi menor que 0,001 e elas foram descartadas. Os cinco candidatos registrados são publicados no teste, inclusive se o escolhido perder.

## Regra de alerta, congelada junto
- Limite endêmico: média mais 1,96 desvio-padrão de `log(1 + casos)` nas mesmas cinco semanas do ano (duas antes, duas depois), nos cinco anos anteriores do estado; no mínimo três anos e nunca abaixo de 10 casos.
- Evento: casos da semana-alvo acima do limite, quatro semanas depois da origem.
- Recorte mais difícil: só origens em que o estado ainda está abaixo do limite.
- Comparação: probabilidade tirada da persistência e a regra "já está acima do limite".
