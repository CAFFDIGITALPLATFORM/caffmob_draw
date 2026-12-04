"""Janela própria do modo MAX da Biblioteca (029, T032/D-09).

A Biblioteca continua um overlay de ``VIEW_3D`` — o keymap ``3D View``, o ``RegionView3D`` e os operadores de
clique/arraste são os mesmos. O modo MAX duplica a área atual numa janela do sistema e desenha o painel **lá**;
a viewport principal deixa de ser coberta. Se a janela nova não puder ser criada, o MAX continua na viewport
atual como fallback (o comportamento antigo), sem impedir o uso.

O estado fica em ``WindowManager.btm_library`` (``window_ptr``/``area_ptr``/``rect``), então fechar e reabrir
restaura o retângulo do painel. A posição do sistema é somente leitura no Blender 5.2; guardamos ``window_x/y``
para diagnóstico, mas quem manda no lugar é o gerenciador de janelas do SO.
"""

import bpy  # type: ignore

from ..canvas2d import window as canvas_window


def _state(context):
    return getattr(context.window_manager, 'btm_library', None)


class _Sessao:
    """Proxy com os ponteiros numéricos que `canvas2d.window` espera; o PropertyGroup guarda string (64-bit)."""

    def __init__(self, state):
        self.window_ptr = int(state.window_ptr or 0)
        self.area_ptr = int(state.area_ptr or 0)
        self.restore_area_type = state.restore_area_type or ""


def _sessao(state):
    return _Sessao(state)


def is_library_area(context, state=None):
    state = state or _state(context)
    return bool(state and state.area_ptr and context.area is not None
                and context.area.as_pointer() == int(state.area_ptr or 0))


def draws_here(state, area):
    """O painel da Biblioteca deve ser desenhado nesta área?

    MIN/OPEN desenham na viewport; o MAX mora na janela própria e a viewport principal não repete o painel (e
    vice-versa). area_ptr é StringProperty (o ponteiro de 64 bits não cabe num IntProperty), então a comparação
    com Area.as_pointer() (int) precisa converter: sem isso int != str é sempre verdadeiro, a guarda do MAX
    dispara em toda área e a janela própria abre só com a vista 3D, sem o painel.
    """
    if state is None or area is None:
        return False
    area_ptr = int(state.area_ptr or 0)
    if not area_ptr:
        return True
    if state.mode == 'MAX':
        return area.as_pointer() == area_ptr
    return area.as_pointer() != area_ptr


def window_alive(context, state=None):
    state = state or _state(context)
    return bool(state and state.area_ptr and canvas_window.editor_area(context, _sessao(state))[1] is not None)


def open_max(context):
    """Abre (ou reaproveita) a janela do MAX. Devolve True quando o painel vive numa janela própria."""
    state = _state(context)
    if state is None:
        return False
    if window_alive(context, state):
        return True
    sessao = _sessao(state)
    aberta = canvas_window.open_view3d_window(
        context, sessao, "A Biblioteca CAFFMob precisa de uma janela do Blender aberta.")
    if aberta is None:
        state.window_ptr = state.area_ptr = ""
        state.restore_area_type = ""
        return False
    state.window_ptr, state.area_ptr = str(sessao.window_ptr), str(sessao.area_ptr)
    state.restore_area_type = sessao.restore_area_type or ""
    janela, area, _regiao = aberta
    try:
        state.window_x, state.window_y = int(janela.x), int(janela.y)
        state.window_width, state.window_height = int(janela.width), int(janela.height)
    except (AttributeError, TypeError):
        pass
    area.tag_redraw()
    return True


def close_max(context):
    """Fecha a janela do MAX e esquece os ponteiros; o chamador decide o novo ``mode``."""
    state = _state(context)
    if state is None:
        return
    if state.area_ptr:
        canvas_window.close_later(int(state.window_ptr or 0), int(state.area_ptr or 0), None)
    state.window_ptr = state.area_ptr = ""
    state.restore_area_type = ""


def reset_if_dead(context):
    """O usuário fechou a janela pelo botão do sistema: o MAX cai para OPEN na viewport principal."""
    state = _state(context)
    if state is None or not state.area_ptr:
        return False
    if canvas_window.editor_area(context, _sessao(state))[1] is not None:
        return False
    state.window_ptr = state.area_ptr = ""
    state.restore_area_type = ""
    if state.mode == 'MAX':
        state.mode = 'OPEN'
    return True
