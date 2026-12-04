"""Seleção por componente da porta: o clique resolve para o vão e o painel mostra a porta.

    blender --background --factory-startup --python tests/blender_041_selecao_porta.py

Bug grave (GEISE, "Porta da sala"): clicar na porta pela seleção por componente deixava o painel sem as
opções da porta. Duas causas, medidas aqui:

1. o clique atinge o cortador de parede (`Corte_<uid>`) antes da folha — a caixa de mundo envolve o vão e
   passa da face da parede — e o cortador não resolvia para a abertura: a seleção ficava só nele
   (`OTHER` / "Objeto") e a porta não mostrava nem o contorno;
2. mesmo atingindo a folha, o normalizador marca a subárvore inteira do vão e o resolvedor devolvia
   "Seleção múltipla" (só Cotas no modo Essencial): as opções da porta nunca apareciam.

Parte 1: cena montada (parede + porta real + corte + símbolo), como em `blender_040_selecao_vao.py`.
Parte 2: a cena real do usuário (`GEISE_drive_ok.blend`, ao lado do repositório, em
`~/workspace/user/files/`), quando o arquivo existe — abre com `open_mainfile` e nunca salva. Sem ele,
a parte 2 é pulada e a parte 1 decide.
"""

import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []
PULADOS = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def selecionar(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def painel_da_porta(alvo, rotulo, tem_folha=True, tem_angulo=True):
    """O painel resolve para a porta (OPENING/DOOR) e o ViewModel traz o bloco da porta.

    `tem_folha`: a porta tem folha gerada (a da biblioteca é um modelo estático, sem folha gerada).
    `tem_angulo`: o bloco traz o campo de abertura (só a porta HB; a BTM usa os campos `btm_opening`).
    """
    from caffmob_draw.target import view
    check(f"{rotulo}: o painel resolve para a porta", alvo is not None and alvo.kind == 'OPENING'
          and alvo.detail == 'DOOR', f"{alvo.kind if alvo else None}/{alvo.detail if alvo else None}")
    check(f"{rotulo}: a porta tem folha gerada", bool(alvo and alvo.has_leaf) is tem_folha,
          str(alvo.has_leaf if alvo else None))
    for modo in (view.ESSENTIAL, view.COMPLETE):
        modelo = view.build(alvo, modo)
        abertura = next((s for s in modelo.sections if s.id == 'opening'), None)
        check(f"{rotulo}: o painel {modo} mostra o bloco da porta",
              modelo.header is not None and modelo.header.kind_label == 'Porta' and abertura is not None,
              str([(s.id, len(s.items)) for s in modelo.sections]))
        if abertura is not None and tem_angulo:
            tem_angulo_campo = any(isinstance(i, view.Field) and i.data == 'door' and i.prop == 'angle'
                                   for i in abertura.items)
            check(f"{rotulo}: o bloco da porta traz a abertura (ângulo)", tem_angulo_campo,
                  str([(i.data, i.prop) for i in abertura.items if isinstance(i, view.Field)]))


def montar_porta(nome='Porta'):
    """Parede + porta real com corte e símbolo de giro; devolve (parede, porta, cortador, folha)."""
    from caffmob_draw import hb_types
    from caffmob_draw.openings import direcao
    from caffmob_draw.operators import doors_windows as dw

    parede = hb_types.GeoNodeWall()
    parede.create('Parede')
    parede.set_input('Length', 5.0)
    parede.set_input('Thickness', 0.15)
    parede.set_input('Height', 2.5)
    env.settle()

    porta = hb_types.GeoNodeCage()
    porta.create(nome)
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
    direcao.definir(porta.obj, 'DENTRO_ESQ')
    env.settle()
    cortador = getattr(mod, 'object', None)
    folha = next((o for o in porta.obj.children_recursive
                  if o.type == 'MESH' and o.get('btm_opening_role') == 'LEAF'), None)
    return parede.obj, porta.obj, cortador, folha


def parte_sintetica():
    from caffmob_draw.selection import classify, component, component_select
    from caffmob_draw.target import resolver, snapshot

    env.clean_scene()
    bpy.context.scene.btm_component_select = True
    parede, porta, cortador, folha = montar_porta()
    pecas = {o.name for o in porta.children_recursive}
    check('a porta montou as peças', len(pecas) >= 3 and folha is not None, f'{len(pecas)} peças')

    # 1) O cortador resolve para a abertura (é ele que o clique atinge primeiro).
    info = classify.classify(cortador)
    check('o cortador classifica como porta da abertura',
          info.kind == classify.ROOM_DOOR and info.obj is porta, f'{info.kind}/{info.obj.name if info.obj else None}')
    check('a raiz do cortador é a porta', component.component_root(cortador) is porta)
    check('a raiz da folha é a porta', component.component_root(folha) is porta)

    # 2) O raio até a folha bate no cortador; clicar nele seleciona o vão inteiro, sem o cortador.
    centro = sum((Vector(c) for c in folha.bound_box), Vector()) / 8.0
    centro_mundo = folha.matrix_world @ centro
    depsgraph = bpy.context.evaluated_depsgraph_get()
    origem = centro_mundo + Vector((0, -2.0, 0))
    _ok, _loc, _n, _i, atingido, _m = bpy.context.scene.ray_cast(
        depsgraph, origem, (centro_mundo - origem).normalized())
    check('o raio até a folha bate no cortador', atingido is cortador,
          atingido.name if atingido else None)
    selecionar(atingido)
    component_select.normalize(bpy.context, bpy.context.scene)
    nomes = sorted(o.name for o in bpy.context.selected_objects)
    check('clicar no cortador seleciona o vão inteiro', set(nomes) == {porta.name} | pecas, str(nomes))
    check('o cortador fica fora da seleção do vão', cortador.name not in nomes)
    check('o vão fica ativo', bpy.context.view_layer.objects.active is porta)
    painel_da_porta(snapshot.ensure(bpy.context), 'clique no cortador')

    # 3) Clicar direto na folha dá o mesmo: vão ativo e painel da porta.
    selecionar(folha)
    component_select.normalize(bpy.context, bpy.context.scene)
    nomes = sorted(o.name for o in bpy.context.selected_objects)
    check('clicar na folha seleciona o vão inteiro', set(nomes) == {porta.name} | pecas, str(nomes))
    check('o cortador continua fora da seleção', cortador.name not in nomes)
    painel_da_porta(snapshot.ensure(bpy.context), 'clique na folha')

    # 4) Clicar na parede continua sem trazer a porta.
    selecionar(parede)
    component_select.normalize(bpy.context, bpy.context.scene)
    check('clicar na parede não traz a porta',
          [o.name for o in bpy.context.selected_objects] == [parede.name],
          str([o.name for o in bpy.context.selected_objects]))

    # 5) Duas portas diferentes continuam sendo seleção múltipla (o colapso só vale para um componente só).
    _parede2, porta2, _cortador2, _folha2 = montar_porta('Porta 2')
    porta2.location = (3.5, 0.0, 0.0)
    env.settle()
    bpy.ops.object.select_all(action='DESELECT')
    porta.select_set(True)
    porta2.select_set(True)
    bpy.context.view_layer.objects.active = porta
    alvo = resolver.resolve(porta, [porta, porta2])
    check('duas portas continuam sendo seleção múltipla', alvo is not None and alvo.kind == resolver.MULTIPLE,
          alvo.kind if alvo else None)

    # 6) Porta da biblioteca (raiz BTM, sem símbolo): o clique na folha também abre o painel da porta.
    bpy.ops.object.select_all(action='DESELECT')
    resultado = bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    raiz = bpy.context.view_layer.objects.active
    folha_bib = next((o for o in raiz.children if o.name.startswith('Folha')), None) if raiz is not None else None
    check('a porta da biblioteca entra', resultado == {'FINISHED'} and folha_bib is not None,
          f'{resultado} {raiz.name if raiz else None}')
    if folha_bib is not None:
        selecionar(folha_bib)
        component_select.normalize(bpy.context, bpy.context.scene)
        check('a porta da biblioteca fica ativa',
              bpy.context.view_layer.objects.active is raiz,
              str(bpy.context.view_layer.objects.active))
        painel_da_porta(snapshot.ensure(bpy.context), 'porta da biblioteca', tem_folha=False, tem_angulo=False)


def parte_real():
    """A cena do usuário, quando o arquivo existe ao lado do repositório. Nunca salva."""
    from caffmob_draw.selection import component_select
    from caffmob_draw.target import snapshot

    caminho = Path(__file__).resolve().parents[2] / 'user' / 'files' / 'GEISE_drive_ok.blend'
    if not caminho.is_file():
        PULADOS.append('cena real (sem GEISE_drive_ok.blend ao lado do repositório)')
        print('PULADO cena real: sem GEISE_drive_ok.blend', flush=True)
        return
    bpy.ops.wm.open_mainfile(filepath=str(caminho))
    bpy.context.view_layer.update()
    bpy.context.scene.btm_component_select = True

    porta = bpy.data.objects.get('Porta da sala')
    cortador = bpy.data.objects.get('Corte_c46f48a8')
    folha = next((o for o in porta.children_recursive
                  if o.type == 'MESH' and o.get('btm_opening_role') == 'LEAF'), None) if porta else None
    marco = next((o for o in porta.children_recursive
                  if o.type == 'MESH' and o.get('btm_opening_role') == 'FRAME'), None) if porta else None
    check('a cena real tem a Porta da sala com folha, marco e cortador',
          porta is not None and folha is not None and marco is not None and cortador is not None,
          f'{porta.name if porta else None}/{folha.name if folha else None}/{marco.name if marco else None}/'
          f'{cortador.name if cortador else None}')
    if porta is None or folha is None or marco is None or cortador is None:
        return
    pecas = {o.name for o in porta.children_recursive}

    # O estado salvo no arquivo (8 objetos, ativo "Porta da sala") já resolve para a porta.
    check('o estado salvo resolve para a porta',
          sorted(o.name for o in bpy.context.selected_objects) == sorted({porta.name} | pecas),
          str(sorted(o.name for o in bpy.context.selected_objects)))
    painel_da_porta(snapshot.ensure(bpy.context), 'estado salvo da cena real')

    # O raio até a folha bate no cortador; clicar nele seleciona o vão inteiro, sem o cortador.
    centro = sum((Vector(c) for c in folha.bound_box), Vector()) / 8.0
    centro_mundo = folha.matrix_world @ centro
    eixo_y = (porta.matrix_world.to_quaternion() @ Vector((0, 1, 0))).normalized()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    origem = centro_mundo - eixo_y * 2.0
    _ok, _loc, _n, _i, atingido, _m = bpy.context.scene.ray_cast(
        depsgraph, origem, (centro_mundo - origem).normalized())
    check('na cena real o raio até a folha bate no cortador', atingido is cortador,
          atingido.name if atingido else None)
    selecionar(atingido)
    component_select.normalize(bpy.context, bpy.context.scene)
    nomes = sorted(o.name for o in bpy.context.selected_objects)
    check('na cena real clicar no cortador seleciona o vão inteiro',
          set(nomes) == {porta.name} | pecas, str(nomes))
    check('na cena real o cortador fica fora da seleção', cortador.name not in nomes)
    check('na cena real o vão fica ativo', bpy.context.view_layer.objects.active is porta)
    painel_da_porta(snapshot.ensure(bpy.context), 'cena real, clique no cortador')

    # Clicar direto na folha e no marco dá o mesmo.
    for alvo_clique, rotulo in ((folha, 'folha'), (marco, 'marco')):
        selecionar(alvo_clique)
        component_select.normalize(bpy.context, bpy.context.scene)
        nomes = sorted(o.name for o in bpy.context.selected_objects)
        check(f'na cena real clicar no {rotulo} seleciona o vão inteiro',
              set(nomes) == {porta.name} | pecas, str(nomes))
        check(f'na cena real o vão fica ativo após clicar no {rotulo}',
              bpy.context.view_layer.objects.active is porta)
        painel_da_porta(snapshot.ensure(bpy.context), f'cena real, clique no {rotulo}')


try:
    parte_sintetica()
    parte_real()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print(f"blender_041_selecao_porta: {'OK' if not FAILURES else str(len(FAILURES)) + ' FALHAS'}"
      + (f" (pulados: {', '.join(PULADOS)})" if PULADOS else ""), flush=True)
sys.exit(1 if FAILURES else 0)
