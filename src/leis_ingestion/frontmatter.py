"""Separa o cabeçalho YAML do corpo de um arquivo markdown.

Testes: tests/test_frontmatter.py
"""

from __future__ import annotations

from typing import Any

import yaml

DELIMITADOR = "---"


def separar(texto: str) -> tuple[dict[str, Any], str]:
    """Devolve (metadados, corpo).

    O cabeçalho fica entre uma linha `---` na primeira linha do arquivo e a
    próxima linha `---`:

        ---
        titulo: "Constituição do Estado de São Paulo"
        data: 1989-10-05
        ---
        # Constituição do Estado de São Paulo

    - Os metadados são o YAML do cabeçalho, lido com `yaml.safe_load`. Datas
      sem aspas (`1989-10-05`) viram `datetime.date`; com aspas, ficam string.
      Não converta nada aqui.
    - O corpo é o texto depois da linha `---` de fechamento.
    - Sem cabeçalho (o arquivo não começa com `---`): `({}, texto)`, intacto.
    - Cabeçalho vazio (`---` seguido de `---`): `({}, corpo)`.
    - Cabeçalho aberto e nunca fechado: `ValueError`.
    """
    linhas = texto.split("\n")

    if linhas[0].strip() != DELIMITADOR:
        return {}, texto

    for i, linha in enumerate(linhas[1:], start=1):
        if linha.strip() == DELIMITADOR:
            cabecalho = "\n".join(linhas[1:i])
            corpo = "\n".join(linhas[i + 1 :])
            metadados = yaml.safe_load(cabecalho) or {}
            return metadados, corpo

    raise ValueError("cabeçalho YAML aberto com '---' e nunca fechado")
