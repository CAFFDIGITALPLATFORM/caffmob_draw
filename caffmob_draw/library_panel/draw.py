"""Desenho do painel BIBLIOTECA CAFFMOB no topo da viewport (feature 012, T020; feature 014, T028; D-01, D-18).

Um desenho `POST_PIXEL` sempre registrado (o painel aparece com ou sem o HUD). Ele sai cedo fora da região principal
da `VIEW_3D`. Três estados (`WindowManager.btm_library.mode`, RN-09):
- MIN: só o rótulo, com o ícone CAFF MOBI DRAW;
- OPEN: a coluna de categorias da 012 e o botão de maximizar no rótulo;
- MAX: o retângulo flutuante (`layout_core.max_layout`) com cabeçalho, coluna de fabricantes, grade de miniaturas com
  rolagem recortada e rodapé de download, nos tokens de `style` (design-direction.md).

O desenho só lê: posição inicial, limites e desvio do HUD são calculados aqui sem gravar no estado (gravar fica com o
clique, T030). Layouts em cache por região; o clique (`ops_click`) usa os mesmos layouts.
"""

import math
import os
import time

import blf  # type: ignore
import bpy  # type: ignore
import gpu  # type: ignore

from ..data.i18n import N_, tr
from ..hb_gpu_draw import get_visible_window_bounds
from . import categories, categories_core, detail_core, draw_kit as kit, grid_core, layout_core, loose_core, \
    models_core, style, technical_core, thumbs_gpu, thumbs_render

FONT_SIZE = 11
# A janela própria do MAX é um Image Editor (revisão 2026-12-04): o painel desenha na viewport (MIN/OPEN) e na
# janela 2D (MAX), cada uma com o seu draw handler.
PANEL_AREAS = ('VIEW_3D', 'IMAGE_EDITOR')
# Cores da 012, mantidas para quem as importa; o desenho usa `style` (feature 014).
BG = (1.0, 0.984, 0.961, 0.98)              # janela clara do mockup (#FFFBF5)
BG_HOVER = (1.0, 0.941, 0.875, 0.99)         # #FFF0DF
BG_TITLE = (0.706, 0.325, 0.035, 0.99)       # #B45309
BORDER = (1.0, 1.0, 1.0, 0.14)
TEXT = (0.169, 0.102, 0.055, 1.0)            # #2B1A0E

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
LOGO_PATH = os.path.join(ASSETS, "caffmobi_draw_icon.png")
SORA_PATH = os.path.join(ASSETS, "fonts", "Sora-SemiBold.ttf")
LOGO_KEY = "logo:caffmobi_draw"
TABS = (('BLOCKS', N_("Blocos")), ('TEXTURES', N_("Texturas")))
TITLE_MAX = N_("Biblioteca")
SIGN_IN = N_("Entrar com a conta CAFF Mob")
SEARCH_HINT = N_("Buscar acabamento…")
MANUFACTURERS = N_("Fabricantes")
STATUS = {'DOWNLOADED': N_("Baixada"), 'NOT_DOWNLOADED': N_("Não baixada"), 'HOVER': N_("Arraste para aplicar"),
          'DOWNLOADING': N_("Baixando {}%"), 'ERROR': N_("Falhou · tentar de novo")}
NO_RESULTS = N_("Nenhum resultado para “{}”")
NO_RESULTS_HINT = N_("Confira a escrita ou busque em todos os fabricantes.")
BLOCKS_PICK = N_("Escolha uma categoria")
BLOCKS_PICK_HINT = N_("Os modelos prontos e os seus módulos salvos aparecem aqui.")
CATEGORIES = N_("Categorias")
BLOCK_STATUS = {
    'MODEL': N_("Modelo pronto"),
    'PRESET': N_("Modelo pronto"),
    'DOOR': N_("Porta paramétrica"),
    'WINDOW': N_("Janela paramétrica"),
    'MODULE': N_("Meu módulo"),
    'TECHNICAL': N_("Item técnico"),
    'LOOSE': N_("Peça solta"),
    'OBJECT': N_("Objeto"),
    'HOVER': N_("Arraste para a cena"),
}
REPLACE_LABEL = N_("Substituir pelo selecionado")
MATERIAL_LABELS = {
    'madeira': N_("Madeira"),
    'aluminio': N_("Alumínio"),
    'blindex': N_("Blindex"),
}
BLOCKS_TTL = 2.0                          # segundos de cache da lista de módulos salvos (lida do disco)
DOWNLOAD_FOOTER = N_("Baixando {} de {} · {} de {} MB")
CANCEL = N_("Cancelar")
LOAD_MORE = N_("Carregar mais texturas")
_more_id = "MOBI:MORE"

_handle = [None, None]        # 0: SpaceView3D (MIN/OPEN na viewport); 1: SpaceImageEditor (janela própria do MAX)
_mouse = {'pos': (-1, -1), 'region': 0}
_cache = {}
_font = {'title': 0, 'loaded': False}
_blocks = {}                              # categoria → (hora, entradas)
_model_sizes = {}                         # (linha, tipo) → (hora, (largura, altura, z) em mm) do Padrão de Dimensões
_search = {'active': False}               # digitação da busca ligada (T031)
_selected = {'id': ""}                    # textura selecionada (gravada pelo clique e pelo arraste, T030/T032)


def _scale(context):
    try:
        return context.preferences.system.ui_scale or 1.0
    except AttributeError:
        return 1.0


def _nav_right(context, area):
    """Borda direita do botão de navegação do HUD, quando o HUD está ligado; senão None."""
    from ..operators import viewport_hud
    if not viewport_hud._hud_enabled():
        return None
    for widget, rect in viewport_hud.compute_layout(context, area):
        if isinstance(widget, viewport_hud._NavButton):
            return rect[0] + rect[2]
    return None


def hud_rects(context, area):
    """Retângulos ocupados pelo plugin na região (o painel não os cobre, RN-09, RF-16)."""
    from ..operators import viewport_hud
    try:
        return viewport_hud.occupied_rects(context, area)
    except (AttributeError, TypeError, ValueError):
        return []


def offer_groups():
    """Há grupos salvos das bibliotecas herdadas para oferecer converter (D-30)?"""
    try:
        from ..legacy import groups
        return groups.should_offer()
    except (ImportError, AttributeError, OSError):
        return False


def items(context):
    names = [c.name for c in categories.sidebar_categories()]
    return [(key, tr(label)) for key, label in layout_core.menu_items(names, offer_groups())]


def _measure(size, font=0):
    def width(text):
        blf.size(font, size)
        return blf.dimensions(font, text)[0]
    return width


def layout(context, area, region):
    """Layout do rótulo e da coluna (estados MIN e OPEN), em cache por região."""
    state = context.window_manager.btm_library
    scale = _scale(context)
    is_open = state.mode == 'OPEN'
    entries = items(context) if is_open else []
    x_min, _x_max, _y_min, y_max = get_visible_window_bounds(area)
    key = ('COL', x_min, y_max, scale, is_open, tuple(entries), _nav_right(context, area))
    cached = _cache.get(region.as_pointer())
    if cached is not None and cached[0] == key:
        return cached[1]
    result = layout_core.panel_layout(x_min, y_max, scale, key[6], is_open, entries, _measure(FONT_SIZE * scale),
                                      with_maximize=True)
    _cache[region.as_pointer()] = (key, result)
    return result


def label_rect(context, area, nav_right):
    """Rótulo do estado MIN/OPEN para quem precisa desviar dele (HUD, BUG-20261023-EI4W); None no MAX. Recebe a borda
    do botão de navegação para não perguntar ao HUD (que pergunta a esta função)."""
    state = context.window_manager.btm_library
    if state.mode == 'MAX':
        return None
    scale = _scale(context)
    x_min, _x_max, _y_min, y_max = get_visible_window_bounds(area)
    return layout_core.panel_layout(x_min, y_max, scale, nav_right, state.mode == 'OPEN', [],
                                    _measure(FONT_SIZE * scale), with_maximize=True).label


def max_rect(context, area, state=None):
    """Retângulo do MAX: quando ainda não foi ajustado, abre no tamanho inicial dentro do maior espaço livre (fora
    do HUD); senão usa o gravado, sempre limitado à região visível e fora do HUD (sem gravar no estado)."""
    state = state or context.window_manager.btm_library
    scale = _scale(context)
    x_min, x_max, y_min, y_max = get_visible_window_bounds(area)
    bounds = (x_min, y_min, x_max - x_min, y_max - y_min)
    hud = hud_rects(context, area)
    rect = tuple(state.rect)
    if rect[2] <= 0 or rect[3] <= 0:
        livre = grid_core.free_rect(bounds, hud, scale)
        rect = grid_core.initial_rect(livre, scale) if livre else grid_core.initial_rect(bounds, scale)
    # O painel pode ter sido arrastado para fora da viewport: só a faixa do cabeçalho fica presa à vista.
    return grid_core.soltar(rect, bounds, scale)


def _account_info():
    """Dados públicos da sessão (nome, titular, estado); sem o módulo da conta, deslogado."""
    try:
        from ..texture_library import auth
        return auth.account_info()
    except (ImportError, AttributeError):
        return {"conectado": False, "nome": "", "pessoa": "", "titular": "", "desde": "",
                "servidor": "", "aguardando": False, "codigo": ""}


def _account():
    """(rótulo, conectada?) do chip da conta; o rótulo é a pessoa conectada, não só o titular."""
    info = _account_info()
    if info.get("conectado"):
        return (info.get("nome") or tr(SIGN_IN), True)
    return (tr(SIGN_IN), False)


def _downloads():
    """(concluídos, total, MB recebidos, MB total) quando há download em andamento (T021); senão None."""
    try:
        from ..texture_library import downloads
        return downloads.summary()
    except (ImportError, AttributeError):
        return None


def max_layout(context, area):
    state = context.window_manager.btm_library
    scale = _scale(context)
    rect = max_rect(context, area, state)
    account_label, _connected = _account()
    footer = _downloads() is not None
    tabs = [(k, tr(label)) for k, label in TABS]
    return layout_core.max_layout(rect, scale, _measure(style.FONT_BODY * scale), tabs, account_label, footer=footer)


# Catálogo e estado das texturas ------------------------------------------------------------------------------------
def _catalog():
    from ..texture_library import catalog
    return catalog


def texture_tree():
    cat = _catalog()
    data, _warnings = cat.load()
    own = (lambda m, text: tr(text) if m["id"] == cat.PBR_MANUFACTURER else text)   # 073: nomes do addon traduzidos
    return [(m["id"], own(m, m["name"]), m.get("total", sum(len(c["items"]) for c in m["collections"])),
             [(c["id"], own(m, c["name"]), c.get("total", len(c["items"]))) for c in m["collections"]])
            for m in data["manufacturers"]]


def texture_items(state):
    cat = _catalog()
    found = cat.search(state.search, manufacturer=state.manufacturer, collection=state.collection)
    return found + ([{"id": _more_id, "name": tr(LOAD_MORE)}] if cat.has_more() else [])


def _module_entries(category):
    hit = _blocks.get(category)
    if hit is not None and time.monotonic() - hit[0] < BLOCKS_TTL:
        return hit[1]
    from ..customize import library_io
    try:
        modules = [e for e in library_io.list_modules() if e["category"].casefold() == category.casefold()]
    except (OSError, ValueError):
        modules = []
    entries = [{"id": "BLK:MODULE:" + e["blend"], "name": e["name"], "kind": 'MODULE', "blend": e["blend"],
                "thumb_file": e["png"] if os.path.exists(e["png"]) else ""} for e in modules]
    _blocks[category] = (time.monotonic(), entries)
    return entries


def _model_size(line, cabinet_type):
    """(largura, altura, z) em mm do Padrão de Dimensões ativo para a linha e o tipo (em cache por alguns segundos)."""
    key = (line, cabinet_type)
    hit = _model_sizes.get(key)
    if hit is not None and time.monotonic() - hit[0] < BLOCKS_TTL:
        return hit[1]
    try:
        from ..operators.cabinet_builder import standard_defaults
        found, _definition = standard_defaults(bpy.context, line, cabinet_type)
        size = (found.width * 1000.0, found.height * 1000.0, found.z * 1000.0)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        size = {'WALL': (800.0, 700.0, 1500.0), 'TALL': (600.0, 2200.0, 0.0)}.get(cabinet_type, (800.0, 720.0, 0.0))
    _model_sizes[key] = (time.monotonic(), size)
    return size


def _thumb_modelo(modelo_id):
    """PNG 3D do modelo (em cache ou embutido no pacote), ou '' (a célula cai no desenho 2D e enfileira o render)."""
    try:
        return thumbs_render.caminho_leitura(modelo_id)
    except Exception:  # noqa: BLE001 - sem miniatura, a grade segue com o desenho 2D
        return ""


def _subcategorias_armarios():
    """[(id, rótulo)] das subcategorias de armários (as 6 abas do catálogo, agora em `subcategorias`).

    Import tardio: `subcategorias` é do mesmo pacote, mas o topo deste módulo não pode
    importar nada que puxe `bpy` fora de hora nos testes puros.
    """
    from . import subcategorias

    return subcategorias.subcategorias_armarios()


def _subcategoria_ids():
    """Ids das subcategorias de armários."""
    return [aba_id for aba_id, _rotulo in _subcategorias_armarios()]


def _objetos_ids():
    """Ids das categorias de objetos (filhas de "Objetos")."""
    from . import objetos_core

    return objetos_core.categoria_ids()


def _filhos_categoria(nome):
    """Filhos da categoria na coluna de filtros: grupos de "Peças Soltas", subcategorias de
    "Armários" ou categorias de objetos de "Objetos"."""
    if nome == "Peças Soltas":
        return [(gid, glabel, 0) for gid, glabel in loose_core.groups()]
    if nome == "Armários":
        return [(aba_id, tr(rotulo), 0) for aba_id, rotulo in _subcategorias_armarios()]
    if nome == "Objetos":
        from . import objetos_core

        return [(cat_id, tr(rotulo), 0) for cat_id, rotulo in objetos_core.categorias()]
    return []


def _entradas_armarios(line):
    """Entradas da categoria "Armários": modelos + presets do catálogo + módulos salvos."""
    entries = []
    models, _warnings = models_core.load_default()
    for m in models:
        width, height, z = _model_size(line, m.cabinet_type)
        entries.append({"id": "BLK:MODEL:" + m.id, "name": tr(m.label), "kind": 'MODEL', "model": m.id,
                        "line": line, "thumb_file": _thumb_modelo(m.id), "cabinet_type": m.cabinet_type,
                        "door_swing": m.door_swing, "shelves": m.shelves,
                        "size_mm": (m.width_mm or width, height, z)})
    presets, _pw = models_core.load_presets()
    for m in presets:
        width, height, z = _model_size(line, m.cabinet_type)
        entries.append({"id": "BLK:PRESET:" + m.id, "name": tr(m.label), "kind": 'PRESET',
                        "model": m.id, "line": line, "thumb_file": _thumb_modelo(m.id), "cabinet_type": m.cabinet_type,
                        "door_swing": m.door_swing, "shelves": m.shelves, "drawers": m.drawers,
                        "corner_kind": m.corner_kind, "right_width_mm": m.right_width_mm,
                        "size_mm": (m.width_mm or width, height, z)})
    entries += _module_entries("Armários")
    return entries


def block_entries(state):
    """Blocos da categoria aberta (T040 + feature 078): modelos prontos, presets, aberturas e módulos salvos."""
    name = state.category
    if not name:
        return []
    entries = []
    if name == "Técnico":
        entries = technical_core.entries()
    elif name == "Peças Soltas":
        entries = loose_core.entries()
    elif name in loose_core.group_ids():          # grupo dentro de "Peças Soltas" (Tampos, Pernas de mesa, ...)
        entries = loose_core.entries(name)
    elif name == "Objetos":
        from . import objetos_core

        entries = objetos_core.entries()
    elif name in _objetos_ids():
        from . import objetos_core

        entries = objetos_core.entries(name)
    elif name in ("Portas", "portas_giro", "portas_correr"):
        cat = name if name != "Portas" else None
        openings, _w = models_core.load_openings(kind='DOOR', category=cat)
        for m in openings:
            entries.append({
                "id": "BLK:OPENING:" + m.id, "name": tr(m.label), "kind": 'DOOR', "model": m.id,
                "opening_model": m.opening_model, "default_material": m.default_material,
                "line": 'COZ', "thumb_file": "", "cabinet_type": 'BASE', "door_swing": 'NONE',
                "shelves": 0, "size_mm": (m.width_mm, m.height_mm, m.sill_mm),
            })
    elif name in ("Janelas", "janelas_correr", "janelas_abrir", "janelas_basculantes", "janelas_fixas"):
        cat = name if name != "Janelas" else None
        openings, _w = models_core.load_openings(kind='WINDOW', category=cat)
        for m in openings:
            entries.append({
                "id": "BLK:OPENING:" + m.id, "name": tr(m.label), "kind": 'WINDOW', "model": m.id,
                "opening_model": m.opening_model, "default_material": m.default_material,
                "line": 'COZ', "thumb_file": "", "cabinet_type": 'BASE', "door_swing": 'NONE',
                "shelves": 0, "size_mm": (m.width_mm, m.height_mm, m.sill_mm),
            })
    else:
        found = categories.find(name)
        line = found.line if found is not None else categories_core.DEFAULT_LINE
        models, _warnings = models_core.load_default()
        # Feature 026: "Armários" é a categoria de todos os armários do documento; as demais continuam
        # filtrando pelo ambiente/linha da categoria (Portas/Janelas usam o caminho de aberturas acima).
        if name == "Armários":
            entries = _entradas_armarios(line)
        elif name in _subcategoria_ids():
            # Subcategoria de "Armários" (fix 2026-12-09): só os modelos da aba do catálogo
            # com esse id — a linha é a da categoria "Armários", e os módulos salvos (sem modelo
            # de catálogo) ficam só em "Armários", não numa subcategoria.
            from . import subcategorias

            linha_armarios = categories.find("Armários")
            line = linha_armarios.line if linha_armarios is not None else categories_core.DEFAULT_LINE
            entries = [e for e in _entradas_armarios(line)
                       if e.get("model") and subcategorias.subcategoria_de(
                           e["model"], e.get("cabinet_type", "BASE")) == name]
        else:
            models = models_core.by_environment(models, line)
            for m in models:
                width, height, z = _model_size(line, m.cabinet_type)
                entries.append({"id": "BLK:MODEL:" + m.id, "name": tr(m.label), "kind": 'MODEL', "model": m.id,
                                "line": line, "thumb_file": _thumb_modelo(m.id), "cabinet_type": m.cabinet_type,
                                "door_swing": m.door_swing, "shelves": m.shelves,
                                "size_mm": (m.width_mm or width, height, z)})
            presets, _pw = models_core.load_presets()
            presets = models_core.by_environment(presets, line)
            for m in presets:
                width, height, z = _model_size(line, m.cabinet_type)
                entries.append({"id": "BLK:PRESET:" + m.id, "name": tr(m.label), "kind": 'PRESET',
                                "model": m.id, "line": line, "thumb_file": _thumb_modelo(m.id), "cabinet_type": m.cabinet_type,
                                "door_swing": m.door_swing, "shelves": m.shelves, "drawers": m.drawers,
                                "corner_kind": m.corner_kind, "right_width_mm": m.right_width_mm,
                                "size_mm": (m.width_mm or width, height, z)})
            entries += _module_entries(name)
    text = state.search.strip().casefold()
    return [e for e in entries if text in e["name"].casefold()] if text else entries


def grid_entries(state):
    """Entradas da grade na aba atual (texturas do catálogo ou blocos da categoria)."""
    return texture_items(state) if state.tab == 'TEXTURES' else block_entries(state)


def entry_key(entry):
    return entry["id"]


def sidebar_tree(state):
    """Árvore da coluna de filtros: fabricantes e coleções (Texturas) ou categorias (Blocos, chave 'MAN:<nome>').

    Na aba Blocos, "Peças Soltas" abre os grupos como filhos (chave 'COL:Peças Soltas/<grupo>'), para pegar
    cada peça solta sem sair da categoria; "Armários" abre as subcategorias (chave
    'COL:Armários/<subcategoria>'), as mesmas abas do catálogo (fix 2026-12-09); "Objetos" abre
    as categorias da biblioteca de objetos (chave 'COL:Objetos/<categoria>').
    """
    if state.tab == 'TEXTURES':
        return texture_tree()
    return [(c.name, tr(c.name) if c.fixed else c.name, 0, _filhos_categoria(c.name))
            for c in categories.sidebar_categories()]


def sidebar_open_id(state):
    """Categoria aberta na coluna de filtros (Blocos): "Peças Soltas" quando a categoria é ela ou um grupo dela."""
    if state.tab == 'TEXTURES':
        return state.manufacturer
    if state.category == "Peças Soltas" or state.category in loose_core.group_ids():
        return "Peças Soltas"
    if state.category in _subcategoria_ids():
        return "Armários"
    if state.category == "Objetos" or state.category in _objetos_ids():
        return "Objetos"
    return ""


def texture_state(item):
    """('DOWNLOADED' | 'NOT_DOWNLOADED' | 'DOWNLOADING' | 'ERROR', progresso 0–1), pela ponte de download (T021)."""
    if item.get("pbr"):                       # 073 (RN-12): textura do pacote, sempre à mão, nada a baixar
        return 'DOWNLOADED', 1.0
    try:
        from ..texture_library import downloads
        found = downloads.state(item["id"])
        if downloads.state(item["id"] + ":miniatura") == 'FAILED':
            found = 'FAILED'
        progress = downloads.progress(item["id"])
    except (ImportError, AttributeError, ValueError, RuntimeError):
        return 'NOT_DOWNLOADED', 0.0
    if found == 'DONE':
        return 'DOWNLOADED', 1.0
    if found in ('PENDING', 'ACTIVE'):
        return 'DOWNLOADING', progress or 0.0
    if found == 'FAILED':
        return 'ERROR', 0.0
    return 'NOT_DOWNLOADED', 0.0


# Desenho -----------------------------------------------------------------------------------------------------------
def _logo(x, y, size):
    tex = thumbs_gpu.texture(LOGO_KEY, LOGO_PATH)
    if tex is not None:
        kit.image(tex, x, y, size, size)
    else:
        kit.rect(x, y, size, size, style.CREAM, size * 0.22)


def _title_font():
    if not _font['loaded']:
        _font['loaded'] = True
        if os.path.exists(SORA_PATH):
            font_id = blf.load(SORA_PATH)
            _font['title'] = font_id if font_id != -1 else 0
    return _font['title']


def _draw_column(context, region, state, mouse, viewport):
    s = _scale(context)
    lay = layout(context, context.area, region)
    hovered = layout_core.hit(lay, *mouse, maximize_scale=s)
    x, y, w, h = lay.label
    if not lay.items:
        kit.shadow(x, y, w, h, style.RADIUS_CONTROL * s, s)
    kit.rect(x, y, w, h, style.SURFACE_HOVER if hovered == 'LABEL' else style.SURFACE, style.RADIUS_CONTROL * s)
    kit.outline(x, y, w, h, style.BORDER, viewport, style.RADIUS_CONTROL * s)
    _logo(x + 8 * s, y + (h - 16 * s) / 2.0, 16 * s)
    kit.text_centered_y(layout_core.TITLE, lay.label, x + (layout_core.PAD_X + style.LABEL_LOGO - 4) * s,
                        style.FONT_LABEL * s, style.TEXT)
    if not lay.items:
        return
    bx, by, bw, bh = layout_core.maximize_button(lay, s)
    if hovered == 'MAXIMIZE':
        kit.rect(bx, by, bw, bh, style.SURFACE_HOVER, style.RADIUS_CONTROL * s)
    kit.icon('MAXIMIZE', bx + 2 * s, by + 2 * s, 14 * s, style.TEXT_MUTED, viewport)
    rects = [r for _k, r in lay.items]
    bottom = min(r[1] for r in rects) - 4 * s
    col_top = y - 2 * s
    kit.shadow(x, bottom, w, col_top - bottom, style.RADIUS_PANEL * s, s)
    kit.rect(x, bottom, w, col_top - bottom, style.SURFACE, style.RADIUS_PANEL * s)
    kit.outline(x, bottom, w, col_top - bottom, style.BORDER, viewport, style.RADIUS_PANEL * s)
    labels = dict(items(context))
    for key, rect in lay.items:
        if key == hovered:
            kit.rect(rect[0] + 4 * s, rect[1] + 1 * s, rect[2] - 8 * s, rect[3] - 2 * s, style.SURFACE_HOVER,
                     style.RADIUS_CONTROL * s)
        muted = key == layout_core.CREATE_CATEGORY
        kit.text_centered_y(labels.get(key, key), rect, rect[0] + style.SPACE_MD * s, style.FONT_BODY * s,
                            style.TEXT_SUBTLE if muted else style.TEXT)


def _draw_header(lay, state, mouse, viewport, s):
    hx, hy, hw, hh = lay.header
    kit.rect(hx + 1, hy, hw - 2, hh - 1, style.SURFACE_RAISED, (style.RADIUS_PANEL - 2) * s)
    kit.polyline([(hx, hy), (hx + hw, hy)], style.BORDER, 1.0, viewport)
    lx, ly, lsize, _ = lay.logo
    _logo(lx, ly, lsize)
    kit.text_centered_y(tr(TITLE_MAX), lay.header, lay.title[0], style.FONT_TITLE * s, style.TEXT, _title_font(),
                        max_w=lay.title[2])
    for key, rect in lay.tabs:
        active = state.tab == key
        label = tr(dict(TABS)[key])
        kit.text_centered_y(label, rect, rect[0], style.FONT_BODY * s, style.TEXT if active else style.TEXT_SUBTLE)
        if active:
            kit.rect(rect[0], hy + 2 * s, rect[2], 2 * s, style.ACCENT)
    sx, sy, sw, sh = lay.search
    kit.rect(sx, sy, sw, sh, style.SURFACE_SUNKEN, style.RADIUS_CONTROL * s)
    typing = _search['active']
    kit.outline(sx, sy, sw, sh, style.ACCENT if typing else (style.BORDER_STRONG if state.search else style.BORDER),
                viewport, style.RADIUS_CONTROL * s)
    kit.icon('SEARCH', sx + 7 * s, sy + (sh - 13 * s) / 2.0, 13 * s, style.TEXT_SUBTLE, viewport)
    hint = state.search or ("" if typing else tr(SEARCH_HINT))
    shown = kit.text_centered_y(hint, lay.search, sx + 26 * s, style.FONT_LABEL * s,
                                style.TEXT if state.search else style.TEXT_SUBTLE, max_w=sw - 40 * s)
    if typing:                                          # cursor da digitação
        cx = sx + 26 * s + (shown if state.search else 0.0) + 1 * s
        kit.rect(cx, sy + 5 * s, 1.5 * s, sh - 10 * s, style.TEXT)
    ax, ay, aw, ah = lay.account
    label, connected = _account()
    kit.rect(ax, ay, aw, ah, style.SURFACE_SUNKEN, style.RADIUS_CHIP * s)
    if lay.compact:                                     # cabeçalho estreito: só o ponto de estado
        kit.circle(ax + aw / 2.0, ay + ah / 2.0, 3.5 * s, style.SUCCESS if connected else style.TEXT_SUBTLE)
    else:
        kit.circle(ax + 11 * s, ay + ah / 2.0, 3.5 * s, style.SUCCESS if connected else style.TEXT_SUBTLE)
        kit.text_centered_y(label, lay.account, ax + 20 * s, style.FONT_LABEL * s, style.TEXT_MUTED,
                            max_w=aw - 24 * s)
    hovered = layout_core.hit_max(lay, *mouse, scale=s)
    for key, (bx, by, bw, bh) in lay.buttons:
        on = key == 'PIN' and state.pinned
        if on:
            kit.rect(bx, by, bw, bh, style.ACCENT_TINT, style.RADIUS_CONTROL * s)
        elif hovered == key:
            kit.rect(bx, by, bw, bh, style.SURFACE_HOVER, style.RADIUS_CONTROL * s)
        kit.icon(key, bx + 4 * s, by + 4 * s, 14 * s, style.ACCENT if on else style.TEXT_MUTED, viewport)


def _draw_sidebar(lay, state, mouse, viewport, s):
    x, y, w, h = lay.sidebar
    kit.rect(x + 1, y, w - 1, h, style.SURFACE_RAISED)
    kit.polyline([(x + w, y), (x + w, y + h)], style.BORDER, 1.0, viewport)
    blocks = state.tab != 'TEXTURES'
    kit.text(tr(CATEGORIES if blocks else MANUFACTURERS), x + style.SPACE_MD * s, y + h - 20 * s,
             style.FONT_SMALL * s, style.TEXT_SUBTLE)
    tree = sidebar_tree(state)
    rows = layout_core.sidebar_rows(lay.sidebar, tree, sidebar_open_id(state), s)
    names = {('MAN:' + m): (n, c) for m, n, c, _cols in tree}
    names.update({'COL:{}/{}'.format(m, cid): (cn, cc) for m, _n, _c, cols in tree for cid, cn, cc in cols})
    hovered = layout_core.hit_rows(rows, *mouse)
    selected = 'COL:{}/{}'.format(state.manufacturer, state.collection) if state.collection else ""
    if blocks:
        if state.category in loose_core.group_ids():
            selected = 'COL:Peças Soltas/' + state.category
        elif state.category in _subcategoria_ids():
            selected = 'COL:Armários/' + state.category
        elif state.category in _objetos_ids():
            selected = 'COL:Objetos/' + state.category
        else:
            selected = 'MAN:' + state.category if state.category else ""
    for key, rect, depth in rows:
        name, count = names.get(key, (key, 0))
        rx, ry, rw, rh = rect
        if key == selected:
            kit.rect(rx + 6 * s, ry, rw - 12 * s, rh, style.ACCENT_TINT, style.RADIUS_CONTROL * s)
        elif key == hovered:
            kit.rect(rx + 6 * s, ry, rw - 12 * s, rh, style.SURFACE_HOVER, style.RADIUS_CONTROL * s)
        if blocks:
            recuo = (style.INDENT + 8) * s if depth else style.SPACE_MD * s
            kit.text_centered_y(name, rect, rx + recuo, style.FONT_BODY * s,
                                style.TEXT if key == selected else style.TEXT_MUTED, max_w=rw - 24 * s)
            continue
        if depth == 0:
            is_open = key == 'MAN:' + state.manufacturer
            kit.icon('CHEVRON_DOWN' if is_open else 'CHEVRON_RIGHT', rx + 8 * s, ry + (rh - 12 * s) / 2.0, 12 * s,
                     style.TEXT_SUBTLE, viewport)
            kit.text_centered_y(name, rect, rx + 26 * s, style.FONT_BODY * s,
                                style.TEXT if is_open else style.TEXT_MUTED, max_w=rw - 70 * s)
        else:
            kit.text_centered_y(name, rect, rx + (style.INDENT + 8) * s, style.FONT_LABEL * s,
                                style.TEXT if key == selected else style.TEXT_MUTED, max_w=rw - 80 * s)
        number = str(count)
        kit.text_centered_y(number, rect, rx + rw - style.SPACE_MD * s - kit.width_of(number, style.FONT_SMALL * s),
                            style.FONT_SMALL * s, style.TEXT_SUBTLE)
    if blocks:
        _draw_blocks_controls(lay.sidebar, state, mouse, viewport, s)


def _draw_blocks_controls(sidebar, state, mouse, viewport, s):
    """Seletor rápido Madeira | Alumínio | Blindex, botão 'Substituir pelo selecionado' e as ações
    que migraram do painel "Inserir" (Módulo Rápido, Importar modelo, Acrescentar à biblioteca) na aba Blocos."""
    em_objetos = state.category == "Objetos" or state.category in _objetos_ids()
    replace_rect, mats, acoes = layout_core.blocks_controls(sidebar, s, em_objetos)
    hovered_ctrl = layout_core.hit_blocks_controls(sidebar, *mouse, s, em_objetos)
    active_mat = getattr(state, 'opening_material', 'madeira') or 'madeira'
    for key, rect in mats:
        mat_id = key[4:]
        mx, my, mw, mh = rect
        is_active = mat_id == active_mat
        bg = style.ACCENT_TINT if is_active else (style.SURFACE_HOVER if hovered_ctrl == key else style.SURFACE_SUNKEN)
        kit.rect(mx, my, mw, mh, bg, style.RADIUS_CONTROL * s)
        kit.outline(mx, my, mw, mh, style.ACCENT if is_active else style.BORDER, viewport, style.RADIUS_CONTROL * s)
        label = tr(MATERIAL_LABELS.get(mat_id, mat_id))
        lw = kit.width_of(label, style.FONT_SMALL * s)
        kit.text_centered_y(label, rect, mx + max(2.0 * s, (mw - lw) / 2.0), style.FONT_SMALL * s,
                            style.TEXT if is_active else style.TEXT_MUTED, max_w=mw - 4.0 * s)

    from . import objetos_core

    rotulos_acao = {layout_core.MODULO_RAPIDO: objetos_core.ACAO_MODULO_RAPIDO,
                    layout_core.IMPORTAR: objetos_core.ACAO_IMPORTAR,
                    layout_core.ADICIONAR_BIBLIOTECA: objetos_core.ACAO_ADICIONAR_BIBLIOTECA}
    for key, rect in acoes:
        ax, ay, aw, ah = rect
        is_hover = hovered_ctrl == key
        kit.rect(ax, ay, aw, ah, style.SURFACE_HOVER if is_hover else style.SURFACE_SUNKEN,
                 style.RADIUS_CONTROL * s)
        kit.outline(ax, ay, aw, ah, style.BORDER, viewport, style.RADIUS_CONTROL * s)
        rotulo = tr(rotulos_acao[key])
        lw = kit.width_of(rotulo, style.FONT_SMALL * s)
        kit.text_centered_y(rotulo, rect, ax + max(4.0 * s, (aw - lw) / 2.0), style.FONT_SMALL * s,
                            style.TEXT, max_w=aw - 8.0 * s)

    rx, ry, rw, rh = replace_rect
    is_hover = hovered_ctrl == layout_core.REPLACE_SELECTED
    kit.rect(rx, ry, rw, rh, style.ACCENT if is_hover else style.ACCENT_TINT, style.RADIUS_CONTROL * s)
    kit.outline(rx, ry, rw, rh, style.ACCENT, viewport, style.RADIUS_CONTROL * s)
    btn_label = tr(REPLACE_LABEL)
    bw = kit.width_of(btn_label, style.FONT_SMALL * s)
    kit.text_centered_y(btn_label, replace_rect, rx + max(4.0 * s, (rw - bw) / 2.0), style.FONT_SMALL * s,
                        style.TEXT, max_w=rw - 8.0 * s)


def _clip(region, rect):
    """Liga o recorte da área e devolve o recorte anterior para restaurar.

    No desenho POST_PIXEL o framebuffer tem o tamanho da região (viewport em 0, 0; medido no Blender 5.2), então o
    recorte usa coordenadas da região. O teste de scissor é ligado aqui: a região não o deixa ligado. Restaurar a caixa
    cheia da região deixa o teste ligado sem efeito para quem desenha depois.
    """
    previous = gpu.state.scissor_get()
    x, y, w, h = rect
    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(int(x), int(y), int(max(0, w)), int(max(0, h)))
    return previous


def _draw_cell(item, rect, state_kind, progress, hovered, viewport, s):
    x, y, w, h = rect
    if item["id"] == _more_id:
        kit.text_centered_y(tr(LOAD_MORE), rect, x, style.FONT_LABEL * s, style.TEXT)
        return
    selected = item["id"] == _selected['id']
    if hovered or selected:
        kit.rect(x - 4 * s, y - 4 * s, w + 8 * s, h + 8 * s, style.SURFACE_HOVER, (style.RADIUS_CELL + 2) * s)
    side = style.CELL_W * s
    ty = y + h - side
    kit.rect(x, ty, side, side, style.SURFACE_SUNKEN, style.RADIUS_CELL * s)
    tex = thumbs_gpu.texture(item["id"], _catalog().thumb_path(item))
    if tex is not None:
        kit.image(tex, x, ty, side, side, src_size=item.get("px"))
    if selected:
        kit.outline(x - 1, ty - 1, side + 2, side + 2, style.ACCENT, viewport, style.RADIUS_CELL * s, 2.0)
    badge = {'DOWNLOADED': ('CHECK', style.SUCCESS), 'ERROR': ('ALERT', style.ERROR),
             'NOT_DOWNLOADED': ('CLOUD', style.TEXT_MUTED)}.get(state_kind)
    if badge:
        bx, by = x + side - 24 * s, ty + side - 24 * s
        kit.rect(bx, by, 20 * s, 20 * s, (0.04, 0.12, 0.12, 0.72), 10 * s)
        kit.icon(badge[0], bx + 3 * s, by + 3 * s, 14 * s, badge[1], viewport)
    if state_kind == 'DOWNLOADING':
        kit.rect(x, ty, side, 4 * s, (0.0, 0.0, 0.0, 0.5))
        kit.rect(x, ty, side * max(0.0, min(1.0, progress)), 4 * s, style.INFO)
    line_y = ty - 14 * s
    for line in kit.wrap2(item["name"], style.FONT_LABEL * s, side):
        kit.text(line, x, line_y, style.FONT_LABEL * s, style.TEXT)
        line_y -= 13 * s
    on_hover_bg = hovered or selected            # sobre SURFACE_HOVER, TEXT_SUBTLE cai a 3,7:1 (design-direction.md)
    if state_kind == 'DOWNLOADING':
        label, color = tr(STATUS['DOWNLOADING']).format(int(progress * 100)), style.INFO
    elif state_kind == 'ERROR':
        label, color = tr(STATUS['ERROR']), (style.TEXT_MUTED if on_hover_bg else style.ERROR)
    elif hovered:
        label, color = tr(STATUS['HOVER']), style.TEXT_MUTED
    elif state_kind == 'DOWNLOADED':
        label, color = tr(STATUS['DOWNLOADED']), (style.TEXT_MUTED if on_hover_bg else style.SUCCESS)
    else:
        label, color = tr(STATUS['NOT_DOWNLOADED']), (style.TEXT_MUTED if on_hover_bg else style.TEXT_SUBTLE)
    kit.text(label, x, line_y - 1 * s, style.FONT_SMALL * s, color, max_w=side)


def _draw_model_front(entry, box, viewport, s):
    """Frente do modelo pronto no traço da marca: piso, rodapé, caixa, portas, puxadores e prateleiras."""
    width, height, z = entry["size_mm"]
    extra = {}
    if entry.get("drawers"):
        extra["drawers"] = entry["drawers"]
    if entry.get("corner_kind") and entry["corner_kind"] != 'NONE':
        extra["corner_kind"] = entry["corner_kind"]
        extra["right_width_mm"] = entry.get("right_width_mm", 0)
    if entry["kind"] in ('DOOR', 'WINDOW'):
        extra["kind"] = entry["kind"]
        extra["opening_model"] = entry.get("opening_model", "")
    shapes = models_core.thumb_shapes(entry["cabinet_type"], width, height, z, entry["door_swing"], entry["shelves"],
                                      box, **extra)
    x0, fy, x1 = shapes["floor"]
    kit.polyline([(x0, fy), (x1, fy)], style.TEXT_SUBTLE, 1.0, viewport)
    cx, cy, cw, ch = shapes["carcass"]
    kit.rect(cx, cy, cw, ch, style.SURFACE_RAISED, 1.5 * s)
    if shapes["plinth"] is not None:
        px, py, pw, ph = shapes["plinth"]
        kit.rect(px, py, pw, ph, style.SURFACE_SUNKEN)
    for y in shapes["shelves"]:
        kit.polyline([(cx + 3 * s, y), (cx + cw - 3 * s, y)], style.TEXT_SUBTLE, 1.0, viewport)
    for dx, dy, dw, dh in shapes["doors"]:
        kit.rect(dx, dy, dw, dh, style.SURFACE_HOVER, 1.0 * s)
        kit.outline(dx, dy, dw, dh, style.BORDER_STRONG, viewport, 1.0 * s)
    kit.outline(cx, cy, cw, ch, style.TEXT_MUTED, viewport, 1.5 * s, 1.5)
    for hx, hy in shapes["handles"]:
        kit.circle(hx, hy, max(1.5, 1.8 * s), style.ACCENT)


def _circle_outline(cx, cy, radius, color, viewport, s):
    """Círculo só de contorno (o `kit.circle` é cheio)."""
    pts = [(cx + radius * math.cos(2 * math.pi * i / 24), cy + radius * math.sin(2 * math.pi * i / 24))
           for i in range(25)]
    kit.polyline(pts, color, max(1.0, 1.5 * s), viewport)


def _draw_technical_symbol(entry, box, viewport, s):
    """Símbolo 2D de planta do item técnico na caixa `box` (traço da marca, NBR 5444/NBR 14100)."""
    shapes = models_core.technical_thumb_shapes(entry.get("obstacle_type", ""), box)
    for x, y, w, h in shapes["rects"]:
        kit.outline(x, y, w, h, style.TEXT_MUTED, viewport, 1.0 * s, 1.5)
    for x, y, w, h in shapes["filled"]:
        kit.rect(x, y, w, h, style.TEXT)
    for cx, cy, r in shapes["circles"]:
        _circle_outline(cx, cy, r, style.TEXT_MUTED, viewport, s)
    for cx, cy, r in shapes["dots"]:
        kit.circle(cx, cy, max(1.5, r), style.TEXT)
    for points in shapes["lines"]:
        kit.polyline(points, style.TEXT_MUTED, max(1.0, 1.5 * s), viewport)


def _draw_loose_symbol(entry, box, viewport, s):
    """Frente 2D da peça solta na caixa `box` (traço da marca, como o símbolo técnico)."""
    shapes = models_core.loose_thumb_shapes(entry.get("loose_id", ""), entry.get("group", ""),
                                            entry.get("size_mm", (0.0, 0.0, 0.0)), box)
    for x, y, w, h in shapes["rects"]:
        kit.outline(x, y, w, h, style.TEXT_MUTED, viewport, 1.0 * s, 1.5)
    for x, y, w, h in shapes["filled"]:
        kit.rect(x, y, w, h, style.TEXT)
    for cx, cy, r in shapes["circles"]:
        _circle_outline(cx, cy, r, style.TEXT_MUTED, viewport, s)
    for cx, cy, r in shapes["dots"]:
        kit.circle(cx, cy, max(1.5, r), style.TEXT)
    for points in shapes["lines"]:
        kit.polyline(points, style.TEXT_MUTED, max(1.0, 1.5 * s), viewport)


def _draw_block_cell(entry, rect, hovered, viewport, s):
    x, y, w, h = rect
    selected = entry["id"] == _selected['id']
    if hovered or selected:
        kit.rect(x - 4 * s, y - 4 * s, w + 8 * s, h + 8 * s, style.SURFACE_HOVER, (style.RADIUS_CELL + 2) * s)
    side = style.CELL_W * s
    ty = y + h - side
    kit.rect(x, ty, side, side, style.SURFACE_SUNKEN, style.RADIUS_CELL * s)
    tex = thumbs_gpu.texture(entry["id"], entry["thumb_file"]) if entry["thumb_file"] else None
    if tex is not None:
        kit.image(tex, x, ty, side, side)
    elif entry["kind"] in ('MODEL', 'PRESET', 'DOOR', 'WINDOW'):    # modelo pronto/abertura em escala (BUG-20261014-RWU2)
        if entry["kind"] in ('MODEL', 'PRESET'):
            # Sem PNG em cache: enfileira o render 3D (um por vez, fora do desenho); o traço 2D fica até ele existir.
            thumbs_render.enfileirar(entry["model"], entry.get("line", "COZ"))
        _draw_model_front(entry, (x, ty, side, side), viewport, s)
    elif entry["kind"] == 'TECHNICAL':                   # item técnico: símbolo 2D de planta, sem miniatura 3D
        _draw_technical_symbol(entry, (x, ty, side, side), viewport, s)
    elif entry["kind"] == 'LOOSE':                       # peça solta: frente 2D, sem miniatura 3D
        _draw_loose_symbol(entry, (x, ty, side, side), viewport, s)
    else:                                               # sem miniatura: o desenho de um módulo em traço
        m = side / 140.0
        bx, by, bw, bh = x + 38 * m, ty + 30 * m, 64 * m, 80 * m
        kit.outline(bx, by, bw, bh, style.TEXT_SUBTLE, viewport, 2 * m, 1.5)
        kit.polyline([(bx + bw / 2.0, by + 6 * m), (bx + bw / 2.0, by + bh - 6 * m)], style.TEXT_SUBTLE, 1.5, viewport)
        kit.circle(bx + bw / 2.0 - 6 * m, by + bh / 2.0, 2 * m, style.TEXT_SUBTLE)
        kit.circle(bx + bw / 2.0 + 6 * m, by + bh / 2.0, 2 * m, style.TEXT_SUBTLE)
    if selected:
        kit.outline(x - 1, ty - 1, side + 2, side + 2, style.ACCENT, viewport, style.RADIUS_CELL * s, 2.0)
    line_y = ty - 14 * s
    for line in kit.wrap2(entry["name"], style.FONT_LABEL * s, side):
        kit.text(line, x, line_y, style.FONT_LABEL * s, style.TEXT)
        line_y -= 13 * s
    label = tr(BLOCK_STATUS['HOVER' if hovered else entry["kind"]])
    kit.text(label, x, line_y - 1 * s, style.FONT_SMALL * s, style.TEXT_MUTED if hovered or selected
             else style.TEXT_SUBTLE, max_w=side)


def _draw_empty(area, title, hint, viewport, s):
    ax, ay, aw, ah = area
    cx, cy = ax + aw / 2.0, ay + ah / 2.0
    kit.icon('SEARCH', cx - 14 * s, cy + 40 * s, 28 * s, style.TEXT_SUBTLE, viewport)
    kit.text(title, cx - kit.width_of(title, style.FONT_TITLE * s) / 2.0, cy + 8 * s, style.FONT_TITLE * s, style.TEXT)
    if hint:
        kit.text(hint, cx - kit.width_of(hint, style.FONT_BODY * s) / 2.0, cy - 16 * s, style.FONT_BODY * s,
                 style.TEXT_MUTED)


def _nome_cortado(nome, s):
    """True quando o nome perde texto na célula (o `wrap2` corta a 2ª linha com reticências)."""
    return any(linha.endswith("…") for linha in kit.wrap2(nome, style.FONT_LABEL * s, style.CELL_W * s))


def _draw_tooltip_nome(nome, rect, viewport, s):
    """Dica com o nome completo da célula sob o mouse (o nome cortado na célula some sem ela).

    A caixa flutua acima da célula (ou abaixo, sem espaço) e fica dentro da região: sem ela, o
    nome comprido ("Superior Médio Canto Reto 2 portas esquerdo 1176") perdia o tamanho — a
    parte mais importante — na segunda linha cortada.
    """
    largura = 220.0 * s
    linhas = kit.quebrar(nome, style.FONT_LABEL * s, largura - 16.0 * s)
    if not linhas:
        return
    altura_linha = 13.0 * s
    altura = len(linhas) * altura_linha + 12.0 * s
    x, y, w, _h = rect
    tx = min(max(x, 4.0 * s), max(4.0 * s, viewport[0] - largura - 4.0 * s))
    ty = y + _h + 4.0 * s
    if ty + altura > viewport[1] - 4.0 * s:
        ty = y - altura - 4.0 * s
    kit.shadow(tx, ty, largura, altura, style.RADIUS_CELL * s, s)
    kit.rect(tx, ty, largura, altura, style.SURFACE_RAISED, style.RADIUS_CELL * s)
    kit.outline(tx, ty, largura, altura, style.BORDER_STRONG, viewport, style.RADIUS_CELL * s, 1.0)
    linha_y = ty + altura - 15.0 * s
    for linha in linhas:
        kit.text(linha, tx + 8.0 * s, linha_y, style.FONT_LABEL * s, style.TEXT)
        linha_y -= altura_linha


def _draw_grid(region, lay, state, mouse, viewport, s):
    area = lay.grid
    blocks = state.tab != 'TEXTURES'
    if blocks and not state.category:
        _draw_empty(area, tr(BLOCKS_PICK), tr(BLOCKS_PICK_HINT), viewport, s)
        return
    warnings = [] if blocks else _catalog().load()[1]
    entries = grid_entries(state)
    if not entries:
        if warnings:
            _draw_empty(area, tr(warnings[0]), "", viewport, s)
        else:
            _draw_empty(area, tr(NO_RESULTS).format(state.search), tr(NO_RESULTS_HINT) if state.search else "",
                        viewport, s)
        return
    if warnings:
        kit.text(tr(warnings[0]), area[0] + 4 * s, area[1] + area[3] + 4 * s,
                 style.FONT_SMALL * s, style.TEXT, max_w=area[2])
    fixed = 2 if blocks else 0
    content = grid_core.content_height(area[2], len(entries), s, fixed)
    scroll = grid_core.clamp_scroll(state.scroll, content, area[3])
    cells = grid_core.visible_cells(area, len(entries), s, scroll, fixed)
    hovered = grid_core.hit_cell(cells, *mouse)
    previous = _clip(region, (area[0] - 6 * s, area[1], area[2] + 12 * s, area[3] + 6 * s))
    try:
        for index, rect in cells:
            if blocks:
                _draw_block_cell(entries[index], rect, index == hovered, viewport, s)
                continue
            kind, progress = texture_state(entries[index])
            _draw_cell(entries[index], rect, kind, progress, index == hovered, viewport, s)
    finally:
        gpu.state.scissor_set(*previous)
    if blocks and hovered is not None:
        # Nome completo da célula sob o mouse, quando a célula o corta: a dica sai depois do
        # recorte (scissor) da grade, para não ser cortada junto com a célula do topo.
        entrada = entries[hovered]
        if _nome_cortado(entrada["name"], s):
            rect_hovered = next(rect for indice, rect in cells if indice == hovered)
            _draw_tooltip_nome(entrada["name"], rect_hovered, viewport, s)
    if content > area[3]:
        ax, ay, aw, ah = area
        kit.rect(ax + aw - 3 * s, ay, 3 * s, ah, (0.17, 0.10, 0.05, 0.10), 1.5 * s)
        thumb_h = max(24 * s, ah * ah / content)
        thumb_y = ay + (ah - thumb_h) * (1.0 - scroll / max(1.0, content - ah))
        kit.rect(ax + aw - 3 * s, thumb_y, 3 * s, thumb_h, (0.17, 0.10, 0.05, 0.28), 1.5 * s)


def _draw_footer(lay, viewport, s):
    summary = _downloads()
    if summary is None or lay.footer is None:
        return
    done, total, received_mb, total_mb = summary
    fx, fy, fw, fh = lay.footer
    kit.polyline([(fx, fy + fh), (fx + fw, fy + fh)], style.BORDER, 1.0, viewport)
    label = tr(DOWNLOAD_FOOTER).format(done, total, "{:.1f}".format(received_mb).replace(".", ","),
                                       "{:.1f}".format(total_mb).replace(".", ","))
    kit.text_centered_y(label, lay.footer, fx + style.SPACE_MD * s, style.FONT_LABEL * s, style.TEXT_MUTED)
    bar_x = fx + 300 * s
    kit.rect(bar_x, fy + 12 * s, 220 * s, 4 * s, (0.17, 0.10, 0.05, 0.12), 2 * s)
    kit.rect(bar_x, fy + 12 * s, 220 * s * (received_mb / total_mb if total_mb else 0.0), 4 * s, style.INFO, 2 * s)
    cancel = tr(CANCEL)
    kit.text_centered_y(cancel, lay.footer, fx + fw - style.SPACE_MD * s - kit.width_of(cancel, style.FONT_LABEL * s),
                        style.FONT_LABEL * s, style.TEXT_MUTED)


def _draw_detail(region, lay, state, viewport, s):
    """Card branco do módulo: nome, ambiente, medidas, chips de ambiente, aviso e botões."""
    d = detail_core.layout(lay.grid, s)
    x, y, w, h = d.card
    kit.shadow(x, y, w, h, style.RADIUS_PANEL * s, s)
    kit.rect(x, y, w, h, detail_core.FUNDO, 12 * s)
    kit.outline(x, y, w, h, detail_core.BORDA, viewport, 12 * s)
    kit.text(state.detail_name, d.title[0], d.title[1] + 4 * s, style.FONT_TITLE * s, detail_core.TINTA,
             max_w=d.title[2])
    kit.text(tr("Ambiente: {}").format(tr(detail_core.ambiente_label(state.detail_line))),
             d.subtitle[0], d.subtitle[1] + 2 * s, style.FONT_LABEL * s, detail_core.TINTA_FRACA,
             max_w=d.subtitle[2])
    labels = dict(detail_core.CAMPOS)
    for key, rect in d.campos:
        active = state.detail_field == key
        kit.rect(rect[0], rect[1], rect[2], rect[3], detail_core.CAMPO, 6 * s)
        kit.outline(rect[0], rect[1], rect[2], rect[3], style.ACCENT if active else detail_core.BORDA, viewport, 6 * s)
        kit.text(tr(labels[key]), rect[0] + 10 * s, rect[1] + rect[3] - 15 * s, style.FONT_SMALL * s,
                 detail_core.TINTA_FRACA, max_w=rect[2] - 20 * s)
        value = (state.detail_text + "|") if active else detail_core.fmt(getattr(state, 'detail_' + key))
        kit.text(value, rect[0] + 10 * s, rect[1] + 7 * s, style.FONT_BODY * s, detail_core.TINTA,
                 max_w=rect[2] - 20 * s)
    for code, rect in d.chips:
        active = state.detail_line == code
        kit.rect(rect[0], rect[1], rect[2], rect[3], style.ACCENT_TINT if active else detail_core.CAMPO, 12 * s)
        kit.outline(rect[0], rect[1], rect[2], rect[3], style.ACCENT if active else detail_core.BORDA, viewport, 12 * s)
        label = tr(detail_core.ambiente_label(code))
        lw = kit.width_of(label, style.FONT_SMALL * s)
        kit.text_centered_y(label, rect, rect[0] + max(4 * s, (rect[2] - lw) / 2.0), style.FONT_SMALL * s,
                            detail_core.TINTA if active else detail_core.TINTA_FRACA, max_w=rect[2] - 8 * s)
    kit.text(tr("Espessura da chapa: {} mm").format(detail_core.fmt(state.detail_thickness)),
             d.espessura[0], d.espessura[1], style.FONT_SMALL * s, detail_core.TINTA_FRACA, max_w=d.espessura[2])
    if state.detail_error:
        kit.text(state.detail_error, d.erro[0], d.erro[1] + 8 * s, style.FONT_SMALL * s, detail_core.ERRO,
                 max_w=d.erro[2])
    ox, oy, ow, oh = d.ok
    insertar = tr("Inserir módulo")
    kit.rect(ox, oy, ow, oh, style.ACCENT, 6 * s)
    kit.text_centered_y(insertar, d.ok, ox + max(4 * s, (ow - kit.width_of(insertar, style.FONT_LABEL * s)) / 2.0),
                        style.FONT_LABEL * s, style.ACCENT_INK)
    cx, cy, cw, ch = d.cancelar
    cancelar = tr("Cancelar")
    kit.outline(cx, cy, cw, ch, detail_core.BORDA, viewport, 6 * s)
    kit.text_centered_y(cancelar, d.cancelar, cx + max(4 * s, (cw - kit.width_of(cancelar, style.FONT_LABEL * s)) / 2.0),
                        style.FONT_LABEL * s, detail_core.TINTA_FRACA)


def account_box_layout(context, area):
    """Layout da caixa de sessão aberta, ou None fechada (o clique usa a mesma geometria)."""
    state = context.window_manager.btm_library
    if not getattr(state, 'account_open', False):
        return None
    info = _account_info()
    return layout_core.account_box_layout(
        max_layout(context, area), _scale(context), signed_in=bool(info.get("conectado")),
        waiting=bool(info.get("aguardando")), downloading=_downloads() is not None)


def _iniciais(nome):
    partes = [parte for parte in str(nome or "").replace("@", " ").replace(".", " ").split() if parte]
    if not partes:
        return "?"
    return "".join(parte[0].upper() for parte in partes[:2])


def _draw_account_box(lay, state, mouse, viewport, s):
    """Caixa de sessão da conta: quem está conectado, estado e ações — sair só pelo botão da caixa."""
    info = _account_info()
    caixa = layout_core.account_box_layout(
        lay, s, signed_in=bool(info.get("conectado")), waiting=bool(info.get("aguardando")),
        downloading=_downloads() is not None)
    x, y, w, h = caixa.box
    kit.shadow(x, y, w, h, style.RADIUS_PANEL * s, s)
    kit.rect(x, y, w, h, style.SURFACE, style.RADIUS_PANEL * s)
    kit.outline(x, y, w, h, style.BORDER_STRONG, viewport, style.RADIUS_PANEL * s)
    ax, ay, aw, ah = caixa.avatar
    kit.circle(ax + aw / 2.0, ay + ah / 2.0, aw / 2.0, style.ACCENT_TINT)
    kit.outline(ax, ay, aw, ah, style.BORDER, viewport, aw / 2.0)
    iniciais = _iniciais(info.get("nome"))
    kit.text_centered_y(iniciais, caixa.avatar,
                        ax + max(0.0, (aw - kit.width_of(iniciais, style.FONT_BODY * s)) / 2.0),
                        style.FONT_BODY * s, style.ACCENT)
    nome = info.get("nome") or tr("Nenhum usuário")
    kit.text(nome, ax + 56.0 * s, ay + ah - 16.0 * s, style.FONT_TITLE * s, style.TEXT,
             max_w=w - 56.0 * s - 64.0 * s)
    conectado = bool(info.get("conectado"))
    aguardando = bool(info.get("aguardando"))
    sx, sy, sw, sh = caixa.status
    kit.rect(sx, sy, sw, sh, style.ACCENT_TINT if conectado else style.SURFACE_SUNKEN, sh / 2.0)
    kit.circle(sx + 11.0 * s, sy + sh / 2.0, 3.5 * s, style.SUCCESS if conectado else style.TEXT_SUBTLE)
    estado = tr("Aguardando confirmação") if aguardando else (
        tr("Logado") if conectado else tr("Deslogado"))
    kit.text_centered_y(estado, caixa.status, sx + 20.0 * s, style.FONT_SMALL * s,
                        style.SUCCESS if conectado else style.TEXT_MUTED, max_w=sw - 24.0 * s)
    hovered = layout_core.hit_account_box(caixa, *mouse)
    cx, cy, cw, ch = caixa.close
    if hovered == 'ACCOUNT_CLOSE':
        kit.rect(cx, cy, cw, ch, style.SURFACE_HOVER, style.RADIUS_CONTROL * s)
    kit.icon('CLOSE', cx + 4.0 * s, cy + 4.0 * s, 14.0 * s, style.TEXT_MUTED, viewport)
    desde = str(info.get("desde") or "")[:16].replace("T", " ")
    linhas = [
        (tr("Usuário"), info.get("pessoa") or info.get("nome") or tr("—")),
        (tr("Conta"), info.get("titular") or tr("—")),
        (tr("Sessão desde"), desde or tr("—")),
    ]
    if aguardando and info.get("codigo"):
        linhas[2] = (tr("Código"), tr("Código {}: confirme no navegador que abriu").format(info["codigo"]))
    for (rotulo, valor), rect in zip(linhas, caixa.rows):
        kit.text_centered_y(rotulo, rect, rect[0], style.FONT_LABEL * s, style.TEXT_SUBTLE,
                            max_w=104.0 * s)
        kit.text_centered_y(str(valor), rect, rect[0] + 112.0 * s, style.FONT_LABEL * s,
                            style.TEXT, max_w=rect[2] - 112.0 * s)
        kit.polyline([(rect[0], rect[1]), (rect[0] + rect[2], rect[1])], style.BORDER, 1.0, viewport)
    botoes = (
        ('ACCOUNT_LOGIN', caixa.login, tr("Entrar com a conta CAFF Mob"), True),
        ('ACCOUNT_LOGOUT', caixa.logout, tr("Sair da conta"), False),
        ('ACCOUNT_OFFLINE_SELECTED', caixa.offline_selected, tr("Baixar categoria"), False),
        ('ACCOUNT_OFFLINE_ALL', caixa.offline_all, tr("Baixar todas"), False),
        ('ACCOUNT_CANCEL_DOWNLOADS', caixa.cancel_downloads, tr("Cancelar downloads"), False),
    )
    for chave, rect, rotulo, principal in botoes:
        if rect is None:
            continue
        bx, by, bw, bh = rect
        fundo = style.ACCENT if principal else (
            style.SURFACE_HOVER if hovered == chave else style.SURFACE_RAISED)
        kit.rect(bx, by, bw, bh, fundo, style.RADIUS_CONTROL * s)
        if not principal:
            kit.outline(bx, by, bw, bh, style.BORDER, viewport, style.RADIUS_CONTROL * s)
        largura_texto = kit.width_of(rotulo, style.FONT_LABEL * s)
        kit.text_centered_y(rotulo, rect, bx + max(6.0 * s, (bw - largura_texto) / 2.0),
                            style.FONT_LABEL * s, style.ACCENT_INK if principal else style.TEXT,
                            max_w=bw - 12.0 * s)


def _draw_max(context, region, state, mouse, viewport):
    s = _scale(context)
    lay = max_layout(context, context.area)
    x, y, w, h = lay.rect
    kit.shadow(x, y, w, h, style.RADIUS_PANEL * s, s)
    kit.rect(x, y, w, h, style.SURFACE, style.RADIUS_PANEL * s)
    kit.outline(x, y, w, h, style.BORDER, viewport, style.RADIUS_PANEL * s)
    _draw_header(lay, state, mouse, viewport, s)
    _draw_sidebar(lay, state, mouse, viewport, s)
    _draw_grid(region, lay, state, mouse, viewport, s)
    if state.detail_open:
        _draw_detail(region, lay, state, viewport, s)
    _draw_footer(lay, viewport, s)
    if getattr(state, 'account_open', False):
        _draw_account_box(lay, state, mouse, viewport, s)
    for i in range(3):                                   # alça de redimensionar
        kit.polyline([(x + w - (4 + 4 * i) * s, y + 3 * s), (x + w - 3 * s, y + (4 + 4 * i) * s)], style.TEXT_SUBTLE,
                     1.0, viewport)


def draw_panel():
    context = bpy.context
    area, region = context.area, context.region
    if area is None or area.type not in PANEL_AREAS or region is None or region.type != 'WINDOW':
        return
    state = getattr(context.window_manager, 'btm_library', None)
    if state is None:
        return
    from . import window as panel_window
    panel_window.reset_if_dead(context)
    # O MAX mora na janela própria; a viewport principal não repete o painel. Se a janela não abriu, o MAX
    # continua na viewport atual como fallback. A conferência está em window.draws_here, que converte o ponteiro:
    # area_ptr é StringProperty e as_pointer() é int — comparar direto deixava a guarda sempre verdadeira e a
    # janela do MAX abria só com a vista 3D, sem o painel.
    if not panel_window.draws_here(state, area):
        return
    style.aplicar_tema(getattr(state, 'theme', 'LIGHT'))
    mouse = _mouse['pos'] if _mouse['region'] == region.as_pointer() else (-1, -1)
    viewport = (region.width, region.height)
    try:
        if state.mode == 'MAX':
            _draw_max(context, region, state, mouse, viewport)
        else:
            _draw_column(context, region, state, mouse, viewport)
    finally:
        gpu.state.blend_set('NONE')


def tag_redraw(context):
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in PANEL_AREAS:
                area.tag_redraw()


# (063 RF-11; D-07) O timer só redesenha. Navegar pela Biblioteca não usa a rede: o catálogo é o local e as miniaturas
# vêm com ele; a conta entra ao aplicar ou soltar a textura (BUG-20261023-EIAR, RF01 e RF02).
def _remote_tick():
    from ..texture_library import downloads
    state = getattr(bpy.context.window_manager, 'btm_library', None)
    if state is not None and state.mode == 'MAX' and state.tab == 'TEXTURES' and downloads.summary() is not None:
        tag_redraw(bpy.context)                       # progresso dos downloads no rodapé
    return 0.4


def register():
    if not bpy.app.timers.is_registered(_remote_tick):
        bpy.app.timers.register(_remote_tick, first_interval=0.4, persistent=True)
    if _handle[0] is None:
        _handle[0] = bpy.types.SpaceView3D.draw_handler_add(draw_panel, (), 'WINDOW', 'POST_PIXEL')
    if _handle[1] is None:                                  # janela própria do MAX (Image Editor)
        _handle[1] = bpy.types.SpaceImageEditor.draw_handler_add(draw_panel, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    if bpy.app.timers.is_registered(_remote_tick):
        bpy.app.timers.unregister(_remote_tick)
    if _handle[0] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle[0], 'WINDOW')
        _handle[0] = None
    if _handle[1] is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle[1], 'WINDOW')
        _handle[1] = None
    _cache.clear()
    thumbs_gpu.free()
    thumbs_render.free()
    if _font['loaded'] and _font['title']:
        blf.unload(SORA_PATH)
    _font.update(title=0, loaded=False)
