"""Checagens do resultado do parser. O parser erra em silêncio; isto grita.

Testes: tests/test_valida.py
"""

from __future__ import annotations

from dataclasses import dataclass

from leis_ingestion.modelo import Dispositivo


@dataclass(frozen=True)
class Problema:
    regra: str  # "duplicado", "buraco", "vazio", "grande", "sem_titulo"
    parte: str
    numero: str | None
    detalhe: str = ""


def checar_sequencia(dispositivos: list[Dispositivo]) -> list[Problema]:
    """Duplicatas e buracos na numeração dos artigos, separado por parte.

    - Mesmo (parte, numero) mais de uma vez → Problema("duplicado", parte, numero),
      um por número repetido.
    - Número-base faltando entre 1 e o maior da parte → Problema("buraco", parte,
      "<número que falta>"). Número-base de "37-A" é 37; sufixos não abrem buraco.
    - Ignore o preâmbulo.
    """
    raise NotImplementedError("valida.checar_sequencia")


def checar_textos(dispositivos: list[Dispositivo], maximo: int = 30_000) -> list[Problema]:
    """Textos suspeitos.

    - texto vazio (ou só espaços) → Problema("vazio", parte, numero)
    - texto com mais de `maximo` caracteres → Problema("grande", parte, numero),
      sinal de dois artigos colados.
    """
    raise NotImplementedError("valida.checar_textos")


def checar_hierarquia(dispositivos: list[Dispositivo]) -> list[Problema]:
    """Artigo da parte permanente sem título → Problema("sem_titulo", parte, numero).

    Só vale se algum dispositivo tem título: há constituições sem títulos, e aí
    não é problema.
    """
    raise NotImplementedError("valida.checar_hierarquia")


def validar(dispositivos: list[Dispositivo]) -> list[Problema]:
    return [
        *checar_sequencia(dispositivos),
        *checar_textos(dispositivos),
        *checar_hierarquia(dispositivos),
    ]
