# leis-ingestion

Ingestão reprodutível das constituições brasileiras no Elasticsearch, para busca textual (BM25) e, posteriormente, semântica. As fontes foram fixadas no arquivo [fontes.toml](fontes.toml), permitindo que o índice gerado seja sempre o mesmo.

> Projeto de estudo e em andamento. A estrutura, a infraestrutura e os testes estão prontos; o parser e a normalização estão sendo escritos, então parte dos testes ainda falha de propósito. Veja [Estado](#estado).

## Como rodar

Requisitos: [uv](https://docs.astral.sh/uv/), git e Elasticsearch versão 9.x. O Elasticsearch pode rodar em uma máquina local ou remota e a configuração está fora do escopo deste repositório.

```sh
git clone https://github.com/tacensi/leis-ingestion && cd leis-ingestion
uv sync
cp .env.example .env            # URL e credenciais do seu Elasticsearch
uv run leis-ingestion baixar    # fontes no commit travado do fontes.toml
uv run leis-ingestion parsear   # fontes → dados/documentos.jsonl
uv run leis-ingestion validar   # buracos, duplicatas, textos, hierarquia
uv run leis-ingestion ingerir   # JSONL → índice constituicoes-v1 + alias constituicoes
uv run leis-ingestion avaliar   # métricas das consultas de avaliacao/consultas.toml
```

Testes: `uv run pytest`. Os testes do gabarito da CF (`-m dados`) precisam da fonte baixada antes (`uv run leis-ingestion baixar`).

### GPU e NixOS (busca semântica)

Os modelos de embedding ([modelos.toml](modelos.toml)) rodam localmente com PyTorch, na GPU se houver uma NVIDIA, e na CPU, mais devagar, se não houver. No NixOS, o PyTorch do PyPI não encontra o `libstdc++` nem o driver; o [.envrc](.envrc) ajusta o `LD_LIBRARY_PATH` e precisa do [direnv](https://direnv.net/) e do nix-ld (`programs.nix-ld.enable = true;`):

```sh
direnv allow                    # uma vez, na pasta do projeto
uv run python -c "import torch; print(torch.cuda.is_available())"
```

## Como funciona

```
fontes.toml ─▶ baixar ─▶ .md ─▶ frontmatter ─▶ normaliza ─▶ parser ─▶ JSONL ─▶ valida
                                                                        │
                                              avaliar ◀─ índice ◀─ ingerir
```

- **Cada artigo é um documento.** O artigo é a unidade de citação ("art. 7º, XVII"), tem um bom tamanho para o BM25 e quase sempre cabe em um embedding sem precisar ser dividido. Artigos longos serão divididos por inciso ou parágrafo (v2). O preâmbulo é um documento à parte; o ADCT tem numeração própria e fica separado com um campo `parte: "adct"`.
- **Metadados** da norma vêm do cabeçalho YAML de cada arquivo (ou do `fontes.toml`, quando o arquivo não tem cabeçalho, como a CF).
- **Jurisdição** (`federal`, `estadual`, `distrital`, `municipal`, UF, código IBGE) em um objeto próprio, separada do tipo da norma.
- **Anotações** do texto compilado ("Redação dada pela EC nº…") são retiradas do texto e vão para `notas`, para não poluírem a busca.
- **_id determinístico** (`br-cf-1988-permanente-art-5`): permite sobrescrever o documento quando for feita a reingestão.
- **Índice versionado com alias**: `constituicoes` aponta para `constituicoes-vN`. Para atualizar o mapping é preciso criar uma nova versão (ex: `--versao 2`) e o alias passa a apontar para ela automaticamente, caso não haja erros.

### Fontes

`fontes.toml` lista cada fonte com o repositório, o **commit específico** e os caminhos usados. Faz o papel de um submódulo, sem que seja necessário fazer download dos ~8 GB do repositório: o `baixar` busca só o commit específico, em sparse checkout.

```sh
uv run leis-ingestion verificar-fontes   # verifica atualizações desde o commit registrado
```

Para atualizar uma fonte é necessário trocar o `commit` no `fontes.toml`, rodar `uv run leis-ingestion baixar` e os testes.

## Estrutura

```
fontes.toml               fontes com o hash do commit usado
src/leis_ingestion/
  config.py  fontes.py    .env, fontes.toml, download parcial
  modelo.py               Dispositivo, Norma, Jurisdicao, Documento
  frontmatter.py          cabeçalho YAML → dict              (TDD)
  parser.py               markdown → artigos                 (TDD)
  normaliza.py            tipo, nível, jurisdição            (TDD)
  valida.py               checagens do resultado             (TDD)
  metricas.py             nDCG@k, MRR, recall@k              (TDD)
  pipeline.py  carga.py   cola das etapas; mapping, bulk, alias
  busca.py  avaliacao.py  consulta BM25; avaliação
  cli.py                  comandos
avaliacao/consultas.toml  consultas e artigos esperados
tests/                    testes e fixtures (trechos reais da CF)
tools/gerar_gabarito_cf.py
```

## Estado

| Versão | Corpus | Busca | Situação |
|---|---|---|---|
| v1 | CF | BM25 + métricas | em andamento |
| v2 | CF | + semântica / híbrida | |
| v3 | + constituições estaduais | as duas | |
| v4 | + Lei Orgânica do DF | as duas | |
| v5 | + Leis Orgânicas municipais | as duas | |

A técnica de busca muda antes do corpus crescer, para que as métricas de uma versão sejam comparáveis com as da anterior.

## Fontes e licenças

- **[ctresb/leis](https://github.com/ctresb/leis)**: legislação brasileira em Markdown, convertida de fontes oficiais. Fonte do texto das constituições.
- **[normas.leg.br](https://normas.leg.br/)** (Congresso Nacional), licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): gabarito da CF nos testes (`tests/fixtures/gabarito_cf.json`).
- Textos legais são atos oficiais e não têm proteção de direito autoral no Brasil (Lei 9.610/1998, art. 8º, IV). Os textos têm caráter informativo e não substituem a publicação no Diário Oficial.

O código deste repositório está sob a [licença MIT](LICENSE).
