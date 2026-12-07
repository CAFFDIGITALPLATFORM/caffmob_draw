"""Miniatura da galeria isolada: cada preview só com o seu armário (RESET).

    blender --background --factory-startup --python tests/blender_091_miniatura_isolada.py

Regressão do "T" da galeria: a cena temporária do render reutilizava a coleção
`Marcenaria` pelo nome — a cena era apagada, mas a coleção órfã sobrevivia com os
armários dos renders anteriores, e o próximo preview os mostrava dentro dele (o aéreo
renderizado depois da torre mostrava a torre saindo por baixo dele, alfa 65% em vez
de ~49%). Sem o isolamento, a `Marcenaria` acumulava 11 → 34 → 49 objetos ao
renderizar balcão, torre e aéreo em sequência; com ele, fica vazia após cada render
e cada PNG só tem o seu modelo — inclusive quando a cena principal já tem armário.
"""

import os
import shutil
import sys
from array import array
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401  (registra o addon; uso por efeito colateral)

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import draw as draw_mod  # noqa: E402
from caffmob_draw.library_panel import thumbs_render  # noqa: E402

FAILURES = []

# (modelo, alfa mínimo, alfa máximo) do preview sozinho — medido no 088 (44/49/18%).
ALFAS = (("balcao_1p", 0.32, 0.56), ("torre", 0.05, 0.29), ("aereo_2p", 0.37, 0.61))


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def estatisticas(caminho):
    """Cobertura de alfa do PNG, sem deixar a imagem aberta."""
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        visiveis = 0
        amostras = 0
        for i in range(0, total, 4 * 101):
            amostras += 1
            if pixels[i + 3] > 0.5:
                visiveis += 1
        return largura, altura, visiveis / max(1, amostras)
    finally:
        bpy.data.images.remove(imagem)


def diferenca(p1, p2):
    """Fração de pixels com diferença visível entre dois PNGs 256x256."""
    a = bpy.data.images.load(str(p1), check_existing=False)
    b = bpy.data.images.load(str(p2), check_existing=False)
    try:
        total = 256 * 256 * 4
        pa = array('f', bytes(4 * total))
        pb = array('f', bytes(4 * total))
        a.pixels.foreach_get(pa)
        b.pixels.foreach_get(pb)
        diferentes = 0
        amostras = 0
        for i in range(0, total, 4 * 7):
            amostras += 1
            if max(abs(pa[i + k] - pb[i + k]) for k in range(4)) > 0.05:
                diferentes += 1
        return diferentes / max(1, amostras)
    finally:
        bpy.data.images.remove(a)
        bpy.data.images.remove(b)


def objetos_marcenaria():
    col = bpy.data.collections.get("Marcenaria")
    if col is None:
        return []
    todos = list(col.objects)
    for sub in col.children_recursive:
        todos.extend(sub.objects)
    return todos


def main():
    saida = Path("/tmp/miniatura_isolada_091")
    saida.mkdir(exist_ok=True)
    # A cena de fábrica já traz o Cube: a base é o que existe antes dos renders.
    malhas_base = len([o for o in bpy.data.objects if o.type == 'MESH'])

    # 1. Sequência como a fila do timer: balcão, torre, aéreo na mesma sessão.
    for modelo_id, alfa_min, alfa_max in ALFAS:
        caminho = thumbs_render.render_modelo(bpy.context, modelo_id, "COZ")
        check("miniatura renderizada de {}".format(modelo_id),
              caminho is not None and os.path.isfile(caminho), caminho or "")
        if caminho is None:
            continue
        _largura, _altura, alfa = estatisticas(caminho)
        check("{} só tem ele mesmo (alfa {:.0%})".format(modelo_id, alfa), alfa_min <= alfa <= alfa_max,
              "alfa {:.0%} fora de [{:.0%}, {:.0%}] — outro armário dentro do preview".format(
                  alfa, alfa_min, alfa_max))
        check("Marcenaria vazia após render de {}".format(modelo_id),
              len(objetos_marcenaria()) == 0,
              "{} objetos sobraram: {}".format(
                  len(objetos_marcenaria()),
                  ", ".join(sorted({o.name for o in objetos_marcenaria()})[:6])))
        check("só a cena principal após render de {}".format(modelo_id),
              len(bpy.data.scenes) == 1, "{} cenas".format(len(bpy.data.scenes)))
        check("nenhuma peça órfã após render de {}".format(modelo_id),
              len([o for o in bpy.data.objects if o.type == 'MESH']) == malhas_base,
              "{} malhas (base {})".format(
                  len([o for o in bpy.data.objects if o.type == 'MESH']), malhas_base))
        check("sem câmera órfã após render de {}".format(modelo_id),
              bpy.data.objects.get("_caffmob_miniatura_cam") is None, "")

    estado = SimpleNamespace(category="Armários", search="")
    entradas = {e["model"]: e for e in draw_mod.block_entries(estado)}
    for modelo_id, _a, _b in ALFAS:
        entrada = entradas.get(modelo_id)
        check("lista resolve a miniatura de {}".format(modelo_id),
              entrada is not None and entrada.get("thumb_file")
              and os.path.isfile(entrada["thumb_file"]),
              (entrada or {}).get("thumb_file", ""))

    # 2. A cena principal já tem armário: o preview da torre não pode carregar o balcão dela.
    caminho_antes = thumbs_render.render_modelo(bpy.context, "torre", "COZ")
    check("torre renderizada antes do balcão na cena", caminho_antes is not None, "")
    antes = saida / "torre_antes.png"
    if caminho_antes:
        shutil.copyfile(caminho_antes, antes)
    raiz, gerou, _avisos = galeria_v2.inserir(bpy.context, "balcao_1p", "COZ")
    check("balcão inserido na cena principal", gerou and raiz is not None, "")
    principal_antes = len(objetos_marcenaria())
    caminho_depois = thumbs_render.render_modelo(bpy.context, "torre", "COZ")
    check("torre renderizada depois do balcão na cena", caminho_depois is not None, "")
    if caminho_antes and caminho_depois:
        check("preview da torre idêntico com balcão na cena principal",
              diferenca(antes, caminho_depois) == 0.0,
              "diferença {:.1%} — o balcão da cena entrou no preview".format(
                  diferenca(antes, caminho_depois)))
    check("balcão da cena principal intacto após o render",
          len(objetos_marcenaria()) == principal_antes and raiz.name in bpy.data.objects,
          "{} objetos na Marcenaria (eram {})".format(len(objetos_marcenaria()), principal_antes))

    if FAILURES:
        print("blender_091_miniatura_isolada: FALHOU")
        raise SystemExit(1)
    print("blender_091_miniatura_isolada: OK")


main()
