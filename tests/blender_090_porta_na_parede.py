"""Porta da biblioteca na parede: hospedagem, corte, direção, espessura e altura (090).

    blender --background --factory-startup --python tests/blender_090_porta_na_parede.py

O vídeo do Leonardo (2026-12-06, NOSSA CASA.blend, 1.45.0): a porta "Porta de giro lisa"
da biblioteca era solta no piso pelo G nativo e terminava flutuando no meio do cômodo, girada,
sem corte na parede. As 4 queixas, reproduzidas antes da correção (probe 090):

1. o arraste só movia direita/esquerda — cima/baixo (altura da base) não existia no modal;
2. a porta da biblioteca não abria o corte na parede (sem boolean, sem `Corte_<uid>`);
3. a porta não respeitava a direção da parede (rotação 0, parede a 90°);
4. a porta saía da espessura da parede (solta, sem pai; o modal nem engajava — poll falhava).

Depois da correção: a soltura sobre uma parede hospeda a porta nela (pai, direção, espessura
e corte); o modal move a base em altura dentro de [0, pé-direito - altura da porta]; a porta
solta perto de uma parede é hospedada ao agarrar; longe de qualquer parede o evento passa
adiante e o G nativo continua valendo. O aviso de medidas ("L 0 × A 0 × P 0") passa a mostrar
as medidas reais da porta da biblioteca.
"""

import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FALHAS = []
PONTO = {'hit_location': None, 'hit_object': None}


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def perto(a, b, tol=1e-6):
    return all(abs(x - y) < tol for x, y in zip(a, b))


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


def evento(tipo, valor='PRESS', x=0, y=0):
    return types.SimpleNamespace(type=tipo, value=valor, mouse_x=x, mouse_y=y, mouse_region_x=x,
                                mouse_region_y=y, shift=False, ctrl=False, alt=False)


class _ContextoFalso:
    def __init__(self, cena):
        self.scene = cena
        self.view_layer = bpy.context.view_layer
        self.window = types.SimpleNamespace(cursor_set=lambda *a: None)
        self.window_manager = types.SimpleNamespace(modal_handler_add=lambda *a: None)
        self.area = types.SimpleNamespace(header_text_set=self._gravar_cabecalho)
        self.region = None
        self.region_data = None
        self.cabecalho = ""

    def _gravar_cabecalho(self, texto):
        self.cabecalho = texto or ""

    @property
    def active_object(self):
        return bpy.context.view_layer.objects.active

    def evaluated_depsgraph_get(self):
        return bpy.context.evaluated_depsgraph_get()


def _modal_falso(classe):
    falso = types.SimpleNamespace()
    for nome in ('invoke', 'modal', '_avisar', '_posicao_pelo_mouse', '_posicao_e_altura_pelo_mouse',
                 '_parede_sob_mouse', '_trocar_de_parede', '_sair', '_aplicar_distancia',
                 '_esconder_para_o_raio', '_acertou_a_folha', 'handle_typing_event',
                 'get_default_typing_target', 'get_next_typing_target', 'on_typed_value_changed',
                 'apply_typed_value', 'parse_typed_distance', 'stop_typing', 'start_typing',
                 'get_typed_display_string'):
        metodo = getattr(classe, nome, None)
        if metodo is None:
            check('método ' + nome + ' existe no modal', False, 'ausente')
            continue
        setattr(falso, nome, types.MethodType(metodo, falso))

    def _injetar(_contexto, _evento):
        falso.hit_location = PONTO['hit_location']
        falso.hit_object = PONTO['hit_object']

    falso.update_snap = _injetar
    return falso


def parede(comprimento=5.0, espessura=0.15, altura=3.0, rotacao_z=0.0, posicao=(0.0, 0.0, 0.0)):
    from caffmob_draw import hb_types
    parede = hb_types.GeoNodeWall()
    parede.create('Parede')
    parede.set_input('Length', comprimento)
    parede.set_input('Thickness', espessura)
    parede.set_input('Height', altura)
    parede.obj.rotation_euler = (0.0, 0.0, rotacao_z)
    parede.obj.location = posicao
    env.settle()
    return parede.obj


def main():
    from caffmob_draw import hb_types
    from caffmob_draw.library_panel import models_core
    from caffmob_draw.openings import ops as abertura_ops
    from caffmob_draw.operators import doors_windows as dw
    from caffmob_draw.selection import element_size

    # --- A: a porta da biblioteca solta sobre a parede (girada 90°) ------------------
    env.clean_scene()
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'
    parede_a = parede(rotacao_z=1.5707963)
    antes = volume(parede_a)
    cena.cursor.location = (0.0, 2.5, 0.0)
    res = bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    check('a porta da biblioteca insere', res == {'FINISHED'}, str(res))
    raiz = bpy.context.view_layer.objects.active
    env.settle()
    check('Q4: a porta solta sobre a parede é hospedada nela', raiz.parent is parede_a,
          str(raiz.parent))
    check('Q3: a porta fica alinhada à direção da parede (rotação local 0, mundo 90°)',
          abs(raiz.rotation_euler.z) < 1e-6
          and abs(raiz.matrix_world.to_euler().z - 1.5707963) < 1e-6,
          f'local {raiz.rotation_euler.z} mundo {raiz.matrix_world.to_euler().z}')
    check('Q4: a porta fica dentro da espessura (y local 0)',
          abs(raiz.location.y) < 1e-9, str(raiz.location.y))
    check('Q4: a porta fica no x do ponto na parede', abs(raiz.location.x - 2.5) < 1e-6,
          str(raiz.location.x))
    check('a porta ganha a flag de abertura', bool(raiz.get('IS_ENTRY_DOOR_BP')))
    check('a abertura sabe a parede hospedeira',
          raiz.btm_opening_real.host_wall is parede_a)
    booleanos = [m for m in parede_a.modifiers if m.type == 'BOOLEAN']
    cortes = [o for o in cena.objects if o.name.startswith('Corte_')]
    check('Q2: o corte é criado na parede (boolean + cortador)',
          len(booleanos) == 1 and len(cortes) == 1,
          f'booleanos {len(booleanos)} cortadores {len(cortes)}')
    check('Q2: o vão abre o furo na parede', volume(parede_a) < antes - 0.1,
          f'{antes} -> {volume(parede_a)}')
    check('Q4: o modal de arraste engaja na porta da biblioteca',
          abertura_ops.BTM_OT_DoorArrastar.poll(bpy.context) is True)
    check('as medidas do vão são as da porta (0,8 × 0,15 × 2,1)',
          perto(dw.dims_do_vao(raiz), (0.8, 0.15, 2.1)), str(dw.dims_do_vao(raiz)))
    el = element_size.element(raiz)
    check('o aviso de medidas mostra as medidas reais (não 0 × 0 × 0)',
          el is not None and perto(element_size.size(el), (0.8, 2.1, 0.15)),
          str(element_size.size(el)) if el is not None else None)

    # Medidas fora do padrão: a porta do vídeo (800 × 196 × 2157 mm) não fura com o padrão.
    raiz['btm_opening_h'] = 2.157
    check('o vão lê a altura guardada (2,157 m, não 2,1 m)',
          abs(dw.dims_do_vao(raiz)[2] - 2.157) < 1e-9, str(dw.dims_do_vao(raiz)))

    # --- B: longe de qualquer parede a porta fica solta (sem corte, sem pai) ------------
    env.clean_scene()
    cena = bpy.context.scene
    parede_b = parede()
    cena.cursor.location = (3.0, 3.0, 0.0)
    res = bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    raiz2 = bpy.context.view_layer.objects.active
    env.settle()
    check('longe da parede a porta fica solta', raiz2.parent is None)
    check('longe da parede não abre corte',
          not [m for m in parede_b.modifiers if m.type == 'BOOLEAN']
          and not [o for o in cena.objects if o.name.startswith('Corte_')])
    # O poll aceita a porta solta (ela pode ser arrastada); é o invoke que decide: longe de
    # qualquer parede ele passa o evento adiante e o G nativo continua valendo.
    PONTO['hit_location'] = Vector((3.0, 3.0, 0.0))
    PONTO['hit_object'] = parede_b
    contexto_b = _ContextoFalso(cena)
    bpy.context.view_layer.objects.active = raiz2
    falso_b = _modal_falso(abertura_ops.BTM_OT_DoorArrastar)
    resultado_b = falso_b.invoke(contexto_b, evento('LEFTMOUSE', 'PRESS'))
    check('longe da parede o modal passa o evento adiante',
          resultado_b == {'PASS_THROUGH'}, str(resultado_b))

    # --- C: a janela da biblioteca é hospedada na altura do peitoril ------------------
    env.clean_scene()
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'
    parede_c = parede()
    modelo = models_core.find_any('janela_correr_2f')
    cena.cursor.location = (2.0, 0.0, 0.0)
    res = bpy.ops.caffmob.library_insert_model(model_id='janela_correr_2f', line='COZ')
    janela = bpy.context.view_layer.objects.active
    env.settle()
    check('a janela é hospedada na parede', janela.parent is parede_c)
    check('a janela ganha a flag de janela', bool(janela.get('IS_WINDOW_BP')))
    check('a janela fica na altura do peitoril',
          abs(janela.location.z - modelo.sill_mm / 1000.0) < 1e-6,
          f'{janela.location.z} vs {modelo.sill_mm / 1000.0}')
    check('a janela abre o corte na parede',
          len([m for m in parede_c.modifiers if m.type == 'BOOLEAN']) == 1)

    # --- D: o modal move a base em altura, dentro dos limites -------------------------
    env.clean_scene()
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'
    parede_d = parede()
    porta = hb_types.GeoNodeCage()
    porta.create('Porta')
    porta.obj['IS_ENTRY_DOOR_BP'] = True
    porta.set_input('Dim X', 0.8)
    porta.set_input('Dim Y', 0.15)
    porta.set_input('Dim Z', 2.1)
    porta.obj.parent = parede_d
    porta.obj.location = (1.5, 0.0, 0.0)
    porta.obj.btm_opening_real.kind = 'DOOR'
    env.settle()
    dw.cut_wall(parede_d, porta.obj)
    env.settle()

    contexto = _ContextoFalso(cena)
    bpy.context.view_layer.objects.active = porta.obj
    falso = _modal_falso(abertura_ops.BTM_OT_DoorArrastar)
    resultado = falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o modal abre (invoke)', resultado == {'RUNNING_MODAL'}, str(resultado))

    def mover(ponto_mundo, objeto):
        PONTO['hit_location'] = Vector(ponto_mundo)
        PONTO['hit_object'] = objeto
        return falso.modal(contexto, evento('MOUSEMOVE', 'PRESS', 600, 400))

    mover((3.0, 0.0, 1.5), parede_d)
    check('Q1: a primeira subida só marca a pegada (a base fica no piso)',
          abs(porta.obj.location.z) < 1e-9 and abs(porta.obj.location.x - 3.0) < 1e-6,
          f'x={porta.obj.location.x} z={porta.obj.location.z}')
    mover((3.0, 0.0, 2.0), parede_d)
    check('Q1: o mouse para cima sobe a base (z 0,5 m)',
          abs(porta.obj.location.z - 0.5) < 1e-6, str(porta.obj.location.z))
    check('o cabeçalho mostra a altura da base',
          'base 500 mm' in contexto.cabecalho, contexto.cabecalho)
    mover((3.0, 0.0, 3.5), parede_d)
    check('Q1: a altura prende no teto (3,0 - 2,1 = 0,9 m)',
          abs(porta.obj.location.z - 0.9) < 1e-6, str(porta.obj.location.z))
    mover((3.0, 0.0, 0.5), parede_d)
    check('Q1: a altura prende no piso (z 0)', abs(porta.obj.location.z) < 1e-6,
          str(porta.obj.location.z))
    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    check('o Esc volta à posição de antes (x e z)',
          abs(porta.obj.location.x - 1.5) < 1e-6 and abs(porta.obj.location.z) < 1e-9,
          f'x={porta.obj.location.x} z={porta.obj.location.z}')
    check('o Esc cancela o modal', resultado == {'CANCELLED'}, str(resultado))

    # Digitação da altura: TAB alterna início → fim → base; "400" põe a base a 400 mm.
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    falso.modal(contexto, evento('ONE', 'PRESS'))
    falso.modal(contexto, evento('TAB', 'PRESS'))
    falso.modal(contexto, evento('TAB', 'PRESS'))
    for tecla in ('FOUR', 'ZERO', 'ZERO'):
        falso.modal(contexto, evento(tecla, 'PRESS'))
    check('a digitação da base mostra o lado certo',
          'Altura da base' in contexto.cabecalho, contexto.cabecalho)
    falso.modal(contexto, evento('RET', 'PRESS'))
    check('o Enter aplica a altura digitada (base 400 mm)',
          abs(porta.obj.location.z - 0.4) < 1e-6, str(porta.obj.location.z))
    falso.modal(contexto, evento('ESC', 'PRESS'))

    # --- E: a porta solta perto da parede é hospedada ao agarrar ----------------------
    env.clean_scene()
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'
    parede_e = parede()
    cena.cursor.location = (3.0, 3.0, 0.0)
    bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    solta = bpy.context.view_layer.objects.active
    env.settle()
    check('a porta solta nasce sem pai', solta.parent is None)
    solta.location = (2.0, 0.15, 0.0)      # 15 cm da parede (dentro dos 0,3 m)
    env.settle()
    contexto = _ContextoFalso(cena)
    bpy.context.view_layer.objects.active = solta
    falso = _modal_falso(abertura_ops.BTM_OT_DoorArrastar)
    resultado = falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o modal abre na porta solta perto da parede',
          resultado == {'RUNNING_MODAL'}, str(resultado))
    check('agarrar hospeda a porta solta na parede', solta.parent is parede_e)
    check('a porta solta ganha o corte ao hospedar',
          len([m for m in parede_e.modifiers if m.type == 'BOOLEAN']) == 1)
    mover((3.0, 0.0, 1.0), parede_e)
    check('a porta hospedada segue o mouse', abs(solta.location.x - 3.0) < 1e-6,
          str(solta.location.x))
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o clique confirma a porta hospedada', resultado == {'FINISHED'}, str(resultado))

    # Longe de qualquer parede o evento passa adiante (o G nativo continua valendo).
    env.clean_scene()
    cena = bpy.context.scene
    parede()     # parede longe do ponto, para o teste provar que nada hospeda
    cena.cursor.location = (3.0, 3.0, 0.0)
    bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    longe = bpy.context.view_layer.objects.active
    env.settle()
    longe.location = (2.0, 2.0, 0.0)
    env.settle()
    contexto = _ContextoFalso(cena)
    bpy.context.view_layer.objects.active = longe
    falso = _modal_falso(abertura_ops.BTM_OT_DoorArrastar)
    resultado = falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('longe da parede o modal passa o evento adiante',
          resultado == {'PASS_THROUGH'}, str(resultado))
    check('longe da parede a porta continua solta', longe.parent is None)


try:
    main()
except Exception:
    traceback.print_exc()
    FALHAS.append('excecao')

print('blender_090_porta_na_parede:', 'OK' if not FALHAS else f'{len(FALHAS)} FALHAS')
sys.exit(1 if FALHAS else 0)
