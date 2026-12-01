"""Fumaça da conversão em armário (029): o desfazer devolve a cena, numa cena própria e sem janela.

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_conversao_undo_smoke.py

O `tests/_blender_env.py` registra o add-on inteiro, então o operador chamado aqui é o mesmo do submenu "Converter
em": `caffmob.armario_v2_converter_pecas`. O ensaio existe porque a prova do desfazer não pode ser feita na pilha do
usuário em produção — aqui a cena é descartável.

1. cinco chapas de 600 × 500 × 800 mm marcadas com os papéis;
2. `Converter em armário` cria a raiz com as medidas da caixa envolvente;
3. as peças de origem continuam na cena, ocultas e fora do corte, sem cópia nenhuma;
4. o operador declara `UNDO` (o desfazer em si é provado na sessão real: em `--background` o Blender recusa).
"""

import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import ponte  # noqa: E402

FAILURES = []


def check(rotulo, condicao, detalhe=''):
    if condicao:
        print('ok   %s' % rotulo)
    else:
        print('FALHA %s %s' % (rotulo, detalhe))
        FAILURES.append(rotulo)


def caixa(nome, x0, x1, y0, y1, z0, z1):
    import bmesh
    malha = bpy.data.meshes.new(nome)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vertice in bm.verts:
        vertice.co.x = vertice.co.x * (x1 - x0) + (x0 + x1) / 2.0
        vertice.co.y = vertice.co.y * (y1 - y0) + (y0 + y1) / 2.0
        vertice.co.z = vertice.co.z * (z1 - z0) + (z0 + z1) / 2.0
    bm.to_mesh(malha)
    bm.free()
    objeto = bpy.data.objects.new(nome, malha)
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


def executar():
    env.clean_scene()                     # o `_blender_env` já registrou o add-on ao ser importado
    cena = bpy.context.scene
    camada = bpy.context.view_layer or cena.view_layers[0]
    pecas = {
        'lateral_esq': caixa('ZZ029_lat_esq', 2.0, 2.018, -1.5, -1.0, 0.3, 1.1),
        'lateral_dir': caixa('ZZ029_lat_dir', 2.582, 2.6, -1.5, -1.0, 0.3, 1.1),
        'base_inf': caixa('ZZ029_base_inf', 2.018, 2.582, -1.5, -1.0, 0.3, 0.318),
        'base_sup': caixa('ZZ029_base_sup', 2.018, 2.582, -1.5, -1.0, 1.082, 1.1),
        'fundo': caixa('ZZ029_fundo', 2.018, 2.582, -1.5, -1.494, 0.318, 1.082),
    }
    for objeto in list(camada.objects):
        if objeto is not None:
            objeto.select_set(False)
    for objeto in pecas.values():
        objeto.select_set(True)
    camada.objects.active = pecas['lateral_esq']
    for papel, objeto in pecas.items():
        objeto[ponte.PROP_PAPEL] = papel

    antes = len(bpy.data.objects)
    resultado = bpy.ops.caffmob.armario_v2_converter_pecas()
    raiz = next((o for o in cena.objects if o.name.startswith('Armário convertido')), None)
    check('conversao concluiu', resultado == {'FINISHED'}, str(resultado))
    check('raiz criada', raiz is not None)
    if raiz is not None:
        medidas = (round(raiz.btm_armario.largura), round(raiz.btm_armario.altura),
                   round(raiz.btm_armario.profundidade))
        check('medidas da caixa envolvente', medidas == (600, 800, 500), str(medidas))
        check('raiz sem chapas geradas ainda', not raiz.btm_armario.gerado)
    check('sem duplicata de peça', len(bpy.data.objects) == antes + 1, '%d -> %d' % (antes, len(bpy.data.objects)))
    check('origens preservadas', all(o.name in bpy.data.objects for o in pecas.values()))
    check('origens ocultas e fora do corte', all(o.hide_viewport and o.btm_cut_exclude for o in pecas.values()))

    check('operador guarda passo de desfazer', 'UNDO' in ponte.BTM_OT_ArmarioV2ConverterPecas.bl_options,
          str(ponte.BTM_OT_ArmarioV2ConverterPecas.bl_options))
    # O desfazer de verdade não roda em `--background`: sem janela, `bpy.ops.ed.undo` recusa o contexto ("Undo
    # disabled at startup in background-mode"). Ele é provado na sessão real, com um passo empilhado antes.


try:
    executar()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

if FAILURES:
    print('blender_029_conversao_undo_smoke: FALHAS %s' % FAILURES)
    raise SystemExit(1)
print('blender_029_conversao_undo_smoke: OK')
