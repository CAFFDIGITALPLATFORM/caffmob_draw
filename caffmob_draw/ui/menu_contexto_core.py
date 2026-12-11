"""Geometria pura do menu de opções persistente (129).

O menu do objeto deixou de ser um popup que some: ele é uma casca desenhada na viewport,
minimizada num canto ou aumentada no mesmo canto. Este módulo só calcula retângulos — quem
desenha e clica é `menu_contexto_overlay.py`, com os tokens da Biblioteca CAFF MOBI.
"""

MARGEM = 16.0
LARGURA_MINIMIZADO = 252.0
ALTURA_MINIMIZADO = 42.0
LARGURA_AUMENTADO = 400.0
ALTURA_MAXIMA = 680.0
ALTURA_CABECALHO = 52.0
ALTURA_ABAS = 38.0
ALTURA_RODAPE = 42.0


def _clamp(valor, minimo, maximo):
    return max(minimo, min(valor, maximo))


def retangulo_painel(limites, escala=1.0, minimizado=False, altura_desejada=None):
    """Retângulo do menu no canto superior direito da área visível.

    `limites` = (x_min, x_max, y_min, y_max), em pixels da região e y para cima. Minimizado e
    aumentado compartilham a mesma borda direita e o mesmo topo: maximizar cresce para baixo e
    para a esquerda, sem trocar de canto.
    """
    s = max(0.5, float(escala or 1.0))
    x_min, x_max, y_min, y_max = (float(v) for v in limites)
    largura_disponivel = max(120.0 * s, x_max - x_min - 2.0 * MARGEM * s)
    altura_disponivel = max(80.0 * s, y_max - y_min - 2.0 * MARGEM * s)
    if minimizado:
        largura = min(LARGURA_MINIMIZADO * s, largura_disponivel)
        altura = min(ALTURA_MINIMIZADO * s, altura_disponivel)
    else:
        largura = min(LARGURA_AUMENTADO * s, largura_disponivel)
        desejada = float(altura_desejada) if altura_desejada else ALTURA_MAXIMA * s
        altura = min(ALTURA_MAXIMA * s, altura_disponivel, max(220.0 * s, desejada))
    direita = x_max - MARGEM * s
    topo = y_max - MARGEM * s
    x = _clamp(direita - largura, x_min + MARGEM * s, max(x_min + MARGEM * s, direita - 80.0 * s))
    y = _clamp(topo - altura, y_min + MARGEM * s, max(y_min + MARGEM * s, topo - 42.0 * s))
    return (x, y, largura, altura)


def partes_painel(retangulo, escala=1.0, minimizado=False):
    """Cabeçalho, abas, corpo rolável e rodapé do menu aumentado (ou só o cabeçalho minimizado)."""
    s = max(0.5, float(escala or 1.0))
    x, y, w, h = (float(v) for v in retangulo)
    cabecalho_h = min(h, ALTURA_CABECALHO * s) if not minimizado else h
    cabecalho = (x, y + h - cabecalho_h, w, cabecalho_h)
    if minimizado:
        return {'painel': tuple(retangulo), 'cabecalho': cabecalho, 'abas': None,
                'corpo': None, 'rodape': None}
    abas_h = min(ALTURA_ABAS * s, max(0.0, h - cabecalho_h))
    rodape_h = min(ALTURA_RODAPE * s, max(0.0, h - cabecalho_h - abas_h))
    abas = (x, y + h - cabecalho_h - abas_h, w, abas_h)
    rodape = (x, y, w, rodape_h)
    corpo = (x, y + rodape_h, w, max(0.0, h - cabecalho_h - abas_h - rodape_h))
    return {'painel': tuple(retangulo), 'cabecalho': cabecalho, 'abas': abas,
            'corpo': corpo, 'rodape': rodape}


def retangulos_abas(retangulo_abas, chaves, escala=1.0):
    """[(chave, retângulo)] das abas, dividindo a largura em partes iguais com respiro."""
    if not retangulo_abas or not chaves:
        return []
    s = max(0.5, float(escala or 1.0))
    x, y, w, h = (float(v) for v in retangulo_abas)
    pad = 12.0 * s
    gap = 6.0 * s
    util = max(0.0, w - 2.0 * pad - gap * (len(chaves) - 1))
    largura = util / len(chaves)
    altura = max(0.0, h - 10.0 * s)
    return [(chave, (x + pad + i * (largura + gap), y + 5.0 * s, largura, altura))
            for i, chave in enumerate(chaves)]


def dentro(px, py, retangulo):
    if not retangulo:
        return False
    x, y, w, h = retangulo
    return x <= px <= x + w and y <= py <= y + h


def limitar_rolagem(rolagem, altura_conteudo, altura_corpo):
    """Rolagem válida do corpo: nunca negativa e nunca além do fim do conteúdo."""
    return _clamp(float(rolagem or 0.0), 0.0, max(0.0, float(altura_conteudo) - float(altura_corpo)))
