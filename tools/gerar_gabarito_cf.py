"""Gera tests/fixtures/gabarito_cf.json a partir do normas.leg.br.

O gabarito é a lista oficial de artigos da CF (corpo permanente e ADCT), com o
número e se o artigo está revogado hoje. Os testes comparam o resultado do
parser de markdown contra ele.

Uso:
    uv run python tools/gerar_gabarito_cf.py

Só precisa rodar de novo quando a CF mudar (nova emenda). O arquivo gerado vai
para o git, para os testes não dependerem da rede.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

API = "https://normas.leg.br/api/public/normas?urn={urn}&tipo_documento=maior-detalhe"
URNS = {
    "permanente": "urn:lex:br:federal:constituicao:1988-10-05;1988",
    "adct": "urn:lex:br:federal:ato.disposicoes.constitucionais.transitorias:1988-10-05;1988",
}
SAIDA = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "gabarito_cf.json"


def baixar(urn: str) -> dict:
    req = urllib.request.Request(API.format(urn=urn), headers={"User-Agent": "leis-ingestion"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def como_lista(valor) -> list:
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


def tipo_dispositivo(no: dict) -> str | None:
    tipo = no.get("legislationType")
    if isinstance(tipo, dict):
        return tipo.get("@id", "").rsplit(":", 1)[-1]
    return None


def artigos(norma: dict) -> list[dict]:
    encontrados: list[dict] = []

    def visitar(no):
        if not isinstance(no, dict):
            return
        if tipo_dispositivo(no) == "artigo":
            encontrados.append(no)
            return
        for filho in como_lista(no.get("hasPart")):
            visitar(filho)

    visitar(norma["hasPart"])
    return encontrados


def numero(urn_id: str) -> str:
    """'...!art103-2,emc-45-2004-12-08' -> '103-B'."""
    fragmento = urn_id.rsplit("!", 1)[-1].split(",")[0]
    m = re.fullmatch(r"art(\d+)((?:-\d+)*)", fragmento)
    if not m:
        raise ValueError(f"identificador de artigo inesperado: {urn_id}")
    sufixos = [chr(ord("A") + int(n) - 1) for n in m.group(2).split("-")[1:]] if m.group(2) else []
    return "-".join([m.group(1), *sufixos])


def versao_atual(no: dict) -> dict:
    versoes = [v for v in como_lista(no.get("workExample")) if isinstance(v, dict)]
    return max(versoes, key=lambda v: v.get("legislationDate") or "")


def main() -> int:
    saida = {
        "fonte": "normas.leg.br (CC BY 4.0)",
        "gerado_em": date.today().isoformat(),
        "dateModified": {},
        "artigos": [],
    }
    for parte, urn in URNS.items():
        norma = baixar(urn)
        saida["dateModified"][parte] = norma.get("dateModified")
        for no in artigos(norma):
            tipo_versao = versao_atual(no).get("legislationType", "")
            # Artigo renumerado: a posição antiga fica com uma versão de supressão por
            # movimento e o artigo reaparece com outro identificador. Só a nova conta.
            if "Suppression_By_Moviment" in tipo_versao:
                continue
            saida["artigos"].append(
                {"parte": parte, "numero": numero(no["@id"]), "revogado": "Repeal" in tipo_versao}
            )

    SAIDA.write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    total = {p: sum(a["parte"] == p for a in saida["artigos"]) for p in URNS}
    print(f"{SAIDA}: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
