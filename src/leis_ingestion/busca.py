"""Consultas de busca: BM25 (linha de base) e kNN nos índices semânticos.

Cada função devolve os argumentos de `es.search(index=..., **corpo)`.

Por padrão, as duas deixam de fora os artigos revogados: a pergunta é "o que a
CF diz hoje". `incluir_revogados=True` fica para buscas históricas (a fonte
atual não tem o texto antigo deles; ver "Fontes alternativas" no README).
"""

from __future__ import annotations

from typing import Any

SO_VIGENTES = {"term": {"revogado": False}}


def consulta_bm25(texto: str, tamanho: int = 10, incluir_revogados: bool = False) -> dict[str, Any]:
    """BM25 sobre o texto do artigo, com um pouco de peso para a hierarquia.

    É a linha de base: mude aqui e compare com `leis-ingestion avaliar`. O
    retorno vira argumentos de `es.search(index=..., **consulta)`.
    """
    busca = {
        "multi_match": {
            "query": texto,
            "fields": ["texto", "titulo^0.5", "capitulo^0.5", "secao^0.5", "subsecao^0.5"],
            "type": "best_fields",
        }
    }
    # Num `bool`, o `filter` só tira documentos; não mexe na nota do BM25.
    return {
        "size": tamanho,
        "query": busca if incluir_revogados else {"bool": {"must": busca, "filter": SO_VIGENTES}},
    }


def consulta_knn(vetor: list[float], tamanho: int = 10, incluir_revogados: bool = False) -> dict[str, Any]:
    """kNN nos pedaços; cada artigo vale a nota do seu melhor pedaço.

    Como `pedacos` é nested, o ES agrupa os pedaços por artigo e devolve
    `tamanho` artigos distintos. Com o índice "flat" a busca é exata, e
    `num_candidates` só precisa ser ≥ k.
    """
    knn: dict[str, Any] = {
        "field": "pedacos.vetor",
        "query_vector": vetor,
        "k": tamanho,
        "num_candidates": max(100, tamanho),
    }
    if not incluir_revogados:
        # Dentro do `knn`, o filtro vale antes de escolher os vizinhos: os k
        # devolvidos já são todos vigentes. (Hoje os revogados nem têm vetor.)
        knn["filter"] = SO_VIGENTES
    return {
        "size": tamanho,
        "knn": knn,
        # Os vetores são grandes e não interessam no resultado.
        "source": {"excludes": ["pedacos.vetor"]},
    }
