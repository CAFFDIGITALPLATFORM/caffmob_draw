"""Luzes leves no Blender: "Luzes do Quarto" não empilha e o LED não vaza dados.

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_099_luzes_leves.py

Relato do Leonardo (2026-12-08): em Luzes, o sistema adicionava luzes em quantidade excessiva e a cena
ficava muito pesada. Duas causas provadas na sonda:

1. "Luzes do Quarto" (`caffmob_walls.add_room_lights`): a grade é 4 luzes num quarto 3x3 m, 12 num 4x5 m,
   24 num 6x8 m e 48 num 8x10 m (POINT de 200 W com sombra) — e apertar o botão de novo EMPILHAVA outra
   grade inteira por cima (12, 24, 36...). Agora o operador apaga as luzes antigas antes de criar a nova.
2. LED do nicho (`armario_v2/led.py`): uma Area Light por fita (6 num nicho de 6 prateleiras), cada uma com
   sombra ligada — e cada Gerar deixava 6 blocos de luz órfãos em `bpy.data.lights`, porque o
   `remover_sistema` apagava só os objetos. Agora a luz nasce sem sombra (a fita fica 2 mm abaixo do
   difusor, dentro do nicho: a sombra não muda nada no visual e custa um mapa por luz no Eevee) e o
   remover apaga os dados órfãos junto.

O operador é testado de ponta a ponta com 4 paredes falsas (vazio + filho `obj_x` com o comprimento, como
`get_wall_endpoints` lê) e um `GeoNodeWall` de mentira que devolve a altura 2,5 m — o `get_input('Height')`
real exigiria o modificador de Geometry Nodes da parede. O resto é o caminho real do operador.
"""

import math
import os
import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import build, led, nicho, ops, vaos  # noqa: E402
from caffmob_draw.operators import walls as walls_mod  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def luzes_do_quarto():
    return [obj for obj in bpy.context.scene.objects if obj.get('IS_ROOM_LIGHT')]


def grade(largura, profundidade):
    cls = walls_mod.home_builder_walls_OT_add_room_lights
    pontos = [Vector((0, 0, 0)), Vector((largura, 0, 0)), Vector((largura, profundidade, 0)),
              Vector((0, profundidade, 0)), Vector((0, 0, 0))]
    return cls.calculate_light_grid(None, pontos, min_spacing=1.2192, edge_offset=0.6096)


def montar_quarto(largura, profundidade):
    """4 paredes falsas em circuito fechado: vazio com filho `obj_x` (comprimento em X local)."""
    env.clean_scene()
    cantos = [(0.0, 0.0, 0.0, 0.0, largura), (largura, 0.0, 0.0, 90.0, profundidade),
              (largura, profundidade, 0.0, 180.0, largura), (0.0, profundidade, 0.0, 270.0, profundidade)]
    for indice, (x, y, _z, graus, comprimento) in enumerate(cantos):
        parede = bpy.data.objects.new(f"Parede {indice + 1}", None)
        bpy.context.scene.collection.objects.link(parede)
        parede.location = (x, y, 0.0)
        parede.rotation_euler = (0.0, 0.0, math.radians(graus))
        parede['IS_WALL_BP'] = True
        eixo = bpy.data.objects.new("obj_x", None)
        bpy.context.scene.collection.objects.link(eixo)
        eixo.parent = parede
        eixo.location = (comprimento, 0.0, 0.0)
    bpy.context.view_layer.update()


class _ParedeFalsa:
    """`GeoNodeWall` de mentira: o operador só lê a altura do teto da primeira parede do circuito."""

    def __init__(self, obj):
        self.obj = obj

    def get_input(self, nome):
        if nome == 'Height':
            return 2.5
        raise ValueError(nome)


def conferir_quarto():
    montar_quarto(4.0, 5.0)
    original = walls_mod.hb_types.GeoNodeWall
    walls_mod.hb_types.GeoNodeWall = _ParedeFalsa
    try:
        base_dados = len(bpy.data.lights)
        resultado = bpy.ops.caffmob_walls.add_room_lights('EXEC_DEFAULT')
        luzes = luzes_do_quarto()
        check("botão cria 12 luzes num quarto 4x5 m", resultado == {'FINISHED'} and len(luzes) == 12,
              f"{resultado} {len(luzes)}")
        check("luzes POINT de 200 W com sombra (o teto precisa da sombra)",
              all(luz.data.type == 'POINT' and abs(luz.data.energy - 200.0) < 0.01
                  and luz.data.use_shadow for luz in luzes))
        check("luzes na altura do teto menos o recuo (2,5 - 0,0254 m)",
              all(abs(luz.location.z - 2.4746) < 0.001 for luz in luzes),
              str(sorted({round(luz.location.z, 4) for luz in luzes})))
        dados_1a = len(bpy.data.lights)
        resultado = bpy.ops.caffmob_walls.add_room_lights('EXEC_DEFAULT')
        luzes = luzes_do_quarto()
        check("apertar de novo recria em vez de empilhar (12, não 24)",
              resultado == {'FINISHED'} and len(luzes) == 12, f"{resultado} {len(luzes)}")
        check("segundo aperto não vaza blocos de luz órfãos",
              len(bpy.data.lights) == dados_1a, f"{len(bpy.data.lights)} != {dados_1a}")
        resultado = bpy.ops.caffmob_walls.delete_room_lights('EXEC_DEFAULT')
        check("apagar remove as luzes e os dados",
              resultado == {'FINISHED'} and not luzes_do_quarto()
              and len(bpy.data.lights) == base_dados,
              f"{resultado} {len(bpy.data.lights)} != {base_dados}")
    finally:
        walls_mod.hb_types.GeoNodeWall = original


def montar_nicho(n_prateleiras):
    """Nicho 1000x2000x500 mm com LED na frente das prateleiras; devolve a raiz."""
    env.clean_scene()
    raiz = build.criar_raiz(bpy.context.scene, nome="Nicho de teste")
    ops.semear_contrato(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = 1000.0, 2000.0, 500.0
    armario.espessura_lateral_mm = 18.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.fundo_ativo = True
    armario.nicho = True
    armario.led_ativo = True
    armario.led_posicao = nicho.PRAT_FRENTE
    armario.led_temperatura = '3000'
    armario.led_intensidade = 80.0
    divisoes = [vaos.Divisao(f'p{i}', vaos.HORIZONTAL, 's0', 250.0 * i, vaos.MOVEL, 15.0)
                for i in range(1, n_prateleiras + 1)]
    ops.gravar_divisoes(armario, divisoes)
    ops.gerar_armario(raiz, bpy.context)
    return raiz


def conferir_led():
    base_dados = len(bpy.data.lights)
    raiz = montar_nicho(6)
    colecao = bpy.data.collections.get(led.nome_colecao(raiz))
    luzes = [obj for obj in colecao.objects if obj.type == 'LIGHT'] if colecao is not None else []
    check("nicho de 6 prateleiras tem 6 luzes (uma por fita)", len(luzes) == 6, str(len(luzes)))
    check("luz do LED nasce sem sombra", all(not luz.data.use_shadow for luz in luzes))
    check("luz do LED continua Area retangular com a energia certa",
          all(luz.data.type == 'AREA' and luz.data.shape == 'RECTANGLE'
              and abs(luz.data.energy - 15.424) < 0.01 for luz in luzes),
          str([round(luz.data.energy, 3) for luz in luzes]))
    check("difusor emissivo continua (o brilho do LED não depende da sombra)",
          bpy.data.materials.get(led.MATERIAL_DIFUSOR) is not None)
    dados_1o = len(bpy.data.lights)
    for _ in range(5):
        ops.gerar_armario(raiz, bpy.context)
    colecao = bpy.data.collections.get(led.nome_colecao(raiz))
    luzes = [obj for obj in colecao.objects if obj.type == 'LIGHT'] if colecao is not None else []
    check("5 Gerar seguidos não duplicam as luzes na cena", len(luzes) == 6, str(len(luzes)))
    check("5 Gerar seguidos não vazam blocos de luz órfãos",
          len(bpy.data.lights) == dados_1o, f"{len(bpy.data.lights)} != {dados_1o}")
    raiz.btm_armario.led_ativo = False
    ops.gerar_armario(raiz, bpy.context)
    check("LED desligado remove a coleção e os dados (volta à base)",
          bpy.data.collections.get(led.nome_colecao(raiz)) is None
          and len(bpy.data.lights) == base_dados,
          f"{len(bpy.data.lights)} != {base_dados}")


def main():
    for largura, profundidade, esperado in [(3.0, 3.0, 4), (4.0, 5.0, 12), (6.0, 8.0, 24), (8.0, 10.0, 48)]:
        check(f"grade {largura:g}x{profundidade:g} m tem {esperado} luzes",
              len(grade(largura, profundidade)) == esperado,
              str(len(grade(largura, profundidade))))
    conferir_quarto()
    conferir_led()


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_099_luzes_leves: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
