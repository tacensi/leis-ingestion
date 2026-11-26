"""Métricas de relevância, com julgamento binário (relevante ou não).

`ranking` é a lista de _ids na ordem que a busca devolveu; `relevantes`, o
conjunto de _ids que deveriam aparecer.

Testes: tests/test_metricas.py
"""

from __future__ import annotations


def recall_at_k(ranking: list[str], relevantes: set[str], k: int) -> float:
    """Fração dos relevantes que aparecem nos k primeiros.

    Sem relevantes: `ValueError` (a consulta está mal julgada).
    """
    raise NotImplementedError("metricas.recall_at_k")


def reciprocal_rank(ranking: list[str], relevantes: set[str]) -> float:
    """1 / posição do primeiro relevante (posições começam em 1). Nenhum: 0.0.

    A média disto entre as consultas é o MRR.
    """
    raise NotImplementedError("metricas.reciprocal_rank")


def ndcg_at_k(ranking: list[str], relevantes: set[str], k: int) -> float:
    """nDCG@k binário.

    DCG  = soma, para cada relevante na posição i (1..k), de 1 / log2(i + 1)
    IDCG = o DCG do ranking ideal: todos os relevantes no topo (até k)
    nDCG = DCG / IDCG

    Sem relevantes: `ValueError`.
    """
    raise NotImplementedError("metricas.ndcg_at_k")
