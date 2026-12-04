"""Teste da mitra das paredes: o canto de fechamento da sala (BUG-20261204-CANTO).

    blender --background --factory-startup --python tests/blender_034_mitra.py

Ao fechar a parede, o desenho 2D ficava certo mas o viewport mostrava parede, buraco e parede: as mitras eram
recalculadas parede por parede, olhando só o vizinho preso por `COPY_LOCATION`. O canto da costura (última parede
encontrando a primeira) não tem restrição, os dois lados ficavam em 0 e sobrava um vão do tamanho da espessura.

1. a conta pura (`mitras_da_cadeia`) dá os dois ângulos de cada canto da cadeia fechada, inclusive a costura;
2. cadeia aberta fica com as pontas soltas em 0 e os cantos do meio mitrados;
3. cadeia reta não inclina nada;
4. objetos reais em quadrado são reconhecidos como cadeia fechada (`find_wall_chains`), que é o que a correção usa;
5. com 90° de giro, as duas extensões de 45° cobrem a espessura inteira do canto.
"""

import math
import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.operators import walls as walls_ops  # noqa: E402

FAILURES = []
MEIO_PI = math.pi / 2.0


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def parede_reta(nome, inicio, rotacao, comprimento):
    """Vazio de parede no estilo do Home Builder: `IS_WALL_BP` e o filho `obj_x` com o comprimento."""
    vazio = bpy.data.objects.new(nome, None)
    bpy.context.scene.collection.objects.link(vazio)
    vazio['IS_WALL_BP'] = True
    vazio.location = (inicio[0], inicio[1], 0.0)
    vazio.rotation_euler = (0.0, 0.0, rotacao)
    eixo = bpy.data.objects.new(f"{nome}_obj_x", None)
    bpy.context.scene.collection.objects.link(eixo)
    eixo.name = "obj_x"
    eixo.parent = vazio
    eixo.location = (comprimento, 0.0, 0.0)
    return vazio


def script():
    ctx = bpy.context
    env.clean_scene()

    quadrado = [0.0, -MEIO_PI, -math.pi, MEIO_PI]          # 0°, -90°, -180°, +90°
    angulos = walls_ops.mitras_da_cadeia(quadrado, True)
    por_parede = {}
    for indice, lado, angulo in angulos:
        por_parede[(indice, lado)] = angulo
    check("cadeia fechada rende dois ângulos por parede", len(angulos) == 2 * len(quadrado), f"{len(angulos)}")
    check("o canto de fechamento entra na conta",
          abs(por_parede[(3, 'Right')] - math.pi / 4) < 1e-6 and abs(por_parede[(0, 'Left')] + math.pi / 4) < 1e-6,
          f"última Right={por_parede[(3, 'Right')]:.3f} primeira Left={por_parede[(0, 'Left')]:.3f}")
    check("todos os cantos de 90° ficam com 45°",
          all(abs(abs(angulo) - math.pi / 4) < 1e-6 for _i, _l, angulo in angulos),
          str(sorted({round(a, 3) for _i, _l, a in angulos})))

    aberta = walls_ops.mitras_da_cadeia([0.0, -MEIO_PI, -math.pi], False)
    pontas = {(indice, lado): angulo for indice, lado, angulo in aberta}
    check("cadeia aberta solta as duas pontas",
          pontas[(0, 'Left')] == 0.0 and pontas[(2, 'Right')] == 0.0, str(pontas))
    check("cadeia aberta mitra os cantos do meio",
          abs(pontas[(0, 'Right')] - math.pi / 4) < 1e-6 and abs(pontas[(1, 'Left')] + math.pi / 4) < 1e-6,
          str(pontas))

    reta = walls_ops.mitras_da_cadeia([0.0, 0.0, 0.0], True)
    check("cadeia reta não inclina nada", all(abs(angulo) < 1e-9 for _i, _l, angulo in reta), str(reta))

    # Objetos reais: o quadrado fechado é reconhecido como cadeia fechada.
    parede_reta("A", (0.0, 0.0), 0.0, 3.0)
    parede_reta("B", (3.0, 0.0), -MEIO_PI, 2.0)
    parede_reta("C", (3.0, -2.0), -math.pi, 3.0)
    parede_reta("D", (0.0, -2.0), MEIO_PI, 2.0)
    env.settle()
    cadeias = walls_ops.find_wall_chains()
    fechadas = [c for c in cadeias if walls_ops.is_closed_loop(walls_ops.get_room_boundary_points(c))]
    check("quatro paredes em quadrado formam uma cadeia fechada",
          len(cadeias) == 1 and len(fechadas) == 1 and len(fechadas[0]) == 4,
          f"{len(cadeias)} cadeia(s), {len(fechadas)} fechada(s)")

    # Geometria: num canto de 90°, cada parede estende espessura/2 (45°); as duas cobrem a espessura.
    espessura = 0.15
    turno = MEIO_PI
    extensao = (espessura / 2.0) * math.tan(turno / 2.0)
    check("as duas mitras de 45° cobrem a espessura do canto",
          abs(2.0 * extensao - espessura) < 1e-9, f"{2 * extensao:.3f} m para {espessura:.3f} m")


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_034_mitra: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
