"""Roda as consultas de avaliacao/consultas.toml no índice e calcula as métricas.

As fórmulas ficam em metricas.py; aqui só se busca, junta e resume.

Métrica principal: recall@10 (no RAG, o artigo que não foi recuperado não chega
ao LLM). De apoio: recall@5, nDCG@10 e MRR.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from elasticsearch import Elasticsearch

from leis_ingestion import metricas
from leis_ingestion.busca import consulta_bm25

TIPOS_CONSULTA = ("literal", "parafrase", "pergunta", "tema")
GRAUS_VALIDOS = (0, 1, 2)
METRICA_PRINCIPAL = "recall@10"


@dataclass
class Consulta:
    id: str
    tipo: str  # literal | parafrase | pergunta | tema
    texto: str
    graus: dict[str, int]  # _id → 0 (irrelevante), 1 (relacionado), 2 (responde)

    @property
    def relevantes(self) -> set[str]:
        """_ids com grau ≥ 1."""
        return {doc for doc, grau in self.graus.items() if grau >= 1}


@dataclass
class ResultadoConsulta:
    consulta: Consulta
    ranking: list[str]
    metricas: dict[str, float] = field(default_factory=dict)


def carregar_consultas(caminho: Path) -> list[Consulta]:
    with caminho.open("rb") as f:
        bruto = tomllib.load(f)
    consultas = [
        Consulta(id=c["id"], tipo=c["tipo"], texto=c["texto"], graus=dict(c["relevantes"]))
        for c in bruto["consultas"]
    ]
    for c in consultas:
        if c.tipo not in TIPOS_CONSULTA:
            raise ValueError(f"{c.id}: tipo {c.tipo!r} não é um de {TIPOS_CONSULTA}")
        if any(g not in GRAUS_VALIDOS for g in c.graus.values()):
            raise ValueError(f"{c.id}: graus têm que ser 0, 1 ou 2")
        if not c.relevantes:
            raise ValueError(f"{c.id}: precisa de pelo menos um relevante (grau 1 ou 2)")
    return consultas


def calcular(ranking: list[str], consulta: Consulta) -> dict[str, float]:
    return {
        "recall@10": metricas.recall_at_k(ranking, consulta.relevantes, 10),
        "recall@5": metricas.recall_at_k(ranking, consulta.relevantes, 5),
        "ndcg@10": metricas.ndcg_at_k(ranking, consulta.graus, 10),
        "rr": metricas.reciprocal_rank(ranking, consulta.relevantes),
    }


def avaliar(es: Elasticsearch, indice: str, consultas: list[Consulta]) -> list[ResultadoConsulta]:
    resultados = []
    for consulta in consultas:
        resposta = es.search(index=indice, **consulta_bm25(consulta.texto, tamanho=10))
        ranking = [hit["_id"] for hit in resposta["hits"]["hits"]]
        resultados.append(ResultadoConsulta(consulta, ranking, calcular(ranking, consulta)))
    return resultados


def resumo(resultados: list[ResultadoConsulta]) -> dict[str, float]:
    """Média de cada métrica. A média do `rr` é o MRR."""
    if not resultados:
        return {}
    nomes = resultados[0].metricas.keys()
    medias = {n: sum(r.metricas[n] for r in resultados) / len(resultados) for n in nomes}
    medias["mrr"] = medias.pop("rr")
    return medias


def resumo_por_tipo(resultados: list[ResultadoConsulta]) -> dict[str, dict[str, float]]:
    """Médias separadas por tipo de consulta, na ordem de TIPOS_CONSULTA."""
    por_tipo = {}
    for tipo in TIPOS_CONSULTA:
        do_tipo = [r for r in resultados if r.consulta.tipo == tipo]
        if do_tipo:
            por_tipo[tipo] = resumo(do_tipo)
    return por_tipo
