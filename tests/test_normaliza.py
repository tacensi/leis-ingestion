import pytest

from leis_ingestion.modelo import Jurisdicao
from leis_ingestion.normaliza import jurisdicao_de, normalizar_tipo

# --- normalizar_tipo -----------------------------------------------------------


@pytest.mark.parametrize(
    ("original", "esperado"),
    [
        ("Constituição Federal", ("constituicao", "constitucional")),
        ("Constituição Estadual", ("constituicao", "constitucional")),
        ("Emenda Constitucional", ("emenda_constitucional", "constitucional")),
        ("Lei Orgânica", ("lei_organica", "constitucional")),
        ("Lei Complementar", ("lei_complementar", "legal")),
        ("Lei Ordinária", ("lei_ordinaria", "legal")),
        ("Medida Provisória", ("medida_provisoria", "legal")),
        ("Decreto-Lei", ("decreto_lei", "legal")),
        ("Decreto", ("decreto", "infralegal")),
        ("Decreto (não numerado)", ("decreto", "infralegal")),
        ("Resolução", ("resolucao", "infralegal")),
        ("Portaria", ("portaria", "infralegal")),
    ],
)
def test_normalizar_tipo(original, esperado):
    assert normalizar_tipo(original) == esperado


def test_tipo_desconhecido_e_erro_com_o_tipo_na_mensagem():
    with pytest.raises(ValueError, match="Tipo Inventado"):
        normalizar_tipo("Tipo Inventado")


# --- jurisdicao_de -------------------------------------------------------------


def test_cf_e_federal():
    assert jurisdicao_de("constituicao.md", {}) == Jurisdicao(esfera="federal")


def test_constituicao_estadual():
    j = jurisdicao_de("estaduais/SP/constituicao/1989/constituicao-sp.md", {"uf": "SP"})

    assert j == Jurisdicao(esfera="estadual", uf="SP")


def test_uf_vem_do_caminho():
    j = jurisdicao_de("estaduais/RJ/constituicao/1989/constituicao-rj.md", {})

    assert j == Jurisdicao(esfera="estadual", uf="RJ")


def test_df_e_distrital():
    j = jurisdicao_de("estaduais/DF/lei-organica/1993/lei-organica-df.md", {"uf": "DF"})

    assert j == Jurisdicao(esfera="distrital", uf="DF")


def test_municipal_usa_municipio_e_ibge_do_cabecalho():
    meta = {"municipio": "Tocos do Moji", "uf": "MG", "codigo_ibge": "3169059"}

    j = jurisdicao_de("municipais/MG/tocos-do-moji/emendas-lei-organica/2019/x.md", meta)

    assert j == Jurisdicao(esfera="municipal", uf="MG", municipio="Tocos do Moji", ibge="3169059")
