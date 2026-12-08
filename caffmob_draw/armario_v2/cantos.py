"""Cantos da galeria (032, Pacote E): geometria em L, oblíqua e de canto reto.

Python puro, em milímetros, no referencial do armário (`build.pecas`): X centrado na largura, Y de
-profundeidade (frente) a 0 (trás) e Z de 0 (piso do corpo) a altura. A segunda perna do L/obliquo
estende-se para trás (Y positivo) — é o que o `build._caixa` retangular não faz.

Definições confirmadas por Leonardo (2026-12-04):

- "CR" = canto reto: caixa retangular, um vão cego de `right_width_mm` (350 mm nos
  presets) fechado por um painel fixo ("porta cega") e as folhas só na zona aberta, com dobradiça de 95°
  (canto falso, `dobradica.py: ANGULO_CANTO_FALSO`). O vão cego não ganha divisória nem prateleira.
- "Ct" = canto: o "Gaveteiro Ct" é o gaveteiro de canto.
- "L Esq" = 1 folha na frente + porta lateral; "L 2P Esq" = 2 folhas na frente + porta lateral
  (o "2P" acrescenta duas portas; a largura padrão do L 2P nos Sup é 800 mm).
- "Oblíquo 1P" = 1 porta, largura padrão 400 mm.
- "Oblíquo": quina frontal cortada a 45° com chanfro de 300 mm por face (porta diagonal de ~424 mm). A
  lateral do lado do chanfro é encurtada e as bases são prismas pentagonais; prateleiras e divisórias
  recuam o chanfro para não furar a diagonal.
- "Testa de ajuste": chapa lateral de 15–60 mm no lado do canto, fora da caixa (encosto na parede).
"""

import math

# Chanfro do oblíquo por face e vão cego padrão do CR, em milímetros.
CHANFRO_MM = 300.0
CEGO_PADRAO_MM = 350.0
# Raio padrão do arco côncavo (decisão 13): a tabela não dá número — 250 mm é a hipótese de trabalho.
RAIO_CONCAVO_PADRAO_MM = 250.0


def _area_com_sinal(pontos):
    """Área com sinal do polígono (x, y): positiva = anti-horário visto de +Z."""
    total = 0.0
    for (x0, y0), (x1, y1) in zip(pontos, pontos[1:] + pontos[:1]):
        total += x0 * y1 - x1 * y0
    return total / 2.0


def _ccw(pontos):
    """Pontos em sentido anti-horário (a ordem que dá normais para fora no prisma)."""
    pontos = list(pontos)
    return pontos if _area_com_sinal(pontos) >= 0.0 else list(reversed(pontos))


def prisma(pontos_xy, z0, z1):
    """(vértices, faces) do prisma reto do polígono, em milímetros.

    Anel inferior em z0 e superior em z1; faces: base (invertida), topo e laterais. Os vértices saem em
    milímetros no referencial do armário — quem converte para metros é o `build._malha_poligono`.
    """
    pontos = _ccw(pontos_xy)
    n = len(pontos)
    vertices = [(float(x), float(y), float(z0)) for x, y in pontos]
    vertices += [(float(x), float(y), float(z1)) for x, y in pontos]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return vertices, faces


def caixa_envolvente(pontos_xy, z0, z1):
    """`box` ((x0, y0, z0), (x1, y1, z1)) que envolve o polígono — é o que o corte e o BOM leem."""
    xs = [float(x) for x, _y in pontos_xy]
    ys = [float(y) for _x, y in pontos_xy]
    return ((min(xs), min(ys), float(z0)), (max(xs), max(ys), float(z1)))


def _peca(papel, nome, box, espessura, *, veio='NONE', fitas=(False, False, False, False),
          material='CHAPA', movel=False, curso=0.0, eixo='Y', vertices=None, faces=None):
    """Dict de peça no mesmo formato de `build._peca`, com `vertices`/`faces` opcionais (prisma).

    O componente do Padrão de Dimensões sai de `build.COMPONENTES` (import tardio: `build` importa
    este módulo no topo, então o import aqui não pode ser no topo do arquivo).
    """
    from . import build as build_mod

    return {'papel': papel, 'componente': build_mod.COMPONENTES.get(papel, 'ESP'), 'nome': nome,
            'box': box, 'espessura': espessura, 'veio': veio, 'fitas': fitas, 'material': material,
            'movel': movel, 'curso': curso, 'eixo': eixo, 'origem_uid': '', 'vertices': vertices,
            'faces': faces}


def _peca_prisma(papel, nome, pontos_xy, z0, z1, espessura, **kwargs):
    """Peça prismática: a malha é o polígono e a `box` é só o envolvente (corte/BOM)."""
    vertices, faces = prisma(pontos_xy, z0, z1)
    return _peca(papel, nome, caixa_envolvente(pontos_xy, z0, z1), espessura,
                 vertices=vertices, faces=faces, **kwargs)


def medida_a(spec):
    """Medida A do L: extensão da perna principal além do braço (`largura − profundidade`), ≥ 0.

    Regra do editor de L (2026-12-08): o braço (`profundidade`) é fixo e as medidas A/B são as
    extensões além dele. A regra "total = 400 + perna" do vídeo do Promob NÃO fechou na validação:
    com Largura 1000 e Medida A 550 o núcleo seria 450, não 400 (o vídeo tem 950/550 e 550/150 com
    núcleo 400, mas 1000/550 com núcleo 450 — o Promob deixa Largura e Medida A independentes e
    estica o braço ao editar a Largura). Aqui o braço não estica: editar a Medida A move a Largura.
    """
    return max(0.0, float(spec.largura) - float(spec.profundidade))


def medida_b(spec):
    """Medida B do L: extensão da segunda perna além do braço (`right_width_mm − profundidade`), ≥ 0."""
    return max(0.0, float(getattr(spec, 'right_width_mm', 0.0) or 0.0) - float(spec.profundidade))


def pontos_l(largura, right_width, profundidade, lado='ESQ'):
    """Polígono (x, y) do footprint em L: perna principal de `largura` × `profundidade` e segunda perna
    de `profundidade` de largura estendida até `right_width` de profundidade total."""
    w, r, d = float(largura), float(right_width), float(profundidade)
    x0, x1 = -w / 2.0, w / 2.0
    if str(lado or 'ESQ').upper() == 'DIR':
        pontos = [(x1, -d), (x0, -d), (x0, 0.0), (x1 - d, 0.0), (x1 - d, r - d), (x1, r - d)]
    else:
        pontos = [(x0, -d), (x1, -d), (x1, 0.0), (x0 + d, 0.0), (x0 + d, r - d), (x0, r - d)]
    return _ccw(pontos)


def pontos_obliquo(largura, profundidade, corte=CHANFRO_MM, lado='ESQ'):
    """Polígono (x, y) do footprint oblíquo: retângulo com a quina frontal cortada a 45° (`corte` por face)."""
    w, d, c = float(largura), float(profundidade), float(corte)
    x0, x1 = -w / 2.0, w / 2.0
    if str(lado or 'ESQ').upper() == 'DIR':
        pontos = [(x0, -d), (x1 - c, -d), (x1, -d + c), (x1, 0.0), (x0, 0.0)]
    else:
        pontos = [(x0 + c, -d), (x1, -d), (x1, 0.0), (x0, 0.0), (x0, -d + c)]
    return _ccw(pontos)


def pontos_concavo(largura, right_width, profundidade, raio, lado='ESQ'):
    """Polígono (x, y) do footprint côncavo: o L com o canto interno reentrante substituído por um
    arco côncavo de raio `raio`, tangente às duas faces do canto (o arco corta para dentro da região
    vazia do canto, não para dentro do armário)."""
    w, r, d, raio = float(largura), float(right_width), float(profundidade), float(raio)
    x0, x1 = -w / 2.0, w / 2.0
    if str(lado or 'ESQ').upper() == 'DIR':
        cx, cy = x1 - d - raio, raio
        arco = pontos_arco(cx, cy, raio, 270.0, 360.0, 8)
        pontos = [(x1, -d), (x0, -d), (x0, 0.0)] + arco + [(x1 - d, r - d), (x1, r - d)]
    else:
        cx, cy = x0 + d + raio, raio
        arco = list(reversed(pontos_arco(cx, cy, raio, 180.0, 270.0, 8)))
        pontos = [(x0, -d), (x1, -d), (x1, 0.0)] + arco + [(x0 + d, r - d), (x0, r - d)]
    return _ccw(pontos)


def raio_concavo(spec):
    """Raio do arco côncavo em milímetros: o do spec, limitado ao espaço livre do canto (mínimo 50 mm,
    com 20 mm de margem para a perna não sumir no arco)."""
    raio = float(getattr(spec, 'raio_concavo_mm', 0.0) or RAIO_CONCAVO_PADRAO_MM)
    livre = min(float(spec.largura), float(getattr(spec, 'right_width_mm', 0.0) or 0.0)) \
        - float(spec.profundidade) - 20.0
    return max(50.0, min(raio, livre))


def pontos_arco(cx, cy, raio, angulo0, angulo1, segmentos=8):
    """Pontos (x, y) ao longo do arco de círculo, de `angulo0` a `angulo1` (graus, anti-horário).

    O arco é aproximado por `segmentos` retos (o prisma do tampo/componente curvo não tem curva
    verdadeira); inclui os dois extremos. `segmentos` menor que 1 vira 1.
    """
    n = max(1, int(segmentos))
    a0 = math.radians(float(angulo0))
    a1 = math.radians(float(angulo1))
    pontos = []
    for i in range(n + 1):
        angulo = a0 + (a1 - a0) * i / n
        # cos(90°) sai 6e-17 em vez de 0: o resíduo vira 3e-14 na caixa envolvente; zera.
        x = float(cx) + float(raio) * math.cos(angulo)
        y = float(cy) + float(raio) * math.sin(angulo)
        pontos.append((0.0 if abs(x) < 1e-9 else x, 0.0 if abs(y) < 1e-9 else y))
    return pontos


def corte_do_obliquo(_spec):
    """Chanfro do oblíquo por face, em milímetros (300 mm fixos nesta versão)."""
    return CHANFRO_MM


def vao_cego_mm(spec):
    """Largura do vão cego do CR, em milímetros (`right_width_mm`, ou o padrão de 350 mm)."""
    return float(getattr(spec, 'right_width_mm', 0.0) or CEGO_PADRAO_MM)


def faixa_frente(spec, quadro):
    """(x_inicio, x_fim, painel_cego) das folhas na frente, em milímetros.

    Reto e L usam o vão inteiro; o CR tira a zona cega do lado do canto e devolve o painel fixo que a
    cobre (ou `None`); o oblíquo tira o chanfro do lado do canto. O painel cego é a `box` da chapa fixa.
    """
    x0 = quadro['x0']
    x1 = quadro['x1']
    esq = quadro['esq']
    dir_ = quadro['dir_']
    y_frente = quadro['y_frente']
    inf = quadro['inf']
    topo = quadro['altura'] - quadro['sup']
    esp_porta = quadro['esp_porta']
    tipo = str(getattr(spec, 'corner_kind', 'NONE') or 'NONE').upper()
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    x_interno0 = x0 + esq
    x_interno1 = x1 - dir_
    if tipo == 'CR':
        cego = vao_cego_mm(spec)
        if lado == 'DIR':
            painel = ((x_interno1 - cego, y_frente - esp_porta, inf), (x_interno1, y_frente, topo))
            return x_interno0, x_interno1 - cego, painel
        painel = ((x_interno0, y_frente - esp_porta, inf), (x_interno0 + cego, y_frente, topo))
        return x_interno0 + cego, x_interno1, painel
    if tipo == 'OBLIQUE':
        corte = corte_do_obliquo(spec)
        if lado == 'DIR':
            return x_interno0, x1 - corte, None
        return x0 + corte, x_interno1, None
    return x_interno0, x_interno1, None


def carcassa_l(spec, quadro):
    """[peças] da carcaça em L: laterais, bases em prisma hexagonal, fundos e porta lateral.

    A perna principal é a caixa de `largura` × `profundidade`; a segunda perna é um compartimento separado
    atrás dela, do lado do canto. A porta lateral fica na face interna da segunda perna, voltada para a
    sala; a lateral oposta é estendida para fechar o vão morto do canto.
    """
    largura = float(spec.largura)
    profundidade = float(spec.profundidade)
    perna = float(getattr(spec, 'right_width_mm', 0.0) or 0.0)
    x0, x1 = quadro['x0'], quadro['x1']
    y_frente = quadro['y_frente']
    altura = quadro['altura']
    esq, dir_ = quadro['esq'], quadro['dir_']
    inf, sup = quadro['inf'], quadro['sup']
    esp_porta = quadro['esp_porta']
    t_fundo = float(spec.espessura_fundo)
    recuo_fundo = float(spec.fundo_recuo)
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    y_perna = perna - profundidade
    pontos = pontos_l(largura, perna, profundidade, lado)
    pecas = []
    # Laterais: a do lado da perna e a oposta (que fecha o vão morto) vão até o fundo da segunda perna.
    if quadro.get('lat_esq', True):
        pecas.append(_peca('LATERAL', "Lateral esquerda",
                           ((x0, y_frente, 0.0), (x0 + esq, y_perna, altura)), esq,
                           veio='VERTICAL', fitas=(True, False, False, False)))
    if quadro.get('lat_dir', True):
        pecas.append(_peca('LATERAL', "Lateral direita",
                           ((x1 - dir_, y_frente, 0.0), (x1, y_perna, altura)), dir_,
                           veio='VERTICAL', fitas=(True, False, False, False)))
    # Bases em prisma hexagonal (o footprint em L inteiro).
    if quadro.get('base_inf', True):
        pecas.append(_peca_prisma('BASE_INF', "Base inferior", pontos, 0.0, inf, inf,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    if quadro.get('base_sup', True):
        pecas.append(_peca_prisma('BASE_SUP', "Base superior", pontos, altura - sup, altura, sup,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    # Fundos: o da perna principal (que também fecha o vão morto) e o da segunda perna.
    if quadro.get('fundo', True):
        fy1 = -recuo_fundo
        pecas.append(_peca('FUNDO', "Fundo", ((x0 + esq, fy1 - t_fundo, inf), (x1 - dir_, fy1, altura - sup)),
                           t_fundo))
        if lado == 'DIR':
            pecas.append(_peca('FUNDO', "Fundo da segunda perna",
                               ((x1 - profundidade, fy1 - t_fundo + y_perna, inf),
                                (x1 - dir_, y_perna, altura - sup)), t_fundo))
        else:
            pecas.append(_peca('FUNDO', "Fundo da segunda perna",
                               ((x0 + esq, fy1 - t_fundo + y_perna, inf),
                                (x0 + profundidade, y_perna, altura - sup)), t_fundo))
    # Porta lateral: na face interna da segunda perna (plano x = borda da perna), voltada para a sala.
    if quadro.get('porta', True):
        if lado == 'DIR':
            x_porta = x1 - profundidade
            caixa_porta = ((x_porta - esp_porta, 0.0, inf), (x_porta, y_perna, altura - sup))
        else:
            x_porta = x0 + profundidade
            caixa_porta = ((x_porta, 0.0, inf), (x_porta + esp_porta, y_perna, altura - sup))
        pecas.append(_peca('PORTA', "Porta lateral do canto em L", caixa_porta, esp_porta,
                           veio='VERTICAL', movel=True, curso=95.0, eixo='GIRO'))
    return pecas


def carcassa_obliquo(spec, quadro):
    """[peças] da carcaça oblíqua: lateral curta, bases em prisma pentagonal, fundo e porta diagonal."""
    largura = float(spec.largura)
    profundidade = float(spec.profundidade)
    x0, x1 = quadro['x0'], quadro['x1']
    y_frente = quadro['y_frente']
    altura = quadro['altura']
    esq, dir_ = quadro['esq'], quadro['dir_']
    inf, sup = quadro['inf'], quadro['sup']
    esp_porta = quadro['esp_porta']
    t_fundo = float(spec.espessura_fundo)
    recuo_fundo = float(spec.fundo_recuo)
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    corte = corte_do_obliquo(spec)
    pontos = pontos_obliquo(largura, profundidade, corte, lado)
    pecas = []
    # Lateral do lado do chanfro é encurtada (começa depois do corte); a outra é inteira.
    if lado == 'DIR':
        if quadro.get('lat_dir', True):
            pecas.append(_peca('LATERAL', "Lateral direita",
                               ((x1 - dir_, y_frente + corte, 0.0), (x1, 0.0, altura)), dir_,
                               veio='VERTICAL', fitas=(True, False, False, False)))
        if quadro.get('lat_esq', True):
            pecas.append(_peca('LATERAL', "Lateral esquerda",
                               ((x0, y_frente, 0.0), (x0 + esq, 0.0, altura)), esq,
                               veio='VERTICAL', fitas=(True, False, False, False)))
    else:
        if quadro.get('lat_esq', True):
            pecas.append(_peca('LATERAL', "Lateral esquerda",
                               ((x0, y_frente + corte, 0.0), (x0 + esq, 0.0, altura)), esq,
                               veio='VERTICAL', fitas=(True, False, False, False)))
        if quadro.get('lat_dir', True):
            pecas.append(_peca('LATERAL', "Lateral direita",
                               ((x1 - dir_, y_frente, 0.0), (x1, 0.0, altura)), dir_,
                               veio='VERTICAL', fitas=(True, False, False, False)))
    if quadro.get('base_inf', True):
        pecas.append(_peca_prisma('BASE_INF', "Base inferior", pontos, 0.0, inf, inf,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    if quadro.get('base_sup', True):
        pecas.append(_peca_prisma('BASE_SUP', "Base superior", pontos, altura - sup, altura, sup,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    if quadro.get('fundo', True):
        fy1 = -recuo_fundo
        pecas.append(_peca('FUNDO', "Fundo", ((x0 + esq, fy1 - t_fundo, inf), (x1 - dir_, fy1, altura - sup)),
                           t_fundo))
    # Porta diagonal: chapa fina sobre a linha do chanfro, para fora da carcaça.
    if quadro.get('porta', True):
        if lado == 'DIR':
            a = (x1 - corte, y_frente)
            b = (x1, y_frente + corte)
            nx, ny = 1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0)
        else:
            a = (x0 + corte, y_frente)
            b = (x0, y_frente + corte)
            nx, ny = -1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0)
        losango = [(a[0], a[1]), (b[0], b[1]),
                   (b[0] + esp_porta * nx, b[1] + esp_porta * ny),
                   (a[0] + esp_porta * nx, a[1] + esp_porta * ny)]
        pecas.append(_peca_prisma('PORTA', "Porta diagonal do canto oblíquo", losango, inf, altura - sup,
                                  esp_porta, veio='VERTICAL', movel=True, curso=95.0, eixo='GIRO'))
    return pecas


def carcassa_concavo(spec, quadro):
    """[peças] da carcaça côncava: laterais, bases em prisma com arco reentrante, fundos e porta curva.

    É o L com o canto interno arredondado: as bases seguem o footprint côncavo, os fundos ficam
    retangulares (longe do arco) e a porta da segunda perna é o setor anular do arco — a porta curva
    fecha o canto. O pivô dessa porta sai da caixa envolvente (aproximado — o arco não tem canto reto
    para a dobradiça).
    """
    largura = float(spec.largura)
    profundidade = float(spec.profundidade)
    perna = float(getattr(spec, 'right_width_mm', 0.0) or 0.0)
    x0, x1 = quadro['x0'], quadro['x1']
    y_frente = quadro['y_frente']
    altura = quadro['altura']
    esq, dir_ = quadro['esq'], quadro['dir_']
    inf, sup = quadro['inf'], quadro['sup']
    esp_porta = quadro['esp_porta']
    t_fundo = float(spec.espessura_fundo)
    recuo_fundo = float(spec.fundo_recuo)
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    raio = raio_concavo(spec)
    y_perna = perna - profundidade
    pontos = pontos_concavo(largura, perna, profundidade, raio, lado)
    pecas = []
    # Laterais: a do lado da perna e a oposta (que fecha o vão morto) vão até o fundo da segunda perna.
    if quadro.get('lat_esq', True):
        pecas.append(_peca('LATERAL', "Lateral esquerda",
                           ((x0, y_frente, 0.0), (x0 + esq, y_perna, altura)), esq,
                           veio='VERTICAL', fitas=(True, False, False, False)))
    if quadro.get('lat_dir', True):
        pecas.append(_peca('LATERAL', "Lateral direita",
                           ((x1 - dir_, y_frente, 0.0), (x1, y_perna, altura)), dir_,
                           veio='VERTICAL', fitas=(True, False, False, False)))
    # Bases em prisma com o footprint côncavo.
    if quadro.get('base_inf', True):
        pecas.append(_peca_prisma('BASE_INF', "Base inferior", pontos, 0.0, inf, inf,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    if quadro.get('base_sup', True):
        pecas.append(_peca_prisma('BASE_SUP', "Base superior", pontos, altura - sup, altura, sup,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    # Fundos retangulares: o da perna principal (que também fecha o vão morto) e o da segunda perna.
    if quadro.get('fundo', True):
        fy1 = -recuo_fundo
        pecas.append(_peca('FUNDO', "Fundo", ((x0 + esq, fy1 - t_fundo, inf), (x1 - dir_, fy1, altura - sup)),
                           t_fundo))
        if lado == 'DIR':
            pecas.append(_peca('FUNDO', "Fundo da segunda perna",
                               ((x1 - profundidade, fy1 - t_fundo + y_perna, inf),
                                (x1 - dir_, y_perna, altura - sup)), t_fundo))
        else:
            pecas.append(_peca('FUNDO', "Fundo da segunda perna",
                               ((x0 + esq, fy1 - t_fundo + y_perna, inf),
                                (x0 + profundidade, y_perna, altura - sup)), t_fundo))
    # Porta curva: setor anular do arco — arco externo de raio R e interno de R - espessura da porta.
    if quadro.get('porta', True):
        if lado == 'DIR':
            cx, cy = x1 - profundidade - raio, raio
            a0, a1 = 270.0, 360.0
        else:
            cx, cy = x0 + profundidade + raio, raio
            a0, a1 = 180.0, 270.0
        setor = pontos_arco(cx, cy, raio, a0, a1, 8) \
            + list(reversed(pontos_arco(cx, cy, raio - esp_porta, a0, a1, 8)))
        pecas.append(_peca_prisma('PORTA', "Porta curva do canto côncavo", setor, inf, altura - sup,
                                  esp_porta, veio='VERTICAL', movel=True, curso=95.0, eixo='GIRO'))
    return pecas


def testa_ajuste(spec, quadro):
    """[peça] da testa de ajuste lateral (15–60 mm), fora da caixa, no lado do canto."""
    testa = float(getattr(spec, 'testa_ajuste_mm', 0.0) or 0.0)
    if testa <= 0.0:
        return []
    x0, x1 = quadro['x0'], quadro['x1']
    y_frente = quadro['y_frente']
    altura = quadro['altura']
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    if lado == 'DIR':
        box = ((x1, y_frente, 0.0), (x1 + testa, 0.0, altura))
    else:
        box = ((x0 - testa, y_frente, 0.0), (x0, 0.0, altura))
    return [_peca('ENG_LAT', "Testa de ajuste", box, testa, veio='VERTICAL',
                  fitas=(True, False, False, False))]
