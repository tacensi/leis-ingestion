"""Testes do parser.

As fixtures são trechos reais do constituicao.md do ctresb/leis
(tests/fixtures/cf_trecho.md). Vale abrir o arquivo ao lado dos testes.
"""

import pytest

from leis_ingestion.parser import (
    eh_revogado,
    limpar_markdown,
    normalizar_numero,
    parsear_constituicao,
    separar_notas,
    tirar_rotulo,
)

# --- normalizar_numero ---------------------------------------------------------


@pytest.mark.parametrize(
    ("rotulo", "esperado"),
    [
        ("Art. 1º", "1"),
        ("Art. 9º", "9"),
        ("Art. 1º.", "1"),
        ("Art. 10.", "10"),
        ("Art. 250.", "250"),
        ("Art. 37-A.", "37-A"),
        ("Art. 103-B.", "103-B"),
        ("Artigo 1° -", "1"),
        ("Artigo 25 -", "25"),
    ],
)
def test_normalizar_numero(rotulo, esperado):
    assert normalizar_numero(rotulo) == esperado


@pytest.mark.parametrize("rotulo", ["Parágrafo único.", "§ 1º", "I -", ""])
def test_normalizar_numero_recusa_o_que_nao_e_artigo(rotulo):
    with pytest.raises(ValueError):
        normalizar_numero(rotulo)


# --- limpar_markdown -----------------------------------------------------------


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("**Art. 1º** A República", "Art. 1º A República"),
        ("**Parágrafo único.** Todo o poder", "Parágrafo único. Todo o poder"),
        ("**§ 1º** - Será assegurada", "§ 1º - Será assegurada"),
        ("*(Última atualização: ADI 7436)*", "(Última atualização: ADI 7436)"),
        ("Veja o [texto compilado](https://www.planalto.gov.br/x.htm).", "Veja o texto compilado."),
        ("Texto compilado  ", "Texto compilado"),
        ("I - a soberania;", "I - a soberania;"),
    ],
)
def test_limpar_markdown(entrada, esperado):
    assert limpar_markdown(entrada) == esperado


# --- separar_notas -------------------------------------------------------------


def test_separa_uma_nota():
    texto, notas = separar_notas(
        "IV - os valores sociais do trabalho e da livre iniciativa; (Vide Lei nº 13.874, de 2019)"
    )

    assert texto == "IV - os valores sociais do trabalho e da livre iniciativa;"
    assert notas == ["Vide Lei nº 13.874, de 2019"]


def test_separa_varias_notas_na_ordem():
    texto, notas = separar_notas(
        "§ 4º O texto do parágrafo. (Incluído pela Emenda Constitucional nº 45, de 2004) "
        "(Vide Lei nº 11.417, de 2006)"
    )

    assert texto == "§ 4º O texto do parágrafo."
    assert notas == ["Incluído pela Emenda Constitucional nº 45, de 2004", "Vide Lei nº 11.417, de 2006"]


def test_nota_no_meio_do_texto():
    texto, notas = separar_notas("Art. 6º São direitos (Redação dada pela EC nº 90, de 2015) sociais.")

    assert texto == "Art. 6º São direitos sociais."
    assert notas == ["Redação dada pela EC nº 90, de 2015"]


def test_prefixo_sem_diferenciar_maiusculas():
    _, notas = separar_notas("que devem vigorar no País. (Vide emenda Constitucional nº 2, de 1992)")

    assert notas == ["Vide emenda Constitucional nº 2, de 1992"]


def test_parenteses_que_nao_sao_nota_ficam():
    entrada = "a forma (república ou monarquia constitucional) e o sistema de governo"

    assert separar_notas(entrada) == (entrada, [])


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (
            "II - a diversidade; Incluído pela Emenda Constitucional nº 71, de 2012",
            ("II - a diversidade;", ["Incluído pela Emenda Constitucional nº 71, de 2012"]),
        ),
        (
            "VIII - programas de formação; e Incluído pela Emenda Constitucional nº 71, de 2012",
            ("VIII - programas de formação; e", ["Incluído pela Emenda Constitucional nº 71, de 2012"]),
        ),
        ("V - a filiação partidária; Regulamento", ("V - a filiação partidária;", ["Regulamento"])),
        ("garantir a eficiência de suas atividades. Vigência", ("garantir a eficiência de suas atividades.", ["Vigência"])),
        ("e de pensões. (Redação dada pela EC nº 103, de 2019) (Vigência", ("e de pensões.", ["Redação dada pela EC nº 103, de 2019", "Vigência"])),
        ("publicados na forma da lei. Vide art. 96 - ADCT", ("publicados na forma da lei.", ["Vide art. 96 - ADCT"])),
        (
            "Art. 1º Texto. (Incluído pela EC nº 1, de 1992) Regulamento",
            ("Art. 1º Texto.", ["Incluído pela EC nº 1, de 1992", "Regulamento"]),
        ),
    ],
)
def test_nota_sem_parenteses_no_fim(entrada, esperado):
    assert separar_notas(entrada) == esperado


@pytest.mark.parametrize(
    "entrada",
    [
        "V - os serviços públicos de interesse local, incluído o de transporte coletivo;",
        "§ 1º O regulamento disporá sobre a matéria.",
        "I - Vide o disposto no artigo anterior para o resto",
    ],
)
def test_texto_parecido_com_nota_fica(entrada):
    assert separar_notas(entrada) == (entrada, [])


def test_sem_notas():
    assert separar_notas("I - a soberania;") == ("I - a soberania;", [])


# --- tirar_rotulo --------------------------------------------------------------


@pytest.mark.parametrize(
    ("caput", "esperado"),
    [
        ("Art. 1º A República Federativa", "A República Federativa"),
        ("Art. 1º. Os Ministros", "Os Ministros"),
        ("Art. 37-A. Lei disporá", "Lei disporá"),
        ("Artigo 1° - O Estado", "O Estado"),
        ("Art. 171.", ""),
        ("Parágrafo único. Todo o poder", "Parágrafo único. Todo o poder"),
    ],
)
def test_tirar_rotulo(caput, esperado):
    assert tirar_rotulo(caput) == esperado


# --- eh_revogado ---------------------------------------------------------------


@pytest.mark.parametrize(
    "caput",
    [
        "Art. 171. (Revogado pela Emenda Constitucional nº 6, de 1995)",
        "Art. 117. e Parágrafo único. (Revogados pela Emenda Constitucional nº 24, de 1999)",
        "Art. 111-A. (Revogado pela Emenda Constitucional nº 126, de 2022)",
    ],
)
def test_caput_revogado(caput):
    assert eh_revogado(caput) is True


@pytest.mark.parametrize(
    "caput",
    [
        "Art. 6º São direitos sociais a educação, a saúde. (Redação dada pela Emenda Constitucional nº 90, de 2015)",
        "Art. 32. O Distrito Federal, vedada sua divisão em Municípios, reger-se-á por lei orgânica.",
        "Art. 103-A. O Supremo Tribunal Federal poderá aprovar súmula. (Incluído pela Emenda Constitucional nº 45, de 2004)",
    ],
)
def test_caput_vigente(caput):
    assert eh_revogado(caput) is False


# --- parsear_constituicao: com o trecho real da CF ------------------------------


@pytest.fixture
def dispositivos(ler_fixture):
    return parsear_constituicao(ler_fixture("cf_trecho.md"))


def artigo(dispositivos, parte, numero):
    achados = [d for d in dispositivos if d.parte == parte and d.numero == numero]
    assert len(achados) == 1, f"esperava 1 artigo {parte} {numero}, achei {len(achados)}"
    return achados[0]


def test_primeiro_dispositivo_e_o_preambulo(dispositivos):
    p = dispositivos[0]

    assert p.dispositivo == "preambulo"
    assert p.numero is None
    assert p.parte == "permanente"
    assert p.titulo is None
    assert p.revogado is False
    assert p.texto.startswith("Nós, representantes do povo brasileiro")


def test_artigos_na_ordem_por_parte(dispositivos):
    artigos = [d for d in dispositivos if d.dispositivo == "artigo"]

    assert [a.numero for a in artigos if a.parte == "permanente"] == [
        "1", "2", "6", "32", "34", "91", "103-A", "117", "171",
    ]
    assert [a.numero for a in artigos if a.parte == "adct"] == ["1", "2"]


def test_ordem_comeca_em_1_e_e_continua(dispositivos):
    assert [d.ordem for d in dispositivos] == list(range(1, len(dispositivos) + 1))


def test_titulo_do_documento_e_fonte_nao_viram_dispositivo(dispositivos):
    textos = " ".join(d.texto for d in dispositivos)

    assert "Constituição da República Federativa do Brasil de 1988" not in textos
    assert "Fonte:" not in textos


def test_hierarquia_do_artigo_1(dispositivos):
    a = artigo(dispositivos, "permanente", "1")

    assert a.titulo == "TÍTULO I — Dos Princípios Fundamentais"
    assert a.capitulo is None
    assert a.secao is None
    assert a.subsecao is None


def test_capitulo_novo_herda_o_titulo(dispositivos):
    a = artigo(dispositivos, "permanente", "6")

    assert a.titulo == "TÍTULO II — Dos Direitos e Garantias Fundamentais"
    assert a.capitulo == "CAPÍTULO II — DOS DIREITOS SOCIAIS"


def test_secao(dispositivos):
    a = artigo(dispositivos, "permanente", "32")

    assert a.capitulo == "CAPÍTULO V — DO DISTRITO FEDERAL E DOS TERRITÓRIOS"
    assert a.secao == "Seção I — DO DISTRITO FEDERAL"


def test_capitulo_novo_zera_a_secao(dispositivos):
    a = artigo(dispositivos, "permanente", "34")

    assert a.capitulo == "CAPÍTULO VI — DA INTERVENÇÃO"
    assert a.secao is None


def test_subsecao(dispositivos):
    a = artigo(dispositivos, "permanente", "91")

    assert a.titulo == "TÍTULO IV — DA ORGANIZAÇÃO DOS PODERES"
    assert a.capitulo == "CAPÍTULO II — DO PODER EXECUTIVO"
    assert a.secao == "Seção V — DO CONSELHO DA REPÚBLICA E DO CONSELHO DE DEFESA NACIONAL"
    assert a.subsecao == "Subseção II — Do Conselho de Defesa Nacional"


def test_capitulo_novo_zera_secao_e_subsecao(dispositivos):
    a = artigo(dispositivos, "permanente", "103-A")

    assert a.capitulo == "CAPÍTULO III — DO PODER JUDICIÁRIO"
    assert a.secao == "Seção II — DO SUPREMO TRIBUNAL FEDERAL"
    assert a.subsecao is None


def test_secao_sem_nome(dispositivos):
    assert artigo(dispositivos, "permanente", "117").secao == "Seção V"


def test_texto_do_artigo_tem_caput_incisos_e_paragrafos(dispositivos):
    a = artigo(dispositivos, "permanente", "1")

    assert a.texto.startswith("A República Federativa do Brasil")
    assert "\nI - a soberania;\n" in a.texto
    assert "\nV - o pluralismo político." in a.texto
    assert "\nParágrafo único. Todo o poder emana do povo" in a.texto
    assert "Art. 2º" not in a.texto


def test_texto_sem_markdown(dispositivos):
    for d in dispositivos:
        assert "**" not in d.texto, f"markdown no texto de {d.parte} {d.numero}"
        assert not d.texto.startswith("#")


def test_notas_saem_do_texto(dispositivos):
    a = artigo(dispositivos, "permanente", "1")

    assert a.notas == ["Vide Lei nº 13.874, de 2019"]
    assert "Vide" not in a.texto
    assert "\nIV - os valores sociais do trabalho e da livre iniciativa;\n" in a.texto


def test_notas_de_todos_os_paragrafos(dispositivos):
    a = artigo(dispositivos, "permanente", "6")

    assert a.notas == [
        "Redação dada pela Emenda Constitucional nº 90, de 2015",
        "Incluído pela Emenda Constitucional nº 114, de 2021",
        "Vide Lei nº 14.601, de 2023",
    ]


def test_revogados(dispositivos):
    revogados = {(d.parte, d.numero) for d in dispositivos if d.revogado}

    assert revogados == {("permanente", "117"), ("permanente", "171")}


def test_artigo_revogado_guarda_a_nota(dispositivos):
    a = artigo(dispositivos, "permanente", "171")

    assert a.texto == ""
    assert a.notas == ["Revogado pela Emenda Constitucional nº 6, de 1995"]


def test_assinaturas_nao_entram_no_ultimo_artigo(dispositivos):
    for parte in ("permanente", "adct"):
        ultimo = [d for d in dispositivos if d.parte == parte][-1]
        assert "Brasília" not in ultimo.texto
        assert "Ulysses" not in ultimo.texto
        assert "Este texto não substitui" not in ultimo.texto


def test_adct_zera_a_hierarquia(dispositivos):
    a = artigo(dispositivos, "adct", "1")

    assert a.titulo is None
    assert a.capitulo is None
    assert a.secao is None
    assert a.texto.startswith("O Presidente da República")


def test_paragrafos_do_adct(dispositivos):
    a = artigo(dispositivos, "adct", "2")

    assert "\n§ 1º - Será assegurada gratuidade" in a.texto
    assert "\n§ 2º - O Tribunal Superior Eleitoral" in a.texto
    assert "(república ou monarquia constitucional)" in a.texto
    assert a.notas == ["Vide emenda Constitucional nº 2, de 1992"]


# --- parsear_constituicao: casos pequenos ---------------------------------------


def test_inciso_revogado_nao_revoga_o_artigo():
    corpo = (
        "## TÍTULO I — Teste\n\n"
        "**Art. 50.** O caput continua valendo:\n\n"
        "I - primeiro inciso;\n\n"
        "IV - (Revogado pela Emenda Constitucional nº 45, de 2004)\n"
    )

    [a] = parsear_constituicao(corpo)

    assert a.revogado is False
    assert a.notas == ["Revogado pela Emenda Constitucional nº 45, de 2004"]


def test_nivel_do_heading_nao_importa():
    corpo = (
        "### TÍTULO I — Dos Fundamentos do Estado\n\n"
        "**Artigo 1° -** O Estado de São Paulo exerce as competências.\n\n"
        "#### CAPÍTULO I — Disposições Preliminares\n\n"
        "**Artigo 5° -** São Poderes do Estado o Legislativo, o Executivo e o Judiciário.\n"
    )

    a1, a5 = parsear_constituicao(corpo)

    assert (a1.numero, a1.titulo, a1.capitulo) == ("1", "TÍTULO I — Dos Fundamentos do Estado", None)
    assert (a5.numero, a5.capitulo) == ("5", "CAPÍTULO I — Disposições Preliminares")
    assert a5.texto.startswith("São Poderes do Estado")
