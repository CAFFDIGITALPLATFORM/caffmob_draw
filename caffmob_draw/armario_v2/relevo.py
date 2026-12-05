"""Relevo das frentes perfiladas da galeria (032, Pacote E — decisão 13).

Python puro, em milímetros, no referencial do armário (`build.pecas`): X centrado na largura,
Y de -profundidade (frente) a 0 (trás) e Z de 0 (piso) a altura. A folha da porta/frente de gaveta
é uma chapa plana de espessura `esp`; o relevo do estilo é a **malha composta** da própria folha
(base + moldura + painel), para a animação continuar girando a folha inteira num só pivô — peça
separada com papel PORTA e curso viraria folha própria e giraria no pivô errado (`anim.py`).

Os dois lados da decisão 13 saem daqui, dos mesmos parâmetros:

- visual: `malha_da_folha(estilo, box, espessura)` devolve (vértices, faces) da folha com relevo,
  no mesmo formato de `cantos.prisma` — `build.pecas` grava na peça e `gerar` desenha a malha;
- técnico: `usinagem_da_folha(estilo, box, espessura)` devolve a operação CNC da folha
  (fresa, profundidade, percurso), que `usinagem.aplicar` anexa a `peca['usinagens']` — o mesmo
  padrão do mapa de furação da dobradiça — e `linhas_bom(spec)` soma o material extra
  (miolo bicolor, réguas do Country) no BOM.

Fonte: `_reversa_forward/032-galeria/especificacao-tabelas-transcritas.md`, Imagem 9. As medidas que
a tabela dá estão em `frentes.PARAMETROS`; as que ela não dá são hipóteses de trabalho documentadas
abaixo (mesma convenção de `pecas_avulsas.py`): fresa Ø12 mm, relevo de 5 mm, quadro de 60/70 mm,
flecha do arco de 50 mm, régua do Country de 80 mm. Nada aqui inventa medida da tabela — onde a
tabela dá a faixa, o padrão cai dentro dela.
"""

import math

# Fresa reta padrão para o rebaixo em MDF 18 mm (a tabela cita "raio da fresa" sem número).
FRESA_MM = 12.0
# Profundidade da usinagem da Fresada: a tabela dá 4–6 mm; o padrão é 5 mm.
PROFUNDIDADE_MM = 5.0
# Largura do quadro: Fresada/Bicolor 45–80 mm (tabela); padrão 60 mm.
QUADRO_MM = 60.0
# Largura do quadro da Almofada/Colonial: 50–90 mm (tabela); padrão 70 mm.
QUADRO_ALMOFADA_MM = 70.0
# Segundo degrau da moldura escalonada (Fresada 02/Colonial): 25 mm de largura e metade da
# profundidade — hipótese (a tabela só diz "friso duplo / moldura escalonada").
DEGRAU_LARGURA_MM = 25.0
DEGRAU_PROFUNDIDADE_MM = 2.5
# Chanfro do painel almofadado (6 mm): hipótese — a tabela pede "profundidade do rebaixo" e "tipo
# de perfil" sem números. O painel fica no plano da face visível (elevado 5 mm acima do fundo do
# rebaixo, no mesmo plano da moldura) para o pivô da animação não se deslocar — não há elevação
# separada acima da moldura.
CHANFRO_PAINEL_MM = 6.0
# Altura do arco colonial (02 abatido, 03 chapéu de gendarme): hipótese — a tabela pede para
# "parametrizar a altura do arco superior" sem número; 50 mm cabe no quadro de 70 mm com 20 mm de
# moldura restante no pico.
ARCO_FLECHA_MM = 50.0
# Réguas do Country: largura 80 mm e relevo 8 mm — hipóteses (a tabela pede "largura das réguas" e
# "profundidade do relevo" sem números).
REGUA_COUNTRY_MM = 80.0
RELEVO_COUNTRY_MM = 8.0
# Miolo bicolor: 2 mm abaixo da face da moldura (encaixe na ranhura do quadro) — hipótese.
MIOLO_RECUO_MM = 2.0

# Estilos com relevo (os 9 da Imagem 9 que eram 'perfil_pendente' em `frentes.py`).
PERFILADOS = ('ALMOFADA', 'FRESADA', 'FRESADA_02', 'COLONIAL', 'COLONIAL_02', 'COLONIAL_03',
              'BICOLOR', 'CHANFRADA', 'COUNTRY')
DESENHOS_COUNTRY = ('Z', 'X', 'DIAGONAL')


# Sólidos -----------------------------------------------------------------------------------------------------------
def _normal_newell(vertices, face):
    """Normal da face pela fórmula de Newell (soma sobre as arestas)."""
    nx = ny = nz = 0.0
    for i, j in zip(face, face[1:] + face[:1]):
        xi, yi, zi = vertices[i]
        xj, yj, zj = vertices[j]
        nx += (yi - yj) * (zi + zj)
        ny += (zi - zj) * (xi + xj)
        nz += (xi - xj) * (yi + yj)
    return nx, ny, nz


def _corrigir_sentido(vertices, faces):
    """Faces com a normal para fora: vira a face cuja normal aponta para o centroide do sólido.

    Todos os sólidos daqui são convexos (ou em estrela em relação ao centroide, como o painel em
    arco), então a normal para fora é a que se afasta do centroide. Sem isso, o sentido de cada
    face dependeria da ordem dos pontos do polígono em cada eixo — aqui a ordem é livre.
    """
    n = len(vertices)
    cx = sum(v[0] for v in vertices) / n
    cy = sum(v[1] for v in vertices) / n
    cz = sum(v[2] for v in vertices) / n
    corrigidas = []
    for face in faces:
        nx, ny, nz = _normal_newell(vertices, face)
        fx = sum(vertices[i][0] for i in face) / len(face)
        fy = sum(vertices[i][1] for i in face) / len(face)
        fz = sum(vertices[i][2] for i in face) / len(face)
        if nx * (fx - cx) + ny * (fy - cy) + nz * (fz - cz) < 0.0:
            corrigidas.append(tuple(reversed(face)))
        else:
            corrigidas.append(tuple(face))
    return corrigidas


def _caixa_solido(x0, x1, y0, y1, z0, z1):
    """(vértices, faces) da caixa de cantos (x0, y0, z0)–(x1, y1, z1), com as normais para fora."""
    vertices = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vertices, _corrigir_sentido(vertices, faces)


def _para_xyz(eixo, u, v, c):
    """(x, y, z) do ponto (u, v) do plano, com `c` no eixo de extrusão."""
    if eixo == 'X':
        return (c, u, v)
    if eixo == 'Y':
        return (u, c, v)
    return (u, v, c)


def _prisma_plano(pontos, eixo, c0, c1):
    """(vértices, faces) do polígono extrudado de `c0` a `c1` ao longo de `eixo` ('X', 'Y' ou 'Z').

    `pontos` são pares (u, v) nos outros dois eixos, nesta ordem: eixo 'X' → (y, z); eixo 'Y' →
    (x, z); eixo 'Z' → (x, y). A ordem dos pontos é livre: o sentido é corrigido pelo centroide.
    """
    n = len(pontos)
    vertices = [_para_xyz(eixo, u, v, c0) for u, v in pontos] \
        + [_para_xyz(eixo, u, v, c1) for u, v in pontos]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return vertices, _corrigir_sentido(vertices, faces)


def _tronco(retangulo_tras, retangulo_frente, y_tras, y_frente):
    """(vértices, faces) do tronco de pirâmide: retângulo de trás para o da frente, ambos em (x, z).

    O retângulo da frente é menor (chanfro do painel almofadado): as 4 faces laterais são trapézios
    inclinados. `y_tras` e `y_frente` são os planos dos dois retângulos (o da frente é o menor Y na
    porta da frente; na traseira o sentido inverte — quem chama passa os valores certos).
    """
    (ax0, az0), (ax1, az1) = retangulo_tras
    (bx0, bz0), (bx1, bz1) = retangulo_frente
    vertices = [(ax0, y_tras, az0), (ax1, y_tras, az0), (ax1, y_tras, az1), (ax0, y_tras, az1),
                (bx0, y_frente, bz0), (bx1, y_frente, bz0), (bx1, y_frente, bz1), (bx0, y_frente, bz1)]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vertices, _corrigir_sentido(vertices, faces)


def _fundir(solidos):
    """(vértices, faces) da união dos sólidos, com os índices deslocados."""
    vertices = []
    faces = []
    for vs, fs in solidos:
        base = len(vertices)
        vertices.extend(vs)
        faces.extend(tuple(i + base for i in face) for face in fs)
    return vertices, faces


# Parâmetros --------------------------------------------------------------------------------------------------------
def parametros(estilo):
    """Parâmetros de relevo do estilo (quadro, profundidade, fresa), ou `None` sem relevo."""
    estilo = str(estilo or '').upper()
    if estilo == 'FRESADA':
        return {'quadro_mm': QUADRO_MM, 'profundidade_mm': PROFUNDIDADE_MM, 'fresa_mm': FRESA_MM}
    if estilo == 'FRESADA_02':
        return {'quadro_mm': QUADRO_MM, 'profundidade_mm': PROFUNDIDADE_MM,
                'degrau_mm': DEGRAU_LARGURA_MM, 'profundidade_degrau_mm': DEGRAU_PROFUNDIDADE_MM,
                'fresa_mm': FRESA_MM}
    if estilo == 'ALMOFADA':
        return {'quadro_mm': QUADRO_ALMOFADA_MM, 'profundidade_mm': PROFUNDIDADE_MM,
                'chanfro_mm': CHANFRO_PAINEL_MM, 'fresa_mm': FRESA_MM}
    if estilo in ('COLONIAL', 'COLONIAL_02', 'COLONIAL_03'):
        params = {'quadro_mm': QUADRO_ALMOFADA_MM, 'profundidade_mm': PROFUNDIDADE_MM,
                  'degrau_mm': DEGRAU_LARGURA_MM, 'profundidade_degrau_mm': DEGRAU_PROFUNDIDADE_MM,
                  'chanfro_mm': CHANFRO_PAINEL_MM, 'fresa_mm': FRESA_MM}
        if estilo in ('COLONIAL_02', 'COLONIAL_03'):
            params['arco_flecha_mm'] = ARCO_FLECHA_MM
        return params
    if estilo == 'BICOLOR':
        return {'quadro_mm': QUADRO_MM, 'miolo_recuo_mm': MIOLO_RECUO_MM}
    if estilo == 'CHANFRADA':
        return {'quadro_mm': QUADRO_MM, 'profundidade_mm': PROFUNDIDADE_MM, 'fresa_mm': FRESA_MM}
    if estilo == 'COUNTRY':
        return {'regua_mm': REGUA_COUNTRY_MM, 'relevo_mm': RELEVO_COUNTRY_MM}
    return None


def _lado_visivel(box):
    """-1 quando a face visível da folha é a de menor Y (porta da frente), +1 quando é a de maior Y
    (porta traseira da dupla-face). A folha da frente tem y1 <= 0 e a traseira tem y0 >= 0."""
    (_x0, y0, _z0), (_x1, y1, _z1) = box
    return 1 if float(y0) >= 0.0 else -1


def _faixa_y(box, espessura, profundidade):
    """(y_visível, y_fundo_rebaixo, y_trás) da folha: a face visível, o fundo do rebaixo e a face de trás.

    O relevo nunca passa da face visível original — o pivô da animação (`anim._limites`) sai do menor
    Y da malha, então estender a folha para fora deslocaria o giro; o painel almofadado fica no plano
    da face (elevado em relação ao rebaixo, não à moldura) e só as réguas do Country passam 8 mm.
    """
    (_x0, y0, _z0), (_x1, y1, _z1) = box
    if _lado_visivel(box) < 0:
        return float(y0), float(y0) + float(profundidade), float(y1)
    return float(y1), float(y1) - float(profundidade), float(y0)


def _moldura(x0, x1, z0, z1, quadro, y_frente, y_tras):
    """[sólidos] das 4 réguas da moldura (superior, inferior, esquerda, direita), na face visível."""
    q = float(quadro)
    return [_caixa_solido(x0, x1, y_frente, y_tras, z1 - q, z1),
            _caixa_solido(x0, x1, y_frente, y_tras, z0, z0 + q),
            _caixa_solido(x0, x0 + q, y_frente, y_tras, z0 + q, z1 - q),
            _caixa_solido(x1 - q, x1, y_frente, y_tras, z0 + q, z1 - q)]


def _moldura_interna(x0, x1, z0, z1, quadro, degrau, y_frente, y_tras):
    """[sólidos] do segundo degrau da moldura escalonada, dentro da abertura do quadro externo."""
    d = float(degrau)
    q = float(quadro)
    return [_caixa_solido(x0 + q, x1 - q, y_frente, y_tras, z1 - q - d, z1 - q),
            _caixa_solido(x0 + q, x1 - q, y_frente, y_tras, z0 + q, z0 + q + d),
            _caixa_solido(x0 + q, x0 + q + d, y_frente, y_tras, z0 + q + d, z1 - q - d),
            _caixa_solido(x1 - q - d, x1 - q, y_frente, y_tras, z0 + q + d, z1 - q - d)]


def _arco_painel(x0, x1, z_base, flecha, gendarme=False, amostras=16):
    """Pontos (x, z) do topo em arco do painel: de (x0, z_base) a (x1, z_base), com o pico em z_base
    + flecha no meio. Abatido (02) é um sino só; chapéu de gendarme (03) tem dois picos com um vale
    no meio — `sin(pi·t) + 0,5·sin(3·pi·t)` normalizado (0,71 nas quartas, 0,33 no meio)."""
    pontos = []
    for i in range(amostras + 1):
        t = i / amostras
        if gendarme:
            forma = (math.sin(math.pi * t) + 0.5 * math.sin(3.0 * math.pi * t)) / 1.5
        else:
            forma = math.sin(math.pi * t) ** 2
        pontos.append((x0 + (x1 - x0) * t, z_base + float(flecha) * forma))
    return pontos


# Malha -------------------------------------------------------------------------------------------------------------
def malha_da_folha(estilo, box, espessura, *, desenho_country='Z'):
    """(vértices, faces) da folha com o relevo do estilo, em milímetros — ou `None` sem relevo.

    Só vale para a folha fina em Y (porta da frente/traseira e frente de gaveta): a porta lateral do
    canto em L é fina em X e a diagonal do oblíquo já é prisma — as duas ficam sem relevo. A caixa
    (`box`) continua sendo a da folha plana: é ela que o corte e o BOM leem.
    """
    estilo = str(estilo or '').upper()
    params = parametros(estilo)
    if params is None:
        return None
    (x0, y0, z0), (x1, y1, z1) = ((float(v) for v in p) for p in (box[0], box[1]))
    esp = float(espessura)
    if abs((y1 - y0) - esp) > 0.01:
        return None          # folha fina em outro eixo (porta lateral do L): sem relevo
    sinal = _lado_visivel(box)
    # A face visível é o plano de referência: o relevo é medido a partir dela, para dentro (ou, no
    # Country, para fora). `frente` é o plano da face; `fundo` é o fundo do rebaixo.
    prof = float(params.get('profundidade_mm', 0.0))
    if sinal < 0:
        frente, fundo = y0, y0 + prof
    else:
        frente, fundo = y1, y1 - prof

    def dentro(distancia):
        """Plano a `distancia` para dentro, a partir da face visível."""
        return frente + distancia if sinal < 0 else frente - distancia

    def fora(distancia):
        """Plano a `distancia` para fora, a partir da face visível (só o Country)."""
        return frente - distancia if sinal < 0 else frente + distancia

    base_y0, base_y1 = (fundo, y1) if sinal < 0 else (y0, fundo)
    solidos = []
    if estilo in ('FRESADA', 'FRESADA_02'):
        prof = float(params['profundidade_mm'])
        q = float(params['quadro_mm'])
        solidos.append(_caixa_solido(x0, x1, base_y0, base_y1, z0, z1))
        solidos.extend(_moldura(x0, x1, z0, z1, q, frente, dentro(prof)))
        if estilo == 'FRESADA_02':
            solidos.extend(_moldura_interna(x0, x1, z0, z1, q, float(params['degrau_mm']),
                                            dentro(float(params['profundidade_degrau_mm'])),
                                            dentro(prof)))
    elif estilo in ('ALMOFADA', 'COLONIAL', 'COLONIAL_02', 'COLONIAL_03'):
        prof = float(params['profundidade_mm'])
        q = float(params['quadro_mm'])
        d = float(params['degrau_mm']) if estilo != 'ALMOFADA' else 0.0
        chanfro = float(params['chanfro_mm'])
        solidos.append(_caixa_solido(x0, x1, base_y0, base_y1, z0, z1))
        solidos.extend(_moldura(x0, x1, z0, z1, q, frente, dentro(prof)))
        if d:
            solidos.extend(_moldura_interna(x0, x1, z0, z1, q, d,
                                            dentro(float(params['profundidade_degrau_mm'])),
                                            dentro(prof)))
        # Painel: retângulo interno (dentro do degrau, quando há) com chanfro de 45° nas 4 bordas;
        # a face do painel fica no plano da face visível (elevada em relação ao rebaixo, não à
        # moldura) — o pivô da animação não se desloca.
        px0, px1 = x0 + q + d, x1 - q - d
        pz0, pz1 = z0 + q + d, z1 - q - d
        if estilo in ('COLONIAL_02', 'COLONIAL_03'):
            flecha = float(params['arco_flecha_mm'])
            arco = _arco_painel(px0, px1, pz1 - flecha, flecha, gendarme=estilo == 'COLONIAL_03')
            # O arco já começa em (px1, pz1 - flecha): não repetir o canto na lista.
            poligono = [(px0, pz0), (px1, pz0)] + list(reversed(arco))
            if sinal < 0:
                solidos.append(_prisma_plano(poligono, 'Y', frente, dentro(prof)))
            else:
                solidos.append(_prisma_plano(poligono, 'Y', dentro(prof), frente))
        else:
            tras = ((px0, pz0), (px1, pz1))
            frente_painel = ((px0 + chanfro, pz0 + chanfro), (px1 - chanfro, pz1 - chanfro))
            solidos.append(_tronco(tras, frente_painel, dentro(prof), frente))
    elif estilo == 'BICOLOR':
        q = float(params['quadro_mm'])
        recuo = float(params['miolo_recuo_mm'])
        # Quadro na espessura inteira da folha; o miolo fica 2 mm abaixo da face da moldura.
        solidos.extend(_moldura(x0, x1, z0, z1, q, frente, y1 if sinal < 0 else y0))
        if sinal < 0:
            solidos.append(_caixa_solido(x0 + q, x1 - q, dentro(recuo), y1, z0 + q, z1 - q))
        else:
            solidos.append(_caixa_solido(x0 + q, x1 - q, y0, dentro(recuo), z0 + q, z1 - q))
    elif estilo == 'CHANFRADA':
        prof = float(params['profundidade_mm'])
        q = float(params['quadro_mm'])
        solidos.append(_caixa_solido(x0, x1, base_y0, base_y1, z0, z1))
        # Réguas chanfradas: a seção é um quadrilátero (o canto interno da moldura é cortado a 45°);
        # a régua superior/inferior extruda ao longo de X e as laterais ao longo de Z. `dentro` e
        # `frente` já carregam o lado visível, então a seção é a mesma para frente e traseira.
        topo = [(dentro(prof), z1 - q), (dentro(prof), z1), (frente, z1), (frente, z1 - q + prof)]
        base = [(dentro(prof), z0 + q), (dentro(prof), z0), (frente, z0), (frente, z0 + q - prof)]
        esq = [(x0, dentro(prof)), (x0 + q, dentro(prof)), (x0 + q, frente), (x0 + q - prof, frente)]
        dir_ = [(x1 - q, dentro(prof)), (x1, dentro(prof)), (x1, frente), (x1 - q + prof, frente)]
        solidos.append(_prisma_plano(topo, 'X', x0 + q, x1 - q))
        solidos.append(_prisma_plano(base, 'X', x0 + q, x1 - q))
        solidos.append(_prisma_plano(esq, 'Z', z0 + q, z1 - q))
        solidos.append(_prisma_plano(dir_, 'Z', z0 + q, z1 - q))
    elif estilo == 'COUNTRY':
        regua = float(params['regua_mm'])
        relevo = float(params['relevo_mm'])
        desenho = str(desenho_country or 'Z').upper()
        if desenho not in DESENHOS_COUNTRY:
            desenho = 'Z'
        solidos.append(_caixa_solido(x0, x1, y0, y1, z0, z1))
        margem_x, margem_z = 20.0, 40.0
        y_a, y_b = (fora(relevo), frente) if sinal < 0 else (frente, fora(relevo))
        solidos.append(_caixa_solido(x0 + margem_x, x1 - margem_x, y_a, y_b, z1 - margem_z - regua,
                                     z1 - margem_z))
        solidos.append(_caixa_solido(x0 + margem_x, x1 - margem_x, y_a, y_b, z0 + margem_z,
                                     z0 + margem_z + regua))
        altura_util = (z1 - margem_z - regua) - (z0 + margem_z + regua)
        if altura_util > 0.0 and (x1 - x0) - 2.0 * (margem_x + regua) > 0.0:
            p0 = (x0 + margem_x + regua, z0 + margem_z + regua)
            p1 = (x1 - margem_x - regua, z1 - margem_z - regua)
            dx, dz = p1[0] - p0[0], p1[1] - p0[1]
            comprimento = math.hypot(dx, dz)
            ux, uz = dx / comprimento, dz / comprimento
            nx, nz = -uz, ux
            meia = regua / 2.0
            cx, cz = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            hx, hz = comprimento / 2.0 * ux, comprimento / 2.0 * uz
            paralelogramo = [(cx - hx - meia * nx, cz - hz - meia * nz),
                             (cx + hx - meia * nx, cz + hz - meia * nz),
                             (cx + hx + meia * nx, cz + hz + meia * nz),
                             (cx - hx + meia * nx, cz - hz + meia * nz)]
            if sinal < 0:
                solidos.append(_prisma_plano(paralelogramo, 'Y', fora(relevo), frente))
            else:
                solidos.append(_prisma_plano(paralelogramo, 'Y', frente, fora(relevo)))
            if desenho == 'X':
                paralelogramo_x = [(cx - hx + meia * nx, cz - hz + meia * nz),
                                   (cx + hx + meia * nx, cz + hz + meia * nz),
                                   (cx + hx - meia * nx, cz + hz - meia * nz),
                                   (cx - hx - meia * nx, cz - hz - meia * nz)]
                if sinal < 0:
                    solidos.append(_prisma_plano(paralelogramo_x, 'Y', fora(relevo), frente))
                else:
                    solidos.append(_prisma_plano(paralelogramo_x, 'Y', frente, fora(relevo)))
    return _fundir(solidos)


# Usinagem CNC ------------------------------------------------------------------------------------------------------
def usinagem_da_folha(estilo, box, espessura, *, material_miolo='', desenho_country='Z'):
    """Operação CNC do relevo da folha (dado técnico), ou `None` sem relevo.

    Campos planos (o painel mostra `tipo` + todos os campos): fresa, profundidade e o percurso em
    texto curto com as medidas. A Fresada 02 tem dois passes (desbaste + acabamento); o Colonial tem
    fresa perfilada; o Bicolor é corte (quadro + miolo); o Country é aplicação das réguas.
    """
    estilo = str(estilo or '').upper()
    params = parametros(estilo)
    if params is None:
        return None
    (x0, _y0, z0), (x1, _y1, z1) = ((float(v) for v in p) for p in (box[0], box[1]))
    largura, altura = x1 - x0, z1 - z0
    if estilo == 'FRESADA':
        return {'tipo': 'FRESA_RELEVO', 'estilo': estilo, 'fresa_mm': params['fresa_mm'],
                'profundidade_mm': params['profundidade_mm'], 'quadro_mm': params['quadro_mm'],
                'percurso': ("quadro {:.0f}x{:.0f} mm").format(largura - 2 * params['quadro_mm'],
                                                               altura - 2 * params['quadro_mm'])}
    if estilo == 'FRESADA_02':
        return {'tipo': 'FRESA_RELEVO', 'estilo': estilo, 'fresa_mm': params['fresa_mm'],
                'profundidade_mm': params['profundidade_mm'], 'quadro_mm': params['quadro_mm'],
                'percurso': ("2 passes: quadro {:.0f}x{:.0f} mm + friso {:.0f} mm").format(
                    largura - 2 * params['quadro_mm'], altura - 2 * params['quadro_mm'],
                    params['degrau_mm'])}
    if estilo == 'ALMOFADA':
        return {'tipo': 'FRESA_RELEVO', 'estilo': estilo, 'fresa_mm': params['fresa_mm'],
                'profundidade_mm': params['profundidade_mm'], 'quadro_mm': params['quadro_mm'],
                'percurso': ("painel {:.0f}x{:.0f} mm, chanfro {:.0f} mm").format(
                    largura - 2 * params['quadro_mm'], altura - 2 * params['quadro_mm'],
                    params['chanfro_mm'])}
    if estilo in ('COLONIAL', 'COLONIAL_02', 'COLONIAL_03'):
        arco = ''
        if estilo == 'COLONIAL_02':
            arco = ", arco abatido flecha {:.0f} mm".format(params['arco_flecha_mm'])
        elif estilo == 'COLONIAL_03':
            arco = ', arco "chapéu de gendarme" flecha {:.0f} mm'.format(params['arco_flecha_mm'])
        return {'tipo': 'FRESA_RELEVO', 'estilo': estilo, 'fresa_mm': params['fresa_mm'],
                'profundidade_mm': params['profundidade_mm'], 'quadro_mm': params['quadro_mm'],
                'percurso': ("perfil colonial, painel {:.0f}x{:.0f} mm{}").format(
                    largura - 2 * params['quadro_mm'], altura - 2 * params['quadro_mm'], arco)}
    if estilo == 'BICOLOR':
        q = params['quadro_mm']
        return {'tipo': 'CORTE_BICOLOR', 'estilo': estilo, 'quadro_mm': q,
                'miolo_mm': "{:.0f}x{:.0f}".format(largura - 2 * q, altura - 2 * q),
                'material_miolo': str(material_miolo or 'BRANCO')}
    if estilo == 'CHANFRADA':
        return {'tipo': 'FRESA_RELEVO', 'estilo': estilo, 'fresa_mm': params['fresa_mm'],
                'profundidade_mm': params['profundidade_mm'], 'quadro_mm': params['quadro_mm'],
                'percurso': "chanfro interno 45° no quadro {:.0f}x{:.0f} mm".format(
                    largura - 2 * params['quadro_mm'], altura - 2 * params['quadro_mm'])}
    if estilo == 'COUNTRY':
        desenho = str(desenho_country or 'Z').upper()
        if desenho not in DESENHOS_COUNTRY:
            desenho = 'Z'
        barras = 3 if desenho == 'Z' else (4 if desenho == 'X' else 1)
        return {'tipo': 'APLICACAO_RELEVO', 'estilo': estilo, 'desenho': desenho,
                'reguas_mm': params['regua_mm'], 'relevo_mm': params['relevo_mm'],
                'barras': barras}
    return None


def usinagens_da_folha(spec, peca):
    """[operação CNC] do relevo da peça (PORTA/FRENTE_GAVETA), ou `[]` sem relevo."""
    estilo = str(getattr(spec, 'frente_estilo', 'RETA') or 'RETA').upper()
    if estilo not in PERFILADOS:
        return []
    operacao = usinagem_da_folha(estilo, peca['box'], peca['espessura'],
                                 material_miolo=getattr(spec, 'frente_miolo_material', 'BRANCO'),
                                 desenho_country=getattr(spec, 'frente_country_desenho', 'Z'))
    return [operacao] if operacao is not None else []


# BOM ---------------------------------------------------------------------------------------------------------------
def area_miolo_bicolor(largura_folha, altura_folha, quadro_mm=QUADRO_MM):
    """Área em m² do miolo de uma folha bicolor (quadro de `quadro_mm` ao redor)."""
    largura = max(0.0, float(largura_folha) - 2.0 * float(quadro_mm))
    altura = max(0.0, float(altura_folha) - 2.0 * float(quadro_mm))
    return round(largura * altura / 1000000.0, 3)


def area_barras_country(largura_folha, altura_folha, desenho='Z', regua_mm=REGUA_COUNTRY_MM):
    """Área em m² das réguas de uma folha Country (2 horizontais + diagonais, 80 mm de largura)."""
    largura, altura = float(largura_folha), float(altura_folha)
    regua = float(regua_mm)
    margem_x, margem_z = 20.0, 40.0
    horizontais = 2.0 * max(0.0, largura - 2.0 * margem_x) * regua
    p0 = (margem_x + regua, margem_z + regua)
    p1 = (largura - margem_x - regua, altura - margem_z - regua)
    diagonal = math.hypot(max(0.0, p1[0] - p0[0]), max(0.0, p1[1] - p0[1])) * regua
    n_diagonais = 1 if str(desenho or 'Z').upper() in ('Z', 'DIAGONAL') else 2
    if str(desenho or 'Z').upper() == 'DIAGONAL':
        n_diagonais = 1
        horizontais = 0.0
    return round((horizontais + n_diagonais * diagonal) / 1000000.0, 3)


def linhas_bom(spec):
    """[{code, name, quantity, unit}] do material extra do relevo (só folhas de porta).

    O miolo bicolor e as réguas do Country são chapas a mais — a folha conta a área inteira no
    plano de chapas, então o extra entra aqui como linha própria. Frentes de gaveta com relevo
    não entram (a altura da frente não está no spec) — limitação documentada.
    """
    from . import spec as spec_mod

    estilo = str(getattr(spec, 'frente_estilo', 'RETA') or 'RETA').upper()
    if estilo not in ('BICOLOR', 'COUNTRY'):
        return []
    n_folhas = max(1, int(getattr(spec, 'porta_folhas', 1) or 1))
    largura_folha = spec_mod.largura_interna(spec) / n_folhas
    altura_folha = spec_mod.altura_interna(spec)
    if estilo == 'BICOLOR':
        material = str(getattr(spec, 'frente_miolo_material', 'BRANCO') or 'BRANCO')
        area = area_miolo_bicolor(largura_folha, altura_folha) * n_folhas
        return [{'code': 'MIOLO_BICOLOR',
                 'name': "Miolo bicolor ({}) — painel central das portas".format(material),
                 'quantity': round(area, 3), 'unit': 'm2'}]
    desenho = str(getattr(spec, 'frente_country_desenho', 'Z') or 'Z').upper()
    area = area_barras_country(largura_folha, altura_folha, desenho) * n_folhas
    return [{'code': 'SARRAFO_COUNTRY',
             'name': "Réguas do relevo Country (em {})".format(desenho),
             'quantity': round(area, 3), 'unit': 'm2'}]
