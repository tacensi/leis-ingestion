"""Configuração: variáveis do .env e fontes do fontes.toml."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Fonte:
    nome: str
    repo: str
    commit: str
    diretorios: list[str] = field(default_factory=list)
    arquivos: list[str] = field(default_factory=list)
    metadados: dict[str, dict] = field(default_factory=dict)

    @property
    def variavel_local(self) -> str:
        """Variável do .env que aponta um clone local: LEIS_FONTE_CTRESB_LEIS."""
        return "LEIS_FONTE_" + self.nome.upper().replace("-", "_")


@dataclass
class Config:
    raiz: Path
    dados: Path
    fontes: dict[str, Fonte]
    es_url: str = "http://localhost:9200"
    es_api_key: str | None = None
    es_usuario: str | None = None
    es_senha: str | None = None
    indice: str = "constituicoes"

    def dir_fonte(self, nome: str) -> Path:
        """Onde a fonte está no disco: o clone local do .env ou dados/fontes/<nome>."""
        local = os.environ.get(self.fontes[nome].variavel_local)
        return Path(local).expanduser() if local else self.dados / "fontes" / nome

    def fonte_e_local(self, nome: str) -> bool:
        return bool(os.environ.get(self.fontes[nome].variavel_local))


def ler_fontes(caminho: Path) -> dict[str, Fonte]:
    with caminho.open("rb") as f:
        bruto = tomllib.load(f)
    return {nome: Fonte(nome=nome, **campos) for nome, campos in bruto.get("fontes", {}).items()}


def carregar(raiz: Path | None = None) -> Config:
    """Lê .env e fontes.toml a partir da raiz do projeto (por padrão, o diretório atual)."""
    raiz = (raiz or Path(os.environ.get("LEIS_RAIZ", Path.cwd()))).resolve()
    load_dotenv(raiz / ".env")
    return Config(
        raiz=raiz,
        dados=Path(os.environ.get("LEIS_DADOS", raiz / "dados")).expanduser(),
        fontes=ler_fontes(raiz / "fontes.toml"),
        es_url=os.environ.get("ES_URL", "http://localhost:9200"),
        es_api_key=os.environ.get("ES_API_KEY") or None,
        es_usuario=os.environ.get("ES_USUARIO") or None,
        es_senha=os.environ.get("ES_SENHA") or None,
        indice=os.environ.get("LEIS_INDICE", "constituicoes"),
    )
