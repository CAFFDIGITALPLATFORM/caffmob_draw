"""Gerador dos previews embutidos da galeria (reproduzível).

    blender --background --factory-startup --python tests/gerar_previews_galeria.py
    CAFFMOB_PREVIEWS_ONLY=balcao_1p,aereo_2p,torre blender --background --factory-startup \\
        --python tests/gerar_previews_galeria.py

Para cada um dos 92 armários do catálogo (`data/library_models.json`), monta o armário de verdade
(`galeria_v2.inserir`) numa cena temporária isolada e renderiza Workbench 256×256 PNG com
transparência em `caffmob_draw/armario_v2/thumbnails/<id>.png` — o mesmo caminho de
`library_panel/thumbs_render.render_modelo`, que já isola a miniatura e descarta tudo no `finally`
(o "T" da PR #63 não volta). Rode de novo quando o catálogo ou o motor mudar; a galeria nunca
renderiza ao abrir.

Sem `CAFFMOB_PREVIEWS_DIR`, escreve dentro do pacote. `CAFFMOB_PREVIEWS_ONLY` (ids separados por
vírgula) rende só os listados — para piloto e para regerar um modelo só. Sem
`CAFFMOB_PREVIEWS_DIR`, o destino é o pacote; com ele, qualquer pasta (piloto e teste).
"""

import os
import sys
import time
from array import array
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import thumbs_render  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
PASTA_PADRAO = RAIZ / "caffmob_draw" / "armario_v2" / "thumbnails"
FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def estatisticas(caminho):
    """(largura, altura, cobertura de alfa, cores distintas) do PNG, sem deixar a imagem aberta.

    Amostra 1 pixel a cada 25 (não 101): o render branco de estúdio tem menos tons por pixel que o
    MatCap antigo, e a amostra esparsa subcontava os modelos pequenos (a torre_forno, com 18% de
    cobertura, dava 13 cores em 119 amostras — 35 em 484). O limiar continua > 15 cores: um PNG
    em branco ou quebrado continua com ~1 cor.
    """
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        visiveis = 0
        cores = set()
        for i in range(0, total, 4 * 25):
            r, g, b, a = pixels[i], pixels[i + 1], pixels[i + 2], pixels[i + 3]
            if a > 0.5:
                visiveis += 1
                cores.add((round(r, 2), round(g, 2), round(b, 2)))
        amostras = total // (4 * 25) + 1
        return largura, altura, visiveis / max(1, amostras), len(cores)
    finally:
        bpy.data.images.remove(imagem)


def modelos():
    """[(id, linha)] dos 92 armários do catálogo, na ordem do arquivo (models, depois presets)."""
    lista = galeria_v2.modelos('')
    saida = []
    for modelo in lista:
        ambientes = list(getattr(modelo, 'environments', ()) or ())
        saida.append((str(modelo.id), ambientes[0] if ambientes else 'COZ'))
    return saida


def main():
    destino = Path(os.environ.get("CAFFMOB_PREVIEWS_DIR") or PASTA_PADRAO)
    destino.mkdir(parents=True, exist_ok=True)
    somente = os.environ.get("CAFFMOB_PREVIEWS_ONLY", "")
    filtro = {item.strip() for item in somente.split(",") if item.strip()} if somente else None
    todos = modelos()
    print("gerar_previews_galeria: {} modelos no catálogo".format(len(todos)), flush=True)
    if filtro is not None:
        todos = [(modelo_id, linha) for modelo_id, linha in todos if modelo_id in filtro]
        print("gerar_previews_galeria: filtro com {} modelos".format(len(todos)), flush=True)
    inicio = time.perf_counter()
    gerados = 0
    for modelo_id, linha in todos:
        antes = len(bpy.data.objects)
        caminho = thumbs_render.render_modelo(bpy.context, modelo_id, linha,
                                              saida=str(destino / (modelo_id + ".png")))
        if caminho is None or not os.path.isfile(caminho):
            check("preview de {}".format(modelo_id), False, "render não devolveu PNG")
            continue
        largura, altura, cobertura, cores = estatisticas(caminho)
        ok = (largura, altura) == (256, 256) and 0.10 < cobertura < 0.95 and cores > 15
        check("preview de {}".format(modelo_id), ok,
              "{}x{} alfa {:.0%} {} cores".format(largura, altura, cobertura, cores))
        if ok:
            gerados += 1
        # Isolamento: o render não pode deixar objetos órfãos na sessão (o "T" da PR #63).
        vazados = len(bpy.data.objects) - antes
        if vazados:
            check("sem órfãos após {}".format(modelo_id), False, "{} objetos a mais".format(vazados))
    duracao = time.perf_counter() - inicio
    print("gerar_previews_galeria: {}/{} PNGs em {:.1f}s em {}".format(
        gerados, len(todos), duracao, destino), flush=True)
    if FALHAS:
        print("gerar_previews_galeria: FALHOU ({} falhas)".format(len(FALHAS)))
        raise SystemExit(1)
    print("gerar_previews_galeria: OK")


main()
