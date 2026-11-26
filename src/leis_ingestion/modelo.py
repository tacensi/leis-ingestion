"""O contrato dos dados: o que o parser produz e o que vai para o Elasticsearch.

- `Dispositivo` é a saída do parser: um artigo (ou o preâmbulo) com a posição
  dele na hierarquia. Não sabe de qual norma veio.
- `Norma` e `Jurisdicao` vêm do cabeçalho YAML (ou do fontes.toml) e da
  normalização.
- `Documento` junta os três e é o que vira uma linha do JSONL e um documento do
  índice.

Se mudar um campo aqui, mude o MAPPING em carga.py: o índice usa
"dynamic": "strict" e recusa campos que não conhece. O teste
tests/test_carga.py confere que os dois estão de acordo.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Jurisdicao:
    esfera: str  # federal | estadual | distrital | municipal
    uf: str | None = None  # "SP"
    municipio: str | None = None  # nome, só para exibir
    ibge: str | None = None  # código IBGE: use para filtrar


@dataclass
class Norma:
    id: str  # slug estável usado no _id: "br-cf-1988", "sp-ce-1989"
    titulo: str
    tipo: str  # canônico: "constituicao", "lei_ordinaria"...
    tipo_original: str  # como veio da fonte: "Constituição Federal"
    nivel: str  # constitucional | legal | infralegal
    data: str  # ISO 8601: "1988-10-05"
    ano: int
    vigente: bool = True
    fonte: str | None = None  # URL do texto na origem
    versao_texto: str | None = None
    baixado_em: str | None = None  # ISO 8601


@dataclass
class Dispositivo:
    parte: str  # permanente | adct
    dispositivo: str  # artigo | preambulo
    numero: str | None  # "5", "37-A"; None no preâmbulo
    ordem: int  # posição no arquivo, começando em 1
    texto: str  # texto limpo: sem markdown e sem anotações
    notas: list[str] = field(default_factory=list)  # "Redação dada pela EC nº 90, de 2015"
    revogado: bool = False  # o artigo inteiro deixou de valer
    titulo: str | None = None  # "TÍTULO II — Dos Direitos e Garantias Fundamentais"
    capitulo: str | None = None
    secao: str | None = None
    subsecao: str | None = None


@dataclass
class Documento:
    norma: Norma
    jurisdicao: Jurisdicao
    dispositivo: Dispositivo

    @property
    def id(self) -> str:
        """_id determinístico: reingerir sobrescreve em vez de duplicar.

        Exemplos: "br-cf-1988-permanente-art-5", "br-cf-1988-adct-art-5",
        "br-cf-1988-permanente-preambulo".
        """
        d = self.dispositivo
        sufixo = f"art-{d.numero}" if d.dispositivo == "artigo" else d.dispositivo
        return f"{self.norma.id}-{d.parte}-{sufixo}"

    def para_es(self) -> dict[str, Any]:
        """Corpo do documento no índice: campos do dispositivo no topo, norma e
        jurisdição como objetos."""
        return {
            "norma": asdict(self.norma),
            "jurisdicao": asdict(self.jurisdicao),
            **asdict(self.dispositivo),
        }

    @classmethod
    def de_es(cls, corpo: dict[str, Any]) -> Documento:
        dados = {k: v for k, v in corpo.items() if k not in ("norma", "jurisdicao", "_id")}
        return cls(
            norma=Norma(**corpo["norma"]),
            jurisdicao=Jurisdicao(**corpo["jurisdicao"]),
            dispositivo=Dispositivo(**dados),
        )
