"""O chefão da v1: a CF inteira contra o gabarito do normas.leg.br.

Precisa da fonte baixada (`uv run leis-ingestion baixar`, ou LEIS_FONTE_CTRESB_LEIS
no .env apontando um clone). Sem ela, os testes são pulados.

O gabarito (tests/fixtures/gabarito_cf.json) sai de tools/gerar_gabarito_cf.py.
"""

import json

import pytest

from leis_ingestion import config, frontmatter, parser, valida
from tests.conftest import FIXTURES, RAIZ

pytestmark = pytest.mark.dados

# Onde as duas fontes oficiais discordam entre si. Não é erro do parser.
DIVERGENCIAS_REVOGADOS = {
    # O Planalto marca como revogado pela EC 126/2022; o normas.leg.br só tem a
    # versão de inclusão (EC 126/2022).
    ("adct", "111-A"),
}


@pytest.fixture(scope="module")
def gabarito():
    return json.loads((FIXTURES / "gabarito_cf.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cf():
    cfg = config.carregar(RAIZ)
    caminho = cfg.dir_fonte("ctresb-leis") / "constituicao.md"
    if not caminho.exists():
        pytest.skip(f"fonte não baixada ({caminho}); rode: uv run leis-ingestion baixar")
    _, corpo = frontmatter.separar(caminho.read_text(encoding="utf-8"))
    return parser.parsear_constituicao(corpo)


def artigos(dispositivos):
    return [d for d in dispositivos if d.dispositivo == "artigo"]


def test_preambulo_e_o_primeiro(cf):
    assert cf[0].dispositivo == "preambulo"
    assert sum(d.dispositivo == "preambulo" for d in cf) == 1


def test_quantidade_de_artigos(cf, gabarito):
    for parte in ("permanente", "adct"):
        esperado = sum(a["parte"] == parte for a in gabarito["artigos"])
        assert sum(a.parte == parte for a in artigos(cf)) == esperado, parte


def test_mesmos_artigos_que_o_gabarito(cf, gabarito):
    esperado = {(a["parte"], a["numero"]) for a in gabarito["artigos"]}
    obtido = {(a.parte, a.numero) for a in artigos(cf)}

    assert sorted(obtido - esperado) == [], "artigos a mais no parser"
    assert sorted(esperado - obtido) == [], "artigos faltando no parser"


def test_mesmos_revogados_que_o_gabarito(cf, gabarito):
    esperado = {(a["parte"], a["numero"]) for a in gabarito["artigos"] if a["revogado"]}
    obtido = {(a.parte, a.numero) for a in artigos(cf) if a.revogado}

    assert sorted((obtido - esperado) - DIVERGENCIAS_REVOGADOS) == [], "revogados a mais"
    assert sorted((esperado - obtido) - DIVERGENCIAS_REVOGADOS) == [], "revogados faltando"


def test_todo_artigo_permanente_tem_titulo(cf):
    sem = [a.numero for a in artigos(cf) if a.parte == "permanente" and a.titulo is None]

    assert sem == []


def test_validacao_nao_acha_problemas(cf):
    assert valida.validar(cf) == []
