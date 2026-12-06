"""Nichos na lista de armários no Blender (item E).

    blender --background --factory-startup --python tests/blender_089_nichos_lista.py

1. os 3 nichos novos estão nos modelos COZ e na lista ("Armários") da biblioteca;
2. cada nicho monta sem portas (`nicho` ligado); os de LED montam o sistema LED
   (coleção `LED_System_*` com difusor e Area Light);
3. cada nicho tem miniatura 3D real em cache (256×256, mostra o nicho).

O difusor não aparece colorido na miniatura: o render é Workbench MatCap (cinza, como o
do catálogo) e a fita fica no rasgo inferior da prateleira, oculta da vista 3/4 de cima.
O LED é provado na cena montada (coleção + difusor + luz), não pela cor do PNG.
"""

import os
import sys
from array import array
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import draw as draw_mod  # noqa: E402
from caffmob_draw.library_panel import thumbs_render  # noqa: E402

FAILURES = []

NICHOS = ('nicho_600', 'nicho_led_600', 'nicho_led_800')
COM_LED = ('nicho_led_600', 'nicho_led_800')


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def _pixels(caminho):
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        return largura, altura, pixels
    finally:
        bpy.data.images.remove(imagem)


def _cobertura(pixels):
    """Fração de pixels visíveis (alfa > 0,5) numa amostra."""
    visiveis = sum(1 for i in range(0, len(pixels), 4 * 101) if pixels[i + 3] > 0.5)
    amostras = len(pixels) // (4 * 101) + 1
    return visiveis / max(1, amostras)


def main():
    ids_coz = {m.id for m in galeria_v2.modelos('COZ')}
    for nicho in NICHOS:
        check("{} está nos modelos COZ".format(nicho), nicho in ids_coz)
    estado = SimpleNamespace(category="Armários", search="")
    ids_lista = {e["model"] for e in draw_mod.block_entries(estado)}
    for nicho in NICHOS:
        check("{} está na lista de armários".format(nicho), nicho in ids_lista)

    for nicho in NICHOS:
        led_antes = len([c for c in bpy.data.collections if c.name.startswith('LED_System_')])
        raiz, gerou, _avisos = galeria_v2.inserir(bpy.context, nicho, 'COZ')
        check("{} monta".format(nicho), raiz is not None and gerou)
        if raiz is None:
            continue
        armario = raiz.btm_armario
        check("{} é nicho sem portas".format(nicho),
              bool(armario.nicho) and not bool(armario.porta_ativa_gerada))
        led_depois = len([c for c in bpy.data.collections if c.name.startswith('LED_System_')])
        tem_led = led_depois == led_antes + (1 if nicho in COM_LED else 0)
        check("{} tem sistema LED".format(nicho), tem_led,
              "led_ativo={} coleções antes/depois={}/{}".format(bool(armario.led_ativo), led_antes, led_depois))
        if nicho in COM_LED and tem_led:
            colecao_nova = [c for c in bpy.data.collections
                            if c.name.startswith('LED_System_')][-1]
            objetos = list(colecao_nova.objects)
            check("{} tem difusor e Area Light".format(nicho),
                  any('DIFUSOR' in o.name.upper() for o in objetos)
                  and any(o.type == 'LIGHT' for o in objetos),
                  [o.name for o in objetos])
        caminho = thumbs_render.render_modelo(bpy.context, nicho, 'COZ')
        check("miniatura 3D de {}".format(nicho), caminho is not None and os.path.isfile(caminho),
              caminho or "")
        if caminho is None:
            continue
        largura, altura, pixels = _pixels(caminho)
        check("miniatura de {} tem 256x256".format(nicho), (largura, altura) == (256, 256))
        cobertura = _cobertura(pixels)
        check("miniatura de {} mostra o nicho (alfa {:.0%})".format(nicho, cobertura),
              0.10 < cobertura < 0.95, "cobertura {:.0%}".format(cobertura))

    if FAILURES:
        print("blender_089_nichos_lista: FALHOU")
        raise SystemExit(1)
    print("blender_089_nichos_lista: OK")


main()
