"""Renders de prova da 127 (offscreen, Workbench + EGL — ver COMO-RODAR.md do 120).

1. `curvo-600.png`: balcão de canto curvo 600 (preset novo), vista 3/4.
2. `sanfonada-50.png`: porta importada do sintético trocada para sanfonada, aberta a 50%
   (a dobra aparece em "V": metade a 45°, metade a 90°).
3. `geladeira-454l.png`: geladeira 454 L reconstruída (700×700×1850), vista 3/4 — confere os
   puxadores pretos na face da porta.

Roda (na raiz do worktree):
    EGL_PLATFORM=surfaceless __EGL_VENDOR_LIBRARY_DIRS=/tmp/egl-vendor \
    LD_LIBRARY_PATH=/tmp/egl-libs/glvnd-egl/usr/lib/x86_64-linux-gnu:/tmp/egl-libs/glvnd/usr/lib/x86_64-linux-gnu:/tmp/egl-libs/mesa-egl25/usr/lib/x86_64-linux-gnu:/tmp/egl-libs/mesa-glapi/usr/lib/x86_64-linux-gnu:/tmp/egl-libs/mesa-xcb/usr/lib/x86_64-linux-gnu \
    blender --background --factory-startup --python-exit-code 1 --python tests/render_127_prova.py
"""
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import _promob_sintetico as ps  # noqa: E402
from caffmob_draw.aggregates import leaf as leaf_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.promob import ops  # noqa: E402

SAIDA = Path('/home/hatch/workspace/auditoria-elede-parte2')
SAIDA.mkdir(parents=True, exist_ok=True)


def _enquadrar(objetos, direcao=(1.0, -1.0, 0.6)):
    """Câmera 3/4 enquadrando a caixa dos objetos; devolve a câmera."""
    cantos = []
    for obj in objetos:
        for canto in obj.bound_box:
            cantos.append(obj.matrix_world @ Vector(canto))
    lo = Vector([min(c[i] for c in cantos) for i in range(3)])
    hi = Vector([max(c[i] for c in cantos) for i in range(3)])
    centro = (lo + hi) / 2.0
    tamanho = max((hi - lo).length, 0.5)
    cam_dados = bpy.data.cameras.new('Camera 127')
    cam_dados.lens = 50.0
    cam = bpy.data.objects.new('Camera 127', cam_dados)
    bpy.context.scene.collection.objects.link(cam)
    direcao = Vector(direcao).normalized()
    cam.location = centro + direcao * (tamanho * 1.9)
    cam.rotation_euler = (centro - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    return cam


def _render(nome):
    cena = bpy.context.scene
    cena.render.engine = 'BLENDER_WORKBENCH'
    cena.display.shading.light = 'STUDIO'
    cena.display.shading.color_type = 'MATERIAL'
    cena.display.shading.show_shadows = True
    cena.render.resolution_x = 800
    cena.render.resolution_y = 600
    cena.render.filepath = str(SAIDA / nome)
    cena.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    print('RENDER:', nome, flush=True)


def _luz():
    sol = bpy.data.lights.new('Sol 127', 'SUN')
    sol.energy = 3.0
    obj = bpy.data.objects.new('Sol 127', sol)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = (math.radians(50), 0.0, math.radians(30))
    bpy.context.view_layer.update()


def curvo():
    env.clean_scene()
    raiz, gerou, _avisos = galeria_v2.inserir(bpy.context, 'inferiores_curvo_600')
    assert gerou and raiz is not None
    _luz()
    _enquadrar([raiz] + list(raiz.children_recursive))
    _render('curvo-600.png')


def sanfonada():
    env.clean_scene()
    dados = ps.zip_de(ps.entradas())
    caminho = ps.gravar('/tmp/prova127.promob', dados)
    erro = ops.importar(caminho, 0)
    assert erro is None, erro
    if bpy.app.timers.is_registered(ops._montar):
        bpy.app.timers.unregister(ops._montar)
    ops._montar()
    colecao = next(c for c in bpy.data.collections if c.name.startswith('Importado · '))
    balcao = next(o for o in colecao.all_objects if o.name.startswith('Balcão 600'))
    porta = next(o for o in balcao.children_recursive if o.name.startswith('Porta'))
    leaf_mod.make_leaf(porta, balcao, motion='SWING', hinge='LEFT', max_angle=90.0)
    bpy.context.view_layer.objects.active = porta
    porta.select_set(True)
    assert bpy.ops.caffmob_draw.porta_tipo(tipo='SANFONADA') == {'FINISHED'}
    leaf_mod.apply_fraction(porta, 0.5)
    bpy.context.view_layer.update()
    # A cena sintética tem quarto inteiro (parede + 2 aberturas com portas detalhadas): fica só
    # a porta dobrada — a 50% a dobra aparece em "V" (metade a 45°, metade a 90°).
    dobra = next((o for o in bpy.data.objects if o.get('btm_painel_dobra') == porta.name), None)
    manter = {porta, dobra} if dobra is not None else {porta}
    for obj in list(bpy.data.objects):
        if obj not in manter and obj.type != 'CAMERA':
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()
    _luz()
    _enquadrar(list(manter), direcao=(1.0, -1.0, 0.4))
    _render('sanfonada-50.png')


def geladeira():
    env.clean_scene()
    pasta = Path(__file__).resolve().parent.parent / 'caffmob_draw' / 'object_library' / 'items' / 'COOKTOPS'
    with bpy.data.libraries.load(str(pasta / 'geladeira-bottom-freezer.blend'), link=False) as (de, para):
        para.objects = list(de.objects)
    for obj in para.objects:
        if obj.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(obj)
    raiz = next(o for o in para.objects if o.name == 'Geladeira bottom freezer')
    _luz()
    # A frente da geladeira é +Y (portas e puxadores em y=0,335): a câmera vem da frente.
    _enquadrar([raiz] + list(raiz.children_recursive), direcao=(0.8, 1.0, 0.5))
    _render('geladeira-454l.png')


curvo()
sanfonada()
geladeira()
print('PROVAS 127 OK', flush=True)
