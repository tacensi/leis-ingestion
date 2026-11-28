from leis_ingestion.modelo import Dispositivo
from leis_ingestion.valida import (
    Problema,
    checar_hierarquia,
    checar_sequencia,
    checar_textos,
)


def art(numero, parte="permanente", texto=None, titulo="TÍTULO I — Teste"):
    return Dispositivo(
        parte=parte,
        dispositivo="artigo",
        numero=numero,
        ordem=0,
        texto=f"Art. {numero} Texto." if texto is None else texto,
        titulo=titulo,
    )


PREAMBULO = Dispositivo(parte="permanente", dispositivo="preambulo", numero=None, ordem=1, texto="Nós...")


# --- checar_sequencia ----------------------------------------------------------


def test_sequencia_completa_nao_tem_problema():
    assert checar_sequencia([PREAMBULO, art("1"), art("2"), art("3")]) == []


def test_sufixo_nao_abre_buraco():
    assert checar_sequencia([art("1"), art("2"), art("2-A"), art("2-B"), art("3")]) == []


def test_buraco():
    assert checar_sequencia([art("1"), art("2"), art("4"), art("6")]) == [
        Problema("buraco", "permanente", "3"),
        Problema("buraco", "permanente", "5"),
    ]


def test_duplicado():
    problemas = checar_sequencia([art("1"), art("2"), art("2"), art("3")])

    assert problemas == [Problema("duplicado", "permanente", "2")]


def test_partes_sao_independentes():
    disps = [art("1"), art("2"), art("1", parte="adct"), art("2", parte="adct")]

    assert checar_sequencia(disps) == []


def test_buraco_no_adct():
    disps = [art("1"), art("1", parte="adct"), art("3", parte="adct")]

    assert checar_sequencia(disps) == [Problema("buraco", "adct", "2")]


# --- checar_textos -------------------------------------------------------------


def test_textos_normais():
    assert checar_textos([PREAMBULO, art("1"), art("2")]) == []


def test_texto_vazio():
    assert checar_textos([art("1"), art("2", texto="   ")]) == [Problema("vazio", "permanente", "2")]


def test_artigo_revogado_pode_ficar_vazio():
    revogado = Dispositivo(
        parte="permanente", dispositivo="artigo", numero="2", ordem=0, texto="", revogado=True, titulo="T"
    )
    assert checar_textos([art("1"), revogado]) == []


def test_texto_grande():
    assert checar_textos([art("1", texto="x" * 101)], maximo=100) == [
        Problema("grande", "permanente", "1")
    ]


# --- checar_hierarquia ---------------------------------------------------------


def test_artigo_sem_titulo():
    disps = [art("1"), art("2", titulo=None)]

    assert checar_hierarquia(disps) == [Problema("sem_titulo", "permanente", "2")]


def test_adct_e_preambulo_nao_precisam_de_titulo():
    disps = [PREAMBULO, art("1"), art("1", parte="adct", titulo=None)]

    assert checar_hierarquia(disps) == []


def test_constituicao_sem_nenhum_titulo_nao_e_problema():
    assert checar_hierarquia([art("1", titulo=None), art("2", titulo=None)]) == []
