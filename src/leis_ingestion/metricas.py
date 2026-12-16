"""Métricas de relevância.

`ranking` é a lista de _ids na ordem que a busca devolveu.

- recall e reciprocal_rank recebem `relevantes`: o conjunto de _ids com grau ≥ 1.
- ndcg recebe `graus`: _id → grau (0 irrelevante, 1 relacionado, 2 responde
  diretamente). Ganho linear (o grau), como no trec_eval e no ranx.

Testes: tests/test_metricas.py
"""

from __future__ import annotations

import math


def recall_at_k(ranking: list[str], relevantes: set[str], k: int) -> float:
    """Fração dos relevantes que aparecem nos k primeiros.

    Sem relevantes: `ValueError` (a consulta está mal julgada).
    """
    if not relevantes:
        raise ValueError("consulta sem nenhum relevante")

    # achados = 0
    # for doc in ranking[:k]:
    #     if doc in relevantes:
    #         achados += 1
    achados = sum(1 for doc in ranking[:k] if doc in relevantes)
    return achados / len(relevantes)


def reciprocal_rank(ranking: list[str], relevantes: set[str]) -> float:
    """1 / posição do primeiro relevante (posições começam em 1). Nenhum: 0.0.

    A média disto entre as consultas é o MRR.
    """
    for posicao, doc in enumerate(ranking, start=1):
        if doc in relevantes:
            return 1 / posicao
    return 0.0


def _desconto(posicao: int) -> float:
    """Peso da posição: 1 na primeira, ~0,63 na segunda, 0,5 na terceira..."""
    return 1 / math.log2(posicao + 1)


def ndcg_at_k(ranking: list[str], graus: dict[str, int], k: int) -> float:
    """nDCG@k com relevância graduada.

    DCG  = soma, para cada posição i (1..k), de grau(doc_i) / log2(i + 1)
           (documento sem julgamento vale 0)
    IDCG = o DCG do ranking ideal: os graus em ordem decrescente, até k
    nDCG = DCG / IDCG

    Sem nenhum grau ≥ 1: `ValueError`.
    """
    # ideais = []
    # for grau in graus.values():
    #     if grau > 0:
    #         ideais.append(grau)
    # ideais.sort(reverse=True)
    ideais = sorted((g for g in graus.values() if g > 0), reverse=True)
    if not ideais:
        raise ValueError("consulta sem nenhum relevante")

    # dcg = 0.0
    # for posicao, doc in enumerate(ranking[:k], start=1):
    #     dcg += graus.get(doc, 0) * _desconto(posicao)
    dcg = sum(graus.get(doc, 0) * _desconto(i) for i, doc in enumerate(ranking[:k], start=1))

    # idcg = 0.0
    # for posicao, grau in enumerate(ideais[:k], start=1):
    #     idcg += grau * _desconto(posicao)
    idcg = sum(grau * _desconto(i) for i, grau in enumerate(ideais[:k], start=1))

    return dcg / idcg


def cobertura_at_k(ranking: list[str], graus: dict[str, int], k: int) -> float:
    """Fração das k posições ocupadas por documentos julgados (qualquer grau).

    Não é métrica de relevância: é controle do gabarito. Documento sem nota conta
    como irrelevante nas outras métricas; cobertura baixa avisa que o sistema
    trouxe muito documento que ninguém olhou, e o recall dele está subestimado.
    Divide por k, não pelo tamanho do ranking: posição vazia não é coberta.
    """
    return sum(1 for doc in ranking[:k] if doc in graus) / k
