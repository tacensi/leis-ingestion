"""Linha de comando: `uv run leis-ingestion <comando>`.

Ordem normal: baixar → parsear → validar → ingerir → avaliar.
Busca semântica (v2): indexar --modelo X → avaliar --modelo X.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

from leis_ingestion import avaliacao, busca, carga, fontes, jsonl, pipeline, valida
from leis_ingestion.config import Config, carregar
from leis_ingestion.modelo import Documento

SAIDA_PADRAO = Path("dados/documentos.jsonl")
MODELOS_PADRAO = Path("modelos.toml")


def cmd_baixar(config: Config, args: argparse.Namespace) -> int:
    for nome, fonte in config.fontes.items():
        destino = config.dir_fonte(nome)
        if config.fonte_e_local(nome):
            atual = fontes.commit_atual(destino)
            aviso = "" if atual == fonte.commit else f" (AVISO: está em {atual}, o travado é {fonte.commit})"
            print(f"{nome}: usando o clone local em {destino}{aviso}")
            continue
        print(f"{nome}: baixando {fonte.commit[:12]} em {destino}")
        fontes.baixar(fonte, destino)
    return 0


def cmd_verificar_fontes(config: Config, args: argparse.Namespace) -> int:
    houve = False
    for nome, fonte in config.fontes.items():
        mudancas = fontes.verificar(fonte, config.dir_fonte(nome), ramo=args.ramo)
        if not mudancas:
            print(f"{nome}: sem mudanças nos arquivos usados desde {fonte.commit[:12]}")
            continue
        houve = True
        print(f"{nome}: {len(mudancas)} arquivo(s) mudaram desde {fonte.commit[:12]}:")
        for m in mudancas:
            print(f"  {m.status}\t{m.caminho}")
        if url := fontes.url_comparacao(fonte, args.ramo):
            print(f"  {url}")
    return 1 if houve else 0


def cmd_parsear(config: Config, args: argparse.Namespace) -> int:
    def linhas():
        for fonte in config.fontes.values():
            for doc in pipeline.documentos_da_fonte(config, fonte):
                yield {"_id": doc.id, **doc.para_es()}

    total = jsonl.gravar(args.saida, linhas())
    print(f"{total} documentos em {args.saida}")
    return 0


def cmd_validar(config: Config, args: argparse.Namespace) -> int:
    dispositivos = [Documento.de_es(linha).dispositivo for linha in jsonl.ler(args.entrada)]
    problemas = valida.validar(dispositivos)
    for p in problemas:
        print(f"{p.regra}\t{p.parte}\t{p.numero}\t{p.detalhe}")
    print(f"{len(dispositivos)} dispositivos, {len(problemas)} problema(s)")
    return 1 if problemas else 0


def cmd_ingerir(config: Config, args: argparse.Namespace) -> int:
    es = carga.cliente(config)
    resultado = carga.ingerir(
        es, jsonl.ler(args.entrada), alias=config.indice, versao=args.versao, recriar=args.recriar
    )
    print(f"{resultado.indexados} documentos em {resultado.indice}")
    if resultado.erros:
        print(f"{len(resultado.erros)} erro(s); o alias '{config.indice}' NÃO foi trocado. Primeiro:")
        print(json.dumps(resultado.erros[0], ensure_ascii=False, indent=2))
        return 1
    print(f"alias '{config.indice}' → {resultado.indice}")
    return 0


def _presets(args: argparse.Namespace):
    """(todos os presets do modelos.toml, o preset de --modelo)."""
    # Imports dentro das funções da v2: embeddings traz o numpy (e o PyTorch,
    # sob demanda), que os comandos da v1 não precisam carregar.
    from leis_ingestion import embeddings

    presets = embeddings.ler_modelos(args.modelos)
    if args.modelo not in presets:
        raise SystemExit(f"modelo {args.modelo!r} não está em {args.modelos}; opções: {', '.join(presets)}")
    return presets, presets[args.modelo]


def cmd_indexar(config: Config, args: argparse.Namespace) -> int:
    from leis_ingestion import pedacos, semantica

    presets, preset = _presets(args)
    limites = pedacos.limites(presets.values())
    resultado, n_pedacos, do_cache = semantica.indexar(
        carga.cliente(config), list(jsonl.ler(args.entrada)), preset, limites,
        alias=config.indice, pasta_cache=config.dados / "vetores", recriar=args.recriar,
    )
    origem = "do cache" if do_cache else "calculados agora"
    print(f"{resultado.indexados} documentos, {n_pedacos} pedaços (vetores {origem}) em {resultado.indice}")
    if resultado.erros:
        print(f"{len(resultado.erros)} erro(s). Primeiro:")
        print(json.dumps(resultado.erros[0], ensure_ascii=False, indent=2))
        return 1
    return 0


def cmd_avaliar(config: Config, args: argparse.Namespace) -> int:
    es = carga.cliente(config)
    consultas = avaliacao.carregar_consultas(args.consultas)
    tamanho = avaliacao.TAMANHO_RUN
    if args.modelo:
        from leis_ingestion import embeddings, semantica

        presets, preset = _presets(args)
        codificador = embeddings.Codificador(preset)
        vetores = codificador.consultas([c.texto for c in consultas])
        indice = semantica.nome_indice(config.indice, preset.chave)
        corpos = [busca.consulta_knn(v.tolist(), tamanho) for v in vetores]
        sistema = {
            "modelo": preset.chave,
            "nome": preset.nome,
            "dims": codificador.dims,
            "chunking": {"metodo": "estrutura, caput repetido", "limites": list(presets)},
        }
    else:
        indice = config.indice
        corpos = [busca.consulta_bm25(c.texto, tamanho) for c in consultas]
        sistema = {"modelo": "bm25"}
    resultados = avaliacao.avaliar(es, indice, consultas, corpos)

    def linha(nome: str, valores: dict[str, float]) -> str:
        return f"{nome:<32} " + "  ".join(f"{n}={v:.3f}" for n, v in valores.items())

    for r in resultados:
        print(linha(f"{r.consulta.id} ({r.consulta.tipo})", r.metricas))
    print()
    por_tipo = avaliacao.resumo_por_tipo(resultados)
    for tipo, medias_tipo in por_tipo.items():
        print(linha(f"média {tipo}", medias_tipo))
    medias = avaliacao.resumo(resultados)
    print(linha("MÉDIA GERAL", medias))
    print(f"\nprincipal: {avaliacao.METRICA_PRINCIPAL} = {medias[avaliacao.METRICA_PRINCIPAL]:.3f}")

    if args.saida:
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(
            json.dumps(
                {
                    "data": date.today().isoformat(),
                    # o índice de verdade, mesmo quando se consultou o alias
                    "indice": next(iter(es.indices.get(index=indice))),
                    **sistema,
                    "tamanho_run": tamanho,
                    # runs só se comparam se o gabarito era o mesmo
                    "consultas_sha256": hashlib.sha256(args.consultas.read_bytes()).hexdigest(),
                    "media": medias,
                    "por_tipo": por_tipo,
                    "consultas": [
                        {
                            "id": r.consulta.id,
                            "tipo": r.consulta.tipo,
                            "ranking": r.ranking,
                            "scores": r.scores,
                            "metricas": r.metricas,
                        }
                        for r in resultados
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"resultados em {args.saida}")
    return 0


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="leis-ingestion", description=__doc__)
    sub = p.add_subparsers(dest="comando", required=True)

    sub.add_parser("baixar", help="baixa as fontes no commit travado do fontes.toml")

    v = sub.add_parser("verificar-fontes", help="mostra o que mudou nas fontes desde o commit travado")
    v.add_argument("--ramo", default="main")

    pa = sub.add_parser("parsear", help="fontes → JSONL de documentos")
    pa.add_argument("--saida", type=Path, default=SAIDA_PADRAO)

    va = sub.add_parser("validar", help="checa o JSONL (buracos, duplicatas, textos, hierarquia)")
    va.add_argument("--entrada", type=Path, default=SAIDA_PADRAO)

    i = sub.add_parser("ingerir", help="JSONL → índice versionado + alias")
    i.add_argument("--entrada", type=Path, default=SAIDA_PADRAO)
    i.add_argument("--versao", type=int, default=1)
    i.add_argument("--recriar", action="store_true", help="apaga o índice da versão se já existir")

    ix = sub.add_parser("indexar", help="JSONL → índice semântico de um modelo (pedaços + vetores)")
    ix.add_argument("--modelo", required=True, help="chave do modelos.toml, ex.: e5-base")
    ix.add_argument("--modelos", type=Path, default=MODELOS_PADRAO)
    ix.add_argument("--entrada", type=Path, default=SAIDA_PADRAO)
    ix.add_argument("--recriar", action="store_true", help="apaga o índice do modelo se já existir")

    a = sub.add_parser("avaliar", help="roda as consultas de avaliação e calcula as métricas")
    a.add_argument("--consultas", type=Path, default=Path("avaliacao/consultas.toml"))
    a.add_argument("--modelo", help="avalia o índice semântico deste modelo; sem ele, o BM25")
    a.add_argument("--modelos", type=Path, default=MODELOS_PADRAO)
    a.add_argument(
        "--saida", type=Path,
        help="grava rankings e métricas em JSON (ex.: avaliacao/resultados/v1.json)",
    )
    return p


COMANDOS = {
    "baixar": cmd_baixar,
    "verificar-fontes": cmd_verificar_fontes,
    "parsear": cmd_parsear,
    "validar": cmd_validar,
    "ingerir": cmd_ingerir,
    "indexar": cmd_indexar,
    "avaliar": cmd_avaliar,
}


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    config = carregar()
    try:
        return COMANDOS[args.comando](config, args)
    except NotImplementedError as e:
        print(f"ainda não implementado: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
