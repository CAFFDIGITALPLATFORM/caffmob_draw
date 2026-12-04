"""Grade e retângulo maximizado da BIBLIOTECA CAFFMOB (feature 014, T017; RN-08, RN-09, D-01, D-06, D-11).
Python puro.

Retângulos como (x, y, largura, altura) em pixels da região, com y de baixo para cima (desenho `POST_PIXEL`). As
medidas são em pixels de escala 1 e multiplicadas pela escala da interface (`scale`).

- Três estados (`next_mode`): MIN (só o rótulo), OPEN (coluna de categorias) e MAX (retângulo com a grade). Fixo, o
  MAX não fecha com clique fora nem com Esc.
- O retângulo fica dentro da região visível e fora dos retângulos proibidos (HUD, navegação, avisos), movendo-se
  para o lado livre mais próximo ou encolhendo até o mínimo (`clamp_rect`). O estado zerado do MAX escolhe o maior
  retângulo livre (`free_rect`) e abre nele no tamanho inicial: maximizar não cobre os botões nem perde a folga do
  arraste (T032).
- A grade preenche colunas pela largura, rola pela altura do conteúdo e devolve só as células visíveis.
"""

MIN_W, MIN_H = 560.0, 300.0           # cabe o cabeçalho com abas, busca mínima, conta compacta e botões
CELL_W, CELL_H = 140.0, 188.0            # miniatura de 140 px + nome em 2 linhas + estado (design-direction.md)
GAP = 8.0
PAD = 12.0
HEADER_H = 36.0                          # cabeçalho: título, abas, busca e botões
SIDEBAR_W = 180.0                        # coluna de fabricantes e coleções
EDGE = 6.0                               # faixa da borda que redimensiona
MARGIN = 12.0
STRIP = 56.0                             # faixa do painel que fica agarravel quando ele sai da viewport
INITIAL_W, INITIAL_H = 0.55, 0.7         # fração da região visível na primeira abertura

MIN, OPEN, MAX = 'MIN', 'OPEN', 'MAX'


def next_mode(mode, event, pinned):
    """Estado depois do evento: 'LABEL', 'MAXIMIZE', 'MINIMIZE', 'OUTSIDE' (clique fora) ou 'ESC'."""
    if event == 'MAXIMIZE':
        return MAX
    if event == 'MINIMIZE':
        return MIN
    if event == 'LABEL':
        return OPEN if mode == MIN else MIN
    if event in ('OUTSIDE', 'ESC'):
        return MAX if (mode == MAX and pinned) else MIN
    return mode


def _overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _fit(rect, bounds):
    """Move (sem encolher além dos limites) para dentro de `bounds`."""
    x, y, w, h = rect
    bx, by, bw, bh = bounds
    w, h = min(w, bw), min(h, bh)
    x = min(max(x, bx), bx + bw - w)
    y = min(max(y, by), by + bh - h)
    return (x, y, w, h)


def _inside(rect, bounds):
    bx, by, bw, bh = bounds
    return rect[0] >= bx - 1e-6 and rect[1] >= by - 1e-6 and rect[0] + rect[2] <= bx + bw + 1e-6 \
        and rect[1] + rect[3] <= by + bh + 1e-6


def clamp_rect(rect, bounds, forbidden, scale):
    """Retângulo dentro de `bounds`, com o tamanho mínimo, fora de `forbidden`."""
    s = float(scale)
    min_w, min_h, gap = MIN_W * s, MIN_H * s, GAP * s
    x, y, w, h = rect
    rect = _fit((x, y, max(w, min_w), max(h, min_h)), bounds)
    if not any(_overlap(rect, f) for f in forbidden):
        return rect
    for _round in range(2):                 # 1ª: só mover; 2ª: mover e encolher a altura até o mínimo
        best = None
        for f in forbidden:
            x, y, w, h = rect
            candidates = [(x, f[1] - gap - h, w, h), (x, f[1] + f[3] + gap, w, h),
                          (f[0] - gap - w, y, w, h), (f[0] + f[2] + gap, y, w, h)]
            if _round:
                below = f[1] - gap - bounds[1]
                above = bounds[1] + bounds[3] - (f[1] + f[3] + gap)
                if below >= min_h:
                    candidates.append((x, bounds[1], w, min(h, below)))
                if above >= min_h:
                    candidates.append((x, f[1] + f[3] + gap, w, min(h, above)))
            for cand in candidates:
                cand = _fit(cand, bounds)
                if not _inside(cand, bounds) or any(_overlap(cand, g) for g in forbidden):
                    continue
                cost = abs(cand[0] - rect[0]) + abs(cand[1] - rect[1]) + (rect[3] - cand[3]) * 2
                if best is None or cost < best[0]:
                    best = (cost, cand)
        if best is not None:
            return best[1]
    return rect                              # sem lugar livre: fica onde dá (região menor que o HUD)


def _subtrair(intervalos, inicio, fim):
    """Intervalos de `intervalos` sem a faixa `[inicio, fim]`."""
    livres = []
    for y0, y1 in intervalos:
        if fim <= y0 or inicio >= y1:
            livres.append((y0, y1))
            continue
        if inicio > y0:
            livres.append((y0, inicio))
        if fim < y1:
            livres.append((fim, y1))
    return livres


def free_rect(bounds, forbidden, scale):
    """Maior retângulo livre dentro de `bounds`, fora de `forbidden`, ou None se nada couber no mínimo.

    O MAX usa este retângulo como área para abrir o painel sem cobrir o HUD (T032). As bordas do resultado encostam
    em `bounds` ou na borda de um retângulo proibido; por isso bastam as colunas dessas bordas: para cada par, os
    obstáculos que atravessam a faixa definem as alturas livres.
    """
    s = float(scale)
    bx, by, bw, bh = (float(valor) for valor in bounds)
    margem = MARGIN * s
    x0, y0 = bx + margem, by + margem
    x1, y1 = bx + bw - margem, by + bh - margem
    min_w, min_h = MIN_W * s, MIN_H * s
    if x1 - x0 < min_w or y1 - y0 < min_h:       # região pequena: usa a área inteira e deixa o mínimo para o clamp
        x0, y0, x1, y1 = bx, by, bx + bw, by + bh
    if x1 - x0 <= 0 or y1 - y0 <= 0:
        return None
    gap = GAP * s
    blocos = []
    for fx, fy, fw, fh in forbidden:
        if float(fw) <= 0.0 or float(fh) <= 0.0:
            continue
        ax0, ay0 = max(float(fx) - gap, x0), max(float(fy) - gap, y0)
        ax1, ay1 = min(float(fx) + float(fw) + gap, x1), min(float(fy) + float(fh) + gap, y1)
        if ax1 - ax0 > 1e-9 and ay1 - ay0 > 1e-9:
            blocos.append((ax0, ay0, ax1, ay1))
    colunas = sorted({x0, x1} | {b[0] for b in blocos} | {b[2] for b in blocos})
    melhor = None
    for indice, esquerda in enumerate(colunas):
        for direita in colunas[indice + 1:]:
            largura = direita - esquerda
            if largura < min_w - 1e-9:
                continue
            livres = [(y0, y1)]
            for ax0, ay0, ax1, ay1 in blocos:
                if ax1 > esquerda + 1e-9 and ax0 < direita - 1e-9:
                    livres = _subtrair(livres, ay0, ay1)
                    if not livres:
                        break
            for baixo, cima in livres:
                altura = cima - baixo
                if altura < min_h - 1e-9:
                    continue
                if melhor is None or largura * altura > melhor[2] * melhor[3]:
                    melhor = (esquerda, baixo, largura, altura)
    return melhor


def initial_rect(bounds, scale):
    s = float(scale)
    bx, by, bw, bh = bounds
    w, h = max(MIN_W * s, bw * INITIAL_W), max(MIN_H * s, bh * INITIAL_H)
    return _fit((bx + MARGIN * s, by + bh - MARGIN * s - h, w, h), bounds)


def soltar(rect, bounds, scale):
    """Retângulo que pode sair de `bounds`, mantendo uma faixa agarraveis dentro da vista.

    O arraste do painel MAX pode levar o painel para fora da viewport (outra tela, fora dos painéis do Blender); só
    uma faixa do cabeçalho precisa ficar visível para o usuário conseguir agarrá-lo de volta.
    """
    bx, by, bw, bh = bounds
    x, y, w, h = rect
    faixa = STRIP * float(scale)
    x = min(max(x, bx - w + faixa), bx + bw - faixa)
    y = min(max(y, by - h + faixa), by + bh - faixa)
    return (x, y, w, h)


def move(rect, dx, dy, bounds, forbidden, scale, livre=False):
    """Move o retângulo; `livre=True` deixa sair de `bounds` (só a faixa do cabeçalho fica presa à vista)."""
    x, y, w, h = rect
    if livre:
        return soltar((x + dx, y + dy, w, h), bounds, scale)
    return clamp_rect((x + dx, y + dy, w, h), bounds, forbidden, scale)


def resize(rect, edge, dx, dy, bounds, forbidden, scale):
    """Arrasta a borda `edge` ('LEFT', 'RIGHT', 'TOP', 'BOTTOM'); a borda oposta fica parada."""
    s = float(scale)
    min_w, min_h = MIN_W * s, MIN_H * s
    x, y, w, h = rect
    if edge == 'RIGHT':
        w = max(min_w, w + dx)
    elif edge == 'LEFT':
        right = x + w
        w = max(min_w, w - dx)
        x = right - w
    elif edge == 'TOP':
        h = max(min_h, h + dy)
    elif edge == 'BOTTOM':
        top = y + h
        h = max(min_h, h - dy)
        y = top - h
    return clamp_rect((x, y, w, h), bounds, forbidden, scale)


def region_at(rect, px, py, scale):
    """'LEFT', 'RIGHT', 'TOP', 'BOTTOM' (bordas), 'HEADER', 'BODY' ou None (fora)."""
    s = float(scale)
    x, y, w, h = rect
    if not (x <= px <= x + w and y <= py <= y + h):
        return None
    edge = EDGE * s
    if px <= x + edge:
        return 'LEFT'
    if px >= x + w - edge:
        return 'RIGHT'
    if py <= y + edge:
        return 'BOTTOM'
    if py >= y + h - edge:
        return 'TOP'
    if py >= y + h - HEADER_H * s:
        return 'HEADER'
    return 'BODY'


def grid_area(rect, scale, sidebar=True):
    """Área da grade dentro do retângulo (sem o cabeçalho, a coluna de filtros e o respiro)."""
    s = float(scale)
    x, y, w, h = rect
    left = x + PAD * s + (SIDEBAR_W * s if sidebar else 0.0)
    return (left, y + PAD * s, max(0.0, x + w - PAD * s - left), max(0.0, h - HEADER_H * s - 2 * PAD * s))


def columns(width, scale, fixed=0):
    """Colunas da grade; `fixed` força a grade 2×3 dos modelos da Biblioteca (documento), 0 calcula pela largura."""
    if fixed:
        return max(1, int(fixed))
    s = float(scale)
    return max(1, int((width + GAP * s) // ((CELL_W + GAP) * s)))


def content_height(width, count, scale, fixed=0):
    s = float(scale)
    rows = -(-count // columns(width, scale, fixed)) if count else 0
    return max(0.0, rows * (CELL_H + GAP) * s - GAP * s)


def clamp_scroll(scroll, content, view):
    return min(max(0.0, float(scroll)), max(0.0, float(content) - float(view)))


def visible_cells(area, count, scale, scroll, fixed=0):
    """[(índice, (x, y, w, h))] das células que aparecem na área, de cima para baixo, rolada por `scroll` px."""
    s = float(scale)
    ax, ay, aw, ah = area
    cols = columns(aw, scale, fixed)
    cw, ch, gap = CELL_W * s, CELL_H * s, GAP * s
    step = ch + gap
    top = ay + ah
    cells = []
    row = int(max(0.0, scroll) // step)      # primeira linha que ainda aparece no topo
    while row * cols < count:
        y_top = top - row * step + scroll
        if y_top <= ay:                       # a linha começa abaixo da área: acabou
            break
        for col in range(cols):
            index = row * cols + col
            if index >= count:
                break
            cells.append((index, (ax + col * (cw + gap), y_top - ch, cw, ch)))
        row += 1
    return cells


def hit_cell(cells, px, py):
    for index, (x, y, w, h) in cells:
        if x <= px <= x + w and y <= py <= y + h:
            return index
    return None
