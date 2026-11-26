from datetime import date

import pytest

from leis_ingestion.frontmatter import separar


def test_le_os_metadados_do_cabecalho(ler_fixture):
    meta, _ = separar(ler_fixture("sp_cabecalho.md"))

    assert meta["titulo"] == "Constituição do Estado de São Paulo"
    assert meta["uf"] == "SP"
    assert meta["tipo"] == "Constituição Estadual"
    assert meta["fonte"].startswith("https://www.al.sp.gov.br/")


def test_datas_sem_aspas_viram_date(ler_fixture):
    meta, _ = separar(ler_fixture("sp_cabecalho.md"))

    assert meta["data"] == date(1989, 10, 5)
    assert meta["baixado_em"] == date(2026, 10, 15)


def test_corpo_comeca_depois_do_cabecalho(ler_fixture):
    _, corpo = separar(ler_fixture("sp_cabecalho.md"))

    assert corpo.lstrip("\n").startswith("# Constituição do Estado de São Paulo")
    assert "titulo:" not in corpo


def test_sem_cabecalho_devolve_texto_intacto(ler_fixture):
    texto = ler_fixture("cf_trecho.md")

    assert separar(texto) == ({}, texto)


def test_cabecalho_vazio():
    meta, corpo = separar("---\n---\n# Título\n")

    assert meta == {}
    assert corpo.lstrip("\n").startswith("# Título")


def test_cabecalho_sem_fechamento_e_erro():
    with pytest.raises(ValueError):
        separar("---\ntitulo: x\n# Título\n")


def test_tracos_no_meio_do_texto_nao_sao_cabecalho():
    texto = "# Título\n\n---\n\ntexto\n"

    assert separar(texto) == ({}, texto)
