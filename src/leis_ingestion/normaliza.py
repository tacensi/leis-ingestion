"""Normalização de metadados: tipo de norma, nível hierárquico e jurisdição.

Testes: tests/test_normaliza.py
"""

from __future__ import annotations

import re

from leis_ingestion.modelo import Jurisdicao

# Tipo como aparece na fonte (em minúsculas, sem complemento entre parênteses)
# → (tipo canônico, nível). Tipo novo na fonte = uma linha nova aqui.
TIPOS: dict[str, tuple[str, str]] = {
    # constitucional
    "constituição federal": ("constituicao", "constitucional"),
    "constituição estadual": ("constituicao", "constitucional"),
    "emenda constitucional": ("emenda_constitucional", "constitucional"),
    "lei orgânica": ("lei_organica", "constitucional"),
    # legal
    "lei complementar": ("lei_complementar", "legal"),
    "lei ordinária": ("lei_ordinaria", "legal"),
    "medida provisória": ("medida_provisoria", "legal"),
    "decreto-lei": ("decreto_lei", "legal"),
    # infralegal
    "decreto": ("decreto", "infralegal"),
    "resolução": ("resolucao", "infralegal"),
    "portaria": ("portaria", "infralegal"),
}

# Complemento entre parênteses no fim: "Decreto (não numerado)" → " (não numerado)".
COMPLEMENTO = re.compile(r"\s*\(.*\)\s*$")


def normalizar_tipo(tipo_original: str) -> tuple[str, str]:
    """Tipo como veio da fonte → (tipo canônico, nível).

    O tipo canônico não carrega a esfera: "Constituição Federal" e
    "Constituição Estadual" são ambos "constituicao" (a esfera fica em
    Jurisdicao). Nível: "constitucional", "legal" ou "infralegal".

        "Constituição Federal"    -> ("constituicao", "constitucional")
        "Constituição Estadual"   -> ("constituicao", "constitucional")
        "Emenda Constitucional"   -> ("emenda_constitucional", "constitucional")
        "Lei Orgânica"            -> ("lei_organica", "constitucional")
        "Lei Complementar"        -> ("lei_complementar", "legal")
        "Lei Ordinária"           -> ("lei_ordinaria", "legal")
        "Decreto (não numerado)"  -> ("decreto", "infralegal")

    Tipo desconhecido: `ValueError` com o tipo na mensagem, para aparecer no
    log e alguém acrescentar no mapeamento.
    """
    chave = COMPLEMENTO.sub("", tipo_original).strip().lower()
    if chave not in TIPOS:
        raise ValueError(f"tipo de norma desconhecido: {tipo_original!r} (acrescente em TIPOS)")
    return TIPOS[chave]


def jurisdicao_de(caminho: str, meta: dict) -> Jurisdicao:
    """Jurisdição a partir do caminho do arquivo na fonte e do cabeçalho.

    `caminho` é relativo à raiz da fonte, com "/":

        "constituicao.md"                               -> federal
        "estaduais/SP/constituicao/1989/x.md"           -> estadual, uf "SP"
        "estaduais/DF/lei-organica/1993/x.md"           -> distrital, uf "DF"
        "municipais/MG/tocos-do-moji/.../x.md"          -> municipal, uf "MG",
            municipio = meta["municipio"], ibge = meta["codigo_ibge"]

    A UF sai do caminho (o segundo pedaço).
    """
    pedacos = caminho.split("/")
    pasta = pedacos[0]

    if pasta == "estaduais":
        uf = pedacos[1]
        esfera = "distrital" if uf == "DF" else "estadual"
        return Jurisdicao(esfera=esfera, uf=uf)

    if pasta == "municipais":
        # meta.get("chave") devolve None se a chave não existir, em vez de dar erro
        # como meta["chave"].
        return Jurisdicao(
            esfera="municipal",
            uf=pedacos[1],
            municipio=meta.get("municipio"),
            ibge=meta.get("codigo_ibge"),
        )

    return Jurisdicao(esfera="federal")
