"""Overlay acompanha a seleção do vão: o contorno de cada peça do vão é destacado.

    blender --background --factory-startup --python tests/blender_042_overlay_selecao.py

1. o conjunto a destacar de qualquer peça do vão (folha, marco, cortador, símbolo, caixa) é o mesmo: as malhas
   visíveis da abertura — sem o cortador (invisível), sem o símbolo (anotação 2D) e sem a caixa;
2. o conjunto não vaza para outro vão nem para a parede/módulo;
3. o hover por raio resolve o vão mesmo quando o raio bate no cortador antes da folha;
4. os desenhadores e o MOUSEMOVE do hover estão registrados e sobrevivem a re-registro e reload do módulo;
5. a chamada de desenho não levanta exceção (o desenho GPU real não dá para validar pixel a pixel no headless).

Parte 1: cena montada (parede + duas portas com corte e símbolo), como em `blender_041_selecao_porta.py`.
Parte 2: a cena real do usuário (`GEISE_drive_ok.blend`, ao lado do repositório, em
`~/workspace/user/files/`), quando o arquivo existe — abre com `open_mainfile` e nunca salva. Sem ele,
a parte 2 é pulada e a parte 1 decide.
"""

import importlib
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


def pecas_esperadas(porta):
    """Malhas visíveis filhas da abertura, calculadas sem usar o código sob teste."""
    return {o for o in porta.children_recursive
            if o.type == 'MESH' and not o.get('IS_2D_ANNOTATION') and not o.get('IS_WALL_CUTTER')}


def parte_sintetica():
    from caffmob_draw.selection import component_overlay

    env.clean_scene()
    bpy.context.scene.btm_component_select = True
    parede, porta, cortador, folha = montar_porta()
    pecas = pecas_esperadas(porta)
    simbolo = next((o for o in porta.children_recursive if o.get('IS_2D_ANNOTATION')), None)
    marco = next((o for o in porta.children_recursive
                  if o.type == 'MESH' and o.get('btm_opening_role') == 'FRAME'), None)
    check('a porta montou peças visíveis, símbolo e cortador',
          len(pecas) >= 3 and folha is not None and simbolo is not None and cortador is not None,
          f'{len(pecas)} peças')

    # 1) Qualquer peça do vão devolve o mesmo conjunto de peças visíveis.
    for alvo_clique, rotulo in ((folha, 'folha'), (marco, 'marco'), (cortador, 'cortador'),
                                (simbolo, 'símbolo'), (porta, 'caixa')):
        conjunto = set(component_overlay.conjunto_para_destacar(alvo_clique))
        check(f'o conjunto da {rotulo} é o vão inteiro', conjunto == pecas,
              f'{len(conjunto)} peças vs {len(pecas)}')
    check('o conjunto tem a folha', folha in pecas)
    check('o conjunto tem o marco', marco in pecas)
    check('o conjunto não tem o cortador', cortador not in pecas)
    check('o conjunto não tem o símbolo', simbolo not in pecas)
    check('o conjunto não tem a caixa', porta not in pecas)

    # 2) O conjunto não vaza: outra porta e a parede ficam de fora.
    check('a parede não destaca nada', component_overlay.conjunto_para_destacar(parede) == [])
    _parede2, porta2, _cortador2, folha2 = montar_porta('Porta 2')
    porta2.location = (3.5, 0.0, 0.0)
    env.settle()
    pecas2 = pecas_esperadas(porta2)
    conjunto2 = set(component_overlay.conjunto_para_destacar(folha2))
    check('a segunda porta destaca só as peças dela', conjunto2 == pecas2,
          f'{len(conjunto2)} peças vs {len(pecas2)}')
    check('o conjunto da segunda porta não tem peça da primeira', not (conjunto2 & pecas))

    # 3) O contorno por peça: 12 segmentos por peça, nos cantos da caixa em mundo.
    segmentos = component_overlay._arestas_das_pecas(sorted(pecas, key=lambda o: o.name))
    check('o contorno tem 12 segmentos por peça', len(segmentos) == 12 * len(pecas),
          f'{len(segmentos)} segmentos / {len(pecas)} peças')
    folha_segmentos = component_overlay._arestas_das_pecas([folha])
    cantos_folha = {tuple(round(v, 4) for v in (folha.matrix_world @ Vector(c))) for c in folha.bound_box}
    pontas = {tuple(round(v, 4) for v in p) for segmento in folha_segmentos for p in segmento}
    check('os segmentos da folha usam os cantos da caixa dela', pontas == cantos_folha,
          f'{len(pontas)} pontas vs {len(cantos_folha)} cantos')

    # 4) Hover por raio: o raio até a folha bate no cortador e mesmo assim resolve para o vão.
    centro = sum((Vector(c) for c in folha.bound_box), Vector()) / 8.0
    centro_mundo = folha.matrix_world @ centro
    origem = centro_mundo + Vector((0, -2.0, 0))
    direcao_raio = (centro_mundo - origem).normalized()
    check('o hover por raio na folha resolve para o vão',
          component_overlay._hover_por_raio(bpy.context, origem, direcao_raio) == porta.name)
    origem_parede = Vector((0.3, -2.0, 1.25))
    alvo_parede = Vector((0.3, 0.0, 1.25))
    check('o hover por raio na parede não resolve para vão',
          component_overlay._hover_por_raio(bpy.context, origem_parede,
                                            (alvo_parede - origem_parede).normalized()) is None)
    component_overlay._definir_hover(porta.name, bpy.context)
    check('o hover guardado resolve para o vão', component_overlay._raiz_hover() is porta)
    component_overlay._definir_hover(None, bpy.context)
    check('limpar o hover tira o vão', component_overlay._raiz_hover() is None)

    # 5) Registro: desenhadores e MOUSEMOVE presentes, sem duplicar no re-registro nem no reload.
    handles = component_overlay._registro()
    check('os dois desenhadores estão registrados', handles[0] is not None and handles[1] is not None)
    component_overlay.register()
    check('re-registrar não duplica os desenhadores',
          component_overlay._registro()[0] is handles[0] and component_overlay._registro()[1] is handles[1])
    importlib.reload(component_overlay)
    component_overlay.register()
    check('reload + registrar mantém os desenhadores',
          component_overlay._registro()[0] is handles[0] and component_overlay._registro()[1] is handles[1])

    def _itens_hover():
        wm = bpy.context.window_manager
        mapa = wm.keyconfigs.addon.keymaps.get('3D View') if wm.keyconfigs.addon else None
        return [i for i in mapa.keymap_items if i.idname == 'caffmob.component_hover'] if mapa else []

    check('o MOUSEMOVE do hover está no keymap do addon (um item só)', len(_itens_hover()) == 1,
          str(len(_itens_hover())))
    component_overlay.register()
    check('re-registrar não duplica o MOUSEMOVE do hover', len(_itens_hover()) == 1,
          str(len(_itens_hover())))

    # 6) A chamada de desenho não levanta exceção (o desenho GPU real não é validável pixel a pixel no headless).
    bpy.context.view_layer.objects.active = porta
    component_overlay._definir_hover(porta.name, bpy.context)
    try:
        component_overlay._desenhar_linhas()
        component_overlay._desenhar_texto()
        check('a chamada de desenho roda sem exceção', True)
    except Exception as exc:  # noqa: BLE001 - o desenho engole os erros dele; aqui nada pode escapar
        check('a chamada de desenho roda sem exceção', False, str(exc))
    component_overlay._definir_hover(None, bpy.context)


def parte_real():
    """A cena do usuário, quando o arquivo existe ao lado do repositório. Nunca salva."""
    from caffmob_draw.selection import component_overlay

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
          porta is not None and folha is not None and marco is not None and cortador is not None)
    if porta is None or folha is None or marco is None or cortador is None:
        return
    pecas = pecas_esperadas(porta)
    check('na cena real o vão tem 4 peças visíveis (folha, marco e 2 ferragens)', len(pecas) == 4,
          str(sorted(o.name for o in pecas)))

    for alvo_clique, rotulo in ((folha, 'folha'), (marco, 'marco'), (cortador, 'cortador')):
        conjunto = set(component_overlay.conjunto_para_destacar(alvo_clique))
        check(f'na cena real o conjunto do {rotulo} é o vão inteiro', conjunto == pecas,
              f'{len(conjunto)} peças vs {len(pecas)}')
    check('na cena real o conjunto não tem o cortador', cortador not in pecas)

    outras = [o for o in bpy.data.objects if o.get('IS_ENTRY_DOOR_BP') and o is not porta]
    if outras:
        for outra in outras:
            folha_outra = next((o for o in outra.children_recursive
                                if o.type == 'MESH' and o.get('btm_opening_role') == 'LEAF'), None)
            if folha_outra is not None:
                conjunto_outra = set(component_overlay.conjunto_para_destacar(folha_outra))
                check(f'na cena real o conjunto de {outra.name} não tem peça da Porta da sala',
                      not (conjunto_outra & pecas), str(sorted(o.name for o in conjunto_outra & pecas)))
    else:
        PULADOS.append('outro vão na cena real (a GEISE só tem a Porta da sala)')
        print('PULADO outro vão na cena real: só a Porta da sala', flush=True)

    # O hover por raio na folha resolve para a Porta da sala (o raio bate no cortador primeiro).
    centro = sum((Vector(c) for c in folha.bound_box), Vector()) / 8.0
    centro_mundo = folha.matrix_world @ centro
    eixo_y = (porta.matrix_world.to_quaternion() @ Vector((0, 1, 0))).normalized()
    origem = centro_mundo - eixo_y * 2.0
    direcao_raio = (centro_mundo - origem).normalized()
    check('na cena real o hover por raio na folha resolve para a Porta da sala',
          component_overlay._hover_por_raio(bpy.context, origem, direcao_raio) == porta.name)

    bpy.context.view_layer.objects.active = porta
    try:
        component_overlay._desenhar_linhas()
        check('na cena real a chamada de desenho roda sem exceção', True)
    except Exception as exc:  # noqa: BLE001 - o desenho engole os erros dele; aqui nada pode escapar
        check('na cena real a chamada de desenho roda sem exceção', False, str(exc))


try:
    parte_sintetica()
    parte_real()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print(f"blender_042_overlay_selecao: {'OK' if not FAILURES else str(len(FAILURES)) + ' FALHAS'}"
      + (f" (pulados: {', '.join(PULADOS)})" if PULADOS else ""), flush=True)
sys.exit(1 if FAILURES else 0)
