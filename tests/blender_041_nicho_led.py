"""Nicho com LED no Blender (032): sistema LED nos 3 modos de instalação.

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_041_nicho_led.py

Nicho de 1000 × 2000 × 500 mm, laterais de 18 mm (largura interna 964 mm, altura interna 1970 mm), duas
prateleiras, fundo ativo, LED a 80% e 3000K. Para cada modo (prateleiras/frente, laterais verticais, topo/base):

1. o Gerar cria a sub-coleção `LED_System_<id>` visível no viewport e fora da seleção direta;
2. perfil em U (3 faces, `MAT_LED_PERFIL`), difusor (`MAT_LED_DIFUSOR`, cor da temperatura, emissão pela
   intensidade) e Area Light retangular com shape, size, size_y, spread, energia, sem sombra e MIS corretos;
3. a energia é 20 W por metro linear ponderada pela intensidade;
4. o operador `caffmob.armario_v2_led_aplicar` muda a energia e a emissão juntas (50% e 0%);
5. o BOM traz o perfil em metros e a prateleira traz a canaleta 17×8 mm na usinagem;
6. o painel desenha a informação do plano de corte com os metros do perfil;
7. gerar de novo não duplica o sistema e desligar o LED remove a coleção.
"""

import json
import math
import os
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import build, led, nicho, ops, panel, vaos  # noqa: E402
from caffmob_draw.cabinet_editor import bridge  # noqa: E402
from caffmob_draw.cutting import hardware  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class _Layout:
    """Layout de mentira: anota as chamadas, como em `blender_031_confirmar.py`."""

    def __init__(self, registro):
        self.registro = registro
        self.enabled = True

    def _filho(self, nome, *args, **kwargs):
        self.registro.append((nome, args, kwargs))
        return _Layout(self.registro)

    def box(self):
        return self._filho('box')

    def row(self, **kwargs):
        return self._filho('row', **kwargs)

    def column(self, **kwargs):
        return self._filho('column', **kwargs)

    def grid_flow(self, **kwargs):
        return self._filho('grid_flow', **kwargs)

    def label(self, **kwargs):
        self.registro.append(('label', (), kwargs))

    def prop(self, obj, nome, **kwargs):
        self.registro.append(('prop', (nome,), kwargs))

    def operator(self, idname, **kwargs):
        self.registro.append(('operator', (idname,), kwargs))
        return SimpleNamespace()


def montar(modo, intensidade=80.0, temperatura='3000'):
    """Nicho gerado no modo pedido, com duas prateleiras; devolve a raiz."""
    env.clean_scene()
    raiz = build.criar_raiz(bpy.context.scene, nome="Nicho de teste")
    ops.semear_contrato(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = 1000.0, 2000.0, 500.0
    # Decisão 11: a espessura canônica é o float `_mm` — escrever só o enum legado não muda nada (o callback só
    # sincroniza no sentido `_mm` -> enum).
    armario.espessura_lateral_mm = 18.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.fundo_ativo = True
    armario.nicho = True
    armario.led_ativo = True
    armario.led_posicao = modo
    armario.led_temperatura = temperatura
    armario.led_intensidade = intensidade
    divisoes = [vaos.Divisao('p1', vaos.HORIZONTAL, 's0', 650.0, vaos.MOVEL, 15.0),
                vaos.Divisao('p2', vaos.HORIZONTAL, 's0', 1300.0, vaos.MOVEL, 15.0)]
    ops.gravar_divisoes(armario, divisoes)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check(f"gerar nicho ({modo})", gerou, str(avisos))
    return raiz


def sistema(raiz):
    colecao = bpy.data.collections.get(led.nome_colecao(raiz))
    if colecao is None:
        return None, [], [], []
    luzes = [obj for obj in colecao.objects if obj.type == 'LIGHT']
    perfis = [obj for obj in colecao.objects if obj.name.startswith('Perfil LED')]
    difusores = [obj for obj in colecao.objects if obj.name.startswith('Difusor LED')]
    return colecao, luzes, perfis, difusores


def conferir_modo(modo, comprimento_m, energia_esperada_w):
    raiz = montar(modo)
    colecao, luzes, perfis, difusores = sistema(raiz)
    check(f"coleção LED_System existe ({modo})", colecao is not None)
    if colecao is None:
        return raiz
    check(f"coleção visível no viewport e fora da seleção ({modo})",
          not colecao.hide_viewport and colecao.hide_select,
          f"hide_viewport={colecao.hide_viewport} hide_select={colecao.hide_select}")
    destino = (raiz.users_collection or (bpy.context.scene.collection,))[0]
    check(f"coleção é filha da coleção do armário ({modo})", colecao.name in [c.name for c in destino.children])
    check(f"duas fitas: perfis, difusores e luzes ({modo})",
          len(perfis) == 2 and len(difusores) == 2 and len(luzes) == 2,
          f"{len(perfis)}/{len(difusores)}/{len(luzes)}")
    check(f"objetos LED fora da seleção direta ({modo})",
          all(obj.hide_select for obj in colecao.objects) and all(obj.parent == raiz for obj in colecao.objects))
    for perfil in perfis:
        check(f"perfil em U com 3 faces ({modo})", len(perfil.data.polygons) == 3, str(len(perfil.data.polygons)))
        check(f"perfil com material metálico ({modo})",
              len(perfil.data.materials) == 1 and perfil.data.materials[0].name == led.MATERIAL_PERFIL)
    for difusor in difusores:
        check(f"difusor com MAT_LED_DIFUSOR ({modo})", difusor.data.materials[0].name == led.MATERIAL_DIFUSOR)
    material = bpy.data.materials.get(led.MATERIAL_DIFUSOR)
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    cor = bsdf.inputs['Emission Color'].default_value
    esperado = nicho.cor_temperatura_rgb(3000)
    check(f"difusor com a cor de 3000K ({modo})",
          all(abs(cor[i] - esperado[i]) < 0.02 for i in range(3)), str(tuple(cor[:3])))
    check(f"difusor com emissão 6.4 a 80% ({modo})",
          abs(bsdf.inputs['Emission Strength'].default_value - 6.4) < 0.01,
          str(bsdf.inputs['Emission Strength'].default_value))
    for luz in luzes:
        dados = luz.data
        check(f"luz retangular ({modo})", dados.shape == 'RECTANGLE' and dados.type == 'AREA')
        check(f"luz size = comprimento − 10 mm ({modo})",
              abs(dados.size - (comprimento_m - 0.010)) < 0.001, f"{dados.size}")
        check(f"luz size_y 0.015 ({modo})", abs(dados.size_y - 0.015) < 1e-6, f"{dados.size_y}")
        check(f"luz spread 120° ({modo})", abs(dados.spread - math.radians(120.0)) < 0.01, f"{dados.spread}")
        check(f"luz energia 20 W/m a 80% ({modo})", abs(dados.energy - energia_esperada_w) < 0.01,
              f"{dados.energy} != {energia_esperada_w}")
        check(f"luz sem sombra ({modo})", not dados.use_shadow,
              "a fita fica 2 mm abaixo do difusor, dentro do nicho: a sombra só custava um mapa por luz")
        check(f"luz com multiple importance sampling ({modo})",
              bool(getattr(dados.cycles, 'use_multiple_importance_sampling', False)))
    return raiz


def conferir_intensidade(raiz, comprimento_m):
    armario = raiz.btm_armario
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    armario.led_intensidade = 50.0
    resultado = bpy.ops.caffmob.armario_v2_led_aplicar()
    _colecao, luzes, _perfis, _difusores = sistema(raiz)
    material = bpy.data.materials.get(led.MATERIAL_DIFUSOR)
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    check("aplicar intensidade 50% muda energia e emissão juntas",
          resultado == {'FINISHED'}
          and abs(luzes[0].data.energy - nicho.energia_luz_watts(comprimento_m, 50.0)) < 0.01
          and abs(bsdf.inputs['Emission Strength'].default_value - 4.0) < 0.01,
          f"{resultado} {luzes[0].data.energy} / {bsdf.inputs['Emission Strength'].default_value}")
    armario.led_intensidade = 0.0
    bpy.ops.caffmob.armario_v2_led_aplicar()
    check("intensidade 0% apaga luz e difusor",
          abs(luzes[0].data.energy) < 1e-9
          and abs(bsdf.inputs['Emission Strength'].default_value) < 1e-9)


def conferir_bom_e_corte(raiz, metros):
    linhas = [linha for linha in hardware.bom_v2_rows(bpy.context.scene) if linha['code'] == 'PERFIL_LED']
    check("BOM traz o perfil LED em metros", len(linhas) == 1 and abs(linhas[0]['quantity'] - metros) < 0.01,
          str(linhas))
    prateleiras = [obj for obj in raiz.children_recursive
                   if getattr(obj, 'btm_armario_parte', None) is not None
                   and obj.btm_armario_parte.papel == 'PRATELEIRA']
    usinagens = [json.loads(obj.btm_armario_parte.usinagens or '[]') for obj in prateleiras]
    check("prateleira traz a canaleta LED na usinagem",
          any(any(item.get('tipo') == 'CANALETA_LED' and item.get('largura') == 17.0
                  and item.get('profundidade') == 8.0 for item in lista) for lista in usinagens),
          str(usinagens))
    registro = []
    panel.desenhar_led(_Layout(registro), raiz)
    textos = [kw.get('text', '') for nome, _args, kw in registro if nome == 'label']
    check("painel informa canaleta e metros do perfil",
          any('17x8mm' in texto and f"{metros:g}" in texto for texto in textos), str(textos))


def main():
    # Prateleiras/frente: fita por prateleira, 0,964 m cada; 20 W/m a 80% = 15,424 W por luz.
    raiz = conferir_modo(nicho.PRAT_FRENTE, 0.964, 15.424)
    conferir_intensidade(raiz, 0.964)
    conferir_bom_e_corte(raiz, 1.93)
    # A luz fica 2 mm abaixo do difusor: prateleira a 650 mm, difusor a 657 mm, luz a 655 mm.
    _colecao, luzes, _perfis, _difusores = sistema(raiz)
    check("luz 2 mm abaixo do difusor (prateleira)", abs(luzes[0].matrix_basis.translation.z - 0.655) < 0.002,
          str(luzes[0].matrix_basis.translation.z))
    # Regerar não duplica o sistema.
    ops.gerar_armario(raiz, bpy.context)
    _colecao, luzes, perfis, difusores = sistema(raiz)
    check("regerar não duplica o sistema LED", len(luzes) == 2 and len(perfis) == 2 and len(difusores) == 2)
    # Laterais verticais: duas fitas de 1,97 m; 20 W/m a 80% = 31,52 W por luz.
    raiz = conferir_modo(nicho.LATERAIS, 1.97, 31.52)
    _colecao, luzes, _perfis, _difusores = sistema(raiz)
    check("luz lateral fica 2 mm para dentro da face interna",
          abs(luzes[0].matrix_basis.translation.x - (-0.472)) < 0.002,
          str(luzes[0].matrix_basis.translation.x))
    # Topo e base: duas fitas de 0,964 m.
    raiz = conferir_modo(nicho.TOPO_BASE, 0.964, 15.424)
    # LED de topo/base a 30 mm da frente (decisão 7): frente em Y = −0,500 m, centro da canaleta em −0,470 m.
    _colecao, luzes, perfis, _difusores = sistema(raiz)
    ys = [v.co.y for v in perfis[0].data.vertices]
    check("LED topo/base a 30 mm da frente",
          abs(luzes[0].matrix_basis.translation.y - (-0.470)) < 0.002
          and abs((min(ys) + max(ys)) / 2.0 - (-0.470)) < 0.002,
          f"luz_y={luzes[0].matrix_basis.translation.y} perfil_y={(min(ys) + max(ys)) / 2.0}")
    # O sistema LED é visível, mas não é peça: o editor de armário não o lista nas peças da elevação.
    partes = bridge.parts(bpy.context, raiz)
    check("editor não lista o LED como peça",
          not any('LED' in parte.name for parte in partes),
          str([parte.name for parte in partes if 'LED' in parte.name]))
    # LED desligado remove a coleção.
    raiz.btm_armario.led_ativo = False
    ops.gerar_armario(raiz, bpy.context)
    colecao, _luzes, _perfis, _difusores = sistema(raiz)
    check("LED desligado remove a coleção", colecao is None)


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_041_nicho_led: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
