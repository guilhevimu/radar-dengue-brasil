# Como contribuir

Ajuda útil, da mais simples à mais trabalhosa:

1. **Achou um número estranho?** Abra uma issue com estado, semana e a fonte com que comparou.
2. **Fez uma previsão?** Abra uma issue "Previsão para o placar" com o código aberto e a saída de `python -m dengue_br avaliar`. Entram previsões reproduzíveis, inclusive as que perdem.
3. **Quer programar?** Boas frentes: dados de 2025 por estado, clima como variável, simulação do atraso de notificação e versão em R do avaliador.

Antes do pull request:

```bash
pip install -r requirements.txt
python -m pytest -q
```

Se mudar algo que gera dados, rode `python -m radar tudo` e inclua o `manifesto.json` novo.

Regra que não muda: nenhuma previsão pode usar informação posterior à sua origem.
