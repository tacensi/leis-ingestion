"""Embeddings da v2: presets do modelos.toml, modelo local e cache de vetores.

O modelo roda em Python (sentence-transformers + PyTorch), na GPU se houver. O
Elasticsearch só guarda os vetores. Os vetores dos documentos ficam em cache em
dados/vetores/<chave>.npy, com uma assinatura ao lado: se o modelo, o prefixo, o
limite ou os textos mudarem, o cache deixa de valer e é recalculado.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Preset:
    chave: str
    nome: str
    max_tokens: int
    prefixo_consulta: str = ""
    prefixo_documento: str = ""


def ler_modelos(caminho: Path) -> dict[str, Preset]:
    with caminho.open("rb") as f:
        bruto = tomllib.load(f)
    # presets = {}
    # for chave, campos in bruto.get("modelos", {}).items():
    #     presets[chave] = Preset(chave=chave, nome=campos["nome"], max_tokens=campos["max_tokens"], ...)
    # return presets
    return {chave: Preset(chave=chave, **campos) for chave, campos in bruto.get("modelos", {}).items()}


class Codificador:
    """Um modelo carregado, pronto para transformar textos em vetores."""

    def __init__(self, preset: Preset, dispositivo: str | None = None):
        # Import dentro da função: carregar o PyTorch leva alguns segundos, e os
        # comandos que não usam embeddings (parsear, avaliar com BM25) não pagam isso.
        from sentence_transformers import SentenceTransformer

        self.preset = preset
        self.modelo = SentenceTransformer(preset.nome, device=dispositivo)
        # Sobrescreve o limite da configuração do modelo (o BERTimbau vem com 75).
        self.modelo.max_seq_length = preset.max_tokens

    @property
    def dims(self) -> int:
        return self.modelo.get_embedding_dimension()

    def contar_tokens(self, texto: str) -> int:
        """Tokens do texto no tokenizador deste modelo, com os especiais ([CLS] etc.)."""
        return len(self.modelo.tokenizer(texto)["input_ids"])

    def _codificar(self, textos: list[str], prefixo: str, lote: int) -> np.ndarray:
        # `prompt` cola o prefixo antes de cada texto. `normalize_embeddings`
        # deixa cada vetor com comprimento 1: aí cosseno e produto escalar dão
        # o mesmo resultado, e o ES pode usar o mais rápido.
        vetores = self.modelo.encode(
            textos,
            prompt=prefixo or None,
            batch_size=lote,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=len(textos) > 100,
        ).astype(np.float32)
        # Normaliza de novo em float32: o Qwen roda em bfloat16, e a normalização
        # feita lá dentro sai com comprimento entre 0,998 e 1,004, que o ES recusa.
        # keepdims=True mantém a norma como coluna (n, 1), para dividir cada linha.
        return vetores / np.linalg.norm(vetores, axis=1, keepdims=True)

    def consultas(self, textos: list[str]) -> np.ndarray:
        return self._codificar(textos, self.preset.prefixo_consulta, lote=32)

    def documentos(self, textos: list[str]) -> np.ndarray:
        return self._codificar(textos, self.preset.prefixo_documento, lote=16)


# --- cache dos vetores dos documentos ----------------------------------------


def assinatura(preset: Preset, textos: list[str]) -> str:
    """Hash do que determina os vetores: o preset inteiro e os textos, em ordem."""
    h = hashlib.sha256(json.dumps(asdict(preset), sort_keys=True).encode())
    for texto in textos:
        # "\0" separa os textos: sem ele, ["ab", "c"] e ["a", "bc"] dariam o mesmo hash.
        h.update(texto.encode() + b"\0")
    return h.hexdigest()


def carregar_cache(pasta: Path, preset: Preset, textos: list[str]) -> np.ndarray | None:
    """Os vetores do cache, ou None se não houver ou se a assinatura não bater."""
    arq_vetores = pasta / f"{preset.chave}.npy"
    arq_meta = arq_vetores.with_suffix(".json")
    if not (arq_vetores.exists() and arq_meta.exists()):
        return None
    meta = json.loads(arq_meta.read_text(encoding="utf-8"))
    if meta["assinatura"] != assinatura(preset, textos):
        return None
    return np.load(arq_vetores)


def salvar_cache(pasta: Path, preset: Preset, textos: list[str], vetores: np.ndarray) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    arq_vetores = pasta / f"{preset.chave}.npy"
    np.save(arq_vetores, vetores)
    meta = {
        "assinatura": assinatura(preset, textos),
        "modelo": preset.nome,
        "dims": int(vetores.shape[1]),
        "textos": len(textos),
    }
    arq_vetores.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
