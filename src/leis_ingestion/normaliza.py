"""Normalização de metadados: tipo de norma, nível hierárquico e jurisdição.

Testes: tests/test_normaliza.py
"""

from __future__ import annotations

from leis_ingestion.modelo import Jurisdicao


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
    raise NotImplementedError("normaliza.normalizar_tipo")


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
    raise NotImplementedError("normaliza.jurisdicao_de")
