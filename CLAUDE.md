# CLAUDE.md

Ingestor das constituições brasileiras no Elasticsearch. Visão geral, comandos e
decisões de projeto estão no README.

## Comandos

```sh
uv sync
uv run pytest                    # todos
uv run pytest -m "not dados"     # sem precisar da fonte baixada
uv run leis-ingestion --help
```

## Convenções

- Nomes em português, sem acento no código (`parsear`, `jurisdicao`).
- `modelo.py` é o contrato. Campo novo lá exige campo no `MAPPING` de
  `carga.py` (o índice é `"dynamic": "strict"`); `tests/test_infra.py` confere.
- Mudou o comportamento esperado de uma função? Ajuste o teste e a docstring
  juntos.
- Fontes só pelo `fontes.toml` com commit travado. Dados baixados e gerados ficam
  em `dados/`, fora do git. Fixtures pequenas com texto público podem ir para
  `tests/fixtures/`.
- O gabarito da CF (`tests/fixtures/gabarito_cf.json`) sai de
  `tools/gerar_gabarito_cf.py`; não edite à mão.
- Consultas de avaliação: não altere uma consulta já medida; acrescente outra.
