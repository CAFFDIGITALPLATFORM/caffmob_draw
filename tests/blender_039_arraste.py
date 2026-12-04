"""Arrastar a porta pela parede: o vão e o corte vão junto (BUG-20261204-ARRASTE).

    blender --background --factory-startup --python tests/blender_039_arraste.py

1. o cortador guarda de que porta ele é (`btm_opening`) e continua sem pai;
2. o vão abre o furo (o volume da parede cai o tamanho do buraco);
3. mover a abertura leva o corte junto (o furo fica no lugar novo, não para trás);
4. o acompanhamento está ligado no depsgraph;
5. cortador sem dono não derruba o handler (o Limpar furos resolve depois).
"""

import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def volume(obj):
    avaliado = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    malha = avaliado.to_mesh()
    total = 0.0
    if malha and len(malha.vertices):
        malha.calc_loop_triangles()
        for tri in malha.loop_triangles:
            a, b, c = (malha.vertices[i].co for i in tri.vertices)
            total += a.cross(b).dot(c) / 6.0
        avaliado.to_mesh_clear()
    return round(abs(total), 4)


def main():
    from caffmob_draw import hb_types
    from caffmob_draw.openings import ops as abertura_ops
    from caffmob_draw.operators import doors_windows as dw

    env.clean_scene()

    parede = hb_types.GeoNodeWall()
    parede.create('Parede')
    parede.set_input('Length', 5.0)
    parede.set_input('Thickness', 0.15)
    parede.set_input('Height', 2.5)
    env.settle()

    porta = hb_types.GeoNodeCage()
    porta.create('Porta')
    porta.obj['IS_ENTRY_DOOR_BP'] = True
    porta.set_input('Dim X', 0.8)
    porta.set_input('Dim Y', 0.15)
    porta.set_input('Dim Z', 2.1)
    porta.obj.parent = parede.obj
    porta.obj.location = (1.5, 0.0, 0.0)
    porta.obj.btm_opening_real.kind = 'DOOR'
    env.settle()

    antes = volume(parede.obj)
    mod = dw.cut_wall(parede.obj, porta.obj)
    env.settle()

    check('o corte foi criado na parede', mod is not None and getattr(mod, 'object', None) is not None)
    cortador = getattr(mod, 'object', None)
    if cortador is None:
        return
    check('o cortador sabe de que porta ele é', cortador.get('btm_opening') == porta.obj.name,
          str(cortador.get('btm_opening')))
    check('o cortador é de mundo, sem pai (o boolean não fecha ciclo)', cortador.parent is None)

    cortado = volume(parede.obj)
    pontos = [cortador.matrix_world @ v.co for v in cortador.data.vertices]
    caixa = tuple(round(max(p[i] for p in pontos) - min(p[i] for p in pontos), 3) for i in range(3))
    check('o vão abriu o furo', cortado < antes - 0.1, f'{antes} -> {cortado} (queda {round(antes - cortado, 4)} m³, caixa {caixa})')

    dw._sync_opening(bpy.context, porta.obj)
    env.settle()

    check('o acompanhamento do corte está ligado no depsgraph',
          abertura_ops.acompanhar_cortes in bpy.app.handlers.depsgraph_update_post)

    x_antes = round(cortador.matrix_world.translation.x, 3)
    porta.obj.location.x = 2.7
    env.settle()
    x_depois = round(cortador.matrix_world.translation.x, 3)
    check('o corte acompanhou o arraste', abs(x_depois - x_antes - 1.2) < 0.01, f'{x_antes} -> {x_depois}')
    check('o furo continua aberto no lugar novo', volume(parede.obj) == cortado, str(volume(parede.obj)))

    cortador['btm_opening'] = 'Inexistente'
    env.settle()
    check('cortador sem dono não derruba o acompanhamento',
          cortador.name in bpy.data.objects and bool(cortador.get('IS_WALL_CUTTER')))


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print('blender_039_arraste:', 'OK' if not FAILURES else f'{len(FAILURES)} FALHAS')
sys.exit(1 if FAILURES else 0)
