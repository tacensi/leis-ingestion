"""Liga as etapas: arquivo da fonte → frontmatter → normalização → parser → Documento.

Esta é a cola entre as partes. A lógica de cada etapa fica no módulo dela
(frontmatter.py, normaliza.py, parser.py), que é onde estão os testes.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from leis_ingestion import frontmatter, normaliza, parser
from leis_ingestion.config import Config, Fonte
from leis_ingestion.fontes import arquivos
from leis_ingestion.modelo import Documento, Norma


def _iso(valor) -> str | None:
    if valor is None or valor == "":
        return None
    return valor.isoformat() if hasattr(valor, "isoformat") else str(valor)


def montar_norma(meta: dict) -> Norma:
    if not meta.get("id"):
        raise ValueError(
            f"sem 'id' para a norma '{meta.get('titulo')}': defina em fontes.toml (metadados)"
        )
    tipo, nivel = normaliza.normalizar_tipo(meta["tipo"])
    data = _iso(meta["data"])
    return Norma(
        id=meta["id"],
        titulo=meta["titulo"],
        tipo=tipo,
        tipo_original=meta["tipo"],
        nivel=nivel,
        data=data,
        ano=int(data[:4]),
        fonte=meta.get("fonte"),
        versao_texto=meta.get("versao_texto") or None,
        baixado_em=_iso(meta.get("baixado_em")),
    )


def documentos_do_arquivo(caminho: Path, relativo: str, extra: dict) -> Iterator[Documento]:
    texto = caminho.read_text(encoding="utf-8")
    meta, corpo = frontmatter.separar(texto)
    meta = {**meta, **extra}
    norma = montar_norma(meta)
    jurisdicao = normaliza.jurisdicao_de(relativo, meta)
    for dispositivo in parser.parsear_constituicao(corpo):
        yield Documento(norma=norma, jurisdicao=jurisdicao, dispositivo=dispositivo)


def documentos_da_fonte(config: Config, fonte: Fonte) -> Iterator[Documento]:
    raiz = config.dir_fonte(fonte.nome)
    for caminho in arquivos(fonte, raiz):
        relativo = caminho.relative_to(raiz).as_posix()
        yield from documentos_do_arquivo(caminho, relativo, fonte.metadados.get(relativo, {}))
