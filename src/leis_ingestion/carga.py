"""Índice no Elasticsearch: mapping, criação, carga em lote e alias.

A aplicação consulta o alias (`constituicoes`), que aponta para um índice
versionado (`constituicoes-v1`). Para mudar o mapping: ingira numa versão nova e
o alias troca de índice numa operação só, sem tempo fora do ar.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from elasticsearch import Elasticsearch, helpers

from leis_ingestion.config import Config

_TEXTO = {"type": "text", "analyzer": "brazilian"}
_TEXTO_COM_RAW = {**_TEXTO, "fields": {"raw": {"type": "keyword"}}}
_KEYWORD = {"type": "keyword"}

MAPPING: dict[str, Any] = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "analyzer": {
                # Nomes de lugar: sem acento e sem caixa ("sao paulo" acha "São Paulo").
                "nome_lugar": {"tokenizer": "standard", "filter": ["lowercase", "asciifolding"]},
            }
        },
    },
    "mappings": {
        "dynamic": "strict",
        "properties": {
            "norma": {
                "properties": {
                    "id": _KEYWORD,
                    "titulo": _TEXTO_COM_RAW,
                    "tipo": _KEYWORD,
                    "tipo_original": _KEYWORD,
                    "nivel": _KEYWORD,
                    "data": {"type": "date"},
                    "ano": {"type": "integer"},
                    "vigente": {"type": "boolean"},
                    "fonte": {"type": "keyword", "index": False},
                    "versao_texto": {"type": "text", "index": False},
                    "baixado_em": {"type": "date"},
                }
            },
            "jurisdicao": {
                "properties": {
                    "esfera": _KEYWORD,
                    "uf": _KEYWORD,
                    "municipio": {
                        "type": "text",
                        "analyzer": "nome_lugar",
                        "fields": {"raw": {"type": "keyword"}},
                    },
                    "ibge": _KEYWORD,
                }
            },
            "parte": _KEYWORD,
            "dispositivo": _KEYWORD,
            "numero": _KEYWORD,
            "ordem": {"type": "integer"},
            "texto": _TEXTO,
            "notas": _TEXTO,
            "revogado": {"type": "boolean"},
            "titulo": _TEXTO_COM_RAW,
            "capitulo": _TEXTO_COM_RAW,
            "secao": _TEXTO_COM_RAW,
            "subsecao": _TEXTO_COM_RAW,
        },
    },
}


def cliente(config: Config) -> Elasticsearch:
    if config.es_api_key:
        return Elasticsearch(config.es_url, api_key=config.es_api_key)
    if config.es_usuario or config.es_senha:
        if not (config.es_usuario and config.es_senha):
            raise ValueError("defina ES_USUARIO e ES_SENHA juntos no .env (ou use ES_API_KEY)")
        return Elasticsearch(config.es_url, basic_auth=(config.es_usuario, config.es_senha))
    return Elasticsearch(config.es_url)


def nome_indice(alias: str, versao: int) -> str:
    return f"{alias}-v{versao}"


def acoes(linhas: Iterable[dict[str, Any]], indice: str) -> Iterator[dict[str, Any]]:
    """Transforma linhas do JSONL ({"_id": ..., ...campos}) em ações do bulk."""
    for linha in linhas:
        corpo = {k: v for k, v in linha.items() if k != "_id"}
        yield {"_op_type": "index", "_index": indice, "_id": linha["_id"], "_source": corpo}


@dataclass
class ResultadoCarga:
    indice: str
    indexados: int = 0
    erros: list[dict[str, Any]] = field(default_factory=list)


def ingerir(
    es: Elasticsearch,
    linhas: Iterable[dict[str, Any]],
    alias: str,
    versao: int,
    recriar: bool = False,
) -> ResultadoCarga:
    """Cria o índice da versão, carrega as linhas e aponta o alias para ele.

    O `_bulk` devolve 200 mesmo quando documentos falham; o streaming_bulk com
    raise_on_error=False entrega o resultado de cada um, e os erros ficam no
    retorno. O alias só troca se não houver erro.
    """
    resultado = carregar(es, nome_indice(alias, versao), MAPPING, linhas, recriar)
    if not resultado.erros:
        apontar_alias(es, alias, resultado.indice)
    return resultado


def carregar(
    es: Elasticsearch,
    indice: str,
    mapping: dict[str, Any],
    linhas: Iterable[dict[str, Any]],
    recriar: bool = False,
) -> ResultadoCarga:
    """Cria `indice` com o mapping e carrega as linhas, sem mexer em alias."""
    if es.indices.exists(index=indice):
        if not recriar:
            raise RuntimeError(f"o índice {indice} já existe; use --recriar ou outro nome")
        es.indices.delete(index=indice)
    es.indices.create(index=indice, settings=mapping["settings"], mappings=mapping["mappings"])

    resultado = ResultadoCarga(indice=indice)
    for ok, item in helpers.streaming_bulk(
        es, acoes(linhas, indice), raise_on_error=False, raise_on_exception=False
    ):
        if ok:
            resultado.indexados += 1
        else:
            resultado.erros.append(item)
    es.indices.refresh(index=indice)
    return resultado


def apontar_alias(es: Elasticsearch, alias: str, indice: str) -> None:
    """Troca o alias de índice numa operação atômica."""
    operacoes: list[dict[str, Any]] = [{"add": {"index": indice, "alias": alias}}]
    if es.indices.exists_alias(name=alias):
        for atual in es.indices.get_alias(name=alias):
            if atual != indice:
                operacoes.insert(0, {"remove": {"index": atual, "alias": alias}})
    es.indices.update_aliases(actions=operacoes)
