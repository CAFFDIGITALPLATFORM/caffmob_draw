"""Cantos da galeria (032, Pacote E): geometria em L, oblíqua e de canto reto.

Python puro, em milímetros, no referencial do armário (`build.pecas`): X centrado na largura, Y de
-profundeidade (frente) a 0 (trás) e Z de 0 (piso do corpo) a altura. A segunda perna do L/obliquo
estende-se para trás (Y positivo) — é o que o `build._caixa` retangular não faz.

Modelo do L (editor em L pelo mockup, 2026-12-08 — o modelo antigo, com D único e Medida A/B como
extensões além do núcleo, foi substituído; ver `migrar_l_antigo`):

- Totais: Largura W (ao longo de X) e Profundidade P (ao longo de Y, total); Altura H; espessura t.
- Medida A = profundidade do braço da frente (o braço ao longo de X tem profundidade A). Medida B =
  largura do braço da esquerda (o braço ao longo de Y tem largura B). A e B são INDEPENDENTES.
- Pegada em L (vista de cima, referencial do mockup): (0,0) → (W,0) → (W,A) → (B,A) → (B,P) →
  (0,P). Núcleo do canto = A×B. Vão morto = (W−B) × (P−A). No referencial do armário (X centrado,
  Y = mockup z − A): (−W/2,−A) → (W/2,−A) → (W/2,0) → (−W/2+B,0) → (−W/2+B,P−A) → (−W/2,P−A).
- O L tem DUAS portas, uma por braço, nas faces voltadas para o vão/sala (ver `carcassa_l`): a do
  braço da frente (plano y=0, dobradiça na ponta externa) e a do braço lateral (plano x=±(W/2−B),
  dobradiça na ponta externa). Não há portas na face da frente (y=−A): ali fica o fundo.
- Restrições do mockup: A < P − 50, B < W − 50, A/B ≥ 150; W/P 400–2000; H 300–2400; t 12–36.

Definições confirmadas por Leonardo (2026-12-04):

- "CR" = canto reto: caixa retangular, um vão cego de `right_width_mm` (350 mm nos
  presets) fechado por um painel fixo ("porta cega") e as folhas só na zona aberta, com dobradiça de 95°
  (canto falso, `dobradica.py: ANGULO_CANTO_FALSO`). O vão cego não ganha divisória nem prateleira.
- "Ct" = canto: o "Gaveteiro Ct" é o gaveteiro de canto.
- "L Esq" / "L Dir" = armário em L com uma porta por braço (a da frente e a lateral); o "2P" do
  catálogo antigo (2 folhas na frente + porta lateral) não existe mais no modelo do mockup: os dois
  presets entregam as mesmas duas portas do mockup.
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
          material='CHAPA', movel=False, curso=0.0, eixo='Y', vertices=None, faces=None,
          origem_uid=''):
    """Dict de peça no mesmo formato de `build._peca`, com `vertices`/`faces` opcionais (prisma).

    O componente do Padrão de Dimensões sai de `build.COMPONENTES` (import tardio: `build` importa
    este módulo no topo, então o import aqui não pode ser no topo do arquivo). `origem_uid` é o `uid`
    da divisão que gerou a peça (bug 043: duas prateleiras com o mesmo nome só se distinguem por ele).
    """
    from . import build as build_mod

    return {'papel': papel, 'componente': build_mod.COMPONENTES.get(papel, 'ESP'), 'nome': nome,
            'box': box, 'espessura': espessura, 'veio': veio, 'fitas': fitas, 'material': material,
            'movel': movel, 'curso': curso, 'eixo': eixo, 'origem_uid': origem_uid, 'vertices': vertices,
            'faces': faces}


def _peca_prisma(papel, nome, pontos_xy, z0, z1, espessura, **kwargs):
    """Peça prismática: a malha é o polígono e a `box` é só o envolvente (corte/BOM)."""
    vertices, faces = prisma(pontos_xy, z0, z1)
    return _peca(papel, nome, caixa_envolvente(pontos_xy, z0, z1), espessura,
                 vertices=vertices, faces=faces, **kwargs)


def medida_a(spec):
    """Medida A do L: profundidade do braço da frente, em milímetros (modelo do mockup).

    É o campo armazenado (`medida_a_mm`); sem ele (spec antigo, antes do modelo do mockup), volta a
    fórmula antiga (`largura − profundidade`) para o chamador não ler zero num arquivo ainda não
    migrado — a migração de verdade está em `migrar_l_antigo` e em `ops.spec_de_dados`.
    """
    valor = float(getattr(spec, 'medida_a_mm', 0.0) or 0.0)
    if valor > 0.0:
        return valor
    return max(0.0, float(spec.largura) - float(spec.profundidade))


def medida_b(spec):
    """Medida B do L: largura do braço lateral, em milímetros (modelo do mockup).

    É o campo armazenado (`medida_b_mm`); sem ele, a fórmula antiga (`right_width_mm − profundidade`).
    """
    valor = float(getattr(spec, 'medida_b_mm', 0.0) or 0.0)
    if valor > 0.0:
        return valor
    return max(0.0, float(getattr(spec, 'right_width_mm', 0.0) or 0.0) - float(spec.profundidade))


# Limites do mockup (editor em L): braço mínimo, folga mínima do vão morto e totais.
BRACO_MINIMO_MM = 150.0
FOLGA_VAO_MORTO_MM = 50.0
# Vão morto mínimo para o L continuar VISÍVEL (fix 2026-12-09, defeito do L inserido): o `validate`
# aceita 50 mm, mas com 51×100 mm o L vira uma caixa aos olhos — o clamp e o preset usam 150 mm.
VAO_MORTO_MINIMO_VISIVEL_MM = 150.0
LARGURA_MINIMA_MM = 400.0
LARGURA_MAXIMA_MM = 2000.0
ALTURA_MINIMA_MM = 300.0
ALTURA_MAXIMA_MM = 2400.0


def limite_braco(total_mm):
    """Teto do braço para o total (W ou P): o maior valor que deixa o vão morto visível (≥ 150 mm).

    Nunca abaixo do braço mínimo do mockup. É o teto que o clamp (`live.aplicar_clamp`) e o painel
    (`props._limite_braco`) usam — um só lugar, para as duas vias não divergirem.
    """
    return max(float(BRACO_MINIMO_MM), float(total_mm) - float(VAO_MORTO_MINIMO_VISIVEL_MM))


def braco_visivel(braco_mm, largura_mm, profundidade_mm):
    """Braço A/B re-proporcionado para os totais: o maior valor que deixa o vão morto visível nos
    dois eixos (o preset do L usa o mesmo braço nos dois braços, então vale o menor dos dois tetos)."""
    return max(float(BRACO_MINIMO_MM),
               min(float(braco_mm),
                   float(largura_mm) - float(VAO_MORTO_MINIMO_VISIVEL_MM),
                   float(profundidade_mm) - float(VAO_MORTO_MINIMO_VISIVEL_MM)))


def migrar_l_antigo(dados):
    """{campo: valor} do spec em L no modelo novo, a partir do dicionário do modelo antigo.

    Modelo antigo (PR #74): `profundidade` era o braço D (único), `right_width_mm` era o total da
    segunda perna e Medida A/B eram as extensões além do braço (A = largura − D, B = perna − D).
    Modelo novo (mockup): `profundidade` é o total P, e Medida A/B são as espessuras dos braços.

    Conversão do antigo (só quando A e B ainda estão em zero e a segunda perna existe): P fica com o
    total antigo (`right_width_mm`) e A/B ficam com o braço antigo (`profundidade`); `right_width_mm`
    passa a espelhar o total P. A dobradiça vai para a ponta externa (o padrão do mockup) quando ainda
    está no padrão antigo (ESQUERDA com perna à esquerda).

    L novo sem medidas (o usuário acabou de trocar o tipo para L, segunda perna ainda em zero):
    A/B ficam com o braço atual (limitado a 150–600 mm) e o total vira A + 400 mm — um L válido de
    saída; o usuário ajusta os números no painel. Sem L, ou com A/B já preenchidos, devolve o
    dicionário como está. Puro e idempotente: rodar duas vezes dá o mesmo resultado.
    """
    dados = dict(dados)
    if str(dados.get('corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return dados
    if float(dados.get('medida_a_mm', 0.0) or 0.0) > 0.0 \
            or float(dados.get('medida_b_mm', 0.0) or 0.0) > 0.0:
        # Pelo menos uma medida já foi preenchida (o usuário está editando): não reescrever.
        return dados
    lado = str(dados.get('corner_side', 'ESQ') or 'ESQ').upper()
    perna = float(dados.get('right_width_mm', 0.0) or 0.0)
    braco = float(dados.get('profundidade', 0.0) or 0.0)
    if perna > 0.0:
        # Spec antigo: o total era a perna e o braço era a profundidade.
        total = perna
        braco_novo = max(BRACO_MINIMO_MM, braco)
    else:
        # L novo: o braço atual vira A/B e o total abre 400 mm além do braço.
        braco_novo = min(600.0, max(BRACO_MINIMO_MM, braco))
        total = braco_novo + 400.0
    dados['profundidade'] = total
    dados['right_width_mm'] = total
    dados['medida_a_mm'] = braco_novo
    dados['medida_b_mm'] = braco_novo
    if str(dados.get('porta_dobradica', 'ESQUERDA') or 'ESQUERDA').upper() == 'ESQUERDA' \
            and lado == 'ESQ':
        # Ponta externa do L esquerdo é a DIREITA (ver `anim._pivo_e_angulo`); no direito a
        # ESQUERDA já é a ponta externa e nada muda.
        dados['porta_dobradica'] = 'DIREITA'
    return dados


def pontos_l(largura, profundidade, medida_a, medida_b, lado='ESQ'):
    """Polígono (x, y) do footprint em L, no modelo do mockup: totais W × P e braços A × B.

    Vista de cima, referencial do armário (X centrado, Y = mockup z − A): o braço da frente ocupa
    y −A..0 em toda a largura e o braço lateral ocupa x −W/2..−W/2+B (ESQ) ou x W/2−B..W/2
    (DIR) até y P−A — a segunda perna fica do lado do canto e o DIR é o espelho do ESQ. O vão
    morto (W−B) × (P−A) fica fora. Assinatura antiga era `(largura, right_width, profundidade)` —
    quem chamava com o total da segunda perna passa a chamar com (W, P, A, B).
    """
    w, p, a, b = float(largura), float(profundidade), float(medida_a), float(medida_b)
    x0, x1 = -w / 2.0, w / 2.0
    if str(lado or 'ESQ').upper() == 'DIR':
        # Espelho do ESQ (fix 2026-12-09): a perna fica à direita (x W/2−B..W/2) e o vão morto à
        # esquerda. A versão anterior punha a perna à esquerda — o mesmo lado do ESQ — e as bases
        # em prisma nasciam espelhadas em relação às laterais/portas, que já eram o espelho certo.
        pontos = [(x0, -a), (x1, -a), (x1, p - a), (x1 - b, p - a), (x1 - b, 0.0), (x0, 0.0)]
    else:
        pontos = [(x0, -a), (x1, -a), (x1, 0.0), (x0 + b, 0.0), (x0 + b, p - a), (x0, p - a)]
    return _ccw(pontos)


def pontos_prateleira_l(largura, profundidade, medida_a, medida_b, espessura, lado='ESQ'):
    """Polígono (x, y) da prateleira em L recuada do mockup: o L insetado da espessura `t`.

    A prateleira tem W−2t × P−2t com braços A−2t × B−2t, afastada t da parede da frente (y=−A) e t
    da parede lateral — é o `pontos_l` menor, deslocado t para dentro nas duas paredes.
    """
    t = float(espessura)
    w, p, a, b = float(largura) - 2.0 * t, float(profundidade) - 2.0 * t, \
        float(medida_a) - 2.0 * t, float(medida_b) - 2.0 * t
    pontos = pontos_l(w, p, a, b, lado)
    # `pontos_l` centra o L menor em y −a..p−a; a prateleira recua t da frente e t do fundo.
    return [(float(x), float(y) - t) for x, y in pontos]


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

    Reto, L e curvo usam o vão inteiro (a porta curva do curvo já ocupa a frente inteira); o CR
    tira a zona cega do lado do canto e devolve o painel fixo que a cobre (ou `None`); o oblíquo
    tira o chanfro do lado do canto. O painel cego é a `box` da chapa fixa.
    """
    x0 = quadro['x0']
    x1 = quadro['x1']
    esq = quadro['esq']
    dir_ = quadro['dir_']
    y_frente = quadro['y_frente']
    inf = quadro['inf']
    esp_porta = quadro['esp_porta']
    tipo = str(getattr(spec, 'corner_kind', 'NONE') or 'NONE').upper()
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    x_interno0 = x0 + esq
    x_interno1 = x1 - dir_
    if tipo == 'CR':
        cego = vao_cego_mm(spec)
        # O painel cego usa a mesma folga superior das folhas (B6: o painel nascia 2 mm mais alto
        # que a porta ao lado porque aqui faltava a `folga_sup`).
        topo = quadro['altura'] - quadro['sup'] - float(quadro.get('folga_sup', 0.0))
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
    """[peças] da carcaça em L no modelo do mockup: bases em prisma, laterais, fundos e duas portas.

    Totais W × P e braços A × B (`medida_a_mm`/`medida_b_mm`); a segunda perna fica do lado do canto
    (ESQ à esquerda, DIR à direita) e o vão morto (W−B) × (P−A) fica fora da carcaça. As laterais:
    a do lado oposto ao canto tem a profundidade do braço da frente (y −A..0); a do lado do canto
    é uma lateral de 15 mm inteira, do fundo do braço da frente até o fim da perna (y −A..P−A),
    respeitando a quina — sem chapa cruzando o canto (B2). As laterais e a traseira ficam ENTRE
    as duas bases em L (z da base inferior ao fundo da base superior, como o fundo e as portas):
    as bases são prismas do footprint inteiro e uma lateral de altura total se sobreporia a elas
    (fix 2026-12-09). A traseira do braço lateral fecha o fim da perna (y P−A−t..P−A), com a
    largura da perna menos a lateral (B−t), para não se sobrepor a ela. O fundo fica só na parede
    de trás do braço da frente (y=−A), entre as duas laterais. As portas são as do mockup, uma por
    braço, nas faces voltadas para o vão/sala — sem porta na face da frente (y=−A), onde fica o
    fundo: a do braço da frente (plano y=0, de x=B até a ponta externa) e a lateral (plano
    x=±(W/2−B), do fim da porta da frente até o fundo da perna, sem sobrepor a outra no canto —
    B1). As duas abrem 0–90° (`curso=90.0`) e a dobradiça fica na ponta externa (ver
    `anim._pivo_e_angulo`).
    """
    largura = float(spec.largura)
    profundidade = float(spec.profundidade)
    braco_a = medida_a(spec)
    braco_b = medida_b(spec)
    x0, x1 = quadro['x0'], quadro['x1']
    altura = quadro['altura']
    esq, dir_ = quadro['esq'], quadro['dir_']
    inf, sup = quadro['inf'], quadro['sup']
    esp_porta = quadro['esp_porta']
    t_fundo = float(spec.espessura_fundo)
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    y_perna = profundidade - braco_a
    pontos = pontos_l(largura, profundidade, braco_a, braco_b, lado)
    pecas = []
    # Laterais (mockup, B2): a do lado oposto ao canto tem a profundidade do braço da frente
    # (y −A..0); a do lado do canto é a lateral inteira de 15 mm (y −A..P−A); a traseira do braço
    # lateral fecha o fim da perna (y P−A−t..P−A, sem sobrepor a lateral). Todas ficam ENTRE as
    # duas bases (z inf..altura−sup): as bases em prisma cobrem o footprint inteiro e uma lateral
    # de altura total se sobreporia a elas em z 0..inf e altura−sup..altura.
    if lado == 'DIR':
        if quadro.get('lat_esq', True):
            pecas.append(_peca('LATERAL', "Lateral esquerda",
                               ((x0, -braco_a, inf), (x0 + esq, 0.0, altura - sup)), esq,
                               veio='VERTICAL', fitas=(True, False, False, False)))
        if quadro.get('lat_dir', True):
            pecas.append(_peca('LATERAL', "Lateral direita",
                               ((x1 - dir_, -braco_a, inf), (x1, y_perna, altura - sup)), dir_,
                               veio='VERTICAL', fitas=(True, False, False, False)))
            pecas.append(_peca('LATERAL', "Traseira do braço lateral",
                               ((x1 - braco_b, y_perna - dir_, inf), (x1 - dir_, y_perna, altura - sup)),
                               dir_, veio='VERTICAL', fitas=(True, False, False, False)))
    else:
        if quadro.get('lat_esq', True):
            pecas.append(_peca('LATERAL', "Lateral esquerda",
                               ((x0, -braco_a, inf), (x0 + esq, y_perna, altura - sup)), esq,
                               veio='VERTICAL', fitas=(True, False, False, False)))
            pecas.append(_peca('LATERAL', "Traseira do braço lateral",
                               ((x0 + esq, y_perna - esq, inf), (x0 + braco_b, y_perna, altura - sup)),
                               esq, veio='VERTICAL', fitas=(True, False, False, False)))
        if quadro.get('lat_dir', True):
            pecas.append(_peca('LATERAL', "Lateral direita",
                               ((x1 - dir_, -braco_a, inf), (x1, 0.0, altura - sup)), dir_,
                               veio='VERTICAL', fitas=(True, False, False, False)))
    # Bases em prisma hexagonal (o footprint em L inteiro).
    if quadro.get('base_inf', True):
        pecas.append(_peca_prisma('BASE_INF', "Base inferior", pontos, 0.0, inf, inf,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    if quadro.get('base_sup', True):
        pecas.append(_peca_prisma('BASE_SUP', "Base superior", pontos, altura - sup, altura, sup,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    # Fundo só na parede de trás do braço da frente (y=−A), entre as duas laterais — o lado do
    # canto já é fechado pela lateral de 15 mm, sem fundo de 6 mm cruzando a quina (B2).
    if quadro.get('fundo', True):
        if lado == 'DIR':
            pecas.append(_peca('FUNDO', "Fundo",
                               ((x0 + esq, -braco_a, inf), (x1 - dir_, -braco_a + t_fundo, altura - sup)),
                               t_fundo))
        else:
            pecas.append(_peca('FUNDO', "Fundo",
                               ((x0 + esq, -braco_a, inf), (x1 - dir_, -braco_a + t_fundo, altura - sup)),
                               t_fundo))
    # Portas do mockup, uma por braço, nas faces voltadas para o vão/sala (dobradiça na ponta externa).
    # B1: a lateral começa depois da espessura da porta da frente (y=esp_porta) — o quadrado do
    # canto (15×15 mm) pertence só à porta da frente, as duas não se sobrepõem mais.
    if quadro.get('porta', True):
        if lado == 'DIR':
            caixa_frente = ((x0, 0.0, inf), (x1 - braco_b, esp_porta, altura - sup))
            caixa_lateral = ((x1 - braco_b - esp_porta, esp_porta, inf), (x1 - braco_b, y_perna, altura - sup))
        else:
            caixa_frente = ((x0 + braco_b, 0.0, inf), (x1, esp_porta, altura - sup))
            caixa_lateral = ((x0 + braco_b, esp_porta, inf), (x0 + braco_b + esp_porta, y_perna, altura - sup))
        pecas.append(_peca('PORTA', "Porta do braço da frente", caixa_frente, esp_porta,
                           veio='VERTICAL', movel=True, curso=90.0, eixo='GIRO'))
        pecas.append(_peca('PORTA', "Porta lateral do canto em L", caixa_lateral, esp_porta,
                           veio='VERTICAL', movel=True, curso=90.0, eixo='GIRO'))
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


def pontos_curvo(raio, lado='ESQ'):
    """Polígono (x, y) do footprint curvo: quarto de disco de raio `raio`, com o centro no canto de
    trás do lado do canto — as duas faces planas (os raios do quarto de disco) encostam nas paredes
    e a frente é o arco convexo de 90° (127). O arco encontra cada face plana a 90° (é a quina do
    quarto de disco, como num pilar de quarto de círculo), não tangente."""
    r = float(raio)
    x0, x1 = -r / 2.0, r / 2.0
    if str(lado or 'ESQ').upper() == 'DIR':
        pontos = [(x1, 0.0)] + pontos_arco(x1, 0.0, r, 180.0, 270.0, 8)
    else:
        pontos = [(x0, 0.0)] + pontos_arco(x0, 0.0, r, 270.0, 360.0, 8)
    return _ccw(pontos)


def raio_curvo(spec):
    """Raio da frente curva em milímetros: o do spec (0 = o menor entre largura e profundidade); a
    validação (`spec.validar`) já exige 300–1200 mm e largura = profundidade = raio."""
    raio = float(getattr(spec, 'raio_curvo_mm', 0.0) or 0.0)
    if raio <= 0.0:
        raio = min(float(spec.largura), float(spec.profundidade))
    return max(300.0, min(raio, 1200.0))


def pontos_prateleira_curvo(spec, quadro):
    """Polígono (x, y) da prateleira do curvo: o quarto de disco insetado de `t` nas três faces
    (a porta curva, a lateral e o fundo) — o mesmo padrão da `pontos_prateleira_l`, que inseta o L
    da espessura. `t` é o maior entre a espessura da porta, da lateral e do fundo, para a prateleira
    não furar nenhuma das três chapas; o centro vai para o canto interno (lateral + fundo) e o raio
    perde 2t, então a prateleira fica ~10 mm atrás do arco no meio da curva."""
    t = max(float(spec.espessura_porta), float(quadro['esq']), float(quadro['dir_']),
            float(spec.espessura_fundo))
    raio = raio_curvo(spec) - 2.0 * t
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    x0, x1 = quadro['x0'], quadro['x1']
    if lado == 'DIR':
        cx, cy = x1 - t, -t
        pontos = [(cx, cy)] + pontos_arco(cx, cy, raio, 180.0, 270.0, 8)
    else:
        cx, cy = x0 + t, -t
        pontos = [(cx, cy)] + pontos_arco(cx, cy, raio, 270.0, 360.0, 8)
    return _ccw(pontos)


def carcassa_curvo(spec, quadro):
    """[peças] da carcaça curva: laterais radiais, bases em prisma de quarto de disco, fundo na face
    de trás e porta curva.

    As duas faces planas encostam nas paredes (a do lado do canto e a de trás); a frente é o arco
    convexo de 90°. A porta é o setor anular do arco, como a do côncavo, e ocupa a frente inteira —
    por isso `build.pecas` pula as portas planas da frente no curvo. Sem divisória vertical: o vão
    é um só arco e a divisória reta furaria a porta curva. O rodapé reto também não entra (ver
    `build.pecas`): o balcão curvo nasce sem rodapé frontal.
    """
    x0, x1 = quadro['x0'], quadro['x1']
    altura = quadro['altura']
    esq, dir_ = quadro['esq'], quadro['dir_']
    inf, sup = quadro['inf'], quadro['sup']
    esp_porta = quadro['esp_porta']
    t_fundo = float(spec.espessura_fundo)
    recuo_fundo = float(spec.fundo_recuo)
    lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
    raio = raio_curvo(spec)
    pontos = pontos_curvo(raio, lado)
    pecas = []
    # Laterais radiais: a do lado do canto, ao longo da parede lateral; a de trás é o fundo.
    if lado == 'DIR':
        if quadro.get('lat_dir', True):
            pecas.append(_peca('LATERAL', "Lateral direita",
                               ((x1 - dir_, -raio, 0.0), (x1, 0.0, altura)), dir_,
                               veio='VERTICAL', fitas=(True, False, False, False)))
    else:
        if quadro.get('lat_esq', True):
            pecas.append(_peca('LATERAL', "Lateral esquerda",
                               ((x0, -raio, 0.0), (x0 + esq, 0.0, altura)), esq,
                               veio='VERTICAL', fitas=(True, False, False, False)))
    # Bases em prisma com o footprint de quarto de disco.
    if quadro.get('base_inf', True):
        pecas.append(_peca_prisma('BASE_INF', "Base inferior", pontos, 0.0, inf, inf,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    if quadro.get('base_sup', True):
        pecas.append(_peca_prisma('BASE_SUP', "Base superior", pontos, altura - sup, altura, sup,
                                  veio='HORIZONTAL', fitas=(True, False, False, False)))
    # Fundo retangular na face de trás (a outra face plana do quarto de disco): começa na face
    # interna da lateral, para não sobrepor a ela.
    if quadro.get('fundo', True):
        fy1 = -recuo_fundo
        if lado == 'DIR':
            pecas.append(_peca('FUNDO', "Fundo",
                               ((x0, fy1 - t_fundo, inf), (x1 - dir_, fy1, altura - sup)), t_fundo))
        else:
            pecas.append(_peca('FUNDO', "Fundo",
                               ((x0 + esq, fy1 - t_fundo, inf), (x1, fy1, altura - sup)), t_fundo))
    # Porta curva: setor anular do arco — arco externo de raio R e interno de R - espessura da porta.
    if quadro.get('porta', True):
        if lado == 'DIR':
            cx, cy = x1, 0.0
            a0, a1 = 180.0, 270.0
        else:
            cx, cy = x0, 0.0
            a0, a1 = 270.0, 360.0
        setor = pontos_arco(cx, cy, raio, a0, a1, 8) \
            + list(reversed(pontos_arco(cx, cy, raio - esp_porta, a0, a1, 8)))
        pecas.append(_peca_prisma('PORTA', "Porta curva do canto curvo", setor, inf, altura - sup,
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
