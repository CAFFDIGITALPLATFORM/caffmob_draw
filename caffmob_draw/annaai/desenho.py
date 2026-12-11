"""Desenho da janela Controle Remoto / AnnaAi na GPU (design da Biblioteca).

Consome os elementos de `layout.montar` e desenha com os tokens de
`library_panel/style.py` e as primitivas de `library_panel/draw_kit.py` — a
mesma página creme, cartões, laranja e teal da Biblioteca CAFF MOBI. Só roda
dentro do Blender (handler POST_PIXEL do Image Editor da janela).
"""

from ..library_panel import draw_kit, style


def _cor(token):
    return getattr(style, token, style.TEXT)


def _texto_centrado(texto, elemento, tamanho, cor, viewport):
    largura = draw_kit.width_of(texto, tamanho)
    x = elemento["x"] + max(0.0, (elemento["w"] - largura) / 2.0)
    draw_kit.text_centered_y(texto, (elemento["x"], elemento["y"], elemento["w"],
                                     elemento["h"]), x, tamanho, cor,
                             max_w=elemento["w"] - 8)


def _linhas(elemento):
    tamanho = elemento["tamanho"]
    cor = _cor(elemento["cor"])
    altura_linha = tamanho * 1.4
    topo = elemento["y"] + elemento["h"]
    for indice, linha in enumerate(elemento["linhas"]):
        if not linha:
            continue
        retangulo = (elemento["x"], topo - (indice + 1) * altura_linha,
                     elemento["w"], altura_linha)
        draw_kit.text_centered_y(linha, retangulo, elemento["x"], tamanho, cor,
                                 max_w=elemento["w"])


def _botao(elemento, escala, viewport, hover_id):
    x, y, w, h = elemento["x"], elemento["y"], elemento["w"], elemento["h"]
    estilo = elemento.get("estilo", "neutro")
    raio = style.RADIUS_CONTROL * escala
    tamanho = style.FONT_BODY * escala
    if estilo == "primario":
        draw_kit.rect(x, y, w, h, style.ACCENT, r=raio)
        _texto_centrado(elemento["rotulo"], elemento, tamanho, style.ACCENT_INK, viewport)
    elif estilo == "icone":
        if elemento["id"] == hover_id:
            draw_kit.rect(x, y, w, h, style.SURFACE_HOVER, r=raio)
        _texto_centrado(elemento["rotulo"], elemento, tamanho, style.TEXT_MUTED, viewport)
    else:
        fundo = style.SURFACE_HOVER if elemento["id"] == hover_id else style.SURFACE
        draw_kit.rect(x, y, w, h, fundo, r=raio)
        draw_kit.outline(x, y, w, h, style.BORDER_STRONG, viewport, r=raio)
        _texto_centrado(elemento["rotulo"], elemento, tamanho, style.TEXT, viewport)


def _chip(elemento, escala, viewport, hover_id):
    x, y, w, h = elemento["x"], elemento["y"], elemento["w"], elemento["h"]
    raio = h / 2.0
    tamanho = style.FONT_LABEL * escala
    if elemento.get("ativa"):
        draw_kit.rect(x, y, w, h, style.ACCENT_TINT, r=raio)
        draw_kit.outline(x, y, w, h, style.ACCENT, viewport, r=raio)
        cor = style.ACCENT
    else:
        fundo = style.SURFACE_HOVER if elemento["id"] == hover_id else style.SURFACE_SUNKEN
        draw_kit.rect(x, y, w, h, fundo, r=raio)
        draw_kit.outline(x, y, w, h, style.BORDER, viewport, r=raio)
        cor = style.TEXT_MUTED
    _texto_centrado(elemento["rotulo"], elemento, tamanho, cor, viewport)


def _aba(elemento, escala, viewport, hover_id):
    x, y, w, h = elemento["x"], elemento["y"], elemento["w"], elemento["h"]
    raio = style.RADIUS_CONTROL * escala
    tamanho = style.FONT_BODY * escala
    if elemento.get("ativa"):
        draw_kit.rect(x, y, w, h, style.ACCENT, r=raio)
        cor = style.ACCENT_INK
    else:
        if elemento["id"] == hover_id:
            draw_kit.rect(x, y, w, h, style.SURFACE_HOVER, r=raio)
        cor = style.TEXT_MUTED
    _texto_centrado(elemento["rotulo"], elemento, tamanho, cor, viewport)


def _campo(elemento, escala, viewport):
    x, y, w, h = elemento["x"], elemento["y"], elemento["w"], elemento["h"]
    raio = style.RADIUS_CONTROL * escala
    tamanho = style.FONT_BODY * escala
    draw_kit.rect(x, y, w, h, style.SURFACE, r=raio)
    borda = style.ACCENT if elemento.get("focado") else style.BORDER_STRONG
    draw_kit.outline(x, y, w, h, borda, viewport, r=raio,
                     width=1.6 if elemento.get("focado") else 1.0)
    texto = (elemento.get("texto") or "").replace("\n", " ⏎ ")
    pad = 10 * escala
    if texto:
        # Mostra o fim do texto quando ele é maior que o campo (digitando/p colando).
        visivel = texto
        while visivel and draw_kit.width_of(visivel, tamanho) > w - 2 * pad:
            visivel = visivel[1:]
        draw_kit.text_centered_y(visivel, (x, y, w, h), x + pad, tamanho, style.TEXT)
        if elemento.get("focado"):
            cursor_x = x + pad + draw_kit.width_of(visivel, tamanho) + 1
            draw_kit.polyline([(cursor_x, y + 6 * escala), (cursor_x, y + h - 6 * escala)],
                              style.ACCENT, 1.4, viewport)
    else:
        draw_kit.text_centered_y(elemento.get("placeholder") or "", (x, y, w, h),
                                 x + pad, tamanho, style.TEXT_SUBTLE,
                                 max_w=w - 2 * pad)
        if elemento.get("focado"):
            draw_kit.polyline([(x + pad, y + 6 * escala), (x + pad, y + h - 6 * escala)],
                              style.ACCENT, 1.4, viewport)


def desenhar(elementos, largura, altura, escala, hover_id=None):
    """Desenha todos os elementos (ordem da lista = ordem de pintura)."""
    viewport = (float(largura), float(altura))
    for elemento in elementos:
        tipo = elemento["tipo"]
        x, y, w, h = elemento["x"], elemento["y"], elemento["w"], elemento["h"]
        if tipo == "fundo":
            draw_kit.rect(x, y, w, h, style.SURFACE)
        elif tipo in ("cabecalho", "rodape"):
            draw_kit.rect(x, y, w, h, style.SURFACE_RAISED)
            linha_y = y if tipo == "cabecalho" else y + h
            draw_kit.polyline([(x, linha_y), (x + w, linha_y)], style.BORDER, 1.0, viewport)
        elif tipo == "logo":
            draw_kit.rect(x, y, w, h, style.ORANGE, r=5 * escala)
            draw_kit.circle(x + w * 0.68, y + h * 0.68, 3.2 * escala, style.BLUE_SPARK)
            draw_kit.circle(x + w * 0.36, y + h * 0.36, 4.2 * escala, style.CREAM)
        elif tipo == "cartao":
            raio = style.RADIUS_PANEL * escala
            draw_kit.rect(x, y, w, h, style.SURFACE_RAISED, r=raio)
            borda = style.ACCENT if elemento.get("destaque") else style.BORDER
            draw_kit.outline(x, y, w, h, borda, viewport, r=raio,
                             width=1.6 if elemento.get("destaque") else 1.0)
        elif tipo == "bolha":
            raio = style.RADIUS_PANEL * escala
            fundo = style.ACCENT_TINT if elemento.get("autor") == "usuario" else style.SURFACE_RAISED
            draw_kit.rect(x, y, w, h, fundo, r=raio)
            draw_kit.outline(x, y, w, h, style.BORDER, viewport, r=raio)
        elif tipo == "ponto":
            draw_kit.circle(x + w / 2.0, y + h / 2.0, w / 2.0, _cor(elemento["cor"]))
        elif tipo == "barra":
            draw_kit.rect(x, y, w, h, _cor(elemento["cor"]), r=1.5 * escala)
        elif tipo == "texto":
            _linhas(elemento)
        elif tipo == "botao":
            _botao(elemento, escala, viewport, hover_id)
        elif tipo == "chip":
            _chip(elemento, escala, viewport, hover_id)
        elif tipo == "aba":
            _aba(elemento, escala, viewport, hover_id)
        elif tipo == "campo":
            _campo(elemento, escala, viewport)
