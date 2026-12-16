"""Chunking com um contador falso (palavras), sem carregar tokenizadores."""

import pytest

from leis_ingestion.pedacos import Limite, dividir


def palavras(texto: str) -> int:
    return len(texto.split())


def limite(max_tokens: int, prefixo: str = "") -> Limite:
    return Limite("falso", palavras, max_tokens, prefixo)


ARTIGO = "caput do artigo:\nI - um dois\nII - tres quatro\nIII - cinco seis"
# palavras: caput 3; cada inciso 4 ("I", "-", "um", "dois"); artigo inteiro 15


def test_artigo_que_cabe_vira_um_pedaco():
    assert dividir(ARTIGO, [limite(15)]) == [ARTIGO]


def test_caput_se_repete_em_cada_pedaco():
    assert dividir(ARTIGO, [limite(11)]) == [
        "caput do artigo:\nI - um dois\nII - tres quatro",
        "caput do artigo:\nIII - cinco seis",
    ]


def test_um_inciso_por_pedaco_quando_aperta():
    assert dividir(ARTIGO, [limite(7)]) == [
        "caput do artigo:\nI - um dois",
        "caput do artigo:\nII - tres quatro",
        "caput do artigo:\nIII - cinco seis",
    ]


def test_vale_o_limite_mais_apertado():
    assert dividir(ARTIGO, [limite(15), limite(7)]) == dividir(ARTIGO, [limite(7)])


def test_prefixo_conta_no_limite():
    # "passage:" ocupa 1 palavra: com 15 o artigo inteiro já não cabe.
    assert len(dividir(ARTIGO, [limite(15, prefixo="passage: ")])) == 2


def test_nenhuma_linha_se_perde_nem_se_quebra():
    pedacos = dividir(ARTIGO, [limite(7)])
    linhas = [l for p in pedacos for l in p.split("\n")[1:]]
    assert linhas == ARTIGO.split("\n")[1:]


def test_erro_quando_caput_e_linha_nao_cabem():
    with pytest.raises(ValueError, match="não cabem"):
        dividir(ARTIGO, [limite(6)])
