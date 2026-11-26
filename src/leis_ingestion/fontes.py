"""Download parcial das fontes em git e verificação de atualizações.

O download busca só o commit travado no fontes.toml (`--depth 1`), sem árvores
nem arquivos de antemão (`--filter=tree:0`), e faz checkout em modo cone só dos
diretórios listados. No ctresb/leis (~8 GB) isso dá alguns MB.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from leis_ingestion.config import Fonte


def _git(*args: str, cwd: Path, capturar: bool = False) -> str:
    resultado = subprocess.run(
        ["git", *args], cwd=cwd, check=True, text=True,
        capture_output=capturar,
    )
    return resultado.stdout.strip() if capturar else ""


def commit_atual(destino: Path) -> str | None:
    if not (destino / ".git").exists():
        return None
    try:
        return _git("rev-parse", "HEAD", cwd=destino, capturar=True)
    except subprocess.CalledProcessError:
        return None


def baixar(fonte: Fonte, destino: Path) -> None:
    """Deixa `destino` no commit travado, só com os caminhos da fonte."""
    destino.mkdir(parents=True, exist_ok=True)
    if not (destino / ".git").exists():
        _git("init", "--quiet", cwd=destino)
        _git("remote", "add", "origin", fonte.repo, cwd=destino)
    _git("sparse-checkout", "set", "--cone", "--sparse-index", *fonte.diretorios, cwd=destino)
    if commit_atual(destino) != fonte.commit:
        _git("fetch", "--quiet", "--depth", "1", "--filter=tree:0", "origin", fonte.commit, cwd=destino)
        _git("-c", "advice.detachedHead=false", "checkout", "--quiet", fonte.commit, cwd=destino)


def arquivos(fonte: Fonte, raiz: Path) -> list[Path]:
    """Expande os globs de `fonte.arquivos` dentro da raiz da fonte, em ordem."""
    encontrados: list[Path] = []
    for padrao in fonte.arquivos:
        casou = sorted(raiz.glob(padrao))
        if not casou:
            raise FileNotFoundError(f"{fonte.nome}: nenhum arquivo para '{padrao}' em {raiz}")
        encontrados.extend(casou)
    return encontrados


@dataclass
class Mudanca:
    status: str  # A (adicionado), M (modificado), D (apagado), R (renomeado)...
    caminho: str


def verificar(fonte: Fonte, destino: Path, ramo: str = "main") -> list[Mudanca]:
    """Lista o que mudou nos caminhos da fonte entre o commit travado e o `ramo` remoto.

    Busca só o último commit do ramo e compara as árvores restritas aos caminhos
    usados, então não precisa do histórico inteiro.
    """
    _git("fetch", "--quiet", "--depth", "1", "--filter=tree:0", "origin", ramo, cwd=destino)
    caminhos = [*fonte.arquivos, *fonte.diretorios]
    saida = _git(
        "diff", "--name-status", fonte.commit, "FETCH_HEAD", "--", *caminhos,
        cwd=destino, capturar=True,
    )
    mudancas = []
    for linha in saida.splitlines():
        status, *resto = linha.split("\t")
        mudancas.append(Mudanca(status=status, caminho=resto[-1]))
    return mudancas


def url_comparacao(fonte: Fonte, ramo: str = "main") -> str | None:
    if fonte.repo.startswith("https://github.com/"):
        return f"{fonte.repo.removesuffix('.git')}/compare/{fonte.commit}...{ramo}"
    return None
