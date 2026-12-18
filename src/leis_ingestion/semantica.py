"""Índices semânticos da v2: um por modelo, com os pedaços como `nested`.

Cada documento é o mesmo artigo do índice BM25 (mesmo _id, mesmos campos) e
mais `pedacos`: uma lista de {texto, vetor}. A busca kNN nested devolve o artigo
pela nota do seu melhor pedaço. Os ids, o gabarito e o `avaliar` não mudam.

Nome do índice: <alias>-<chave do modelo>, ex.: constituicoes-e5-base. Não há
troca de alias aqui; o vencedor ganha um alias quando for escolhido.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from elasticsearch import Elasticsearch

from leis_ingestion import carga, embeddings
from leis_ingestion.embeddings import Preset
from leis_ingestion.pedacos import Limite, dividir


def nome_indice(alias: str, chave: str) -> str:
    return f"{alias}-{chave}"


def mapping(dims: int) -> dict[str, Any]:
    """O MAPPING do BM25 mais o campo `pedacos`."""
    # deepcopy: uma cópia independente, até nos dicts de dentro. Sem ela, mudar
    # m["mappings"]["properties"] mudaria o carga.MAPPING junto.
    m = copy.deepcopy(carga.MAPPING)
    m["mappings"]["properties"]["pedacos"] = {
        "type": "nested",
        "properties": {
            # Guardado para mostrar qual pedaço casou (e para o RAG); não é buscável.
            "texto": {"type": "text", "index": False},
            "vetor": {
                "type": "dense_vector",
                "dims": dims,
                # Os vetores saem normalizados (comprimento 1): produto escalar
                # é o cosseno, mais barato. O ES recusa vetor não normalizado.
                "similarity": "dot_product",
                # "flat": busca exata, comparando com todos os vetores. Com ~560
                # pedaços é instantâneo, e a comparação entre modelos não sofre
                # com a aproximação do HNSW nem com a quantização padrão do ES.
                "index_options": {"type": "flat"},
            },
        },
    }
    return m


@dataclass
class Pedacos:
    """Os pedaços de todos os documentos, numa lista só, e de onde veio cada um."""

    textos: list[str]
    dono: list[int]  # dono[i] = posição, em `linhas`, do documento do pedaço i


def dividir_todos(linhas: list[dict[str, Any]], limites: list[Limite]) -> Pedacos:
    """Pedaços de todos os artigos, menos os revogados e os de texto vazio.

    Esses ficam no índice sem pedaços, e a kNN nunca os devolve. O vetor de um
    texto vazio fica "no meio" de tudo: no bge-m3, os 12 revogados vazios
    ocupavam 70% do top 10 das consultas.
    """
    textos, dono = [], []
    for i, linha in enumerate(linhas):
        if linha["revogado"] or not linha["texto"].strip():
            continue
        for texto in dividir(linha["texto"], limites):
            textos.append(texto)
            dono.append(i)
    return Pedacos(textos, dono)


def vetores(preset: Preset, pedacos: Pedacos, pasta_cache: Path) -> tuple[Any, bool]:
    """Vetores dos pedaços: do cache, se valer; senão, carrega o modelo e calcula.

    Devolve (vetores, veio_do_cache).
    """
    em_cache = embeddings.carregar_cache(pasta_cache, preset, pedacos.textos)
    if em_cache is not None:
        return em_cache, True
    calculados = embeddings.Codificador(preset).documentos(pedacos.textos)
    embeddings.salvar_cache(pasta_cache, preset, pedacos.textos, calculados)
    return calculados, False


def com_pedacos(linhas: list[dict[str, Any]], pedacos: Pedacos, vets: Any) -> list[dict[str, Any]]:
    """Cada linha do JSONL com o campo `pedacos` preenchido."""
    # {**linha, "pedacos": []} copia a linha e acrescenta a chave nova, sem
    # alterar o dict original.
    saida = [{**linha, "pedacos": []} for linha in linhas]
    for texto, i, vetor in zip(pedacos.textos, pedacos.dono, vets, strict=True):
        # .tolist(): o JSON do ES não aceita array do numpy.
        saida[i]["pedacos"].append({"texto": texto, "vetor": vetor.tolist()})
    return saida


def indexar(
    es: Elasticsearch,
    linhas: list[dict[str, Any]],
    preset: Preset,
    limites: list[Limite],
    alias: str,
    pasta_cache: Path,
    recriar: bool = False,
) -> tuple[carga.ResultadoCarga, int, bool]:
    """Divide, vetoriza (com cache) e carrega no índice do modelo.

    Devolve (resultado da carga, número de pedaços, se os vetores vieram do cache).
    """
    pedacos = dividir_todos(linhas, limites)
    vets, do_cache = vetores(preset, pedacos, pasta_cache)
    resultado = carga.carregar(
        es,
        nome_indice(alias, preset.chave),
        mapping(int(vets.shape[1])),
        com_pedacos(linhas, pedacos, vets),
        recriar,
    )
    return resultado, len(pedacos.textos), do_cache
