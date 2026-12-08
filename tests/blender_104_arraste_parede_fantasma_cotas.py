"""Arraste na parede com fantasma e cotas ao vivo (104).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_104_arraste_parede_fantasma_cotas.py

O modal de verdade, com eventos sintéticos (padrão 039/049): o sólido fica na posição original durante o gesto e um
fantasma verde em wireframe mostra a pegada no destino; as 4 cotas (anterior, posterior, inferior, superior) são ao
vivo no cabeçalho e no painel (o painel lê `scene_cotas.for_object`, que devolve a prévia); a altura prende no piso
e no teto; o botão direito troca de parede sem soltar; o clique confirma e o Esc cancela. O desenho GPU do fantasma
e das linhas não é testável headless — a geometria dele é provada pelas funções puras `arestas_fantasma` e
`linhas_cota`, e o ensaio ao vivo (só o Leonardo) confere os pixels na tela.
"""

import sys
import traceback
import types
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw import hb_types, hb_utils  # noqa: E402
from caffmob_draw.data import units  # noqa: E402
from caffmob_draw.measure import cotas as cotas_mod  # noqa: E402
from caffmob_draw.measure import scene_cotas  # noqa: E402
from caffmob_draw.move_over import ops_move_on_wall as mov_mod  # noqa: E402
from caffmob_draw.product_libraries.frameless import types_frameless as tf  # noqa: E402

FALHAS = []
PONTO = {'local': None, 'hit_location': None, 'hit_object': None}


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def close(a, b, tol=1e-4):
    return abs(a - b) < tol


def evento(tipo, valor='PRESS', x=0, y=0, shift=False):
    """Evento do Blender, com os campos que o modal lê (padrão 047)."""
    return types.SimpleNamespace(type=tipo, value=valor, mouse_x=x, mouse_y=y, mouse_region_x=x,
                                mouse_region_y=y, shift=shift, ctrl=False, alt=False)


class _ContextoFalso:
    """Contexto mínimo para o modal sem janela: área e janela falsas gravam o que o modal pede."""

    def __init__(self, cena):
        self.scene = cena
        self.view_layer = bpy.context.view_layer
        self.window = types.SimpleNamespace(cursor_set=lambda *a: None)
        self.window_manager = types.SimpleNamespace(modal_handler_add=lambda *a: None)
        self.area = types.SimpleNamespace(header_text_set=self._gravar_cabecalho,
                                          tag_redraw=lambda: None)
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
    """Modal real com `self` falso: o `invoke`/`modal` rodam de verdade; o ponto e o raio são injetados."""

    def __init__(self):
        self.relatorios = []

    def report(self, tipo, mensagem):
        self.relatorios.append((set(tipo), mensagem))


def modal_falso():
    falso = _ModalFalso()
    classe = mov_mod.BTM_OT_MoveOnWall
    for nome in ('invoke', 'modal', 'cancel', '_parede_sob_mouse', '_trocar_de_parede', '_move',
                 '_aplicar_pendente', '_re_hospedar', '_restaurar_original', '_confirmar', '_cancelar',
                 '_sair', '_header', '_mc_pendente', '_draw'):
        setattr(falso, nome, types.MethodType(getattr(classe, nome), falso))

    def _injetar_ponto(_contexto, _evento):
        return PONTO['local']

    def _injetar_raio(_contexto, _evento):
        return PONTO['hit_location'], PONTO['hit_object']

    falso._wall_point = _injetar_ponto
    falso._raio = _injetar_raio
    return falso


def montar_cena():
    """Duas paredes (A 5 m, B 4 m), um vizinho na A e um balcão para arrastar na A, em x 2,0 m."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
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
    vizinho = tf.BaseCabinet()
    vizinho.default_exterior = 'Open'
    vizinho.create("Vizinho")
    vizinho.obj.parent = parede_a.obj
    vizinho.obj.location = (0.5, 0.0, 0.0)
    movel = tf.BaseCabinet()
    movel.default_exterior = 'Open'
    movel.create("Balcao")
    movel.obj.parent = parede_a.obj
    movel.obj.location = (2.0, 0.0, 0.0)
    hb_utils.run_calc_fix_until_stable(bpy.context, movel.obj)
    bpy.context.view_layer.update()
    cena.btm_settings.collision_global = True
    env.settle()
    return movel.obj, parede_a.obj, parede_b.obj, vizinho.obj


def mm(valor_m):
    """O rótulo que o cabeçalho mostra para `valor_m` (mesma formatação da unidade da cena)."""
    return units.format_length(valor_m, units.get_scene_length_unit(bpy.context.scene))


def main():
    env.clean_scene()
    movel, parede_a, parede_b, vizinho = montar_cena()
    cena = bpy.context.scene
    contexto = _ContextoFalso(cena)
    bpy.context.view_layer.objects.active = movel
    largura = hb_types.GeoNodeObject(movel).get_input('Dim X')
    altura = hb_types.GeoNodeObject(movel).get_input('Dim Z')
    fim_vizinho = 0.5 + hb_types.GeoNodeObject(vizinho).get_input('Dim X')
    mc0 = scene_cotas.for_object(movel, cena)
    teto = mc0.ceiling
    z_max = max(0.0, teto - altura)

    def mover(local, shift=False):
        PONTO['local'] = Vector(local)
        return falso.modal(contexto, evento('MOUSEMOVE', 'PRESS', shift=shift))

    def cotas_painel():
        """O que o painel de cotas lê (`scene_cotas.for_object(...).compute()`)."""
        return scene_cotas.for_object(movel, cena).compute()

    # Geometria pura do fantasma e das cotas, sem modal: 12 arestas e 4 linhas.
    colocacao = cotas_mod.Placement(2.5, largura, 0.0, altura, 0.0)
    arestas = mov_mod.arestas_fantasma(colocacao, 0.35)
    check('o fantasma tem 12 arestas', len(arestas) == 12, str(len(arestas)))
    xs = sorted({round(v[0], 6) for aresta in arestas for v in aresta})
    zs = sorted({round(v[2], 6) for aresta in arestas for v in aresta})
    ys = sorted({round(v[1], 6) for aresta in arestas for v in aresta})
    check('o fantasma cobre a largura e a altura do destino',
          xs == [2.5, round(2.5 + largura, 6)] and zs == [0.0, round(altura, 6)], f'x={xs} z={zs}')
    check('o fantasma cobre a profundidade (fundo..frente)',
          ys == [-0.35, 0.0], f'y={ys}')
    valores = cotas_mod.compute(colocacao, [(0.5, fim_vizinho, 0.0, altura)], 5.0, teto)
    linhas = mov_mod.linhas_cota(colocacao, valores, (fim_vizinho, 5.0), teto, 0.35)
    check('são 4 linhas de cota', [nome for nome, *_resto in linhas]
          == ['anterior', 'posterior', 'inferior', 'superior'], str([n for n, *_r in linhas]))
    nome, inicio, fim, valor = linhas[0]
    check('a linha anterior vai do módulo ao vizinho, na meia-altura',
          close(inicio[0], 2.5) and close(fim[0], fim_vizinho) and close(inicio[2], altura / 2.0)
          and close(valor, 2.5 - fim_vizinho), f'{inicio} {fim} {valor}')
    nome, inicio, fim, valor = linhas[2]
    check('a linha inferior vai da base ao piso, no meio do módulo',
          close(inicio[0], 2.5 + largura / 2.0) and close(inicio[2], 0.0) and close(fim[2], 0.0)
          and close(valor, 0.0), f'{inicio} {fim} {valor}')

    # O modal abre: o sólido fica e o fantasma (prévia) liga.
    falso = modal_falso()
    PONTO['local'] = Vector((2.0, 0.0, 0.0))
    PONTO['hit_location'], PONTO['hit_object'] = None, None
    resultado = falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o modal abre (invoke)', resultado == {'RUNNING_MODAL'}, str(resultado))
    check('a prévia do arraste está ativa', scene_cotas.preview_ativo())
    check('o desenho do fantasma está ligado', getattr(falso, '_handle', None) is not None)
    check('o sólido não se moveu ao abrir', close(movel.location.x, 2.0), str(movel.location.x))
    check('o cabeçalho mostra a parede e as 4 cotas',
          all(palavra in contexto.cabecalho
              for palavra in ('Parede Parede A', 'Anterior', 'Posterior', 'Inferior', 'Superior')),
          contexto.cabecalho)
    check('o cabeçalho explica o botão direito',
          'trocar de parede' in contexto.cabecalho, contexto.cabecalho)

    # Arrastar para a direita: só o fantasma anda; o painel lê o destino.
    mover((2.5, 0.0, 0.0))
    check('o fantasma anda para 2,5 m', close(falso.pending.x0, 2.5), str(falso.pending.x0))
    check('o sólido continua em 2,0 m', close(movel.location.x, 2.0), str(movel.location.x))
    check('o painel lê a cota anterior do destino',
          close(cotas_painel().anterior, 2.5 - fim_vizinho), str(cotas_painel().anterior))
    check('o cabeçalho mostra a cota anterior nova',
          f"Anterior {mm(2.5 - fim_vizinho)}" in contexto.cabecalho, contexto.cabecalho)

    # Trava no vizinho e no fim da parede.
    mover((-5.0, 0.0, 0.0))
    check('o fantasma trava no vizinho', close(falso.pending.x0, fim_vizinho),
          f'{falso.pending.x0} {fim_vizinho}')
    check('o sólido continua em 2,0 m', close(movel.location.x, 2.0), str(movel.location.x))
    mover((9.0, 0.0, 0.0))
    check('o fantasma trava no fim da parede', close(falso.pending.x0, 5.0 - largura),
          f'{falso.pending.x0} {5.0 - largura}')
    mover((2.0, 0.0, 0.0))
    check('o fantasma volta para 2,0 m', close(falso.pending.x0, 2.0), str(falso.pending.x0))

    # Altura (Shift): sobe, prende no teto e no piso; o sólido não sobe junto.
    mover((2.0, 0.0, 1.0), shift=True)
    check('o fantasma sobe para 1,0 m', close(falso.pending.z0, 1.0), str(falso.pending.z0))
    check('o sólido continua no piso', close(movel.location.z, 0.0), str(movel.location.z))
    check('o painel lê a cota inferior do destino', close(cotas_painel().inferior, 1.0),
          str(cotas_painel().inferior))
    mover((2.0, 0.0, 5.0), shift=True)
    check('o fantasma prende no teto', close(falso.pending.z0, z_max),
          f'{falso.pending.z0} {z_max}')
    check('o cabeçalho mostra a cota superior zerada no teto',
          f"Superior {mm(0.0)}" in contexto.cabecalho, contexto.cabecalho)
    mover((2.0, 0.0, -2.0), shift=True)
    check('o fantasma prende no piso', close(falso.pending.z0, 0.0), str(falso.pending.z0))

    # Botão direito sem parede sob o mouse: nada muda, o modal continua.
    PONTO['hit_location'], PONTO['hit_object'] = None, None
    resultado = falso.modal(contexto, evento('RIGHTMOUSE', 'PRESS'))
    check('botão direito sem parede não troca nada e não cancela',
          resultado == {'RUNNING_MODAL'} and falso.pending_wall is parede_a, str(resultado))

    # Botão direito na parede B: o destino troca de parede sem soltar; o sólido fica na A.
    PONTO['hit_location'], PONTO['hit_object'] = Vector((2.0, 2.0, 1.4)), parede_b
    resultado = falso.modal(contexto, evento('RIGHTMOUSE', 'PRESS'))
    check('botão direito troca a parede sem soltar', resultado == {'RUNNING_MODAL'}
          and falso.pending_wall is parede_b, str(resultado))
    check('o destino centra no mouse na parede nova',
          close(falso.pending.x0, 2.0 - largura / 2.0), f'{falso.pending.x0} {2.0 - largura / 2.0}')
    check('o sólido continua na parede A', movel.parent is parede_a, str(movel.parent))
    check('o cabeçalho mostra a parede nova', 'Parede Parede B' in contexto.cabecalho,
          contexto.cabecalho)

    # Clique confirma: o sólido vai para o destino, na parede B.
    resultado = falso.modal(contexto, evento('LEFTMOUSE', 'PRESS'))
    check('o clique confirma', resultado == {'FINISHED'}, str(resultado))
    check('o sólido foi para a parede B', movel.parent is parede_b, str(movel.parent))
    check('o sólido ficou no destino', close(movel.location.x, 2.0 - largura / 2.0)
          and close(movel.location.y, 0.0) and close(movel.location.z, 0.0), str(tuple(movel.location)))
    check('a prévia desligou ao confirmar', not scene_cotas.preview_ativo())
    check('o desenho do fantasma desligou ao confirmar', getattr(falso, '_handle', None) is None)

    # Esc cancela: o sólido volta para onde estava, na parede A.
    falso = modal_falso()
    PONTO['local'] = Vector((2.0, 0.0, 0.0))
    PONTO['hit_location'], PONTO['hit_object'] = None, None
    movel.parent = parede_a
    movel.location = (2.0, 0.0, 0.0)
    env.settle()
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((3.0, 0.0, 0.0))
    check('o fantasma andou antes do Esc', close(falso.pending.x0, 3.0), str(falso.pending.x0))
    resultado = falso.modal(contexto, evento('ESC', 'PRESS'))
    check('o Esc cancela o modal', resultado == {'CANCELLED'}, str(resultado))
    check('o Esc deixa o sólido onde estava', movel.parent is parede_a
          and close(movel.location.x, 2.0) and close(movel.location.z, 0.0), str(tuple(movel.location)))
    check('a prévia desligou ao cancelar', not scene_cotas.preview_ativo())
    check('o desenho do fantasma desligou ao cancelar', getattr(falso, '_handle', None) is None)

    # Interrupção do Blender (cancel): o sólido volta e o fantasma some.
    falso = modal_falso()
    PONTO['local'] = Vector((2.0, 0.0, 0.0))
    falso.invoke(contexto, evento('LEFTMOUSE', 'PRESS'))
    mover((3.0, 0.0, 0.0))
    movel.location.x += 0.7           # o arraste em curso muda a posição (3T7M)
    falso.cancel(contexto)
    check('a interrupção devolve o módulo', close(movel.location.x, 2.0), str(movel.location.x))
    check('a interrupção desliga a prévia', not scene_cotas.preview_ativo())
    check('a interrupção desliga o desenho', getattr(falso, '_handle', None) is None)

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("blender_104: tudo OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
