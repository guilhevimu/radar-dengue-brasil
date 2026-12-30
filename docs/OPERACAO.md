# Operação do monitor

## Rotina
Terça e sexta às 6h17 de Brasília, o GitHub roda `python -m radar monitorar` e grava o resultado em `docs/dados/monitor/`. Para rodar fora de hora: Actions, monitor, Run workflow. O GitHub desliga agendamentos de repositório público depois de 60 dias sem atividade; as rodadas gravam commits, mas confira se ficar parado.

## O que cada rodada faz
1. Consulta 155 cidades e 2 doenças no InfoDengue, com novas tentativas
2. Confere o formato de cada resposta
3. Resume a situação e calcula o limite endêmico
4. Treina, calibra e grava a previsão da semana, se ainda não existir
5. Dá nota às previsões antigas cujo alvo já se consolidou (oito semanas)
6. Guarda a versão do dado naquela data
7. Executa as verificações e registra a rodada

## Verificações
| Código | Regra | Limite | Se der alerta |
|---|---|---|---|
| M01 | Consultas respondidas | 95%; abaixo de 80% nada é gravado | Esperar a próxima rodada; se repetir, ver o site da fonte |
| M02 | Semana mais recente, em cada doença | 21 dias | Atraso da fonte |
| M03 | Formato igual ao contrato | nenhuma fora | Comparar as colunas com `radar/dados/infodengue.py` |
| M04 | Cidades na mesma semana | até 5% atrasadas | Ver quais em `atual.json` |
| M05 | Passado estável entre rodadas | variação de 10% | Revisão grande na fonte; não comparar com meses anteriores |
| M06 | Cobertura da faixa de 80% | 65% a 92% | Recalibrar |
| M07 | Vence a melhor regra simples, em simulação | erro menor | Preferir a regra simples |
| M08 | Vence a melhor regra simples, em previsões registradas | erro menor | Rever o modelo |

Os limites estão em `config/monitor.json`.

## Quando algo quebra
- **A rodada falhou.** Uma issue "Monitor parado" abre sozinha. O painel segue no ar com a última rodada boa e, depois de 9 dias, mostra uma faixa de aviso.
- **Uma cidade não respondeu.** Ela mantém o dado anterior e fica sem previsão nessa rodada.
- **Uma rodada gravou dado ruim.** `git revert` no commit da rodada. Previsão registrada não se edita.

## Ensaiar sem internet
```bash
python -m radar baixar
PYTHONPATH=. python tests/servidor_falso.py 8765 2024-12-22 falhar=2507507 &
RADAR_FONTE_URL=http://127.0.0.1:8765/ RADAR_AGORA=2025-01-03T12:00:00 python -m radar monitorar
```
O ensaio grava em `docs/dados/monitor/`. Descarte com `git checkout docs/dados/monitor && git clean -fd docs/dados/monitor`.
