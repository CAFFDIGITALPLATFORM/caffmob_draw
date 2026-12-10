"""Modelos prontos CAFFMob (feature 012, T057; feature 078, T020; D-10, D-16, RN-15). Python puro.

O catálogo é dado (`data/library_models.json`), para crescer sem mudar código (princípio III):
- `models`: os 5 modelos clássicos da linha;
- `presets`: balcões adicionais, gaveteiros (`drawers > 0`) e armários de canto (`corner_kind` `'L'` ou `'OBLIQUE'`,
  `right_width_mm`);
- `openings`: os 30 modelos paramétricos de portas (`DOOR`, 5 giro + 5 correr) e janelas (`WINDOW`, 20 modelos nas 4
  famílias de folha).
"""

import json
import math
from collections import namedtuple
from pathlib import Path

from ..caffmob.v2 import contrato as v2_contrato
from ..data.dimension_schema import LINE_CODES
from ..data.i18n import tr

Model = namedtuple(
    'Model',
    'id label cabinet_type width_mm door_swing shelves structure_id '
    'drawers corner_kind right_width_mm kind opening_model default_material height_mm sill_mm category '
    'environments corner_side testa_mm depth_mm',
    defaults=("", 0, 'NONE', 0, 'MODULE', "", "", 0, 0, "", (), 'ESQ', 0, 0),
)
CABINET_TYPES = ('BASE', 'WALL', 'TALL')
DOOR_SWINGS = ('NONE', 'LEFT', 'RIGHT', 'DOUBLE', 'FLIP', 'SLIDE', 'BIFOLD')
CORNER_KINDS = ('NONE', 'L', 'OBLIQUE', 'CR', 'CONCAVO', 'CURVO')
OPENING_KINDS = ('DOOR', 'WINDOW')
OPENING_CATEGORIES = (
    'portas_giro',
    'portas_correr',
    'janelas_correr',
    'janelas_abrir',
    'janelas_basculantes',
    'janelas_fixas',
)
CATALOG = Path(__file__).resolve().parents[1] / "data" / "library_models.json"


def _parse_cabinet_item(item, warnings):
    if not isinstance(item, dict) or not item.get('id'):
        warnings.append(tr("Modelo sem identificador ignorado"))
        return None
    if item.get('cabinet_type') not in CABINET_TYPES:
        warnings.append(tr("Modelo {}: tipo desconhecido").format(item['id']))
        return None
    swing = item.get('door_swing') or 'NONE'          # null = ausente (F-06)
    if swing not in DOOR_SWINGS:
        warnings.append(tr("Modelo {}: frente desconhecida").format(item['id']))
        return None
    corner_kind = str(item.get('corner_kind') or 'NONE')
    if corner_kind not in CORNER_KINDS:
        warnings.append(tr("Modelo {}: canto desconhecido").format(item['id']))
        return None
    # Lado do canto (032, Pacote E): 'ESQ' ou 'DIR'; sem ele, o canto nasce à esquerda.
    corner_side = str(item.get('corner_side') or 'ESQ').upper()
    if corner_side not in ('ESQ', 'DIR'):
        warnings.append(tr("Modelo {}: lado do canto desconhecido").format(item['id']))
        return None
    width = _count(item, 'width_mm', warnings)
    shelves = _count(item, 'shelves', warnings)
    drawers = _count(item, 'drawers', warnings)
    right_width = _count(item, 'right_width_mm', warnings)
    # Altura por modelo (032, Pacote E): 0 = altura do Padrão de Dimensões, como antes.
    height = _count(item, 'height_mm', warnings)
    testa = _count(item, 'testa_mm', warnings)
    structure_id = str(item.get('structure_id') or "")      # feature 015 (D-16): vazio = equivalência
    if structure_id and not _known_structure(structure_id):
        warnings.append(tr("Modelo {}: estrutura desconhecida").format(item['id']))
        return None
    environments = item.get('environments')                 # 032: acervo por ambiente (vazio = todos)
    if environments is None:
        envs = ()
    elif (not isinstance(environments, list)
          or any(not isinstance(code, str) or code not in LINE_CODES for code in environments)):
        warnings.append(tr("Modelo {}: ambiente desconhecido").format(item['id']))
        return None
    else:
        envs = tuple(environments)
    # Profundidade por modelo (127): 0 = a do Padrão de Dimensões, como antes; o curvo precisa dela
    # (profundidade = largura = raio).
    depth = _count(item, 'depth_mm', warnings)
    return Model(
        str(item['id']),
        str(item.get('label') or item['id']),
        item['cabinet_type'],
        width,
        swing,
        shelves,
        structure_id,
        drawers,
        corner_kind,
        right_width,
        'MODULE',
        "",
        "",
        height,
        0,
        "",
        envs,
        corner_side,
        testa,
        depth,
    )


def _parse_opening_item(item, warnings):
    if not isinstance(item, dict) or not item.get('id'):
        warnings.append(tr("Modelo sem identificador ignorado"))
        return None
    kind = item.get('kind')
    if kind not in OPENING_KINDS:
        warnings.append(tr("Modelo {}: tipo desconhecido").format(item['id']))
        return None
    opening_model = str(item.get('opening_model') or item['id'])
    valid_models = v2_contrato.MODELOS_DE_PORTA if kind == 'DOOR' else v2_contrato.MODELOS_DE_JANELA
    if opening_model not in valid_models:
        warnings.append(tr("Modelo {}: modelo de abertura desconhecido").format(item['id']))
        return None
    default_mat = str(item.get('default_material') or v2_contrato.PADRAO_ABERTURA[kind]['material'])
    if default_mat not in v2_contrato.MATERIAIS_DE_ABERTURA:
        warnings.append(tr("Modelo {}: material desconhecido").format(item['id']))
        return None
    width = _count(item, 'width_mm', warnings) or (800 if kind == 'DOOR' else 1200)
    height = _count(item, 'height_mm', warnings) or (2100 if kind == 'DOOR' else 1200)
    sill = _count(item, 'sill_mm', warnings)
    category = str(item.get('category') or ('portas_giro' if kind == 'DOOR' else 'janelas_correr'))
    return Model(
        str(item['id']),
        str(item.get('label') or item['id']),
        'BASE',
        width,
        'NONE',
        0,
        "",
        0,
        'NONE',
        0,
        kind,
        opening_model,
        default_mat,
        height,
        sill,
        category,
    )


def parse(text):
    """(modelos válidos, avisos). Item inválido é pulado com aviso."""
    try:
        data = json.loads(text)
    except ValueError:
        return [], [tr("Catálogo de modelos inválido")]
    models, warnings = [], []
    for item in data.get('models', []) if isinstance(data, dict) else []:
        if isinstance(item, dict) and item.get('kind') in OPENING_KINDS:
            parsed = _parse_opening_item(item, warnings)
        else:
            parsed = _parse_cabinet_item(item, warnings)
        if parsed is not None:
            models.append(parsed)
    return models, warnings


def parse_all(text):
    """(móveis, aberturas, avisos) lendo `models`, `presets` e `openings` do catálogo."""
    try:
        data = json.loads(text)
    except ValueError:
        return [], [], [tr("Catálogo de modelos inválido")]
    if not isinstance(data, dict):
        return [], [], [tr("Catálogo de modelos inválido")]
    cabinets, openings, warnings = [], [], []
    for key in ('models', 'presets'):
        for item in data.get(key, []):
            if isinstance(item, dict) and item.get('kind') in OPENING_KINDS:
                parsed = _parse_opening_item(item, warnings)
                if parsed is not None:
                    openings.append(parsed)
            else:
                parsed = _parse_cabinet_item(item, warnings)
                if parsed is not None:
                    cabinets.append(parsed)
    for item in data.get('openings', []):
        parsed = _parse_opening_item(item, warnings)
        if parsed is not None:
            openings.append(parsed)
    return cabinets, openings, warnings


def in_environment(model, line):
    """O modelo aparece no ambiente `line`? Sem `environments` no catálogo, aparece em todos."""
    return not model.environments or not line or line in model.environments


def by_environment(models, line):
    """Modelos disponíveis no ambiente `line` (vazio = catálogo inteiro)."""
    return [model for model in models if in_environment(model, line)]


def _known_structure(structure_id):
    from ..cabinet_editor import structures_core
    return structures_core.get(structure_id) is not None


def model_structure(model, line):
    """Estrutura de caixa do modelo: a do catálogo ou, sem ela, a equivalente pela linha e pelo tipo (RN-22)."""
    if model.structure_id:
        return model.structure_id
    from ..cabinet_editor import structures_core
    return structures_core.load().legacy_structure(line, model.cabinet_type) or ""


def _count(item, key, warnings):
    """Inteiro ≥ 0; valor não numérico vale 0, com aviso, e o catálogo continua (EC-07)."""
    try:
        return max(0, int(item.get(key) or 0))
    except (TypeError, ValueError):
        warnings.append(tr("Modelo {}: {} não numérico ignorado").format(item['id'], key))
        return 0


def load_default():
    try:
        return parse(CATALOG.read_text(encoding='utf-8'))
    except OSError:
        return [], [tr("Catálogo de modelos não encontrado")]


def load_presets():
    """(presets de armários adicionais: balcões, gaveteiros e cantos, avisos)."""
    try:
        data = json.loads(CATALOG.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return [], [tr("Catálogo de modelos não encontrado")]
    presets, warnings = [], []
    for item in data.get('presets', []) if isinstance(data, dict) else []:
        parsed = _parse_cabinet_item(item, warnings)
        if parsed is not None:
            presets.append(parsed)
    return presets, warnings


def load_all_cabinets():
    """Todos os modelos de armário (`models` + `presets`)."""
    models, w1 = load_default()
    presets, w2 = load_presets()
    return models + presets, w1 + w2


def load_openings(kind=None, category=None):
    """(modelos de aberturas, avisos), opcionalmente filtrados por `kind` ('DOOR'|'WINDOW') ou `category`."""
    try:
        _cabs, openings, warnings = parse_all(CATALOG.read_text(encoding='utf-8'))
    except OSError:
        return [], [tr("Catálogo de modelos não encontrado")]
    if kind is not None:
        openings = [o for o in openings if o.kind == kind]
    if category is not None:
        openings = [o for o in openings if o.category == category]
    return openings, warnings


def load_all():
    """(todos os modelos de móveis e aberturas, avisos)."""
    try:
        cabs, openings, warnings = parse_all(CATALOG.read_text(encoding='utf-8'))
        return cabs + openings, warnings
    except OSError:
        return [], [tr("Catálogo de modelos não encontrado")]


def find(models, model_id):
    return next((m for m in models if m.id == model_id), None)


def find_any(model_id):
    """Busca `model_id` entre todos os móveis (`models` + `presets`) e aberturas (`openings`)."""
    all_items, _warnings = load_all()
    return find(all_items, model_id)


# Miniatura do modelo pronto na grade (BUG-20261014-RWU2 + feature 078) ----------------------------------------------
THUMB_REF_MM = 2400.0                 # altura de referência: todos os modelos na mesma escala
THUMB_PAD = 0.08                      # respiro da caixa, em fração do lado
PLINTH_MM, DOOR_GAP_MM = 100.0, 12.0
DOOR_COUNT = {'LEFT': 1, 'RIGHT': 1, 'DOUBLE': 2, 'FLIP': 1, 'SLIDE': 2, 'BIFOLD': 2}


def opening_thumb_shapes(opening_model, width_mm, height_mm, sill_mm, box):
    """Frente vetorial de uma porta ou janela na caixa `box` (x, y, w, h; y para cima), em escala comum."""
    bx, by, bw, bh = box
    pad = min(bw, bh) * THUMB_PAD
    width = max(1.0, float(width_mm))
    height = max(1.0, float(height_mm))
    sill = max(0.0, float(sill_mm))
    scale = (bh - 2 * pad) / max(THUMB_REF_MM, sill + height)
    scale = min(scale, (bw - 2 * pad) / width)
    floor_y = by + pad
    cw, ch = width * scale, height * scale
    cx = bx + (bw - cw) / 2.0
    cy = floor_y + sill * scale
    carcass = (cx, cy, cw, ch)
    gap = max(1.5, 25.0 * scale)
    ix, iy, iw, ih = cx + gap, cy + gap, max(2.0, cw - 2 * gap), max(2.0, ih_raw := ch - 2 * gap)

    doors = []
    handles = []
    shelves = []
    model = str(opening_model or "")

    # Bandeira superior (transom)
    if "bandeira" in model:
        bh_band = ih * 0.24
        doors.append((ix, iy + ih - bh_band, iw, bh_band))
        shelves.append(iy + ih - bh_band)
        ih = ih - bh_band - gap * 0.5
    elif "maximar_fixo" in model:
        bh_fix = ih * 0.32
        doors.append((ix, iy, iw, bh_fix))
        shelves.append(iy + bh_fix)
        iy = iy + bh_fix + gap * 0.5
        ih = ih - bh_fix - gap * 0.5

    # Número de folhas / colunas
    if any(k in model for k in ("_4f",)):
        cols = 4
    elif any(k in model for k in ("_3f", "_bay")):
        cols = 3
    elif any(k in model for k in ("_2f", "_dupla", "_panoramica", "_camarao", "abrir_veneziana", "correr_veneziana", "abrir_bandeira", "correr_bandeira")):
        cols = 2
    else:
        cols = 1

    leaf_gap = max(1.0, gap * 0.45)
    lw = (iw - leaf_gap * (cols - 1)) / cols
    for i in range(cols):
        lx = ix + i * (lw + leaf_gap)
        doors.append((lx, iy, lw, ih))

    # Detalhes internos por modelo (frisos, almofadas, visor, veneziana, vitrô, maxim-ar 2m)
    if "frisada" in model:
        for r in range(1, 5):
            shelves.append(iy + ih * r / 5.0)
    elif "almofadada" in model:
        pad_x, pad_y = lw * 0.18, ih * 0.10
        doors.append((ix + pad_x, iy + pad_y, lw - 2 * pad_x, ih * 0.34))
        doors.append((ix + pad_x, iy + ih * 0.54, lw - 2 * pad_x, ih * 0.34))
    elif "visor" in model:
        vw = lw * 0.28
        doors.append((ix + lw * 0.58, iy + ih * 0.16, vw, ih * 0.68))
    elif "veneziana" in model:
        for r in range(1, 7):
            shelves.append(iy + ih * r / 7.0)
    elif "vitro" in model:
        for r in range(1, 4):
            shelves.append(iy + ih * r / 4.0)
        doors.append((ix + iw / 2.0 - leaf_gap * 0.5, iy, leaf_gap, ih))
    elif "maximar_2m" in model:
        shelves.append(iy + ih * 0.5)
    elif "basculante" in model:
        for r in range(1, 4):
            shelves.append(iy + ih * r / 4.0)
    elif "aparente" in model:
        # Trilho superior aparente
        shelves.append(cy + ch + max(2.0, 40.0 * scale))

    # Puxadores / maçanetas
    hy = iy + ih * 0.48
    if model.startswith("porta_"):
        if cols == 1:
            handles.append((ix + lw * 0.84, hy))
        else:
            handles.append((ix + lw * 0.88, hy))
            handles.append((ix + lw + leaf_gap + lw * 0.12, hy))
    else:
        handles.append((ix + iw * 0.5, iy + ih * (0.15 if "maximar" in model else 0.5)))

    return {
        "scale": scale,
        "floor": (bx + pad * 0.5, floor_y, bx + bw - pad * 0.5),
        "plinth": None,
        "carcass": carcass,
        "doors": doors,
        "handles": handles,
        "shelves": shelves,
    }


def thumb_shapes(cabinet_type, width_mm, height_mm, z_mm, door_swing, shelves, box,
                 *, drawers=0, corner_kind='NONE', right_width_mm=0, kind='MODULE', opening_model=""):
    """Frente do módulo (ou abertura) desenhada na caixa `box` (x, y, w, h; y para cima), em escala comum.

    Devolve dict com `scale` (px por mm), `floor` (x0, y, x1), `plinth` (retângulo ou None), `carcass`, `doors`
    (retângulos), `handles` ((x, y) de cada puxador) e `shelves` (y das prateleiras). Quando `drawers=0`,
    `corner_kind='NONE'` e `kind='MODULE'`, o retorno é idêntico ao da feature 014 (BUG-20261014-RWU2).
    """
    if kind in OPENING_KINDS or opening_model:
        return opening_thumb_shapes(opening_model or kind, width_mm, height_mm, z_mm, box)

    bx, by, bw, bh = box
    pad = min(bw, bh) * THUMB_PAD
    eff_width = float(width_mm) + (float(right_width_mm) * 0.35
                                   if corner_kind in ('L', 'OBLIQUE', 'CONCAVO') else 0.0)
    width, height, z = max(1.0, eff_width), max(1.0, float(height_mm)), max(0.0, float(z_mm))
    scale = (bh - 2 * pad) / max(THUMB_REF_MM, z + height)
    scale = min(scale, (bw - 2 * pad) / width)                 # largo demais: encolhe para caber
    floor_y = by + pad
    cw, ch = width * scale, height * scale
    cx = bx + (bw - cw) / 2.0
    cy = floor_y + (z * scale if cabinet_type == 'WALL' else 0.0)
    carcass = (cx, cy, cw, ch)
    plinth = None
    front_y = cy
    if cabinet_type != 'WALL':
        ph = min(PLINTH_MM * scale, ch * 0.2)
        inset = cw * 0.04
        plinth = (cx + inset, cy, cw - 2 * inset, ph)
        front_y = cy + ph
    front_h = cy + ch - front_y
    gap = DOOR_GAP_MM * scale
    doors, handles = [], []

    drawer_count = max(0, int(drawers))
    if drawer_count > 0:
        dh = (front_h - gap * (drawer_count + 1)) / drawer_count
        dw = cw - 2 * gap
        for i in range(drawer_count):
            dy = front_y + gap + i * (dh + gap)
            doors.append((cx + gap, dy, dw, dh))
            handles.append((cx + cw / 2.0, dy + dh * 0.55))
    else:
        count = DOOR_COUNT.get(door_swing, 0)
        if count:
            dw = (cw - gap * (count + 1)) / count
            for i in range(count):
                doors.append((cx + gap + i * (dw + gap), front_y + gap, dw, front_h - 2 * gap))
            hy = {'BASE': front_y + front_h * 0.82, 'WALL': front_y + front_h * 0.18}.get(
                cabinet_type, front_y + front_h * 0.5
            )
            if door_swing == 'FLIP':
                handles.append((cx + cw / 2.0, front_y + gap * 2))
            elif door_swing == 'LEFT':
                handles.append((doors[0][0] + doors[0][2] * 0.85, hy))
            elif door_swing == 'RIGHT':
                handles.append((doors[0][0] + doors[0][2] * 0.15, hy))
            else:
                handles += [(doors[0][0] + doors[0][2] * 0.85, hy), (doors[1][0] + doors[1][2] * 0.15, hy)]

    if door_swing == 'SLIDE' and drawer_count == 0 and len(doors) >= 2:
        # Folhas sobrepostas: a segunda folha avança sobre a primeira.
        x1, y1, w1, h1 = doors[1]
        doors[1] = (x1 - w1 * 0.35, y1, w1, h1)
    elif door_swing == 'BIFOLD' and drawer_count == 0 and len(doors) >= 2:
        # Vinco da articulação no meio de cada folha.
        for porta in list(doors[:2]):
            doors.append((porta[0] + porta[2] / 2.0 - max(1.0, gap * 0.4), porta[1],
                          max(2.0, gap * 0.8), porta[3]))

    if corner_kind == 'CR' and drawer_count == 0:
        # Vão cego (032, Pacote E): painel fixo na zona cega e as folhas só na zona aberta. A miniatura desenha
        # o cego à esquerda (lado padrão ESQ); o lado DIR espelha no 3D, não no desenho.
        cego_w = cw * (min(0.9, float(right_width_mm) / max(1.0, float(width_mm)))
                       if right_width_mm else 0.35)
        count = DOOR_COUNT.get(door_swing, 0)
        abertas = []
        if count:
            zona = cw - cego_w
            dw = (zona - gap * (count + 1)) / count
            for i in range(count):
                abertas.append((cx + cego_w + gap + i * (dw + gap), front_y + gap, dw, front_h - 2 * gap))
        doors[:] = [(cx + gap, front_y + gap, max(2.0, cego_w - 2 * gap), front_h - 2 * gap)] + abertas
        hy = {'BASE': front_y + front_h * 0.82, 'WALL': front_y + front_h * 0.18}.get(
            cabinet_type, front_y + front_h * 0.5)
        handles = []
        if count == 1 and abertas:
            handles.append((abertas[0][0] + abertas[0][2] * 0.85, hy))
        elif count >= 2 and len(abertas) >= 2:
            handles += [(abertas[0][0] + abertas[0][2] * 0.85, hy),
                        (abertas[1][0] + abertas[1][2] * 0.15, hy)]

    if corner_kind == 'L':
        # Marca vertical da quina interna em L
        fold_x = cx + cw * 0.52
        doors.append((fold_x - max(1.0, gap * 0.4), front_y + gap, max(2.0, gap * 0.8), front_h - 2 * gap))
    elif corner_kind == 'OBLIQUE':
        # Chanfro central do canto oblíquo
        chamfer_w = cw * 0.46
        doors.append((cx + (cw - chamfer_w) / 2.0, front_y + gap * 1.5, chamfer_w, front_h - 3 * gap))
    elif corner_kind == 'CONCAVO':
        # Arco reentrante do canto côncavo: mesma marca do L, mas curva (esboço; a curva real está no 3D).
        fold_x = cx + cw * 0.52
        doors.append((fold_x - max(1.0, gap * 0.4), front_y + gap, max(2.0, gap * 0.8), front_h - 2 * gap))

    rows = max(0, int(shelves))
    shelf_ys = [front_y + front_h * (i + 1) / (rows + 1) for i in range(rows)]
    return {"scale": scale, "floor": (bx + pad * 0.5, floor_y, bx + bw - pad * 0.5), "plinth": plinth,
            "carcass": carcass, "doors": doors, "handles": handles, "shelves": shelf_ys}


# Símbolo 2D de planta do item técnico (galeria, categoria "Técnico") -----------------------------------------------
def technical_thumb_shapes(tipo, box):
    """Símbolo 2D de planta do item técnico `tipo` na caixa `box` (x, y, w, h; y para cima).

    Devolve dict com `rects` (contornos (x, y, w, h)), `filled` (retângulos cheios), `circles` (contornos
    (cx, cy, r)), `dots` (círculos cheios (cx, cy, r)) e `lines` (polilinhas, lista de pontos). Todo tipo devolve
    ao menos uma forma, toda dentro da caixa.

    Desenho no padrão da NBR 5444/1989 (círculo = ponto de luz, interruptor e dispositivo no teto; triângulo
    equilátero = tomadas; quadrado = elemento no piso; ponto de luz maior que o interruptor) e da NBR 14100
    (incêndio: detector, sprinkler e acionador manual); grelhas e difusores como retângulos com lamelas e o
    ventilador de teto como círculo com pás, no uso corrente de planta baixa.
    """
    bx, by, bw, bh = box
    u = min(bw, bh)
    cx, cy = bx + bw / 2.0, by + bh / 2.0
    r = u * 0.30
    rects, filled, circles, dots, lines = [], [], [], [], []

    def triangulo(x, y, s):
        """Triângulo equilátero (NBR 5444: tomada), fechado, centrado em (x, y) e de lado ~s."""
        return [(x, y + s * 0.58), (x - s * 0.55, y - s * 0.42), (x + s * 0.55, y - s * 0.42), (x, y + s * 0.58)]

    def grelha(x, y, w, h, lamelas):
        """Retângulo com lamelas horizontais."""
        rects.append((x - w / 2.0, y - h / 2.0, w, h))
        for i in range(1, lamelas + 1):
            ly = y - h / 2.0 + h * i / (lamelas + 1)
            lines.append([(x - w / 2.0 + u * 0.03, ly), (x + w / 2.0 - u * 0.03, ly)])

    def cruz(x, y, raio):
        """X dentro do círculo (ponto de luz embutido)."""
        d = raio * 0.7
        lines.append([(x - d, y - d), (x + d, y + d)])
        lines.append([(x - d, y + d), (x + d, y - d)])

    def pas(x, y, raio, n=4, giro=0.0):
        """Pás do ventilador: n raios a partir do centro."""
        for i in range(n):
            a = giro + 2.0 * math.pi * i / n
            lines.append([(x, y), (x + raio * math.cos(a), y + raio * math.sin(a))])

    tipo = str(tipo or "")
    if tipo in ('OUTLET_STANDARD', 'OUTLET_DOUBLE', 'OUTLET_GFCI', 'CABLE_OUTLET'):
        if tipo == 'OUTLET_DOUBLE':
            lines.append(triangulo(cx - u * 0.17, cy, u * 0.34))
            lines.append(triangulo(cx + u * 0.17, cy, u * 0.34))
        else:
            lines.append(triangulo(cx, cy, u * 0.52))
            if tipo == 'OUTLET_GFCI':
                dots.append((cx, cy - u * 0.05, u * 0.05))
            elif tipo == 'CABLE_OUTLET':
                lines.append([(cx, cy - u * 0.30), (cx, cy - u * 0.44)])
            else:
                lines.append([(cx - u * 0.07, cy - u * 0.10), (cx - u * 0.07, cy + u * 0.10)])
                lines.append([(cx + u * 0.07, cy - u * 0.10), (cx + u * 0.07, cy + u * 0.10)])
    elif tipo in ('SWITCH_SINGLE', 'SWITCH_DOUBLE', 'SWITCH_DIMMER'):
        circles.append((cx, cy, r * 0.85))
        lines.append([(cx, cy), (cx + r * 0.6, cy + r * 0.6)])
        if tipo == 'SWITCH_DOUBLE':
            lines.append([(cx, cy), (cx - r * 0.6, cy + r * 0.6)])
        elif tipo == 'SWITCH_DIMMER':
            lines.append([(cx + r * 0.6, cy + r * 0.6), (cx + r * 0.85, cy + r * 0.35)])
    elif tipo == 'THERMOSTAT':
        rects.append((cx - u * 0.28, cy - u * 0.28, u * 0.56, u * 0.56))
        circles.append((cx, cy, u * 0.14))
        lines.append([(cx, cy), (cx, cy + u * 0.14)])
    elif tipo in ('VENT_WALL', 'VENT_WALL_LARGE', 'VENT_RETURN', 'VENT_FLOOR', 'VENT_FLOOR_LARGE', 'VENT_CEILING'):
        if tipo == 'VENT_WALL_LARGE':
            grelha(cx, cy, u * 0.84, u * 0.30, 4)
        elif tipo == 'VENT_RETURN':
            grelha(cx, cy, u * 0.60, u * 0.60, 3)
            rects.append((cx - u * 0.24, cy - u * 0.24, u * 0.48, u * 0.48))
        elif tipo == 'VENT_FLOOR':
            grelha(cx, cy, u * 0.60, u * 0.30, 3)
        elif tipo == 'VENT_FLOOR_LARGE':
            grelha(cx, cy, u * 0.72, u * 0.34, 4)
        elif tipo == 'VENT_CEILING':
            grelha(cx, cy, u * 0.62, u * 0.62, 4)
        else:
            grelha(cx, cy, u * 0.72, u * 0.34, 3)
    elif tipo in ('ACCESS_PANEL', 'ACCESS_PANEL_LARGE'):
        lado = u * 0.72 if tipo == 'ACCESS_PANEL_LARGE' else u * 0.58
        rects.append((cx - lado / 2.0, cy - lado / 2.0, lado, lado))
        rects.append((cx - lado * 0.36, cy - lado * 0.36, lado * 0.72, lado * 0.72))
        dots.append((cx + lado * 0.22, cy, u * 0.03))
    elif tipo == 'INTERCOM':
        rects.append((cx - u * 0.20, cy - u * 0.31, u * 0.40, u * 0.62))
        circles.append((cx, cy + u * 0.12, u * 0.10))
        lines.append([(cx - u * 0.13, cy - u * 0.08), (cx + u * 0.13, cy - u * 0.08)])
        lines.append([(cx - u * 0.13, cy - u * 0.18), (cx + u * 0.13, cy - u * 0.18)])
    elif tipo == 'FIRE_ALARM':
        rects.append((cx - u * 0.25, cy - u * 0.25, u * 0.50, u * 0.50))
        dots.append((cx, cy + u * 0.06, u * 0.08))
        lines.append([(cx, cy - u * 0.06), (cx, cy - u * 0.18)])
    elif tipo == 'FLOOR_DRAIN':
        rects.append((cx - u * 0.28, cy - u * 0.28, u * 0.56, u * 0.56))
        circles.append((cx, cy, u * 0.20))
        cruz(cx, cy, u * 0.20)
    elif tipo == 'FLOOR_OUTLET':
        rects.append((cx - u * 0.31, cy - u * 0.31, u * 0.62, u * 0.62))
        lines.append(triangulo(cx, cy, u * 0.40))
    elif tipo == 'FLOOR_BOX':
        rects.append((cx - u * 0.31, cy - u * 0.31, u * 0.62, u * 0.62))
        rects.append((cx - u * 0.18, cy - u * 0.18, u * 0.36, u * 0.36))
    elif tipo in ('LIGHT_RECESSED', 'LIGHT_RECESSED_SMALL', 'LIGHT_SURFACE'):
        raio = r * 0.7 if tipo == 'LIGHT_RECESSED_SMALL' else r
        circles.append((cx, cy, raio))
        if tipo == 'LIGHT_SURFACE':
            dots.append((cx, cy, u * 0.06))
        else:
            cruz(cx, cy, raio)
    elif tipo in ('CEILING_FAN', 'CEILING_FAN_SMALL'):
        raio = r * 0.75 if tipo == 'CEILING_FAN_SMALL' else r
        circles.append((cx, cy, raio))
        pas(cx, cy, raio * 0.85, n=4, giro=0.785)
        dots.append((cx, cy, u * 0.05))
    elif tipo in ('SMOKE_DETECTOR', 'CO_DETECTOR'):
        circles.append((cx, cy, r))
        if tipo == 'CO_DETECTOR':
            circles.append((cx, cy, r * 0.6))
        dots.append((cx, cy, u * 0.09))
    elif tipo == 'SPRINKLER':
        circles.append((cx, cy, u * 0.20))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            lines.append([(cx + dx * u * 0.20, cy + dy * u * 0.20), (cx + dx * u * 0.32, cy + dy * u * 0.32)])
        dots.append((cx, cy, u * 0.04))
    elif tipo == 'EXHAUST_FAN':
        rects.append((cx - u * 0.28, cy - u * 0.28, u * 0.56, u * 0.56))
        circles.append((cx, cy, u * 0.18))
        pas(cx, cy, u * 0.16, n=3, giro=0.0)
    elif tipo == 'CUSTOM_RECT':
        rects.append((cx - u * 0.30, cy - u * 0.22, u * 0.60, u * 0.44))
    elif tipo == 'CUSTOM_CIRCLE':
        circles.append((cx, cy, u * 0.28))
    elif tipo == 'PIPE_VERTICAL':
        circles.append((cx, cy, u * 0.22))
        dots.append((cx, cy, u * 0.05))
    elif tipo == 'PIPE_HORIZONTAL':
        lines.append([(cx - u * 0.30, cy + u * 0.10), (cx + u * 0.30, cy + u * 0.10)])
        lines.append([(cx - u * 0.30, cy - u * 0.10), (cx + u * 0.30, cy - u * 0.10)])
        lines.append([(cx - u * 0.30, cy - u * 0.10), (cx - u * 0.30, cy + u * 0.10)])
        lines.append([(cx + u * 0.30, cy - u * 0.10), (cx + u * 0.30, cy + u * 0.10)])
    elif tipo == 'COLUMN':
        filled.append((cx - u * 0.25, cy - u * 0.25, u * 0.50, u * 0.50))
    elif tipo == 'BEAM':
        rects.append((cx - u * 0.40, cy - u * 0.14, u * 0.80, u * 0.28))
        lines.append([(cx - u * 0.40, cy), (cx + u * 0.40, cy)])
        lines.append([(cx - u * 0.28, cy - u * 0.14), (cx - u * 0.12, cy + u * 0.14)])
        lines.append([(cx + u * 0.12, cy - u * 0.14), (cx + u * 0.28, cy + u * 0.14)])
    else:
        rects.append((cx - u * 0.25, cy - u * 0.25, u * 0.50, u * 0.50))
    return {"rects": rects, "filled": filled, "circles": circles, "dots": dots, "lines": lines}


# Frente 2D da peça solta (galeria, categoria "Peças Soltas") ---------------------------------------------------------
_LOOSE_L = ('tampo_l', 'tampos_l_rec', 'tampos_concavo', 'tampos_concavo_rec')
_LOOSE_CORTE = ('tampo_obliquo', 'tampos_obliquo_rec', 'tampo_chanf_esq', 'tampo_chanf_dir', 'tampo_diag_esq',
                'tampo_diag_dir', 'tampos_diag_esq_2', 'tampos_diag_dir_2', 'tampos_curvo_cant_esq')


def loose_thumb_shapes(loose_id, group, size_mm, box):
    """Frente 2D da peça solta na caixa `box` (x, y, w, h; y para cima), no mesmo formato de
    `technical_thumb_shapes`: dict com `rects`, `filled`, `circles`, `dots` e `lines`, todo dentro da caixa.

    A frente é esquemática, como o símbolo técnico: o tampo é desenhado em planta (vista de cima — é nela
    que o L, o oblíquo e a diagonal aparecem), a perna é a barra em pé, a prateleira é a tábua com a fita
    de LED embaixo (quando tem), a porta é a folha com o puxador (a dupla tem duas folhas, a deslizante tem
    as folhas sobrepostas e o trilho) e o componente é a barra na orientação da peça.
    """
    bx, by, bw, bh = box
    u = min(bw, bh)
    cx, cy = bx + bw / 2.0, by + bh / 2.0
    rects, filled, circles, dots, lines = [], [], [], [], []
    largura, altura, profundidade = (float(v) for v in (size_mm or (0.0, 0.0, 0.0)))
    loose_id = str(loose_id or "")
    grupo = str(group or "")

    def _encaixar(w_mm, h_mm, centro_y=None):
        """Retângulo (x, y, w, h) da frente `w_mm` × `h_mm` cabendo na caixa, centrado (ou em `centro_y`)."""
        w_mm, h_mm = max(1.0, w_mm), max(1.0, h_mm)
        escala = min((bw * 0.8) / w_mm, (bh * 0.8) / h_mm)
        w, h = w_mm * escala, h_mm * escala
        y = cy - h / 2.0 if centro_y is None else centro_y - h / 2.0
        return (cx - w / 2.0, y, w, h)

    if grupo == 'tampos':
        # Planta (vista de cima): é nela que o L, o oblíquo e a diagonal aparecem. Frente embaixo.
        escala = min((bw * 0.8) / max(1.0, largura), (bh * 0.8) / max(1.0, profundidade))
        def _plano(x0_mm, y0_mm, x1_mm, y1_mm):
            """Retângulo (x, y, w, h) em px do retângulo de planta (x0, y0)–(x1, y1) em mm."""
            return (cx + x0_mm * escala, cy + (y0_mm + profundidade / 2.0) * escala,
                    (x1_mm - x0_mm) * escala, (y1_mm - y0_mm) * escala)
        x0, x1 = -largura / 2.0, largura / 2.0
        y_frente, y_tras = -profundidade, 0.0
        if loose_id in _LOOSE_L:
            # L: perna principal (largura × 600) + segunda perna (600 × 300) atrás, à esquerda.
            rects.append(_plano(x0, -600.0, x1, y_tras))
            rects.append(_plano(x0, 0.0, x0 + 600.0, 300.0))
        elif loose_id in _LOOSE_CORTE:
            # Contorno com o canto cortado: o retângulo vira polilinha com a diagonal na quina.
            corte = min(150.0, largura / 4.0, profundidade / 4.0)
            pts = [(x0, y_frente), (x1, y_frente), (x1, y_tras), (x0, y_tras), (x0, y_frente + corte),
                   (x0 + corte, y_frente), (x0, y_frente)]
            lines.append([(cx + px * escala, cy + (py + profundidade / 2.0) * escala) for px, py in pts])
        else:
            rects.append(_plano(x0, y_frente, x1, y_tras))
    elif grupo == 'pernas':
        x, y, w, h = _encaixar(largura, altura)
        rects.append((x, y, w, h))
        lines.append([(x - u * 0.04, y), (x + w + u * 0.04, y)])        # pé no piso
    elif grupo == 'prateleiras':
        x, y, w, h = _encaixar(largura, altura)
        rects.append((x, y, w, h))
        if loose_id == 'prateleira_led':
            for i in range(5):                                          # a fita de LED sob a tábua
                dots.append((x + w * (0.15 + 0.175 * i), y - u * 0.05, u * 0.025))
    elif grupo == 'portas_armario':
        if loose_id == 'porta_armario_giro_unica':
            x, y, w, h = _encaixar(largura, altura)
            rects.append((x, y, w, h))
            dots.append((x + w * 0.88, y + h * 0.5, u * 0.03))          # puxador
            lines.append([(x, y), (x, y + h)])                          # dobradiça
        elif loose_id == 'porta_armario_giro_dupla':
            x, y, w, h = _encaixar(largura, altura)
            metade = (w - u * 0.03) / 2.0
            rects.append((x, y, metade, h))
            rects.append((x + metade + u * 0.03, y, metade, h))
            dots.append((x + metade - u * 0.04, y + h * 0.5, u * 0.03))
            dots.append((x + metade + u * 0.07, y + h * 0.5, u * 0.03))
            lines.append([(x, y), (x, y + h)])
            lines.append([(x + w, y), (x + w, y + h)])
        else:                                                           # deslizante: folhas sobrepostas + trilho
            x, y, w, h = _encaixar(largura, altura)
            metade = w * 0.62
            rects.append((x, y, metade, h))
            rects.append((x + w - metade, y, metade, h))
            lines.append([(x, y + h + u * 0.04), (x + w, y + h + u * 0.04)])
    else:                                                               # componentes: barra na orientação da peça
        if largura >= profundidade:
            rects.append(_encaixar(largura, altura))
        else:
            rects.append(_encaixar(profundidade, altura))
    return {"rects": rects, "filled": filled, "circles": circles, "dots": dots, "lines": lines}
