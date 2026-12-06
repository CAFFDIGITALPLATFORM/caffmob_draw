"""Arrastar o armário aéreo grudado na parede (049).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_049_aereo_na_parede.py

O modal de verdade, com eventos sintéticos (padrão 039): o aéreo segue o mouse grudado na parede
mais perto, troca de parede sem soltar, trava no obstáculo (porta) sem passar por cima, mostra as
4 cotas no cabeçalho, não afasta da parede por padrão e só afasta pelo botão direito em cima do
armário, com o parser de unidade. A prévia de posicionamento gruda na parede pelo mesmo núcleo.
O desenho GPU das linhas de cota não é testável headless — fica para o ensaio ao vivo.
"""

import sys
import traceback
import types
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw import hb_types  # noqa: E402
from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.move_over import ops_aereo as aereo_mod  # noqa: E402
from caffmob_draw.selection import component_props  # noqa: E402

FALHAS = []
PONTO = {'hit_location': None, 'hit_object': None}


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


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


class _ModalFalso:
    """Modal real com `self` falso: o `invoke`/`modal` rodam de verdade; o raio é injetado."""

    def __init__(self):
        self.relatorios = []

    def report(self, tipo, mensagem):
        self.relatorios.append((set(tipo), mensagem))


def modal_falso():
    falso = _ModalFalso()
    classe = aereo_mod.BTM_OT_MoverAereoNaParede
    for nome in ('invoke', 'modal', '_parede_sob_mouse', '_trocar_de_parede', '_mover', '_aplicar',
                 '_header', '_sair', '_acertou_armario', '_re_hospedar', '_colocacao_atual',
                 '_x_local', '_z_alvo'):
        setattr(falso, nome, types.MethodType(getattr(classe, nome), falso))

    def _injetar(_contexto, _evento):
        return PONTO['hit_location'], PONTO['hit_object']

    falso._raio = _injetar
    falso._raio_sem_esconder = _injetar
    return falso


def registrar_propriedades():
    if not hasattr(bpy.types.Object, "btm_armario"):
        props_mod.register()
    if not hasattr(bpy.types.Scene, "btm_component_select"):
        component_props.register()
    if not aereo_mod.BTM_OT_MoverAereoNaParede.is_registered:
        aereo_mod.register()


def montar_cena():
    """Duas paredes, uma porta na A e um aéreo gerado na A, em (centro 1,0 m, z 1,4 m)."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'
    cena.btm_component_select = True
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
    porta = hb_types.GeoNodeCage()
    porta.create('Porta')
    porta.obj['IS_ENTRY_DOOR_BP'] = True
    porta.set_input('Dim X', 0.8)
    porta.set_input('Dim Y', 0.15)
    porta.set_input('Dim Z', 2.1)
    porta.obj.parent = parede_a.obj
    porta.obj.location = (2.0, 0.0, 0.0)
    env.settle()

    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 600.0
    armario.altura = 800.0
    armario.profundidade = 350.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('aéreo gerado', gerou, '; '.join(avisos))
    raiz.parent = parede_a.obj
    raiz.location = (1.0, 0.0, 1.4)
    env.settle()
    return raiz, parede_a.obj, parede_b.obj, porta.obj


def main():
    env.clean_scene()
    raiz, parede_a, parede_b, porta = montar_cena()
    contexto = _ContextoFalso(bpy.context.scene)
    bpy.context.view_layer.objects.active = raiz

    def mover(ponto_mundo, objeto):
        PONTO['hit_location'] = Vector(ponto_mundo)
        PONTO['hit_object'] = objeto
        return falso.modal(contexto, evento('MOUSEMOVE', 'PRESS', 600, 400))

    falso = modal_falso()
    PONTO['hit_location'] = Vector((1.0, 0.0, 1.4))
    PONTO['hit_object'] = parede_a
    resultado = falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o modal abre (invoke)', resultado == {'RUNNING_MODAL'}, str(resultado))
    check('agarrar já gruda na parede A', raiz.parent is parede_a
          and abs(raiz.location.x - 1.0) < 1e-6 and abs(raiz.location.y) < 1e-9,
          f'{raiz.parent.name if raiz.parent else None} {tuple(raiz.location)}')

    mover((3.0, 0.0, 1.4), parede_a)
    check('trava na porta sem passar por cima (centro 1,7 m)',
          abs(raiz.location.x - 1.7) < 1e-6, str(raiz.location.x))
    check('as 4 cotas estão no cabeçalho',
          all(palavra in contexto.cabecalho
              for palavra in ('Anterior', 'Posterior', 'Inferior', 'Superior')),
          contexto.cabecalho)
    check('cota anterior trava na porta (1400 mm)',
          'Anterior 1400 mm' in contexto.cabecalho, contexto.cabecalho)
    mover((3.0, -1.0, 1.4), parede_a)
    check('o mouse afastado não afasta da parede (grudado, y=0)',
          abs(raiz.location.y) < 1e-9, str(raiz.location.y))

    mover((0.5, 0.0, 1.4), parede_a)
    check('volta para a esquerda sem obstáculo (centro 0,5 m)',
          abs(raiz.location.x - 0.5) < 1e-6, str(raiz.location.x))

    # Troca de parede sem soltar: o mouse vai para a B e o aéreo vai junto, grudado.
    mover((2.0, 2.0, 1.4), parede_b)
    check('troca para a parede sob o mouse sem soltar', raiz.parent is parede_b,
          raiz.parent.name if raiz.parent else None)
    check('fica no x do impacto na parede nova (centro 2,0 m)',
          abs(raiz.location.x - 2.0) < 1e-6, str(raiz.location.x))
    check('grudado na parede nova (y=0)', abs(raiz.location.y) < 1e-9, str(raiz.location.y))

    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    check('o Esc volta à parede e à posição de antes',
          raiz.parent is parede_a and abs(raiz.location.x - 1.0) < 1e-6
          and abs(raiz.location.z - 1.4) < 1e-6,
          f'{raiz.parent.name if raiz.parent else None} {tuple(raiz.location)}')
    check('o Esc cancela o modal', resultado == {'CANCELLED'}, str(resultado))

    # Confirmação com o clique: a posição do arraste fica.
    falso = modal_falso()
    PONTO['hit_location'] = Vector((1.0, 0.0, 1.4))
    PONTO['hit_object'] = parede_a
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((0.8, 0.0, 1.4), parede_a)
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o clique confirma e mantém a posição',
          resultado == {'FINISHED'} and abs(raiz.location.x - 0.8) < 1e-6,
          f'{resultado} {tuple(raiz.location)}')

    # Altura (cima/baixo) dentro dos limites: o mouse sobe e o aéreo sobe junto, preso ao teto.
    # O teto aqui é o pé-direito da cena (2,4384 m = 8 pés, do contrato semeado), não a altura
    # da parede (2,5 m): a base máxima é 2,4384 - 0,8 = 1,6384 m.
    falso = modal_falso()
    PONTO['hit_location'] = Vector((0.8, 0.0, 1.4))
    PONTO['hit_object'] = parede_a
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((0.8, 0.0, 1.9), parede_a)
    check('a primeira subida só marca a pegada (z fica 1,4 m)',
          abs(raiz.location.z - 1.4) < 1e-6, str(raiz.location.z))
    mover((0.8, 0.0, 1.6), parede_a)
    check('o mouse para cima sobe o aéreo (z 1,1 m)',
          abs(raiz.location.z - 1.1) < 1e-6, str(raiz.location.z))
    check('o cabeçalho mostra a cota inferior nova',
          'Inferior 1100 mm' in contexto.cabecalho, contexto.cabecalho)
    mover((0.8, 0.0, 2.2), parede_a)
    check('a altura prende no teto da cena (2,4384 - 0,8 = 1,6384 m)',
          abs(raiz.location.z - 1.6384) < 1e-6, str(raiz.location.z))
    check('o cabeçalho mostra a cota superior zerada no teto',
          'Inferior 1638,4 mm' in contexto.cabecalho and 'Superior 0 mm' in contexto.cabecalho,
          contexto.cabecalho)
    mover((0.8, 0.0, 3.0), parede_a)
    check('a altura continua presa no teto',
          abs(raiz.location.z - 1.6384) < 1e-6, str(raiz.location.z))
    mover((0.8, 0.0, 0.5), parede_a)
    check('a altura prende no piso (z 0)', abs(raiz.location.z) < 1e-6, str(raiz.location.z))
    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    check('o Esc volta a altura de antes', abs(raiz.location.z - 1.4) < 1e-6,
          str(raiz.location.z))

    # Botão direito em cima do armário: não cancela (abre o afastamento); fora, cancela.
    falso = modal_falso()
    PONTO['hit_location'] = Vector((0.8, 0.0, 1.4))
    PONTO['hit_object'] = parede_a
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    folha = next((f for f in raiz.children if f.name.startswith('Lateral')), None)
    PONTO['hit_location'] = Vector((0.8, -0.1, 1.4))
    PONTO['hit_object'] = folha
    resultado = falso.modal(contexto, evento('RIGHTMOUSE', 'PRESS'))
    check('botão direito em cima do armário não cancela o modal',
          resultado == {'RUNNING_MODAL'}, str(resultado))
    PONTO['hit_location'] = Vector((4.5, 0.0, 1.4))
    PONTO['hit_object'] = parede_a
    resultado = falso.modal(contexto, evento('RIGHTMOUSE', 'PRESS'))
    check('botão direito fora do armário cancela', resultado == {'CANCELLED'}, str(resultado))

    # Afastamento: o operador com unidade; inválido recusa sem mexer.
    bpy.context.view_layer.objects.active = raiz
    raiz.parent = parede_a
    raiz.location = (0.8, 0.0, 1.4)
    resultado = bpy.ops.caffmob.aereo_afastamento('EXEC_DEFAULT', distancia='5 cm')
    check('afastamento "5 cm" vira offset de 50 mm',
          resultado == {'FINISHED'} and abs(raiz.location.y + 0.05) < 1e-9,
          f'{resultado} {raiz.location.y}')
    resultado = bpy.ops.caffmob.aereo_afastamento('EXEC_DEFAULT', distancia='0,05 m')
    check('afastamento "0,05 m" vale o mesmo',
          resultado == {'FINISHED'} and abs(raiz.location.y + 0.05) < 1e-9, str(raiz.location.y))
    resultado = bpy.ops.caffmob.aereo_afastamento('EXEC_DEFAULT', distancia='abc')
    check('medida inválida recusa sem mexer',
          resultado == {'CANCELLED'} and abs(raiz.location.y + 0.05) < 1e-9,
          f'{resultado} {raiz.location.y}')

    # O arraste seguinte respeita o afastamento digitado (não volta para grudado).
    falso = modal_falso()
    PONTO['hit_location'] = Vector((0.8, 0.0, 1.4))
    PONTO['hit_object'] = parede_a
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((1.2, 0.0, 1.4), parede_a)
    check('o arraste mantém o afastamento digitado',
          abs(raiz.location.y + 0.05) < 1e-9 and abs(raiz.location.x - 1.2) < 1e-6,
          str(tuple(raiz.location)))
    falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))

    # Prévia: gruda na parede perto dela; longe, devolve None (segue no piso).
    grudado = aereo_mod.posicao_grudada_para_previsao(
        bpy.context, Vector((1.0, 0.05, 1.4)), 0.6, 0.8, 1.4, excluir=(raiz,))
    check('a prévia gruda na parede perto dela',
          grudado is not None and abs(grudado[0].y) < 1e-9 and abs(grudado[0].x - 1.0) < 1e-6,
          str(grudado[0]) if grudado else None)
    check('a prévia longe da parede não gruda',
          aereo_mod.posicao_grudada_para_previsao(
              bpy.context, Vector((1.0, 1.0, 1.4)), 0.6, 0.8, 1.4, excluir=(raiz,)) is None)
    grudado = aereo_mod.posicao_grudada_para_previsao(
        bpy.context, Vector((2.3, 0.05, 1.4)), 0.6, 0.8, 1.4, excluir=(raiz,))
    check('a prévia sobre a porta desliza para o lado livre',
          grudado is not None and abs(grudado[0].x - 1.7) < 1e-6,
          str(grudado[0]) if grudado else None)

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("blender_049: tudo OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
