"""Checagens do resultado do parser. O parser erra em silêncio; isto grita.

Testes: tests/test_valida.py
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from leis_ingestion.modelo import Dispositivo


@dataclass(frozen=True)
class Problema:
    regra: str  # "duplicado", "buraco", "vazio", "grande", "sem_titulo"
    parte: str
    numero: str | None
    detalhe: str = ""


def _numero_base(numero: str) -> int:
    """'37-A' → 37, '5' → 5."""
    return int(numero.split("-")[0])


def checar_sequencia(dispositivos: list[Dispositivo]) -> list[Problema]:
    """Duplicatas e buracos na numeração dos artigos, separado por parte.

    - Mesmo (parte, numero) mais de uma vez → Problema("duplicado", parte, numero),
      um por número repetido.
    - Número-base faltando entre 1 e o maior da parte → Problema("buraco", parte,
      "<número que falta>"). Número-base de "37-A" é 37; sufixos não abrem buraco.
    - Ignore o preâmbulo.
    """
    
    artigos = [d for d in dispositivos if d.dispositivo == "artigo"]

    # Partes na ordem em que aparecem, sem repetir: ["permanente", "adct"].
    # dict.fromkeys guarda só a primeira ocorrência de cada chave e mantém a ordem.
    partes = list(dict.fromkeys(a.parte for a in artigos))

    problemas: list[Problema] = []
    for parte in partes:
        numeros = [a.numero for a in artigos if a.parte == parte]

        # Counter conta quantas vezes cada valor aparece: {"1": 1, "2": 2, "3": 1}.
        contagem = Counter(numeros)
        for numero, vezes in contagem.items():
            if vezes > 1:
                problemas.append(Problema("duplicado", parte, numero))

        # Um set (conjunto) não tem repetição e responde "está dentro?" rápido.
        bases = {_numero_base(n) for n in numeros}
        for esperado in range(1, max(bases) + 1):  # 1, 2, ..., maior
            if esperado not in bases:
                problemas.append(Problema("buraco", parte, str(esperado)))

    return problemas


def checar_textos(dispositivos: list[Dispositivo], maximo: int = 30_000) -> list[Problema]:
    """Textos suspeitos.

    - texto vazio (ou só espaços) → Problema("vazio", parte, numero), exceto
      em artigo revogado, que fica vazio sem o rótulo
    - texto com mais de `maximo` caracteres → Problema("grande", parte, numero),
      sinal de dois artigos colados.
    """
    problemas: list[Problema] = []
    for d in dispositivos:
        if not d.texto.strip() and not d.revogado:  # string vazia é "falsa"
            problemas.append(Problema("vazio", d.parte, d.numero))
        elif len(d.texto) > maximo:
            problemas.append(Problema("grande", d.parte, d.numero))
    return problemas


def checar_hierarquia(dispositivos: list[Dispositivo]) -> list[Problema]:
    """Artigo da parte permanente sem título → Problema("sem_titulo", parte, numero).

    Só vale se algum dispositivo tem título: há constituições sem títulos, e aí
    não é problema.
    """
    tem_titulos = any(d.titulo is not None for d in dispositivos)
    if not tem_titulos:
        return []

    return [
        Problema("sem_titulo", d.parte, d.numero)
        for d in dispositivos
        if d.dispositivo == "artigo" and d.parte == "permanente" and d.titulo is None
    ]


def validar(dispositivos: list[Dispositivo]) -> list[Problema]:
    return [
        *checar_sequencia(dispositivos),
        *checar_textos(dispositivos),
        *checar_hierarquia(dispositivos),
    ]
