"""Desenho 2D do Editor de AREA (item 1, V1): a face da parede e a região, no Image Editor.

A base (face da parede) em amarelo, a região em vermelho com as alças azuis nos vértices — o
mesmo desenho do diálogo do REGIÃO. A aresta selecionada vai em azul, com a corda ao lado. As
coordenadas do modelo são mm; a vista (`View2D`) trabalha em metros.
"""

from ...canvas2d import draw
from ...canvas2d.view import View2D
from ...data.i18n import tr
from . import props, window

COR_FUNDO = (0.11, 0.11, 0.12, 1.0)
COR_GRADE = (0.25, 0.25, 0.28, 1.0)
COR_BASE = (1.0, 0.85, 0.1, 1.0)
COR_BASE_FILL = (1.0, 0.85, 0.1, 0.05)
COR_REGIAO = (1.0, 0.13, 0.13, 1.0)
COR_REGIAO_FILL = (1.0, 0.13, 0.13, 0.12)
COR_SELECIONADA = (0.15, 0.39, 0.92, 1.0)
COR_ALCA = (0.2, 0.45, 1.0, 1.0)
COR_TEXTO = (0.95, 0.95, 0.95, 1.0)
COR_TEXTO_FRACO = (0.7, 0.7, 0.72, 1.0)
TAMANHO_ALCA = 8.0


def _em_metros(pontos_mm):
    return [(x / 1000.0, y / 1000.0) for x, y in pontos_mm]


def _tela(view, pontos_m):
    return [view.to_screen(p) for p in pontos_m]


def ensure_view(region, area=None):
    """Vista 2D da face: enquadra a base na abertura (depois só acompanha o retângulo)."""
    s = props.session()
    largura = window.visible_width(area, region) if area is not None else float(region.width)
    rect = (0.0, 0.0, largura, float(region.height))
    if s.view is None:
        s.view = View2D(rect)
        regiao = s.regiao
        s.view.fit(((0.0, 0.0), (regiao.comprimento_mm / 1000.0,
                                 max(regiao.altura_mm, regiao.altura_final_mm) / 1000.0)), margin=0.15)
    else:
        s.view.rect = rect
    return s.view


def _fechar(pontos_tela):
    return pontos_tela + [pontos_tela[0]] if pontos_tela and pontos_tela[0] != pontos_tela[-1] else pontos_tela


def desenhar(context):
    s = props.session()
    region = context.region
    if s is None or region is None:
        return
    view = ensure_view(region, context.area)
    regiao = s.regiao
    sh = draw.begin()
    draw.rect(sh, (0, 0, region.width, region.height), COR_FUNDO)
    xs, ys = view.grid_lines(0.5)
    grade = []
    for x in xs:
        grade += [view.to_screen((x, ys[0] if ys else 0)), view.to_screen((x, ys[-1] if ys else 0))]
    for y in ys:
        grade += [view.to_screen((xs[0] if xs else 0, y)), view.to_screen((xs[-1] if xs else 0, y))]
    draw.lines(sh, grade, COR_GRADE)

    base_m = _em_metros(regiao.base())
    base_tela = _fechar(_tela(view, base_m))
    draw.polygon(sh, _tela(view, base_m), COR_BASE_FILL)
    draw.lines(sh, [p for i in range(len(base_tela) - 1) for p in (base_tela[i], base_tela[i + 1])],
               COR_BASE)

    pontos_m = _em_metros(regiao.pontos)
    pontos_tela = _fechar(_tela(view, pontos_m))
    draw.polygon(sh, _tela(view, pontos_m), COR_REGIAO_FILL)
    for i in range(len(pontos_tela) - 1):
        a, b = pontos_tela[i], pontos_tela[i + 1]
        if i == s.aresta_selecionada:
            draw.lines(sh, [a, b, (a[0], a[1] + 1), (b[0], b[1] + 1)], COR_SELECIONADA)
        else:
            draw.lines(sh, [a, b], COR_REGIAO)

    for k, p in enumerate(_tela(view, pontos_m)):
        cor = COR_SELECIONADA if s.vertice_selecionado == k else COR_ALCA
        draw.rect(sh, (p[0] - TAMANHO_ALCA / 2, p[1] - TAMANHO_ALCA / 2, TAMANHO_ALCA, TAMANHO_ALCA), cor)

    # Rótulos: dimensões da base, área da região, corda da aresta selecionada.
    topo_base = view.to_screen((regiao.comprimento_mm / 2000.0,
                                max(regiao.altura_mm, regiao.altura_final_mm) / 1000.0))
    draw.text(topo_base[0] - 40, topo_base[1] + 8,
              "{} × {}".format(int(round(regiao.comprimento_mm)),
                               int(round(max(regiao.altura_mm, regiao.altura_final_mm)))),
              COR_TEXTO, size=12)
    cx = sum(p[0] for p in regiao.pontos) / len(regiao.pontos) / 1000.0
    cy = sum(p[1] for p in regiao.pontos) / len(regiao.pontos) / 1000.0
    centro = view.to_screen((cx, cy))
    draw.text(centro[0] + 6, centro[1] + 6, "{:.2f} m²".format(regiao.area_m2()), COR_TEXTO, size=12)
    p0, p1 = regiao.aresta(s.aresta_selecionada)
    meio = view.to_screen(((p0[0] + p1[0]) / 2000.0, (p0[1] + p1[1]) / 2000.0))
    dados = regiao.dados_aresta(s.aresta_selecionada)
    draw.text(meio[0] + 6, meio[1] - 18, "{} mm".format(int(round(dados['corda_mm']))),
              COR_SELECIONADA, size=11)

    draw.text(12, region.height - 22, tr("Editor de AREA — {}").format(s.parede_nome),
              COR_TEXTO, size=13)
    draw.text(12, region.height - 40,
              tr("Arraste os vértices; clique numa aresta para selecionar; OK aplica, Esc cancela"),
              COR_TEXTO_FRACO, size=11)
    if s.erro:
        draw.text(12, region.height - 58, s.erro, COR_REGIAO, size=11)
    draw.end()
