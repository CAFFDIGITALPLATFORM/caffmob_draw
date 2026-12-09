"""Janela 2D própria dos editores (feature 004, T015; D-20). Extraída de `walls2d/window.py` (002, T028).

Duplica a área 3D atual numa janela nova (`screen.area_dupli`) e troca o tipo dessa área para Image Editor sem imagem:
a tela 2D. A região lateral (N) recebe os painéis do editor, na aba `category`. Se a janela nova não puder ser criada,
o editor ocupa a própria área atual e devolve o tipo original ao fechar.

As funções recebem a sessão do editor, que guarda `window_ptr`, `area_ptr` e `restore_area_type`. Usado pelo Editor de
Paredes e pelo Editor de Armário.
"""

import bpy  # type: ignore


def editor_area(context, s):
    """(janela, área, região principal) do editor aberto, ou (None, None, None)."""
    if s is None:
        return None, None, None
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.as_pointer() == s.area_ptr:
                region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                return window, area, region
    return None, None, None


def side_panel(area):
    """Região lateral (N) visível da área, ou None."""
    ui = next((r for r in area.regions if r.type == 'UI'), None) if area is not None else None
    return ui if ui is not None and ui.width > 1 and ui.height > 1 else None


def over_side_panel(area, mouse_x, mouse_y):
    """O mouse (coordenadas da janela) está sobre o painel lateral? Com a sobreposição de regiões ligada (padrão do
    Blender), o painel fica por cima da região do desenho, então o modal precisa deixar esses eventos passarem."""
    ui = side_panel(area)
    return ui is not None and ui.x <= mouse_x < ui.x + ui.width and ui.y <= mouse_y < ui.y + ui.height


def visible_width(area, region):
    """Largura do desenho que não fica atrás do painel lateral (sobreposição de regiões)."""
    ui = side_panel(area)
    if ui is None or ui.x <= region.x or ui.x >= region.x + region.width:
        return float(region.width)
    return float(ui.x - region.x)


def is_editor_area(context, s):
    return s is not None and context.area is not None and context.area.as_pointer() == s.area_ptr


def prepare(area):
    area.type = 'IMAGE_EDITOR'
    space = area.spaces.active
    space.image = None
    space.show_region_ui = True
    # Só o desenho: sem os menus e as ferramentas de imagem do Image Editor.
    space.show_region_toolbar = False
    space.show_region_tool_header = False
    area.show_menus = False
    space.show_region_header = False          # sem View/New/Open do Image Editor: só o desenho e o painel
    return next((r for r in area.regions if r.type == 'WINDOW'), None)


def focus_tab(area, category):
    """Põe a região lateral na aba do editor (e não na "Tool" do Image Editor). A aba só existe depois do primeiro
    desenho da região; devolve True quando ficou ativa."""
    ui = next((r for r in area.regions if r.type == 'UI'), None) if area is not None else None
    if ui is None:
        return False
    if ui.active_panel_category != category:
        try:
            ui.active_panel_category = category
        except (TypeError, AttributeError, ValueError):
            return False
        area.tag_redraw()
    return ui.active_panel_category == category


def focar_aba_retry(area_ptr, categoria, intervalo=0.1, max_tentativas=20):
    """Agenda retries de `focus_tab` até a aba ficar ativa (ou acabarem as tentativas).

    A aba só existe depois do primeiro desenho da região lateral: o `focus_tab` direto, logo após
    `open_new_window`, falha e a janela abre na aba errada — vazia, no caso do Image Editor sem
    imagem (a janela do MCP abria um editor vazio, item 3, V2). O Editor de Armário faz o mesmo
    retry no timer do modal (`cabinet_editor/ops_editor.py`); aqui o retry é um `bpy.app.timers`
    porque o operador que abre a janela não é modal. Devolve True quando agendou.
    """
    estado = {'tentativas': 0}

    def _tentar():
        estado['tentativas'] += 1
        for janela in bpy.context.window_manager.windows:
            for area in janela.screen.areas:
                if area.as_pointer() == area_ptr:
                    if focus_tab(area, categoria):
                        return None
                    if estado['tentativas'] >= max_tentativas:
                        return None
                    return intervalo
        return None

    try:
        bpy.app.timers.register(_tentar, first_interval=intervalo)
        return True
    except (ValueError, RuntimeError, TypeError):
        return False


def open_new_window(context, s, missing_window_message):
    """Duplica a área 3D numa janela nova e a transforma na tela 2D (Image Editor).

    Diferente de `open_window`, **não** usa a área atual como reserva: devolve ``None`` quando a janela nova não pode
    ser criada, para o chamador decidir o fallback (a Biblioteca MAX, por exemplo, continua na viewport). A área
    atual nunca é convertida por aqui — quem abre janela própria não pode trocar a vista 3D do usuário.
    """
    if context.area is None or context.area.type != 'VIEW_3D' or context.window is None:
        return None
    before = {w.as_pointer() for w in context.window_manager.windows}
    try:
        with context.temp_override(window=context.window, area=context.area):
            bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    except RuntimeError:
        return None
    new = [w for w in context.window_manager.windows if w.as_pointer() not in before]
    if not new:
        return None
    window = new[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    region = prepare(area)
    s.window_ptr = window.as_pointer()
    s.area_ptr = area.as_pointer()
    s.restore_area_type = None
    return window, area, region


def open_window(context, s, missing_window_message):
    """Abre a janela do editor. Devolve (janela, área, região) ou levanta RuntimeError."""
    aberta = open_new_window(context, s, missing_window_message)
    if aberta is not None:
        return aberta
    if context.area is None or context.window is None:
        raise RuntimeError(missing_window_message)
    window, area = context.window, context.area
    s.restore_area_type = area.type
    region = prepare(area)
    s.window_ptr = window.as_pointer()
    s.area_ptr = area.as_pointer()
    return window, area, region


def open_view3d_window(context, s, missing_window_message):
    """Duplica a área 3D numa janela própria **mantendo VIEW_3D** (Biblioteca MAX, 029 D-09/T032).

    Diferente de `open_window`, não troca a área para Image Editor: a Biblioteca é um overlay da viewport e
    depende do keymap ``3D View``, do `RegionView3D` e dos operadores de clique/arraste existentes. Devolve
    ``(janela, área, região)`` ou ``None`` quando não há como abrir uma janela nova (o chamador cai no MAX da
    viewport atual).
    """
    if context.area is None or context.area.type != 'VIEW_3D' or context.window is None:
        return None
    source = context.area
    before = {w.as_pointer() for w in context.window_manager.windows}
    try:
        with context.temp_override(window=context.window, area=source):
            bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    except RuntimeError:
        return None
    new = [w for w in context.window_manager.windows if w.as_pointer() not in before]
    if not new:
        return None
    window = new[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = 'VIEW_3D'
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region is None:
        return None
    s.window_ptr = window.as_pointer()
    s.area_ptr = area.as_pointer()
    s.restore_area_type = ""
    return window, area, region


def _back_to_3d(area):
    area.type = 'VIEW_3D'
    area.show_menus = True
    area.spaces.active.show_region_header = True


def _close(window_ptr, area_ptr, restore_area_type):
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.as_pointer() != area_ptr:
                continue
            if restore_area_type:
                area.show_menus = True
                area.spaces.active.show_region_header = True
                area.type = restore_area_type
            elif win.as_pointer() == window_ptr and len(wm.windows) > 1:
                try:
                    with bpy.context.temp_override(window=win):
                        bpy.ops.wm.window_close()
                except RuntimeError:
                    _back_to_3d(area)
            else:                             # janela única (ou outra janela): a área volta a ser a vista 3D (DT-01)
                _back_to_3d(area)
            return None
    return None


def back_to_3d(area):
    """Devolve a área ao estado de viewport 3D (quando a janela própria não pôde ser criada)."""
    _back_to_3d(area)


def close_later(window_ptr, area_ptr, restore_area_type):
    """Fecha a janela (ou devolve o tipo da área) num timer, fora do modal que está rodando nela."""
    bpy.app.timers.register(lambda: _close(window_ptr, area_ptr, restore_area_type), first_interval=0.05)


def window_alive(context, s):
    """A área do editor ainda existe (o usuário pode ter fechado a janela do sistema)?"""
    return editor_area(context, s)[1] is not None
