"""Markdown de uma constituição → lista de Dispositivo (preâmbulo e artigos).

Testes: tests/test_parser.py (unidade, com tests/fixtures/cf_trecho.md) e
tests/test_gabarito_cf.py (a CF inteira contra o gabarito do normas.leg.br).

Sugestão de ordem: normalizar_numero → limpar_markdown → separar_notas →
eh_revogado → parsear_constituicao. As quatro primeiras são funções pequenas e
puras; a última usa todas elas.
"""

from __future__ import annotations

from leis_ingestion.modelo import Dispositivo

# Início do texto de uma anotação, dentro dos parênteses. Compare sem
# diferenciar maiúsculas: a CF tem "(Vide emenda Constitucional nº 2, de 1992)".
PREFIXOS_NOTA = (
    "Redação dada",
    "Incluído",
    "Incluída",
    "Vide",
    "Revogado",
    "Revogada",
    "Revogados",
    "Revogadas",
    "Regulamento",
    "Produção de efeito",
    "Renumerado",
    "Numerado",
    "Vigência",
    "Transformado",
)


def normalizar_numero(rotulo: str) -> str:
    """Rótulo do artigo, já sem os `**`, → número normalizado.

        "Art. 1º"      -> "1"
        "Art. 1º."     -> "1"      (ADCT da CF)
        "Art. 10."     -> "10"
        "Art. 37-A."   -> "37-A"
        "Artigo 1° -"  -> "1"      (SP: "Artigo", e ° em vez de º)

    Qualquer coisa que não seja rótulo de artigo ("Parágrafo único.", "§ 1º"):
    `ValueError`.
    """
    raise NotImplementedError("parser.normalizar_numero")


def limpar_markdown(texto: str) -> str:
    """Tira a formatação markdown de uma linha, mantendo o texto.

        "**Art. 1º** A República"          -> "Art. 1º A República"
        "**§ 1º** - Será assegurada"       -> "§ 1º - Será assegurada"
        "*(Última atualização: ADI 7436)*" -> "(Última atualização: ADI 7436)"
        "[texto compilado](https://x.y)"   -> "texto compilado"

    Também tira espaços nas pontas (o markdown usa dois espaços no fim da linha
    como quebra).
    """
    raise NotImplementedError("parser.limpar_markdown")


def separar_notas(texto: str) -> tuple[str, list[str]]:
    """Tira as anotações do texto compilado e devolve (texto, notas).

    Anotação é um trecho entre parênteses cujo conteúdo começa com um dos
    PREFIXOS_NOTA. As notas voltam sem os parênteses, na ordem em que aparecem.
    Parênteses que não são anotação ficam no texto.

        "IV - os valores sociais; (Vide Lei nº 13.874, de 2019)"
            -> ("IV - os valores sociais;", ["Vide Lei nº 13.874, de 2019"])

        "a forma (república ou monarquia constitucional) e o sistema"
            -> (mesmo texto, [])

    O texto devolvido não tem espaços duplicados nem nas pontas.
    """
    raise NotImplementedError("parser.separar_notas")


def eh_revogado(caput: str) -> bool:
    """O artigo inteiro foi revogado?

    Recebe o primeiro parágrafo do artigo já sem markdown, mas AINDA COM as
    notas (é delas que vem a informação):

        "Art. 171. (Revogado pela Emenda Constitucional nº 6, de 1995)"            -> True
        "Art. 117. e Parágrafo único. (Revogados pela Emenda Constitucional nº 24, de 1999)" -> True
        "Art. 6º São direitos sociais... (Redação dada pela Emenda Constitucional nº 90, de 2015)" -> False

    Só o caput importa: um inciso revogado ("IV - (Revogado pela EC 45...)") não
    revoga o artigo, e essa linha nem chega aqui.
    """
    raise NotImplementedError("parser.eh_revogado")


def parsear_constituicao(corpo: str) -> list[Dispositivo]:
    """Lê o corpo (sem cabeçalho YAML) linha a linha e devolve os dispositivos.

    Estado que o parser carrega enquanto lê:
      parte (começa "permanente"), titulo, capitulo, secao, subsecao e o
      dispositivo em construção.

    Headings (linha que começa com um ou mais `#` e espaço):
      - Fecham o dispositivo em construção.
      - O nível (`##`, `###`) varia entre arquivos: reconheça pela palavra
        inicial, sem diferenciar maiúsculas.
        TÍTULO   → titulo = texto do heading; zera capitulo, secao, subsecao
        CAPÍTULO → capitulo; zera secao, subsecao
        SEÇÃO    → secao; zera subsecao
        SUBSEÇÃO → subsecao
        PREÂMBULO → começa o dispositivo "preambulo" (numero None)
        ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS → parte = "adct";
                   zera titulo, capitulo, secao, subsecao
        qualquer outro (ex.: o título do documento) → ignorado
      - O texto guardado é o do heading sem os `#`:
        "TÍTULO II — Dos Direitos e Garantias Fundamentais", "Seção V".

    Artigos: linha que começa com o rótulo em negrito, `**Art. 5º**`,
      `**Art. 1º.**`, `**Artigo 1° -**`. Fecha o anterior e abre um novo com
      numero = normalizar_numero(rótulo) e a hierarquia atual.

    Linha começando com "Brasília," (data e assinaturas): fecha o dispositivo
      e tudo até o próximo heading é ignorado.

    Outras linhas não vazias, com um dispositivo aberto: são parágrafos dele.
      Fora de um dispositivo (título do documento, `> Fonte:`...): ignoradas.

    Cada dispositivo fechado vira um Dispositivo com:
      - texto: cada parágrafo passa por limpar_markdown e separar_notas;
        os parágrafos ficam unidos por "\\n". O rótulo fica no texto:
        "Art. 1º A República...".
      - notas: todas as notas do artigo, na ordem.
      - revogado: eh_revogado(primeiro parágrafo sem markdown e com notas).
        Sempre False no preâmbulo.
      - ordem: 1, 2, 3... na ordem do arquivo.
    """
    raise NotImplementedError("parser.parsear_constituicao")
