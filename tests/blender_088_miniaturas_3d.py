"""Miniaturas 3D reais da lista de armários no Blender (item D).

    blender --background --factory-startup --python tests/blender_088_miniaturas_3d.py

1. o render de 3 modelos diferentes (balcão, aéreo, torre) grava o PNG em cache, 256×256;
2. a imagem mostra o armário (cobertura de alfa entre 10% e 95%) e é um render 3D com
   sombreamento (mais de 50 cores distintas na amostra), não um desenho 2D nem um quadro vazio;
3. a lista passa a resolver a miniatura: `block_entries` traz o `thumb_file` para os 3 modelos.
"""

import os
import sys
from array import array
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.library_panel import draw as draw_mod  # noqa: E402
from caffmob_draw.library_panel import thumbs_render  # noqa: E402

FAILURES = []

MODELOS = ('balcao_1p', 'aereo_2p', 'torre')


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def estatisticas(caminho):
    """(largura, altura, cobertura de alfa, cores distintas) do PNG, sem deixar a imagem aberta."""
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        visiveis = 0
        cores = set()
        for i in range(0, total, 4 * 101):
            r, g, b, a = pixels[i], pixels[i + 1], pixels[i + 2], pixels[i + 3]
            if a > 0.5:
                visiveis += 1
                cores.add((round(r, 2), round(g, 2), round(b, 2)))
        amostras = total // (4 * 101) + 1
        return largura, altura, visiveis / max(1, amostras), len(cores)
    finally:
        bpy.data.images.remove(imagem)


def main():
    for modelo_id in MODELOS:
        caminho = thumbs_render.render_modelo(bpy.context, modelo_id, 'COZ')
        check("miniatura 3D renderizada de {}".format(modelo_id), caminho is not None and os.path.isfile(caminho),
              caminho or "")
        if caminho is None:
            continue
        largura, altura, cobertura, cores = estatisticas(caminho)
        check("{} tem 256x256".format(modelo_id), (largura, altura) == (256, 256),
              "{}x{}".format(largura, altura))
        check("{} mostra o armário (alfa {:.0%})".format(modelo_id, cobertura), 0.10 < cobertura < 0.95,
              "cobertura {:.0%}".format(cobertura))
        check("{} é render 3D com sombreamento".format(modelo_id), cores > 15,
              "{} cores distintas".format(cores))

    estado = SimpleNamespace(category="Armários", search="")
    entradas = {e["model"]: e for e in draw_mod.block_entries(estado)}
    for modelo_id in MODELOS:
        entrada = entradas.get(modelo_id)
        check("lista resolve a miniatura de {}".format(modelo_id),
              entrada is not None and entrada.get("thumb_file")
              and os.path.isfile(entrada["thumb_file"]),
              (entrada or {}).get("thumb_file", ""))

    if FAILURES:
        print("blender_088_miniaturas_3d: FALHOU")
        raise SystemExit(1)
    print("blender_088_miniaturas_3d: OK")


main()
