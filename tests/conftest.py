from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
RAIZ = Path(__file__).parent.parent


@pytest.fixture
def fixtures() -> Path:
    return FIXTURES


@pytest.fixture
def ler_fixture():
    def ler(nome: str) -> str:
        return (FIXTURES / nome).read_text(encoding="utf-8")

    return ler
