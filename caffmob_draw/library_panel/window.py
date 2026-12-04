"""Janela própria do modo MAX da Biblioteca (029, T032/D-09; revisão 2026-12-04).

O modo MAX abre uma **janela própria 2D**, com a mesma mecânica dos editores (`canvas2d.window.open_new_window`):
a área 3D é duplicada numa janela do sistema e convertida em Image Editor sem imagem, onde o painel é desenhado
por `POST_PIXEL`. Antes a janela era uma viewport 3D duplicada, e o painel ficava dentro de uma vista 3D — o que
não é uma janela da Biblioteca. A viewport principal deixa de ser coberta; se a janela nova não puder ser criada,
o MAX continua na viewport atual como fallback (o comportamento antigo), sem impedir o uso.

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

    - Image Editor: só na janela própria do MAX (os outros editores do addon não recebem o painel);
    - VIEW_3D: MIN/OPEN sempre, e o MAX apenas quando a janela própria não abriu (fallback na viewport).

    area_ptr é StringProperty (o ponteiro de 64 bits não cabe num IntProperty), então a comparação com
    Area.as_pointer() (int) precisa converter: sem isso int != str é sempre verdadeiro e a guarda do MAX dispara em
    toda área, deixando a janela própria sem o painel.
    """
    if state is None or area is None:
        return False
    area_ptr = int(state.area_ptr or 0)
    if getattr(area, 'type', '') == 'IMAGE_EDITOR':
        return state.mode == 'MAX' and area_ptr != 0 and area.as_pointer() == area_ptr
    if state.mode == 'MAX':
        return area_ptr == 0 or area.as_pointer() == area_ptr
    return area_ptr == 0 or area.as_pointer() != area_ptr


def window_alive(context, state=None):
    state = state or _state(context)
    return bool(state and state.area_ptr and canvas_window.editor_area(context, _sessao(state))[1] is not None)


def open_max(context):
    """Abre (ou reaproveita) a janela própria do MAX. Devolve True quando o painel vive numa janela própria.

    A janela é a mesma dos editores 2D (`canvas2d.window.open_new_window`): Image Editor sem imagem. Sem janela nova,
    a área atual **não** é convertida e o MAX continua na viewport (fallback).
    """
    state = _state(context)
    if state is None:
        return False
    if window_alive(context, state):
        return True
    sessao = _sessao(state)
    aberta = canvas_window.open_new_window(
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
