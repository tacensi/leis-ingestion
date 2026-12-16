"""Testes da infraestrutura (config, modelo, carga, avaliação). Já passam."""

from pathlib import Path

from leis_ingestion import carga, config
from leis_ingestion.avaliacao import carregar_consultas
from leis_ingestion.modelo import Dispositivo, Documento, Jurisdicao, Norma
from tests.conftest import RAIZ

NORMA = Norma(
    id="br-cf-1988",
    titulo="Constituição da República Federativa do Brasil de 1988",
    tipo="constituicao",
    tipo_original="Constituição Federal",
    nivel="constitucional",
    data="1988-10-05",
    ano=1988,
)


def doc(dispositivo="artigo", numero="5", parte="permanente"):
    return Documento(
        norma=NORMA,
        jurisdicao=Jurisdicao(esfera="federal"),
        dispositivo=Dispositivo(
            parte=parte, dispositivo=dispositivo, numero=numero, ordem=1, texto="Art. 5º Todos..."
        ),
    )


def test_id_do_documento():
    assert doc().id == "br-cf-1988-permanente-art-5"
    assert doc(parte="adct").id == "br-cf-1988-adct-art-5"
    assert doc(dispositivo="preambulo", numero=None).id == "br-cf-1988-permanente-preambulo"


def test_documento_vai_e_volta_do_es():
    d = doc()

    assert Documento.de_es({"_id": d.id, **d.para_es()}) == d


def _campos_mapping(props: dict, prefixo: str = "") -> set[str]:
    campos = set()
    for nome, definicao in props.items():
        if "properties" in definicao:
            campos |= _campos_mapping(definicao["properties"], f"{prefixo}{nome}.")
        else:
            campos.add(prefixo + nome)
    return campos


def _campos_doc(corpo: dict, prefixo: str = "") -> set[str]:
    campos = set()
    for nome, valor in corpo.items():
        if isinstance(valor, dict):
            campos |= _campos_doc(valor, f"{prefixo}{nome}.")
        else:
            campos.add(prefixo + nome)
    return campos


def test_mapping_e_modelo_tem_os_mesmos_campos():
    """O índice é "dynamic": "strict". Campo novo no modelo exige campo no mapping."""
    assert _campos_doc(doc().para_es()) == _campos_mapping(carga.MAPPING["mappings"]["properties"])


def test_acoes_do_bulk():
    d = doc()
    [acao] = carga.acoes([{"_id": d.id, **d.para_es()}], "constituicoes-v1")

    assert acao["_index"] == "constituicoes-v1"
    assert acao["_id"] == d.id
    assert "_id" not in acao["_source"]


def test_fontes_toml():
    fontes = config.ler_fontes(RAIZ / "fontes.toml")
    leis = fontes["ctresb-leis"]

    assert leis.repo == "https://github.com/ctresb/leis"
    assert len(leis.commit) == 40
    assert "constituicao.md" in leis.arquivos
    assert leis.metadados["constituicao.md"]["id"] == "br-cf-1988"
    assert leis.variavel_local == "LEIS_FONTE_CTRESB_LEIS"


def test_fonte_local_pelo_env(monkeypatch, tmp_path):
    monkeypatch.setenv("LEIS_FONTE_CTRESB_LEIS", str(tmp_path))
    cfg = config.carregar(RAIZ)

    assert cfg.dir_fonte("ctresb-leis") == tmp_path
    assert cfg.fonte_e_local("ctresb-leis")


def test_consultas_de_avaliacao_sao_validas():
    """carregar_consultas já recusa tipo inválido, grau fora de 0–2 e consulta sem relevante."""
    consultas = carregar_consultas(RAIZ / "avaliacao" / "consultas.toml")

    assert consultas
    assert len({c.id for c in consultas}) == len(consultas)
    for c in consultas:
        assert c.texto and c.relevantes


def test_consultas_apontam_para_artigos_do_gabarito():
    import json

    gabarito = json.loads((RAIZ / "tests/fixtures/gabarito_cf.json").read_text(encoding="utf-8"))
    ids = {f"br-cf-1988-{a['parte']}-art-{a['numero']}" for a in gabarito["artigos"]}
    ids.add("br-cf-1988-permanente-preambulo")  # o gabarito só lista artigos

    for c in carregar_consultas(RAIZ / "avaliacao" / "consultas.toml"):
        assert set(c.graus) <= ids, c.id


def test_consulta_invalida_e_recusada(tmp_path):
    import pytest

    base = '[[consultas]]\nid = "x"\ntexto = "x"\n'
    casos = {
        "tipo": base + 'tipo = "outro"\n[consultas.relevantes]\n"a" = 2\n',
        "grau": base + 'tipo = "literal"\n[consultas.relevantes]\n"a" = 3\n',
        "relevante": base + 'tipo = "literal"\n[consultas.relevantes]\n"a" = 0\n',
    }
    for esperado, conteudo in casos.items():
        arquivo = tmp_path / f"{esperado}.toml"
        arquivo.write_text(conteudo, encoding="utf-8")
        with pytest.raises(ValueError, match=esperado):
            carregar_consultas(arquivo)


def test_relevantes_sao_os_de_grau_1_ou_mais():
    from leis_ingestion.avaliacao import Consulta

    c = Consulta(id="x", tipo="literal", texto="x", graus={"a": 2, "b": 1, "c": 0})

    assert c.relevantes == {"a", "b"}


def test_cli_tem_os_comandos():
    from leis_ingestion.cli import COMANDOS, construir_parser

    assert set(COMANDOS) == {"baixar", "verificar-fontes", "parsear", "validar", "ingerir", "indexar", "avaliar"}
    assert construir_parser().parse_args(["ingerir", "--versao", "2"]).versao == 2
    assert isinstance(construir_parser().parse_args(["parsear"]).saida, Path)
