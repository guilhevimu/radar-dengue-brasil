# Arquitetura

## Dois fluxos, uma base de código

| | Estudo | Monitor |
|---|---|---|
| Pergunta | O modelo funciona? | O que está acontecendo agora? |
| Fonte | OpenDengue, fixada por commit e hash | InfoDengue, ao vivo |
| Recorte | 27 estados, 2014 a 2024 | 155 cidades, 47% da população |
| Quando roda | Sob demanda | Terça e sexta, sozinho |
| Comando | `python -m radar tudo` | `python -m radar monitorar` |
| Garantia | Mesmo código, mesmo hash | Cada rodada registrada e verificada |

## Camadas

Uma camada só importa as que estão abaixo dela. `tests/test_camadas.py` falha se alguém furar a regra.

```
fluxos          orquestra; única que junta tudo
entrega         arquivos do painel, manifesto
monitoramento   situação, previsão registrada, saúde do sistema
avaliacao       métricas, intervalos, alerta, sensibilidade
modelos         modelo quantílico e referências simples
atributos       variáveis, sem olhar o futuro
dados           baixar, tratar, verificar, coletar ao vivo
nucleo          configuração, caminhos, utilidades
```

`entrega` e `monitoramento` não se conhecem. O pacote `dengue_br`, para uso externo, não depende de `radar`.

## Onde está cada prática

| Prática | Onde |
|---|---|
| Configuração separada do código | `config/fontes.json`, `config/modelo.json`, `config/monitor.json`, `config/cidades.csv` |
| Dado versionado e com origem | `config/fontes.json`, `manifesto.json` |
| Contrato de dados | `radar/dados/qualidade.py`, `radar/dados/infodengue.py` |
| Avaliação definida antes do resultado | `docs/PROTOCOLO.md` |
| Referência simples obrigatória | `radar/modelos/referencias.py`, `radar/modelos/sazonal.py` |
| Teste contra vazamento de futuro | `tests/test_radar.py` |
| Avaliação em produção | `docs/dados/monitor/previsoes/`, gravadas uma vez, e `desempenho.csv` |
| Observabilidade | `radar/monitoramento/saude.py`, `execucoes.csv`, página Agora |
| Integração contínua | `.github/workflows/auditoria.yml` |
| Entrega contínua dos dados | `.github/workflows/monitor.yml` |
| Cartões de modelo e de dados | `docs/MODELO.md`, `docs/DADOS.md` |
| Registro de decisões | `docs/decisoes/` |

## Entrega

O painel é estático. A página pede os arquivos ao GitHub e, se não conseguir, usa a cópia publicada junto com ela. Não há servidor nem banco para manter.
