"""Consultas de busca: BM25 (linha de base) e kNN nos índices semânticos.

Cada função devolve os argumentos de `es.search(index=..., **corpo)`.
"""

from __future__ import annotations

from typing import Any


def consulta_bm25(texto: str, tamanho: int = 10) -> dict[str, Any]:
    """BM25 sobre o texto do artigo, com um pouco de peso para a hierarquia.

    É a linha de base: mude aqui e compare com `leis-ingestion avaliar`. O
    retorno vira argumentos de `es.search(index=..., **consulta)`.
    """
    return {
        "size": tamanho,
        "query": {
            "multi_match": {
                "query": texto,
                "fields": ["texto", "titulo^0.5", "capitulo^0.5", "secao^0.5", "subsecao^0.5"],
                "type": "best_fields",
            }
        },
    }


def consulta_knn(vetor: list[float], tamanho: int = 10) -> dict[str, Any]:
    """kNN nos pedaços; cada artigo vale a nota do seu melhor pedaço.

    Como `pedacos` é nested, o ES agrupa os pedaços por artigo e devolve
    `tamanho` artigos distintos. Com o índice "flat" a busca é exata, e
    `num_candidates` só precisa ser ≥ k.
    """
    return {
        "size": tamanho,
        "knn": {
            "field": "pedacos.vetor",
            "query_vector": vetor,
            "k": tamanho,
            "num_candidates": max(100, tamanho),
        },
        # Os vetores são grandes e não interessam no resultado.
        "source": {"excludes": ["pedacos.vetor"]},
    }
