"""Cotas do componente selecionado (feature 011): caixa e medidas da extremidade inteira.

A seleção por componente promove o clique ao vazio pai; este overlay desenha na viewport a caixa envolvente do
conjunto (o vazio e todas as peças filhas) e as três medidas em milímetros: comprimento (X), altura (Z) e
profundidade (Y). Só desenha com o interruptor ligado e com um vazio pai ativo, então não interfere no resto.
"""

import blf  # type: ignore
import bpy  # type: ignore
import gpu  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from gpu_extras.batch import batch_for_shader  # type: ignore
from mathutils import Vector  # type: ignore

from ..data.i18n import tr

_handles = [None, None]
_CHAVE_REGISTRO = 'caffmob_component_overlay'       # chave do registro fora do módulo (sobrevive ao reload)

COR = (0.20, 0.62, 0.86, 0.95)
TEXTO = (1.0, 1.0, 1.0, 1.0)
# Ordem dos cantos: x em (lo, hi) por fora, depois y e z.
ARESTAS = ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7))


def alvo(context):
    """Vazio pai ativo com peças filhas, quando a seleção por componente está ligada; None fora disso."""
    cena = getattr(context, 'scene', None)
    if cena is None or not getattr(cena, 'btm_component_select', False):
        return None
    camada = getattr(context, 'view_layer', None)
    obj = camada.objects.active if camada is not None else None
    if obj is None or getattr(obj, 'type', '') != 'EMPTY':
        return None
    try:
        return obj if any(f.type == 'MESH' for f in obj.children_recursive) else None
    except (ReferenceError, AttributeError):
        return None


def caixa(obj):
    """(lo, hi) da caixa envolvente das peças filhas no referencial do vazio pai (o do móvel).

    O móvel pode estar girado no mundo (90 graus é comum na marcenaria); medir no referencial dele é o que dá
    largura x profundidade x altura de projeto em vez de números trocados pela rotação.
    """
    try:
        inversa = obj.matrix_world.inverted()
    except (ValueError, ReferenceError):
        return None
    pontos = []
    for filho in obj.children_recursive:
        if filho.type != 'MESH':
            continue
        matriz = inversa @ filho.matrix_world
        pontos += [matriz @ Vector(canto) for canto in filho.bound_box]
    if not pontos:
        return None
    lo = Vector((min(p[0] for p in pontos), min(p[1] for p in pontos), min(p[2] for p in pontos)))
    hi = Vector((max(p[0] for p in pontos), max(p[1] for p in pontos), max(p[2] for p in pontos)))
    return lo, hi


def medidas_mm(lo, hi, escala=None):
    """(comprimento, profundidade, altura) em milímetros, arredondados.

    BUG-20261204-TEXTO: `caixa` devolve a caixa no referencial do objeto **sem** a escala dele — é o que o desenho
    precisa, porque depois multiplica pela matriz de mundo. O texto, porém, usava essa medida crua e mostrava o
    tamanho de antes de redimensionar, enquanto a barra lateral já mostrava o novo. `escala` (o `obj.scale`) entra
    no cálculo para o número ser o do mundo.
    """
    fator = (1.0, 1.0, 1.0) if escala is None else tuple(abs(float(valor)) for valor in escala)
    return (round((hi.x - lo.x) * fator[0] * 1000.0), round((hi.y - lo.y) * fator[1] * 1000.0),
            round((hi.z - lo.z) * fator[2] * 1000.0))


def medidas_do_armario(obj):
    """(largura, altura, profundidade) do spec quando o vazio e um armario v2, senao None.

    E o mesmo raciocinio do editor de armario: as cotas do projeto vem do spec, nao da caixa envolvente
    das pecas (que inclui frentes e tamponamento e por isso le diferente da barra lateral).
    """
    if not obj.get('btm_armario_v2_root'):
        return None
    armario = getattr(obj, 'btm_armario', None)
    if armario is None:
        return None
    try:
        return (round(float(armario.largura)), round(float(armario.altura)), round(float(armario.profundidade)))
    except (AttributeError, TypeError, ValueError):
        return None


def cantos_da_caixa(lo, hi):
    return [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]


def _desenhar_linhas():
    try:
        contexto = bpy.context
        obj = alvo(contexto)
        if obj is None:
            return
        achado = caixa(obj)
        if achado is None:
            return
        mundo = obj.matrix_world
        cantos = [mundo @ canto for canto in cantos_da_caixa(*achado)]
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        gpu.state.blend_set('ALPHA')
        gpu.state.line_width_set(1.5)
        shader.bind()
        shader.uniform_float('color', COR)
        batch_for_shader(shader, 'LINES', {'pos': [cantos[i] for aresta in ARESTAS for i in aresta]}).draw(shader)
        gpu.state.line_width_set(1.0)
        gpu.state.blend_set('NONE')
    except Exception:
        return


def _desenhar_texto():
    try:
        contexto = bpy.context
        obj = alvo(contexto)
        if obj is None:
            return
        achado = caixa(obj)
        if achado is None:
            return
        regiao, r3d = contexto.region, contexto.region_data
        if regiao is None or r3d is None:
            return
        lo, hi = achado
        ponto = view3d_utils.location_3d_to_region_2d(regiao, r3d, obj.matrix_world @ ((lo + hi) / 2.0))
        if ponto is None:
            return
        do_spec = medidas_do_armario(obj)
        if do_spec is not None:
            comprimento, altura, profundidade = do_spec
        else:
            # A escala do objeto entra na conta: sem ela o texto ficava no tamanho de antes do redimensionar.
            comprimento, profundidade, altura = medidas_mm(lo, hi, obj.scale)
        texto = tr("{} x {} x {} mm").format(comprimento, altura, profundidade)
        blf.size(0, 13)
        blf.color(0, *TEXTO)
        blf.position(0, ponto.x + 14, ponto.y + 10, 0)
        blf.draw(0, texto)
    except Exception:
        return


def _registro():
    """Lista dos desenhadores viva **fora** do módulo (em `bpy.app.driver_namespace`).

    BUG-20261204-TEXTO (duplicata): recarregar o módulo zera `_handles`, mas o desenhador antigo continua
    registrado no Blender e desenha o texto velho por cima do novo. Guardando a lista fora do módulo, o `register`
    seguinte remove o desenhador anterior antes de pôr o seu.
    """
    espaco = getattr(bpy.app, 'driver_namespace', None)
    if espaco is None:
        return _handles
    return espaco.setdefault(_CHAVE_REGISTRO, [None, None])


def register():
    handles = _registro()
    if handles[0] is None:
        handles[0] = bpy.types.SpaceView3D.draw_handler_add(_desenhar_linhas, (), 'WINDOW', 'POST_VIEW')
    if handles[1] is None:
        handles[1] = bpy.types.SpaceView3D.draw_handler_add(_desenhar_texto, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    handles = _registro()
    for indice in (0, 1):
        if handles[indice] is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(handles[indice], 'WINDOW')
            except (ValueError, RuntimeError):
                pass
            handles[indice] = None
