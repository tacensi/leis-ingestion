"""Roda as consultas de avaliacao/consultas.toml no índice e calcula as métricas.

As fórmulas ficam em metricas.py; aqui só se busca, junta e resume.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from elasticsearch import Elasticsearch

from leis_ingestion import metricas
from leis_ingestion.busca import consulta_bm25


@dataclass
class Consulta:
    id: str
    texto: str
    relevantes: set[str]  # _ids dos documentos que deveriam aparecer


@dataclass
class ResultadoConsulta:
    consulta: Consulta
    ranking: list[str]
    metricas: dict[str, float] = field(default_factory=dict)


def carregar_consultas(caminho: Path) -> list[Consulta]:
    with caminho.open("rb") as f:
        bruto = tomllib.load(f)
    return [
        Consulta(id=c["id"], texto=c["texto"], relevantes=set(c["relevantes"]))
        for c in bruto["consultas"]
    ]


def calcular(ranking: list[str], relevantes: set[str], k: int) -> dict[str, float]:
    return {
        f"ndcg@{k}": metricas.ndcg_at_k(ranking, relevantes, k),
        "rr": metricas.reciprocal_rank(ranking, relevantes),
        f"recall@{k}": metricas.recall_at_k(ranking, relevantes, k),
    }


def avaliar(
    es: Elasticsearch, indice: str, consultas: list[Consulta], k: int = 10
) -> list[ResultadoConsulta]:
    resultados = []
    for consulta in consultas:
        resposta = es.search(index=indice, **consulta_bm25(consulta.texto, tamanho=k))
        ranking = [hit["_id"] for hit in resposta["hits"]["hits"]]
        resultados.append(
            ResultadoConsulta(consulta, ranking, calcular(ranking, consulta.relevantes, k))
        )
    return resultados


def resumo(resultados: list[ResultadoConsulta]) -> dict[str, float]:
    """Média de cada métrica. A média do `rr` é o MRR."""
    if not resultados:
        return {}
    nomes = resultados[0].metricas.keys()
    medias = {n: sum(r.metricas[n] for r in resultados) / len(resultados) for n in nomes}
    if "rr" in medias:
        medias["mrr"] = medias.pop("rr")
    return medias
