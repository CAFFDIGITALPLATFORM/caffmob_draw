#!/usr/bin/env python3
"""Confere o que está publicado em https://mobi.caff.digital/blender/extensoes/.

Baixa o índice e o pacote de uma plataforma e verifica: versão no índice, `archive_size`, `archive_hash` e o
`version` do `blender_manifest.toml` de dentro do zip. Sem dependências externas.

Uso: python3 conferir_pacote.py --versao 1.38.0 [--plataforma linux_x64] [--base https://...]
"""
import argparse
import hashlib
import json
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://mobi.caff.digital/blender/extensoes"
UA = "Blender/5.2.2 (Linux x86_64; cycle=release)"   # a borda recusa o User-Agent padrão


def baixar(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=180) as resposta:
        return resposta.read()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--versao", required=True)
    parser.add_argument("--plataforma", default="linux_x64")
    parser.add_argument("--base", default=BASE)
    args = parser.parse_args()
    base = args.base.rstrip("/")

    indice = json.loads(baixar(f"{base}/index.json"))
    itens = indice.get("data", [])
    versoes = sorted({(item.get("version"), tuple(item.get("platforms", []))) for item in itens})
    print("Índice publicado:", versoes)
    # No índice a plataforma usa hífen (`linux-x64`); o nome do zip usa sublinhado (`linux_x64`).
    plataforma = args.plataforma.replace("_", "-")
    item = next((i for i in itens if i.get("platforms") == [plataforma]), None)
    if item is None:
        print(f"FALHA: plataforma {args.plataforma} ausente do índice")
        return 1
    if item.get("version") != args.versao:
        print(f"FALHA: índice em {item.get('version')}, esperado {args.versao}")
        return 1

    url = f"{base}/{item['archive_url'].removeprefix('./')}"
    print("Baixando:", url)
    pacote = baixar(url)
    ok = True
    if len(pacote) != item["archive_size"]:
        print(f"FALHA: tamanho {len(pacote)} != archive_size {item['archive_size']}")
        ok = False
    digest = "sha256:" + hashlib.sha256(pacote).hexdigest()
    if digest != item["archive_hash"]:
        print("FALHA: sha256 diferente de archive_hash")
        ok = False

    with tempfile.TemporaryDirectory() as temporario:
        caminho = Path(temporario) / "pacote.zip"
        caminho.write_bytes(pacote)
        with zipfile.ZipFile(caminho) as zip_file:
            manifesto = zip_file.read("blender_manifest.toml").decode("utf-8")
            versao_interna = next((linha.split('"')[1] for linha in manifesto.splitlines()
                                   if linha.startswith("version = ")), None)
            if versao_interna != args.versao:
                print(f"FALHA: manifesto interno em {versao_interna}")
                ok = False
            print("Manifesto interno:", versao_interna)

    print("OK: versão, tamanho, sha256 e manifesto conferem" if ok else "Verificação com falhas")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
