"""Teste do barramento por colisão de um item de seleção por componente (BUG-20261204-PISO).

    blender --background --factory-startup --python tests/blender_035_colisao.py

O móvel apoiado no piso fica **filho** do piso na hierarquia do Blender. O classificador subia pelos ancestrais e
devolvia `FLOOR` para a cama, que então saía da lista de objetos que a guarda de colisão limita (`_eligible`) — com
"Impedir atravessamento" ligado ela atravessava o objeto vizinho. Aqui:

1. a cama (vazio pai com a peça) é `OTHER`, não `FLOOR`; piso e parede continuam sendo eles mesmos;
2. a guarda considera a cama elegível e o piso/parede não (quem move esses é o modal deles);
3. a parada por `rules.first_contact` acontece na extremidade do corpo da cama, na face do obstáculo;
4. sem a colisão ligada a guarda não está ativa.
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.collision import guard, rules, scan  # noqa: E402
from caffmob_draw.selection import classify  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def caixa(nome, tamanho, centro):
    malha = bpy.data.meshes.new(nome)
    (x, y, z) = tamanho
    malha.from_pydata([(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0),
                       (0, 0, z), (x, 0, z), (x, y, z), (0, y, z)], [],
                      [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    objeto = bpy.data.objects.new(nome, malha)
    bpy.context.scene.collection.objects.link(objeto)
    objeto.location = centro
    return objeto


def script():
    ctx = bpy.context
    env.clean_scene()
    cena = ctx.scene
    cena.btm_settings.block_penetration = True

    piso = caixa("Piso", (10.0, 10.0, 0.05), (0.0, 0.0, -0.05))
    piso.btm_plane.object_kind = 'FLOOR'
    parede = caixa("Parede", (0.15, 4.0, 2.5), (3.0, -2.0, 0.0))
    parede['IS_WALL_BP'] = True

    cama = bpy.data.objects.new("Cama", None)
    cena.collection.objects.link(cama)
    cama.parent = piso
    cama.matrix_parent_inverse = piso.matrix_world.inverted()      # fica na origem, como o addon parenteia
    colchao = caixa("Colchao", (2.0, 2.0, 0.5), (0.0, 0.0, 0.0))
    colchao.parent = cama
    colchao.matrix_parent_inverse = cama.matrix_world.inverted()
    env.settle()

    info = classify.classify(cama)
    check("cama apoiada no piso é objeto, não piso", info.kind == classify.OTHER and info.obj is cama,
          f"{info.kind} (dono {info.obj.name if info.obj else None})")
    check("o piso continua piso", classify.classify(piso).kind == classify.FLOOR)
    check("a parede continua parede", classify.classify(parede).kind == classify.WALL)
    check("a peça da cama também não vira piso", classify.classify(colchao).kind in (classify.OTHER, classify.PART),
          classify.classify(colchao).kind)

    check("a guarda considera a cama elegível", guard._eligible(cama) is True)
    check("piso e parede não são movidos pela guarda",
          guard._eligible(piso) is False and guard._eligible(parede) is False)
    check("colisão ligada", guard.enabled(cena) is True)

    dg = ctx.evaluated_depsgraph_get()
    corpo = guard._body(cama, dg)
    check("o corpo da cama tem a peça", bool(corpo), f"{len(corpo)} peça(s)")

    obstaculo = rules.Item(parede.name, scan.box_of(parede, dg), kind=rules.WALL)
    delta = (5.0, 0.0, 0.0)                       # anda 5 m para +X, contra a parede
    contato = rules.first_contact(corpo, delta, [obstaculo])
    check("a extremidade para na face do obstáculo", contato is not None, str(contato))
    if contato is not None:
        parada = contato.t * delta[0]
        frente = max(item.box.aabb()[1][0] for item in corpo)
        esperado = obstaculo.box.aabb()[0][0] - frente
        check("a parada deixa a peça encostada, sem atravessar", abs(parada - esperado) < 0.02,
              f"andou {parada:.3f} m (esperado {esperado:.3f} m, 5 m pedidos)")

    cena.btm_settings.block_penetration = False
    check("sem a colisão ligada a guarda não atua", guard.enabled(cena) is False)


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_035_colisao: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
