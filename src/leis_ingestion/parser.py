"""Markdown de uma constituição → lista de Dispositivo (preâmbulo e artigos).

Testes: tests/test_parser.py (unidade, com tests/fixtures/cf_trecho.md) e
tests/test_gabarito_cf.py (a CF inteira contra o gabarito do normas.leg.br).

As quatro primeiras funções são pequenas e puras (recebem texto, devolvem
texto); parsear_constituicao usa todas elas.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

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

# --- expressões regulares ------------------------------------------------------
#
# Compiladas uma vez, no carregamento do módulo. O prefixo r"..." (string crua)
# evita ter que dobrar as barras invertidas.

# Rótulo do artigo: "Art. 5º", "Art. 1º.", "Art. 37-A.", "Artigo 1° -".
#   Art(?:igo)?\.?   "Art", "Art." ou "Artigo"  ((?:...) agrupa sem capturar)
#   (\d+)            o número                  (grupo 1)
#   [º°]?            ordinal opcional, com os dois símbolos usados nas fontes
#   (-[A-Z])?        sufixo opcional: "-A"     (grupo 2)
#   [.\-–]?          pontuação opcional no fim: ".", "-" ou "–"
ROTULO_ARTIGO = re.compile(r"^Art(?:igo)?\.?\s*(\d+)\s*[º°]?\s*(-[A-Z])?\s*[.\-–]?\s*$")

# O mesmo rótulo no começo de um texto, seguido do resto do caput.
# "Art. 5º Todos são iguais" → casa "Art. 5º ". Sem o $ do ROTULO_ARTIGO.
PREFIXO_ROTULO = re.compile(r"^Art(?:igo)?\.?\s*\d+\s*[º°]?\s*(-[A-Z])?\s*[.\-–]?\s*")

# Linha que abre um artigo: o rótulo em negrito no começo. "**Art. 5º** Todos..."
LINHA_ARTIGO = re.compile(r"^\*\*(Art(?:igo)?\.?\s*\d+[^*]*)\*\*")

# Heading markdown: um a seis "#", espaço, texto.
LINHA_HEADING = re.compile(r"^#{1,6}\s+(.*\S)\s*$")

# Link markdown: [texto](url) → grupo 1 é o texto.
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")

# Itálico com um asterisco de cada lado, sem pegar asteriscos soltos.
ITALICO = re.compile(r"(?<!\w)\*(\S(?:.*?\S)?)\*(?!\w)")

# Anotação: "(" + um dos prefixos + qualquer coisa sem parênteses + ")".
# re.escape protege caracteres especiais dos prefixos; re.IGNORECASE ignora caixa.
NOTA = re.compile(
    r"\(\s*((?:" + "|".join(re.escape(p) for p in PREFIXOS_NOTA) + r")[^()]*)\)",
    re.IGNORECASE,
)

# Anotação SEM parênteses: só no fim do parágrafo, depois de pontuação ou de "; e",
# e com o prefixo em maiúscula (sem IGNORECASE, para não pegar "incluído o de
# transporte coletivo"). "princípios: Incluído pela Emenda Constitucional nº 71, de 2012"
#   (?:(?<=[.;:,])|(?<=\se))   antes: pontuação, ou " e"  (lookbehind: olha sem consumir;
#                              dois lookbehinds porque cada um precisa de largura fixa)
#   \s+\(?                     espaço e, às vezes, um "(" que nunca fecha (art. 40, § 1º)
#   ((?:prefixos)[^()\n]*?)    a nota                     (grupo 1)
#   \s*$                       e mais nada até o fim
NOTA_FINAL = re.compile(
    r"(?:(?<=[.;:,])|(?<=\se))\s+\(?((?:" + "|".join(re.escape(p) for p in PREFIXOS_NOTA) + r")[^()\n]*?)\s*$"
)


# --- funções pequenas -------------------------------------------------------------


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
    m = ROTULO_ARTIGO.match(rotulo.strip())
    if m is None:
        raise ValueError(f"não é rótulo de artigo: {rotulo!r}")
    numero, sufixo = m.group(1), m.group(2)
    return numero + (sufixo or "")


def limpar_markdown(texto: str) -> str:
    """Tira a formatação markdown de uma linha, mantendo o texto.

        "**Art. 1º** A República"          -> "Art. 1º A República"
        "**§ 1º** - Será assegurada"       -> "§ 1º - Será assegurada"
        "*(Última atualização: ADI 7436)*" -> "(Última atualização: ADI 7436)"
        "[texto compilado](https://x.y)"   -> "texto compilado"

    Também tira espaços nas pontas (o markdown usa dois espaços no fim da linha
    como quebra).
    """
    texto = LINK.sub(r"\1", texto)
    texto = texto.replace("**", "")
    texto = ITALICO.sub(r"\1", texto)
    return texto.strip()


def separar_notas(texto: str) -> tuple[str, list[str]]:
    """Tira as anotações do texto compilado e devolve (texto, notas).

    Anotação é um trecho entre parênteses cujo conteúdo começa com um dos
    PREFIXOS_NOTA. As notas voltam sem os parênteses, na ordem em que aparecem.
    Parênteses que não são anotação ficam no texto.

        "IV - os valores sociais; (Vide Lei nº 13.874, de 2019)"
            -> ("IV - os valores sociais;", ["Vide Lei nº 13.874, de 2019"])

        "a forma (república ou monarquia constitucional) e o sistema"
            -> (mesmo texto, [])

    Também tira a anotação sem parênteses no fim do parágrafo (NOTA_FINAL):

        "V - a filiação partidária; Regulamento"
            -> ("V - a filiação partidária;", ["Regulamento"])

    O texto devolvido não tem espaços duplicados nem nas pontas.
    """
    notas = [m.group(1).strip() for m in NOTA.finditer(texto)]
    limpo = NOTA.sub(" ", texto)
    # final = NOTA_FINAL.search(limpo)
    # if final is not None:
    #     notas.append(final.group(1))
    #     limpo = limpo[: final.start()]
    if final := NOTA_FINAL.search(limpo):
        notas.append(final.group(1))
        limpo = limpo[: final.start()]
    limpo = re.sub(r"\s+", " ", limpo).strip()  # espaços duplicados → um
    limpo = re.sub(r"\s+([.;,:])", r"\1", limpo)  # "direitos ." → "direitos."
    return limpo, notas


def tirar_rotulo(caput: str) -> str:
    """Tira o rótulo do começo do caput, já sem markdown.

        "Art. 1º A República Federativa"  -> "A República Federativa"
        "Art. 1º. Os Ministros"           -> "Os Ministros"      (ADCT)
        "Artigo 1° - O Estado"            -> "O Estado"          (SP)
        "Art. 171."                       -> ""                  (revogado)
        "Parágrafo único. Todo o poder"   -> sem mudança

    O número continua no campo `numero`; o rótulo dá para remontar dele.
    """
    return PREFIXO_ROTULO.sub("", caput, count=1)


def eh_revogado(caput: str) -> bool:
    """O artigo inteiro foi revogado?

    Recebe o primeiro parágrafo do artigo já sem markdown, mas AINDA COM as
    notas (é delas que vem a informação):

        "Art. 171. (Revogado pela Emenda Constitucional nº 6, de 1995)"            -> True
        "Art. 117. e Parágrafo único. (Revogados pela Emenda Constitucional nº 24, de 1999)" -> True
        "Art. 6º São direitos sociais... (Redação dada pela Emenda Constitucional nº 90, de 2015)" -> False

    Só o caput importa: um inciso revogado ("IV - (Revogado pela EC 45...)") não
    revoga o artigo, e essa linha nem chega aqui.

    Regra: há uma nota de revogação e, tirando o rótulo e as notas, não sobra
    texto de verdade (no máximo "e Parágrafo único.").
    """
    sem_notas, notas = separar_notas(caput)
    if not any(nota.lower().startswith("revogad") for nota in notas):
        return False

    resto = tirar_rotulo(sem_notas).strip()
    resto = re.sub(r"^e\s+Parágrafo único\.?", "", resto, flags=re.IGNORECASE).strip()
    return resto in ("", ".")


# --- o parser ------------------------------------------------------------------------

# Níveis da hierarquia, do maior para o menor. Definir um nível zera os de baixo.
NIVEIS = ("titulo", "capitulo", "secao", "subsecao")

# Palavra inicial do heading (sem acento, maiúscula) → nível.
# SUBSECAO vem antes de SECAO: "SUBSECAO..." também não começa com "SECAO",
# mas a ordem deixa a intenção clara.
PALAVRA_NIVEL = (
    ("TITULO", "titulo"),
    ("CAPITULO", "capitulo"),
    ("SUBSECAO", "subsecao"),
    ("SECAO", "secao"),
)

ADCT = "ATO DAS DISPOSICOES CONSTITUCIONAIS TRANSITORIAS"


def _chave(texto: str) -> str:
    """'Seção I — Do DF' → 'SECAO I — DO DF': sem acento e em maiúsculas, para comparar."""
    decomposto = unicodedata.normalize("NFD", texto)
    sem_acento = "".join(c for c in decomposto if unicodedata.category(c) != "Mn")
    return sem_acento.upper()


@dataclass
class _Aberto:
    """Dispositivo em construção enquanto o parser lê as linhas dele."""

    parte: str
    dispositivo: str
    numero: str | None
    hierarquia: dict[str, str | None]
    paragrafos: list[str] = field(default_factory=list)


def _fechar(aberto: _Aberto | None, saida: list[Dispositivo]) -> None:
    """Transforma o dispositivo aberto num Dispositivo e acrescenta em `saida`."""
    if aberto is None:
        return

    paragrafos = [limpar_markdown(p) for p in aberto.paragrafos]
    textos: list[str] = []
    notas: list[str] = []
    for paragrafo in paragrafos:
        texto, notas_do_paragrafo = separar_notas(paragrafo)
        textos.append(texto)
        notas.extend(notas_do_paragrafo)

    revogado = aberto.dispositivo == "artigo" and bool(paragrafos) and eh_revogado(paragrafos[0])
    if aberto.dispositivo == "artigo" and textos:
        textos[0] = tirar_rotulo(textos[0])

    saida.append(
        Dispositivo(
            parte=aberto.parte,
            dispositivo=aberto.dispositivo,
            numero=aberto.numero,
            ordem=len(saida) + 1,
            texto="\n".join(textos),
            notas=notas,
            revogado=revogado,
            **aberto.hierarquia,
        )
    )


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
        os parágrafos ficam unidos por "\\n". O rótulo sai do texto
        (tirar_rotulo): "A República...". Artigo revogado fica com texto vazio.
      - notas: todas as notas do artigo, na ordem.
      - revogado: eh_revogado(primeiro parágrafo sem markdown e com notas).
        Sempre False no preâmbulo.
      - ordem: 1, 2, 3... na ordem do arquivo.
    """
    saida: list[Dispositivo] = []
    parte = "permanente"
    hierarquia: dict[str, str | None] = dict.fromkeys(NIVEIS)  # todos None
    aberto: _Aberto | None = None
    nas_assinaturas = False

    for linha in corpo.split("\n"):
        heading = LINHA_HEADING.match(linha)
        if heading:
            _fechar(aberto, saida)
            aberto = None
            nas_assinaturas = False

            texto = heading.group(1)
            chave = _chave(texto)

            if chave.startswith("PREAMBULO"):
                aberto = _Aberto(parte, "preambulo", None, dict(hierarquia))
            elif chave.startswith(ADCT):
                parte = "adct"
                hierarquia = dict.fromkeys(NIVEIS)
            else:
                for palavra, nivel in PALAVRA_NIVEL:
                    if chave.startswith(palavra):
                        hierarquia[nivel] = texto
                        for abaixo in NIVEIS[NIVEIS.index(nivel) + 1 :]:
                            hierarquia[abaixo] = None
                        break
            continue

        if nas_assinaturas or not linha.strip():
            continue

        if linha.startswith("Brasília,"):
            _fechar(aberto, saida)
            aberto = None
            nas_assinaturas = True
            continue

        artigo = LINHA_ARTIGO.match(linha)
        if artigo:
            _fechar(aberto, saida)
            numero = normalizar_numero(artigo.group(1))
            aberto = _Aberto(parte, "artigo", numero, dict(hierarquia), [linha])
            continue

        if aberto is not None:
            aberto.paragrafos.append(linha)

    _fechar(aberto, saida)
    return saida
