"""Seleção de componente do vão: tocar na porta seleciona o vão e tudo relacionado (pedido do cliente).

    blender --background --factory-startup --python tests/blender_040_selecao_vao.py

1. `component.partes` devolve a subárvore do vão, sem o cortador de parede;
2. clicar na folha sobe para o vão e marca o conjunto todo (folha, ferragens, marco, montagem, eixos);
3. clicar no vão já selecionado marca as peças também;
4. o cortador de parede fica de fora da seleção do vão;
5. clicar na parede não arrasta a porta para a seleção;
6. o vazio controlador (padrão das bibliotecas) continua marcando os filhos;
7. raiz que não é vão não devolve peças.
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


def selecionar_e_normalizar(obj, modulos):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    modulos.normalize(bpy.context, bpy.context.scene)
    return sorted(o.name for o in bpy.context.selected_objects)


def main():
    from caffmob_draw import hb_types
    from caffmob_draw.operators import doors_windows as dw
    from caffmob_draw.selection import component, component_select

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

    mod = dw.cut_wall(parede.obj, porta.obj)
    dw._sync_opening(bpy.context, porta.obj)
    env.settle()

    raiz = porta.obj
    cortador = getattr(mod, 'object', None)
    pecas = list(raiz.children_recursive)
    check('a porta montou as peças', len(pecas) >= 3, f'{len(pecas)} peças')

    nomes_partes = {o.name for o in component.partes(raiz)}
    check('partes devolve a subárvore do vão', nomes_partes == {o.name for o in pecas}, str(sorted(nomes_partes)))
    check('partes não devolve o cortador', cortador is not None and cortador.name not in nomes_partes)
    check('partes da parede é vazio', component.partes(parede.obj) == [])

    folha = next((o for o in pecas if o.type == 'MESH' and 'Folha' in o.name), None)
    if folha is None:
        check('a folha existe para o clique', False)
        return
    nomes = selecionar_e_normalizar(folha, component_select)
    check('clicar na folha seleciona o vão', raiz.name in nomes, str(nomes))
    check('clicar na folha seleciona tudo do vão', set(nomes) == {raiz.name} | nomes_partes, str(nomes))
    check('o cortador fica fora da seleção do vão', cortador.name not in nomes)
    check('o vão fica ativo', bpy.context.view_layer.objects.active == raiz,
          str(bpy.context.view_layer.objects.active))

    nomes = selecionar_e_normalizar(raiz, component_select)
    check('clicar no vão marca as peças também', set(nomes) == {raiz.name} | nomes_partes, str(nomes))

    nomes = selecionar_e_normalizar(parede.obj, component_select)
    check('clicar na parede não traz a porta', nomes == [parede.obj.name], str(nomes))

    controlador = bpy.data.objects.new('Controlador', None)
    bpy.context.scene.collection.objects.link(controlador)
    filho = bpy.data.objects.new('Peça do controlador', None)
    bpy.context.scene.collection.objects.link(filho)
    filho.parent = controlador
    env.settle()
    nomes = selecionar_e_normalizar(filho, component_select)
    check('o vazio controlador continua marcando os filhos', set(nomes) == {'Controlador', 'Peça do controlador'},
          str(nomes))


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print('blender_040_selecao_vao:', 'OK' if not FAILURES else f'{len(FAILURES)} FALHAS')
sys.exit(1 if FAILURES else 0)
