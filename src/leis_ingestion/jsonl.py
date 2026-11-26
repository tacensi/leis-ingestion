"""Leitura e escrita de JSON Lines: um objeto JSON por linha."""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any


def gravar(caminho: Path, linhas: Iterable[dict[str, Any]]) -> int:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with caminho.open("w", encoding="utf-8") as f:
        for linha in linhas:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
            total += 1
    return total


def ler(caminho: Path) -> Iterator[dict[str, Any]]:
    with caminho.open(encoding="utf-8") as f:
        for linha in f:
            if linha.strip():
                yield json.loads(linha)
