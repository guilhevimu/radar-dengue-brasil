# Ficha do modelo

**Objetivo.** Prever os casos prováveis de dengue por estado de 1 a 8 semanas à frente, com incerteza. Uso em pesquisa e demonstração. Não deve orientar decisão de saúde sem validação em tempo real.

**Método.** Sete regressões quantílicas com árvores de reforço de gradiente (scikit-learn), treinadas com todos os estados juntos. O alvo é a variação de `log(1 + casos)` entre a origem e a semana prevista. Reajuste a cada 26 semanas. Os quantis são corrigidos pelos erros das 52 semanas anteriores já observadas.

**Variáveis.** Nível por habitante, variações de 1, 2, 4 e 8 semanas, médias móveis, distância do pico anual, posição frente ao esperado para a época, tendência regional e nacional, sazonalidade, população e horizonte.

**Métrica.** Weighted Interval Score (Bracher et al., 2021) em escala logarítmica, com intervalos de 50%, 80% e 95%.

**Desenvolvimento e teste.** Escolhas feitas em 2018 a 2021; teste em 2022 a 2024. Ver `PROTOCOLO.md`.

**Limite endêmico.** Média mais 1,96 desvio-padrão, em logaritmo, nas mesmas semanas dos cinco anos anteriores. Depois de anos de epidemia o limite sobe, o que torna o alerta menos sensível.

**Limites conhecidos**
- Os dados são a versão final. Atraso de notificação não foi simulado.
- Poucas viradas são antecipadas com o alerta em 50% (sensibilidade de 31%, 60% dos alertas confirmados).
- Sem clima, sorotipo, vacinação ou mobilidade.
- 2024 foi atípico em volume; a métrica em casos absolutos é dominada por ele.
- A comparação com a regra sazonal mais dura foi feita depois de abrir o teste.

## Uso ao vivo, por cidade
O mesmo método é treinado a cada rodada com 155 cidades e prevê de 1 a 4 semanas, a partir dos casos estimados pelo InfoDengue. O desempenho em simulação e em previsões registradas fica em `docs/dados/monitor/atual.json`. A simulação usa séries já corrigidas pela fonte, então é otimista; por isso a nota que vale é a das previsões registradas.
