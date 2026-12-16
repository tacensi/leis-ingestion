"""Chunking da v2: divide um artigo em pedaços que cabem em todos os modelos.

O texto de cada artigo já vem com uma linha por dispositivo (caput, incisos,
parágrafos, alíneas), e a primeira linha é o caput. O corte segue essa estrutura:

- se o artigo inteiro cabe em todos os modelos, vira um pedaço só;
- se não cabe, cada pedaço começa pelo caput e junta as linhas seguintes até a
  próxima não caber. Nenhuma linha é quebrada no meio.

"Caber" é medido em cada modelo do modelos.toml, no tokenizador do próprio
modelo, com o prefixo de documento, contra o max_tokens dele. Os modelos contam
diferente (o BERTimbau é o mais econômico em português; o E5 conta mais), e o
pedaço precisa caber em todos para que a comparação use os mesmos pedaços.

Limitação conhecida: só o caput se repete. Um inciso de um parágrafo que caiu
noutro pedaço perde o texto do parágrafo.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # só para as anotações de tipo: não carrega o numpy do embeddings.py
    from leis_ingestion.embeddings import Preset


@dataclass(frozen=True)
class Limite:
    """Quanto um modelo aceita e como ele conta tokens."""

    nome: str
    contar: Callable[[str], int]  # texto -> tokens, com os especiais
    max_tokens: int
    prefixo: str = ""

    def cabe(self, texto: str) -> bool:
        return self.contar(self.prefixo + texto) <= self.max_tokens


def limites(presets: Iterable[Preset]) -> list[Limite]:
    """Um Limite por modelo, carregando só o tokenizador (sem os pesos)."""
    # Import tardio, como no embeddings.py: o transformers demora a carregar.
    from transformers import AutoTokenizer

    saida = []
    for p in presets:
        tokenizador = AutoTokenizer.from_pretrained(p.nome)
        # `tok=tokenizador` congela o tokenizador deste modelo na função. Sem isso,
        # todas as funções criadas no laço usariam o último tokenizador.
        def contar(texto: str, tok=tokenizador) -> int:
            return len(tok(texto)["input_ids"])

        saida.append(Limite(p.chave, contar, p.max_tokens, p.prefixo_documento))
    return saida


def dividir(texto: str, limites: list[Limite]) -> list[str]:
    """Os pedaços do artigo, em ordem. Erro se caput + uma linha não couberem."""

    def cabe(linhas: list[str]) -> bool:
        trecho = "\n".join(linhas)
        # for limite in limites:
        #     if not limite.cabe(trecho):
        #         return False
        # return True
        return all(limite.cabe(trecho) for limite in limites)

    linhas = texto.split("\n")
    if cabe(linhas):
        return [texto]

    caput = linhas[0]
    pedacos: list[str] = []
    atual = [caput]
    for linha in linhas[1:]:
        # [*atual, linha] é uma lista nova com os itens de `atual` e mais `linha`;
        # `atual` não muda.
        if cabe([*atual, linha]):
            atual.append(linha)
            continue
        if len(atual) > 1:  # fecha o pedaço que já tem linhas além do caput
            pedacos.append("\n".join(atual))
            atual = [caput]
        if not cabe([caput, linha]):
            raise ValueError(f"caput + linha não cabem num pedaço: {linha[:80]!r}")
        atual.append(linha)
    pedacos.append("\n".join(atual))
    return pedacos
