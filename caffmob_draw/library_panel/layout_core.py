"""Layout do painel BIBLIOTECA CAFFMOB (feature 012, T015; D-14, D-30). Python puro.

Canto superior esquerdo da parte **visível** da viewport (`x_min`, `y_max` de `hb_gpu_draw.get_visible_window_bounds`:
o cabeçalho e a barra de ferramentas se sobrepõem à região e pegariam o clique); com o HUD ligado, à direita do botão
de navegação (`nav_right`).
Fechado: só o rótulo. Aberto: uma coluna de largura única abaixo dele, na ordem de `menu_items`. Retângulos como
(x, y, largura, altura) em pixels da região, com y de baixo para cima (como o desenho `POST_PIXEL`).
"""

from collections import namedtuple

from ..data.i18n import N_
from . import grid_core, style

Layout = namedtuple('Layout', 'label items')
TITLE = "BIBLIOTECA CAFFMOB"         # nome próprio, sem tradução (RNF de i18n)
MARGIN_X, MARGIN_Y, GAP = 8.0, 12.0, 8.0
ROW_HEIGHT, ROW_GAP, PAD_X = 24.0, 2.0, 12.0

CREATE_CABINET, CREATE_CATEGORY, CONVERT_GROUPS = 'CREATE_CABINET', 'CREATE_CATEGORY', 'CONVERT_GROUPS'
LABELS = {CREATE_CABINET: N_("Criar armário"), CREATE_CATEGORY: N_("Criar categoria"),
          CONVERT_GROUPS: N_("Converter grupos antigos")}


def menu_items(category_names, offer_groups=False):
    """[(chave, rótulo)]: (oferta dos grupos antigos), Criar armário, categorias, Criar categoria."""
    items = [(CONVERT_GROUPS, LABELS[CONVERT_GROUPS])] if offer_groups else []
    items.append((CREATE_CABINET, LABELS[CREATE_CABINET]))
    items += [("CAT:" + name, name) for name in category_names]
    items.append((CREATE_CATEGORY, LABELS[CREATE_CATEGORY]))
    return items


def category_of(key):
    return key[4:] if key and key.startswith("CAT:") else None


def panel_layout(x_min, y_max, scale, nav_right, is_open, items, text_width, with_maximize=False):
    """`x_min`, `y_max` = limites visíveis da região; `nav_right` = borda direita do botão de navegação do HUD (None
    sem o HUD); `text_width(texto)` em pixels. `with_maximize`: aberto, o rótulo reserva o botão de maximizar
    (feature 014, RN-09)."""
    s = float(scale)
    row_h, pad = ROW_HEIGHT * s, PAD_X * s
    x = (nav_right + GAP * s) if nav_right is not None else x_min + MARGIN_X * s
    top = y_max - MARGIN_Y * s
    label_w = (text_width(TITLE) + 2 * pad + style.LABEL_LOGO * s
               + (style.MAXIMIZE_W * s if (with_maximize and is_open) else 0.0))
    label = (x, top - row_h, label_w, row_h)
    if not is_open:
        return Layout(label, [])
    col_w = max([label_w] + [text_width(text) + 2 * pad for _key, text in items])
    rects = []
    y = top - row_h
    for key, _text in items:
        y -= row_h + ROW_GAP * s
        rects.append((key, (x, y, col_w, row_h)))
    return Layout((x, top - row_h, col_w, row_h), rects)


def _inside(px, py, rect):
    x, y, w, h = rect
    return x <= px <= x + w and y <= py <= y + h


def maximize_button(layout, scale):
    """Botão de maximizar no canto direito do rótulo do estado aberto (feature 014, design-direction.md)."""
    s = float(scale)
    x, y, w, h = layout.label
    size = 18.0 * s
    return (x + w - 6.0 * s - size, y + (h - size) / 2.0, size, size)


def hit(layout, px, py, maximize_scale=None):
    """'MAXIMIZE' (só com `maximize_scale` e o painel aberto), 'LABEL', a chave do item ou None."""
    if maximize_scale is not None and layout.items and _inside(px, py, maximize_button(layout, maximize_scale)):
        return 'MAXIMIZE'
    if _inside(px, py, layout.label):
        return 'LABEL'
    for key, rect in layout.items:
        if _inside(px, py, rect):
            return key
    return None


def bounds(layout):
    """Retângulo que envolve o painel inteiro (para o clique fora fechar)."""
    rects = [layout.label] + [rect for _key, rect in layout.items]
    x0 = min(r[0] for r in rects)
    y0 = min(r[1] for r in rects)
    x1 = max(r[0] + r[2] for r in rects)
    y1 = max(r[1] + r[3] for r in rects)
    return (x0, y0, x1 - x0, y1 - y0)


# ---------------------------------------------------------------------------------------------------------------------
# Retângulo maximizado (feature 014, T018; RN-08, RN-09, D-01, D-18)
# ---------------------------------------------------------------------------------------------------------------------

MaxLayout = namedtuple('MaxLayout', 'rect header logo title tabs search account buttons body sidebar grid footer compact')
BUTTON_KEYS = ('CLOSE', 'MINIMIZE', 'PIN', 'THEME')        # da direita para a esquerda no cabeçalho


def max_layout(rect, scale, text_width, tabs, account_label, footer=False):
    """Partes do retângulo maximizado: cabeçalho (ícone, título, abas, busca, conta, botões), coluna de filtros,
    grade e rodapé de download (opcional). `tabs` = [(chave, rótulo)]; medidas de `style` vezes a escala."""
    s = float(scale)
    x, y, w, h = rect
    head_h = style.HEADER_H * s
    hy = y + h - head_h
    header = (x, hy, w, head_h)
    logo = (x + style.SPACE_MD * s, hy + (head_h - style.LOGO * s) / 2.0, style.LOGO * s, style.LOGO * s)
    title_x = logo[0] + logo[2] + style.TITLE_GAP * s
    tab_x = x + style.TABS_X * s
    title = (title_x, hy, max(0.0, tab_x - title_x - style.SPACE_SM * s), head_h)
    tab_rects = []
    for key, label in tabs:
        tw = text_width(label)
        tab_rects.append((key, (tab_x, hy, tw, head_h)))
        tab_x += tw + style.TAB_GAP * s
    buttons = []
    bx = x + w - style.SPACE_MD * s - style.BUTTON * s
    by = hy + (head_h - style.BUTTON * s) / 2.0
    for key in BUTTON_KEYS:
        buttons.append((key, (bx, by, style.BUTTON * s, style.BUTTON * s)))
        bx -= style.BUTTON_STEP * s
    control_y = hy + (head_h - style.CONTROL_H * s) / 2.0
    account_right = buttons[-1][1][0] - style.SPACE_SM * s
    tabs_end = tab_rects[-1][1][0] + tab_rects[-1][1][2] if tab_rects else title[0] + title[2]
    room = account_right - tabs_end - 2 * style.SPACE_MD * s          # entre as abas e os botões
    account_w = text_width(account_label) + style.CHIP_PAD * s
    compact = room - account_w < style.SEARCH_MIN * s                  # sem espaço: a conta vira só o ponto
    if compact:
        account_w = style.CHIP_PAD * s
    account = (account_right - account_w, control_y, account_w, style.CONTROL_H * s)
    search_right = account[0] - style.SPACE_MD * s
    search_w = max(style.SEARCH_MIN * s, min(style.SEARCH_W * s, search_right - tabs_end - style.SPACE_MD * s))
    search = (search_right - search_w, control_y, search_w, style.CONTROL_H * s)
    foot_h = style.FOOTER_H * s if footer else 0.0
    body = (x, y + foot_h, w, h - head_h - foot_h)
    sidebar = (x, body[1], style.SIDEBAR_W * s, body[3])
    grid = grid_core.grid_area((x, y + foot_h, w, h - foot_h), scale)
    foot = (x, y, w, foot_h) if footer else None
    return MaxLayout(rect, header, logo, title, tab_rects, search, account, buttons, body, sidebar, grid, foot, compact)


def _touch(rect, px, py, scale):
    """Alvo de toque mínimo de 44 px (documento da Biblioteca), sem mudar o tamanho desenhado."""
    x, y, w, h = rect
    alvo = style.MIN_TOUCH * float(scale)
    if w >= alvo and h >= alvo:
        return _inside(px, py, rect)
    cx, cy = x + w / 2.0, y + h / 2.0
    return abs(px - cx) <= alvo / 2.0 and abs(py - cy) <= alvo / 2.0


def hit_max(layout, px, py, scale):
    """Parte do retângulo sob o ponto: borda ('LEFT', 'RIGHT', 'TOP', 'BOTTOM'), botão ('CLOSE', 'MINIMIZE', 'PIN'),
    'TAB:<chave>', 'SEARCH', 'ACCOUNT', 'HEADER', 'FOOTER', 'SIDEBAR', 'GRID', 'BODY' ou None (fora)."""
    region = grid_core.region_at(layout.rect, px, py, scale)
    if region is None:
        return None
    if region in ('LEFT', 'RIGHT', 'TOP', 'BOTTOM'):
        return region
    for key, rect in layout.buttons:
        if _touch(rect, px, py, scale):
            return key
    for key, rect in layout.tabs:
        if _touch(rect, px, py, scale):
            return 'TAB:' + key
    if _inside(px, py, layout.search):
        return 'SEARCH'
    if _inside(px, py, layout.account):
        return 'ACCOUNT'
    if _inside(px, py, layout.header):
        return 'HEADER'
    if layout.footer is not None and _inside(px, py, layout.footer):
        return 'FOOTER'
    if _inside(px, py, layout.sidebar):
        return 'SIDEBAR'
    if _inside(px, py, layout.grid):
        return 'GRID'
    return 'BODY'


def sidebar_rows(sidebar, tree, open_id, scale):
    """[(chave, retângulo, profundidade)] das linhas da coluna de filtros, de cima para baixo.

    `tree` = [(id, nome, contagem, [(id da coleção, nome, contagem)])]; só o fabricante `open_id` mostra as coleções
    (profundidade 1). Chaves 'MAN:<id>' e 'COL:<fabricante>/<coleção>'. Linhas que passariam do fundo ficam de fora.
    """
    s = float(scale)
    x, y, w, h = sidebar
    row = style.ROW_H * s
    top = y + h - style.CAPTION_H * s
    rows = []

    def add(key, depth):
        nonlocal top
        if top - row < y:
            return False
        top -= row
        rows.append((key, (x, top, w, row), depth))
        return True
    for man_id, _name, _count, collections in tree:
        if not add('MAN:' + man_id, 0):
            break
        if man_id == open_id:
            if not all(add('COL:{}/{}'.format(man_id, col_id), 1) for col_id, _cn, _n in collections):
                break
    return rows


def hit_rows(rows, px, py):
    for key, rect, _depth in rows:
        if _inside(px, py, rect):
            return key
    return None


# Controles de Aberturas e "Substituir pelo selecionado" na coluna lateral (feature 078, T027) ------------------------
REPLACE_SELECTED = 'REPLACE_SELECTED'
MODULO_RAPIDO = 'MODULO_RAPIDO'
IMPORTAR = 'IMPORTAR'
ADICIONAR_BIBLIOTECA = 'ADICIONAR_BIBLIOTECA'
MATERIAL_KEYS = ('madeira', 'aluminio', 'blindex')


def blocks_controls(sidebar, scale, mostrar_adicionar=False):
    """Retângulos `(replace_rect, [(chave_mat, rect), ...], [(chave_acao, rect), ...])` na base da coluna lateral da aba Blocos.

    As ações (Módulo Rápido, Importar modelo, Acrescentar à biblioteca) migraram do painel "Inserir"
    (excluído, decisão do Leonardo 2026-12-09): ficam empilhadas acima das pílulas de material, na
    mesma coluna. "Acrescentar à biblioteca" só aparece com a categoria "Objetos" aberta.
    """
    s = float(scale)
    x, y, w, _h = sidebar
    pad = style.SPACE_SM * s
    btn_h = 26.0 * s
    replace_rect = (x + pad, y + 16.0 * s, max(20.0, w - 2 * pad), btn_h)
    mat_y = replace_rect[1] + btn_h + 6.0 * s
    mat_h = 22.0 * s
    gap = 4.0 * s
    pill_w = max(10.0, (w - 2 * pad - 2 * gap) / 3.0)
    mats = []
    for i, key in enumerate(MATERIAL_KEYS):
        mx = x + pad + i * (pill_w + gap)
        mats.append(('MAT:' + key, (mx, mat_y, pill_w, mat_h)))
    acoes = []
    acao_y = mat_y + mat_h + 6.0 * s
    acao_h = 22.0 * s
    for chave in ((MODULO_RAPIDO, IMPORTAR, ADICIONAR_BIBLIOTECA) if mostrar_adicionar
                  else (MODULO_RAPIDO, IMPORTAR)):
        acoes.append((chave, (x + pad, acao_y, max(20.0, w - 2 * pad), acao_h)))
        acao_y += acao_h + gap
    return replace_rect, mats, acoes


def hit_blocks_controls(sidebar, px, py, scale, mostrar_adicionar=False):
    """'REPLACE_SELECTED', 'MAT:<material>', 'MODULO_RAPIDO', 'IMPORTAR', 'ADICIONAR_BIBLIOTECA' ou None."""
    replace_rect, mats, acoes = blocks_controls(sidebar, scale, mostrar_adicionar)
    if _inside(px, py, replace_rect):
        return REPLACE_SELECTED
    for key, rect in mats:
        if _inside(px, py, rect):
            return key
    for key, rect in acoes:
        if _inside(px, py, rect):
            return key
    return None


# Caixa de sessão da conta (129) --------------------------------------------------------------------------------------
# Clicar no chip da conta abre esta caixa — nunca entra nem sai direto. A caixa fica ancorada sob o
# chip, dentro do retângulo da Biblioteca, e só os botões dela executam entrar/sair/offline.
ACCOUNT_BOX_W = 340.0
ACCOUNT_BOX_H = 300.0
AccountBoxLayout = namedtuple(
    'AccountBoxLayout',
    'box close avatar status rows login logout offline_selected offline_all cancel_downloads')


def account_box_layout(layout, scale, signed_in=True, waiting=False, downloading=False):
    """Geometria da caixa de sessão sob o chip da conta do cabeçalho maximizado."""
    s = float(scale)
    x, y, w, h = layout.rect
    ax, ay, aw, _ah = layout.account
    largura = min(ACCOUNT_BOX_W * s, max(240.0 * s, w - 2.0 * style.SPACE_MD * s))
    altura_base = 284.0 if signed_in and not downloading else 252.0
    altura = min(altura_base * s, max(220.0 * s, h - style.HEADER_H * s - 2.0 * style.SPACE_MD * s))
    bx = min(max(x + style.SPACE_MD * s, ax + aw - largura), x + w - largura - style.SPACE_MD * s)
    by = max(y + style.SPACE_MD * s, ay - altura - style.SPACE_SM * s)
    box = (bx, by, largura, altura)
    pad = style.SPACE_LG * s
    close = (bx + largura - pad - 22.0 * s, by + altura - pad - 22.0 * s, 22.0 * s, 22.0 * s)
    avatar = (bx + pad, by + altura - pad - 44.0 * s, 44.0 * s, 44.0 * s)
    status = (bx + pad + 56.0 * s, avatar[1] + 2.0 * s, 104.0 * s, 20.0 * s)
    rows_top = avatar[1] - 18.0 * s
    row_h = 24.0 * s
    rows = [(bx + pad, rows_top - (i + 1) * row_h, largura - 2.0 * pad, row_h) for i in range(3)]
    botoes_y = by + pad
    login = logout = None
    if signed_in:
        logout = (bx + pad, botoes_y, largura - 2.0 * pad, 34.0 * s)
        botoes_y += 42.0 * s
    elif not waiting:
        login = (bx + pad, botoes_y, largura - 2.0 * pad, 34.0 * s)
        botoes_y += 42.0 * s
    offline_selected = offline_all = cancel_downloads = None
    if downloading:
        cancel_downloads = (bx + pad, botoes_y, largura - 2.0 * pad, 30.0 * s)
    elif signed_in:
        metade = (largura - 2.0 * pad - style.SPACE_SM * s) / 2.0
        offline_selected = (bx + pad, botoes_y, metade, 30.0 * s)
        offline_all = (bx + pad + metade + style.SPACE_SM * s, botoes_y, metade, 30.0 * s)
    return AccountBoxLayout(box, close, avatar, status, rows, login, logout,
                            offline_selected, offline_all, cancel_downloads)


def hit_account_box(box_layout, px, py):
    """Parte da caixa de sessão sob o ponto; None fora dela."""
    if box_layout is None or not _inside(px, py, box_layout.box):
        return None
    for key, rect in (('ACCOUNT_CLOSE', box_layout.close), ('ACCOUNT_LOGIN', box_layout.login),
                      ('ACCOUNT_LOGOUT', box_layout.logout),
                      ('ACCOUNT_OFFLINE_SELECTED', box_layout.offline_selected),
                      ('ACCOUNT_OFFLINE_ALL', box_layout.offline_all),
                      ('ACCOUNT_CANCEL_DOWNLOADS', box_layout.cancel_downloads)):
        if rect is not None and _inside(px, py, rect):
            return key
    return 'ACCOUNT_BOX'
