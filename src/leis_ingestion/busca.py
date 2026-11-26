"""Consultas de busca. A v1 é só BM25; a v2 acrescenta a semântica aqui."""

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
