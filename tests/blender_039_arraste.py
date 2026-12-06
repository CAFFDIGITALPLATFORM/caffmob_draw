"""Arrastar a porta pela parede: o vão e o corte vão junto (BUG-20261204-ARRASTE).

    blender --background --factory-startup --python tests/blender_039_arraste.py

1. o cortador guarda de que porta ele é (`btm_opening`) e continua sem pai;
2. o vão abre o furo (o volume da parede cai o tamanho do buraco);
3. mover a abertura leva o corte junto (o furo fica no lugar novo, não para trás);
4. o acompanhamento está ligado no depsgraph;
5. cortador sem dono não derruba o handler (o Limpar furos resolve depois).
6. o modal de verdade, com eventos sintéticos: a porta segue o mouse, o Esc volta,
   a digitação posiciona e a troca de parede re-hospeda a abertura (GAP-ARRASTE-06);
7. o atalho do arraste direto (CLICK_DRAG na 3D View) e o destaque do conjunto.
"""

import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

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

    testar_modal()


# Modal do arraste (GAP-ARRASTE-06) -------------------------------------------------------------------------------

PONTO = {'hit_location': None, 'hit_object': None}


def evento(tipo, valor='PRESS', x=0, y=0):
    """Evento do Blender, com os campos que o modal lê (padrão 047)."""
    return types.SimpleNamespace(type=tipo, value=valor, mouse_x=x, mouse_y=y, mouse_region_x=x,
                                mouse_region_y=y, shift=False, ctrl=False, alt=False)


class _ContextoFalso:
    """Contexto mínimo para o modal sem janela: área e janela falsas gravam o que o modal pede."""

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
    """Modal real com `self` falso (padrão 047): o `invoke` é emprestado e roda de verdade (com o
    `init_placement` caindo no estado mínimo, sem janela); o `update_snap` é trocado por um que
    injeta o ponto de impacto — o raio de verdade só existe com janela (o ensaio ao vivo cobre).

    Método ausente vira FALHA com nome: é assim que o ensaio prova que o código antigo não
    passa (o modal antigo não tem `_x_no_raio`, `_parede_sob_mouse`, `_trocar_de_parede`)."""
    falso = types.SimpleNamespace()
    for nome in ('invoke', 'modal', '_avisar', '_posicao_pelo_mouse', '_posicao_e_altura_pelo_mouse',
                 '_parede_sob_mouse', '_trocar_de_parede', '_sair', '_aplicar_distancia',
                 '_esconder_para_o_raio', '_acertou_a_folha', 'handle_typing_event',
                 'get_default_typing_target', 'get_next_typing_target', 'on_typed_value_changed',
                 'apply_typed_value', 'parse_typed_distance', 'stop_typing', 'start_typing',
                 'get_typed_display_string'):
        metodo = getattr(classe, nome, None)
        if metodo is None:
            check('método ' + nome + ' existe no modal', False, 'ausente no código antigo')
            continue
        setattr(falso, nome, types.MethodType(metodo, falso))

    def _injetar(_contexto, _evento):
        falso.hit_location = PONTO['hit_location']
        falso.hit_object = PONTO['hit_object']

    falso.update_snap = _injetar
    return falso


def _raiz_forcada():
    """Raiz com destaque forçado, ou None (ausente no código antigo — vira None e o
    ensaio segue para as conferências de comportamento, que também falham lá)."""
    from caffmob_draw.selection import component_overlay
    fn = getattr(component_overlay, '_raiz_forcada', None)
    return fn() if fn is not None else None


def testar_modal():
    """O modal de verdade, com eventos sintéticos: a porta segue o mouse, o Esc volta, a
    digitação posiciona e a troca de parede re-hospeda a abertura."""
    from caffmob_draw import hb_placement, hb_types
    from caffmob_draw.openings import ops as abertura_ops
    from caffmob_draw.operators import doors_windows as dw

    env.clean_scene()
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'

    parede_a = hb_types.GeoNodeWall()
    parede_a.create('Parede A')
    parede_a.set_input('Length', 5.0)
    parede_a.set_input('Thickness', 0.15)
    parede_a.set_input('Height', 2.5)
    parede_b = hb_types.GeoNodeWall()
    parede_b.create('Parede B')
    parede_b.set_input('Length', 4.0)
    parede_b.set_input('Thickness', 0.15)
    parede_b.set_input('Height', 2.5)
    parede_b.obj.location = (0.0, 2.0, 0.0)
    env.settle()

    porta = hb_types.GeoNodeCage()
    porta.create('Porta')
    porta.obj['IS_ENTRY_DOOR_BP'] = True
    porta.set_input('Dim X', 0.8)
    porta.set_input('Dim Y', 0.15)
    porta.set_input('Dim Z', 2.1)
    porta.obj.parent = parede_a.obj
    porta.obj.location = (1.5, 0.0, 0.0)
    porta.obj.btm_opening_real.kind = 'DOOR'
    env.settle()
    volume_a_cheia = volume(parede_a.obj)
    mod = dw.cut_wall(parede_a.obj, porta.obj)
    env.settle()
    cortador = getattr(mod, 'object', None)
    volume_b_antes = volume(parede_b.obj)
    check('cena do modal: o corte foi criado', cortador is not None)
    if cortador is None:
        return

    contexto = _ContextoFalso(cena)
    bpy.context.view_layer.objects.active = porta.obj
    falso = _modal_falso(abertura_ops.BTM_OT_DoorArrastar)
    resultado = falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o modal abre (invoke)', resultado == {'RUNNING_MODAL'}, str(resultado))
    check('GAP-07: o conjunto fica destacado ao entrar no modal',
          _raiz_forcada() is porta.obj)

    # Matemática pura do raio (GAP-ARRASTE-01): sem janela, sem cena — só o plano da parede.
    x_no_raio = getattr(abertura_ops, '_x_no_raio', None)
    if x_no_raio is None:
        check('função _x_no_raio existe', False, 'ausente no código antigo')
    else:
        check('o raio na parede acha o x do impacto',
              x_no_raio(Vector((3.0, -2.0, 1.0)), Vector((0.0, 1.0, 0.0)), 5.0, 0.4) == 3.0)
        check('o raio paralelo à parede não move a porta',
              x_no_raio(Vector((3.0, -2.0, 1.0)), Vector((1.0, 0.0, 0.0)), 5.0, 0.4) is None)
        check('o raio para trás não move a porta',
              x_no_raio(Vector((3.0, 2.0, 1.0)), Vector((0.0, 1.0, 0.0)), 5.0, 0.4) is None)
        check('o x prende no fim da parede',
              abs(x_no_raio(Vector((4.9, -2.0, 1.0)), Vector((0.0, 1.0, 0.0)), 5.0, 0.4) - 4.6) < 1e-9)
        check('o x prende no início da parede',
              x_no_raio(Vector((0.1, -2.0, 1.0)), Vector((0.0, 1.0, 0.0)), 5.0, 0.4) == 0.4)
        check('o x sai em múltiplos de 5 mm',
              x_no_raio(Vector((1.234, -2.0, 1.0)), Vector((0.0, 1.0, 0.0)), 5.0, 0.4) == 1.235)

    def mover(ponto_mundo, objeto):
        PONTO['hit_location'] = Vector(ponto_mundo)
        PONTO['hit_object'] = objeto
        return falso.modal(contexto, evento('MOUSEMOVE', 'PRESS', 600, 400))

    mover((3.0, 0.0, 1.0), parede_a.obj)
    check('GAP-01: a porta segue o mouse (3,0 m)', abs(porta.obj.location.x - 3.0) < 1e-6,
          str(porta.obj.location.x))
    check('GAP-05: o cabeçalho mostra as duas distâncias',
          '3000 mm do início' in contexto.cabecalho and '1200 mm do fim' in contexto.cabecalho,
          contexto.cabecalho)
    mover((4.9, 0.0, 1.0), parede_a.obj)
    check('o x prende no fim da parede no arraste', abs(porta.obj.location.x - 4.6) < 1e-6,
          str(porta.obj.location.x))
    mover((1.234, 0.0, 1.0), parede_a.obj)
    check('o x sai em múltiplos de 5 mm no arraste', abs(porta.obj.location.x - 1.235) < 1e-6,
          str(porta.obj.location.x))

    mover((3.0, 0.0, 1.0), parede_a.obj)
    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    check('GAP-02: o Esc volta à posição de antes', abs(porta.obj.location.x - 1.5) < 1e-6,
          str(porta.obj.location.x))
    check('o Esc cancela o modal', resultado == {'CANCELLED'}, str(resultado))
    check('GAP-07: o destaque sai ao cancelar', _raiz_forcada() is None)

    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((2.0, 0.0, 1.0), parede_a.obj)
    resultado = falso.modal(contexto, evento('RIGHTMOUSE', 'PRESS'))
    check('o botão direito volta à posição de antes', abs(porta.obj.location.x - 1.5) < 1e-6,
          str(porta.obj.location.x))
    check('o botão direito cancela o modal', resultado == {'CANCELLED'}, str(resultado))
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((2.5, 0.0, 1.0), parede_a.obj)
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o clique confirma e mantém a posição', resultado == {'FINISHED'}
          and abs(porta.obj.location.x - 2.5) < 1e-6, str(resultado))
    check('GAP-07: o destaque sai ao confirmar', _raiz_forcada() is None)

    # Digitação (GAP-ARRASTE-05): a unidade da cena é milímetro, então "1500" vale 1500 mm.
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    for tecla in ('ONE', 'FIVE', 'ZERO', 'ZERO'):
        falso.modal(contexto, evento(tecla, 'PRESS'))
    check('a digitação mostra o valor no cabeçalho', '1500' in contexto.cabecalho, contexto.cabecalho)
    falso.modal(contexto, evento('RET', 'PRESS'))
    check('o Enter aplica a distância digitada', abs(porta.obj.location.x - 1.5) < 1e-6,
          str(porta.obj.location.x))
    check('o Enter sai do modo de digitação',
          falso.placement_state is hb_placement.PlacementState.PLACING)
    # TAB alterna para a distância do fim; "500" do fim vale x = 5,0 - 0,8 - 0,5 = 3,7 m.
    falso.modal(contexto, evento('FIVE', 'PRESS'))
    falso.modal(contexto, evento('TAB', 'PRESS'))
    for tecla in ('FIVE', 'ZERO', 'ZERO'):
        falso.modal(contexto, evento(tecla, 'PRESS'))
    check('a digitação do fim mostra o lado certo', 'Afastamento' in contexto.cabecalho
          and '→' in contexto.cabecalho, contexto.cabecalho)
    falso.modal(contexto, evento('RET', 'PRESS'))
    check('o Enter aplica a distância do fim', abs(porta.obj.location.x - 3.7) < 1e-6,
          str(porta.obj.location.x))
    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    check('o Esc depois de digitar volta à posição de antes',
          abs(porta.obj.location.x - 2.5) < 1e-6, str(porta.obj.location.x))
    check('o Esc depois de digitar cancela o modal', resultado == {'CANCELLED'}, str(resultado))

    # Troca de parede (GAP-ARRASTE-04): a porta vai para a parede B, o vão da A fecha e o da B abre.
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    volume_a_cortado = volume(parede_a.obj)
    mover((2.0, 2.0, 1.0), parede_b.obj)
    check('GAP-04: a porta muda para a parede sob o mouse', porta.obj.parent is parede_b.obj)
    check('a porta fica no x do impacto na parede nova', abs(porta.obj.location.x - 2.0) < 1e-6,
          str(porta.obj.location.x))
    env.settle()
    check('o vão da parede antiga fecha', abs(volume(parede_a.obj) - volume_a_cheia) < 0.01,
          f'{volume(parede_a.obj)} vs {volume_a_cheia}')
    check('o vão abre na parede nova', volume(parede_b.obj) < volume_b_antes - 0.1,
          f'{volume_b_antes} -> {volume(parede_b.obj)}')
    check('a abertura sabe a parede nova',
          porta.obj.btm_opening_real.host_wall is parede_b.obj)
    check('o cortador não duplica na troca de parede',
          len([o for o in cena.objects if o.name.startswith('Corte_')]) == 1)
    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    env.settle()
    check('o Esc volta a porta para a parede de antes', porta.obj.parent is parede_a.obj
          and abs(porta.obj.location.x - 2.5) < 1e-6, str(porta.obj.location.x))
    check('o Esc reabre o vão na parede de antes',
          abs(volume(parede_a.obj) - volume_a_cortado) < 0.01, str(volume(parede_a.obj)))
    check('o Esc fecha o vão na parede nova', abs(volume(parede_b.obj) - volume_b_antes) < 0.01,
          str(volume(parede_b.obj)))

    # Sem parede válida sob o mouse a porta fica onde está (GAP-ARRASTE-04).
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((20.0, 20.0, 1.0), None)
    check('sem parede sob o mouse a porta fica onde está', abs(porta.obj.location.x - 2.5) < 1e-6,
          str(porta.obj.location.x))
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o clique confirma depois do mouse fora', resultado == {'FINISHED'}, str(resultado))

    # Arraste direto (GAP-ARRASTE-03): no caminho do arraste o clique não confirma — só o soltar.
    # O `_por_arraste` é posto à mão aqui: o `_acertou_a_folha` precisa de região de verdade e
    # fica para o ensaio ao vivo.
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    falso._por_arraste = True
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('no arraste direto o clique não confirma', resultado == {'RUNNING_MODAL'}, str(resultado))
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'RELEASE'))
    check('no arraste direto o soltar confirma', resultado == {'FINISHED'}, str(resultado))

    # Atalho do arraste direto (GAP-ARRASTE-03): CLICK_DRAG do botão esquerdo na 3D View.
    achado = False
    try:
        kc = bpy.context.window_manager.keyconfigs.addon
        mapa = kc.keymaps.get('3D View')
        achado = any(i.idname == 'caffmob.door_arrastar' and i.type == 'LEFTMOUSE'
                     and i.value == 'CLICK_DRAG' for i in mapa.keymap_items) if mapa else False
    except (AttributeError, ReferenceError, RuntimeError):
        achado = False
    check('o arraste direto tem atalho (CLICK_DRAG na 3D View)', achado)

try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print('blender_039_arraste:', 'OK' if not FAILURES else f'{len(FAILURES)} FALHAS')
sys.exit(1 if FAILURES else 0)
