"""Dobradiça de giro do armário v2 (feature 026; modelo `MODELS/DOBRADIÇA.obj`).

Python puro, em milímetros. Calcula as dobradiças de cada folha de porta de abrir: a quantidade pela altura da folha e
a posição de cada uma na aresta da dobradiça, com o copo no verso da porta e o braço entrando no armário.

As medidas do modelo do anexo (`assets/hinges/dobradica.obj`, 27,2 × 87,8 × 52,2 mm, já em metros) valem
para a malha de reserva do `build` quando a configuração Hettich não tem arquivo. O caminho procedural
(sem malha) usa as medidas verificadas no Blum CLIP top BLUMOTION 110° insert (caneco Ø34,5, placa
57×22×3,2, total 80,73 mm — ver `CANECO_ARTICULADO_MM` e seguintes), em 5 partes articuladas pelo
mecanismo de 4 barras medido nos STEPs oficiais (ver `calibracao_quatro_barras`).

Nenhuma parte entra no plano de chapa: `papel` fica **vazio** e o papel de ferragem vai no campo `ferragem`
(`DOBRADICA`), como na corrediça (RN-08). `resumo.lista_de_pecas`, `conferencia.conferir` e
`cutting.part_sources.armario_v2_records` já descartam papel vazio, então a dobradiça não aparece no corte.

Referencial igual ao de `build`: X centrado na largura, Y de `−profundidade` (frente) a 0 (trás), Z de 0 (piso) a
`altura`. A caixa recebida é a da folha de porta.

Catálogo v2 (elicitação `_reversa_forward/031-catalogo-ferragens/elicitacao-ferragens-v2.md` §5): tipo
(reta/curva/supercurva), ângulo, tecnologia (soft-close/tip-on), caneco Ø35/Ø26 e fixação (click/slide-on).
O padrão (`RETA`, 110°, soft-close, Ø35, click) é o comportamento anterior.
"""

import math

from . import portas as portas_mod
from . import quatro_barras as quatro_barras_mod

DOBRADICA = 'DOBRADICA'
ESQUERDA, DIREITA = 'ESQUERDA', 'DIREITA'

# Medidas do modelo do anexo, em milímetros: espessura (X), braço (Y) e altura (Z). O caminho procedural
# não usa mais estas medidas (usa as do Blum, acima); ficam aqui como referência do anexo, que o `build`
# ainda carrega como malha de reserva quando a configuração Hettich não tem arquivo.
MEDIDAS = {'espessura': 27.2, 'braco': 87.8, 'altura': 52.2}

# Regra de mercado para a quantidade e para a distância do parafuso de ponta à borda da folha.
DISTANCIA_DAS_PONTAS = 100.0

# Catálogo v2 -------------------------------------------------------------------------------
# Tipo (recobrimento da lateral, em mm) e folga perimetral exigida pela supercurva (embutida).
RETA, CURVA, SUPERCURVA = 'RETA', 'CURVA', 'SUPERCURVA'
TIPOS = {
    RETA: {'nome': "Reta (cobertura total)", 'recobrimento_mm': (14.0, 18.0)},
    CURVA: {'nome': "Curva (cobertura parcial)", 'recobrimento_mm': (7.0, 9.0)},
    SUPERCURVA: {'nome': "Supercurva (embutida)", 'recobrimento_mm': (0.0, 0.0),
                 'folga_perimetral_mm': (2.0, 3.0)},
}
FOLGA_PERIMETRAL_MIN_MM = 2.0

# Ângulos de abertura, em graus. 155°/165° são de abertura zero: obrigatórios com gaveta interna atrás de porta.
ANGULO_PADRAO = 110
ANGULOS = (30, 45, 95, 105, 110, 135, 155, 165, -30, -45)
ANGULOS_ABERTURA_ZERO = (155, 165)
ANGULO_CANTO_FALSO = 95

# Tecnologias de fechamento e fixação.
SOFT_CLOSE, TIP_ON = 'SOFT_CLOSE', 'TIP_ON'
TECNOLOGIAS = {SOFT_CLOSE: "Soft-close (amortecimento integrado)",
               TIP_ON: "Tip-On (sem mola, com pulsador)"}
CLICK, SLIDE_ON = 'CLICK', 'SLIDE_ON'
FIXACOES = {CLICK: "Click (engate rápido)", SLIDE_ON: "Slide-on (deslizante com parafuso)"}

# Caneco: diâmetro e profundidade de furação, em mm. A profundidade do Ø26 não foi verificada nos catálogos
# consultados — não inventada: o mapa de furação grava só o diâmetro nesse caso (elicitação v2, §6).
CANECO_PADRAO_MM = 35
CANECOS = {35: {'diametro_mm': 35, 'profundidade_mm': 12.8,
                'referencia': "Hettich Sensys 8645i art. 9071205 (reta) / 9071206 (curva), TH 52"},
           26: {'diametro_mm': 26, 'profundidade_mm': None,
                'referencia': "Perfil de alumínio; profundidade a confirmar no catálogo do fabricante"}}

# Distância do centro do caneco à borda da porta (furação): mesmo valor padrão de
# `cutting.drilling.furo_caneco` (22,5 mm, Hettich Sensys TH 52, C 3-7 mm).
# É a âncora do caneco: a malha Hettich medida tem a origem no centro da boca
# do caneco Ø35, então o alinhamento usa este ponto, não a bbox da malha.
DISTANCIA_CANECO_BORDA_MM = 22.5

# Dobradiças Hettich medidas (031, CC BY-ND 4.0 — no pacote desde 2026-12-05, assets/ferragens/):
# (tipo, ângulo) → arquivo esperado, artigo, e bbox da malha em mm *relativa à origem*,
# que é o centro da boca do caneco Ø35. O caneco está no eixo Y 0 (boca) até −12,8 mm
# nas 8645i e −11,5 mm na 8657i; a placa de montagem está a +19 mm do caneco em +X
# (a malha como baixada é a dobradiça DIREITA; a ESQUERDA gira 180° em torno de Y).
HETTICH = {
    (RETA, 110): {'arquivo': 'sensys_8645i_reta_110.obj', 'artigo': 'Hettich Sensys 8645i 9071205',
                  'bbox_min': (-17.49, -12.8, -33.57), 'bbox_max': (21.25, 70.97, 33.58)},
    (CURVA, 110): {'arquivo': 'sensys_8645i_curva_110.obj', 'artigo': 'Hettich Sensys 8645i 9071206',
                   'bbox_min': (-17.49, -12.8, -33.57), 'bbox_max': (21.25, 70.97, 33.58)},
    (RETA, 165): {'arquivo': 'sensys_8657i_165_abertura_zero.obj',
                  'artigo': 'Hettich Sensys 8657i 9099540 (dobradiça + calço)',
                  'bbox_min': (-17.48, -11.5, -33.58), 'bbox_max': (51.88, 78.06, 33.58)},
}


def hettich(tipo, angulo):
    """Dados da malha Hettich medida da configuração, ou None quando não há malha."""
    dados = modelo_dobradica(tipo, angulo)
    return HETTICH.get((dados['tipo'], dados['angulo']))


def ancora_caneco(caixa_porta, lado, centro_z, traseira=False):
    """Centro do caneco Ø35 no referencial do armário, em mm.

    X = 22,5 mm da borda da dobradiça (mesmo valor de `cutting.drilling.furo_caneco`);
    Y = face do verso da folha da porta — `y1` da caixa na frente, `y0` atrás (ilha dupla-face: o
    verso da folha traseira é a face voltada para o interior do armário, em Y = 0); Z = centro da
    dobradiça.
    """
    (x0, y0, _z0), (x1, y1, _z1) = caixa_porta
    x = x0 + DISTANCIA_CANECO_BORDA_MM if lado != DIREITA else x1 - DISTANCIA_CANECO_BORDA_MM
    return (x, y0 if traseira else y1, centro_z)


def _caixa_hettich(ancora, lado, modelo, traseira=False):
    """Caixa da dobradiça Hettich no referencial do armário, em mm.

    A caixa é a bbox medida da malha, posicionada pela âncora (centro do caneco):
    para a ESQUERDA a malha gira 180° em torno do eixo do caneco (Y), então o
    vão em X espelha; Y e Z são iguais nos dois lados. Na traseira (ilha dupla-face) o Y
    espelha: o copo vai para dentro da folha (+Y a partir da âncora) e o braço entra no
    armário (−Y), o contrário da frente.
    """
    minimo, maximo = modelo['bbox_min'], modelo['bbox_max']
    if lado == DIREITA:
        x_a, x_b = ancora[0] + minimo[0], ancora[0] + maximo[0]
    else:
        x_a, x_b = ancora[0] - maximo[0], ancora[0] - minimo[0]
    if traseira:
        y_a, y_b = ancora[1] - maximo[1], ancora[1] - minimo[1]
    else:
        y_a, y_b = ancora[1] + minimo[1], ancora[1] + maximo[1]
    return _caixa(x_a, x_b, y_a, y_b, ancora[2] + minimo[2], ancora[2] + maximo[2])


# Padrões = comportamento anterior à v2.
TIPO_PADRAO, TECNOLOGIA_PADRAO, FIXACAO_PADRAO = RETA, SOFT_CLOSE, CLICK


def _angulo(valor):
    return int(float(valor))


def _caneco(valor):
    return int(float(valor))


def abertura_zero(angulo):
    """`True` quando o ângulo é de abertura zero (155° ou 165°), sem colidir com gavetas internas."""
    return _angulo(angulo) in ANGULOS_ABERTURA_ZERO


def modelo_dobradica(tipo=RETA, angulo=ANGULO_PADRAO, tecnologia=SOFT_CLOSE, caneco=CANECO_PADRAO_MM,
                     fixacao=CLICK):
    """Dados da dobradiça configurada; valores desconhecidos caem no padrão (comportamento anterior)."""
    tipo = str(tipo or RETA).upper()
    if tipo not in TIPOS:
        tipo = RETA
    try:
        angulo = _angulo(angulo)
    except (TypeError, ValueError):
        angulo = ANGULO_PADRAO
    if angulo not in ANGULOS:
        angulo = ANGULO_PADRAO
    tecnologia = str(tecnologia or SOFT_CLOSE).upper()
    if tecnologia not in TECNOLOGIAS:
        tecnologia = SOFT_CLOSE
    try:
        caneco = _caneco(caneco)
    except (TypeError, ValueError):
        caneco = CANECO_PADRAO_MM
    if caneco not in CANECOS:
        caneco = CANECO_PADRAO_MM
    fixacao = str(fixacao or CLICK).upper()
    if fixacao not in FIXACOES:
        fixacao = CLICK
    return {'tipo': tipo, 'nome_tipo': TIPOS[tipo]['nome'], 'angulo': angulo,
            'abertura_zero': abertura_zero(angulo), 'tecnologia': tecnologia,
            'nome_tecnologia': TECNOLOGIAS[tecnologia], 'caneco_mm': caneco,
            'caneco': CANECOS[caneco], 'fixacao': fixacao, 'nome_fixacao': FIXACOES[fixacao]}


def codigo_bom(tipo=RETA, angulo=ANGULO_PADRAO, tecnologia=SOFT_CLOSE, caneco=CANECO_PADRAO_MM,
               fixacao=CLICK):
    """Código da lista de ferragens, ex. `DOBRADICA_RETA_110` ou `DOBRADICA_RETA_155_TIP_ON`.

    A configuração padrão (reta 110° soft-close Ø35 click) mantém o código genérico antigo `DOBRADICA`, para não
    quebrar a paridade 026 nem a lista de corte existente; só a configuração diferente ganha código próprio.
    """
    dados = modelo_dobradica(tipo, angulo, tecnologia, caneco, fixacao)
    if (dados['tipo'], dados['angulo'], dados['tecnologia'], dados['caneco_mm'], dados['fixacao']) == (
            RETA, ANGULO_PADRAO, SOFT_CLOSE, CANECO_PADRAO_MM, CLICK):
        return DOBRADICA
    codigo = f"DOBRADICA_{dados['tipo']}_{dados['angulo']}"
    if dados['tecnologia'] != SOFT_CLOSE:
        codigo += f"_{dados['tecnologia']}"
    if dados['caneco_mm'] != CANECO_PADRAO_MM:
        codigo += f"_C{dados['caneco_mm']}"
    return codigo


def nome_bom(tipo=RETA, angulo=ANGULO_PADRAO, tecnologia=SOFT_CLOSE, caneco=CANECO_PADRAO_MM,
             fixacao=CLICK):
    """Nome da lista de ferragens da dobradiça configurada."""
    dados = modelo_dobradica(tipo, angulo, tecnologia, caneco, fixacao)
    return (f"Dobradiça {dados['nome_tipo'].split(' (')[0].lower()} {dados['angulo']}° "
            f"({dados['nome_tecnologia'].split(' (')[0].lower()}, caneco Ø{dados['caneco_mm']})")


def validar_dobradica(tipo=RETA, angulo=ANGULO_PADRAO, tem_gaveta_interna=False, folga_perimetral_mm=None):
    """[str] dos problemas da dobradiça escolhida (RF03); lista vazia = combinação válida."""
    dados = modelo_dobradica(tipo, angulo)
    problemas = []
    if tem_gaveta_interna and not dados['abertura_zero']:
        problemas.append(
            f"Gaveta interna atrás de porta de giro exige dobradiça de 155° ou 165° (abertura zero); "
            f"a de {dados['angulo']}° colide com a gaveta ao abrir")
    if dados['tipo'] == SUPERCURVA and folga_perimetral_mm is not None \
            and float(folga_perimetral_mm) < FOLGA_PERIMETRAL_MIN_MM - 1e-9:
        problemas.append(
            f"Dobradiça supercurva (embutida) exige folga perimetral de 2 a 3 mm; "
            f"a folga atual é de {float(folga_perimetral_mm):g} mm")
    return problemas


def quantidade(altura):
    """Número de dobradiças de uma folha pela altura, em milímetros (2 até 900, 5 acima de 2100).

    RN01 (elicitação v2, §6): 2 até 900 mm, 3 até 1600 mm, 4 até 2100 mm, 5 acima de 2100 mm.
    Decisão do Leonardo (2026-12-05): vale a elicitação, 2100 mm.
    """
    altura = float(altura)
    if altura <= 900.0:
        return 2
    if altura <= 1600.0:
        return 3
    if altura <= 2100.0:
        return 4
    return 5


def alturas(altura):
    """Z central de cada dobradiça, de baixo para cima, na folha de altura `altura`."""
    altura = float(altura)
    total = quantidade(altura)
    if altura <= 2.0 * DISTANCIA_DAS_PONTAS:
        passo = altura / (total + 1.0)          # folha baixa: distribui sem passar das bordas
        return [passo * (indice + 1) for indice in range(total)]
    inferior, superior = DISTANCIA_DAS_PONTAS, altura - DISTANCIA_DAS_PONTAS
    if total == 2:
        return [inferior, superior]
    passo = (superior - inferior) / (total - 1)
    return [inferior + passo * indice for indice in range(total)]


def _caixa(x0, x1, y0, y1, z0, z1):
    return ((x0, y0, z0), (x1, y1, z1))


# Dobradiça articulada procedural (opção 2, decisão do Leonardo 2026-12-05): as entradas do catálogo sem
# malha (RETA_95, RETA_155 e a genérica) geram cada dobradiça em 5 partes — placa e braço parados na lateral
# (a terra do 4-barras), copo girando com a folha (o acoplador) e os dois elos articulando entre os pivôs —
# em vez do bloco rígido único. As malhas Hettich (Sensys/Quadro) continuam rígidas (1 objeto), como antes.
DOBRADICA_PLACA, DOBRADICA_COPO, DOBRADICA_BRACO = 'DOBRADICA_PLACA', 'DOBRADICA_COPO', 'DOBRADICA_BRACO'
DOBRADICA_ELO_2, DOBRADICA_ELO_3 = 'DOBRADICA_ELO_2', 'DOBRADICA_ELO_3'
PARTES = (DOBRADICA_PLACA, DOBRADICA_COPO, DOBRADICA_BRACO, DOBRADICA_ELO_2, DOBRADICA_ELO_3)

# Altura dos elos (espessura em Z), em mm, medida nos STEPs oficiais da Blum (71B3550), 2026-12-05.
ELO_2_ALTURA_MM = 14.55
ELO_3_ALTURA_MM = 7.30

# Ângulo da terra (J_A–J_D) com a transversal da folha, em graus: ±60° põe os dois pivôs fixos dentro
# da caixa do braço (u 0–9,25) e os dois do copo fora dela (u 19,61/25,37) — ver `calibracao_quatro_barras`.
TERRA_ANGULO_GRAUS = 60.0

# Medidas verificadas no modelo Blum CLIP top BLUMOTION 110° insert (Jony Flaer, 3D Warehouse), em mm,
# medidas em 2026-12-05: caneco Ø34,4–34,8 mm, placa 57×22×3,2 mm, total 45,10×80,73×57,00 mm. O modelo
# em si NÃO entrou no repo (licença General Model License: sem redistribuição avulsa nem sublicenciamento
# GPL) — só as medidas foram aproveitadas. A profundidade do copo (12,7 mm) e a altura do braço
# (16,76 mm) vêm dos STEPs oficiais da Blum (71B3550), medidos em 2026-12-05 (ver MEDICOES.md em
# ferragens-downloads/blum-oficiais/) — o modelo do 3D Warehouse media ~13,5 mm e 12,0 mm.
CANECO_ARTICULADO_MM = 34.5
COPO_PROFUNDIDADE_MM = 12.7
PLACA_ALTURA_MM = 57.0
PLACA_PROFUNDIDADE_MM = 22.0
PLACA_ESPESSURA_MM = 3.2
COMPRIMENTO_TOTAL_MM = 80.73   # da boca do copo ao fim da placa, medido no Blum (o anexo tinha 87,8)
BRACO_LARGURA_MM = 9.25
BRACO_ALTURA_MM = 16.76
# O braço entra até o fundo do copo (a profundidade dele) e fica parado: no 4-barras ele é a terra,
# junto com a placa — os pinos estimados do desenho anterior (2 pinos, erro de ~9 mm a 95°) foram
# substituídos pelos 4 pivôs medidos, resolvidos em `quatro_barras.py` e calibrados aqui.


def sinal_uv(lado, sentido, traseira=False):
    """Sinal do giro da folha no referencial (u, v) da dobradiça: −1 abre para fora, +1 para dentro.

    (u, v): u da borda da dobradiça para dentro da folha, v da boca do copo para dentro do armário. O
    giro no armário é `sinal_de_giro(lado, sentido)`; o mapa (u, v) → (x, y) espelha em X quando o lado
    é DIREITA e em Y quando a folha é traseira, então o sinal em (u, v) é d·a·s. `sentido` é o sentido
    bruto do spec (`porta_sentido`): a traseira espelha o sentido da frente, então `traseira=True`
    inverte por dentro — frente e traseira têm o mesmo sinal em (u, v) para o mesmo sentido de abertura.
    """
    sentido = str(sentido or 'FORA').upper()
    if sentido not in ('FORA', 'DENTRO'):
        sentido = 'FORA'
    if traseira:
        sentido = 'DENTRO' if sentido == 'FORA' else 'FORA'
    dentro = -1.0 if lado == DIREITA else 1.0
    para_armario = -1.0 if traseira else 1.0
    return int(dentro * para_armario * portas_mod.sinal_de_giro(lado, sentido))


def calibracao_quatro_barras(caixa_porta, lado, sentido, traseira=False, centro_z=0.0):
    """Pivôs do 4-barras no referencial do armário, em mm, para a folha fechada (fase 2).

    Devolve `{'J_A': ..., 'J_B': ..., 'J_C': ..., 'J_D': ..., 'espelhado': ..., 'beta_graus': ...}`,
    cada pivô (x, y, z) no referencial do armário. `sentido` é o sentido bruto do spec (`porta_sentido`):
    a traseira espelha o sentido da frente (ver `sinal_uv`), então `traseira=True` inverte por dentro.

    O centro do copo fica em (22,5, 0) no referencial (u, v) — a âncora do caneco — e a terra (J_A–J_D)
    faz ±60° com a transversal: com isso os dois pivôs fixos caem dentro da caixa do braço (u 0–9,25)
    e os dois do copo fora dela (u 19,61/25,37). O sinal em (u, v) decide o ramo: −1 abre para fora
    (espelhado, β = +60°) e +1 para dentro (β = −60°). Só os comprimentos dos elos entram — a pose
    plana/canônica do STEP não é copiada (MEDICOES.md em `ferragens-downloads/blum-oficiais/`).
    """
    esquerda = lado != DIREITA
    borda = caixa_porta[0][0] if esquerda else caixa_porta[1][0]
    yv = caixa_porta[0][1] if traseira else caixa_porta[1][1]
    dentro = 1.0 if esquerda else -1.0
    para_armario = -1.0 if traseira else 1.0
    s_uv = sinal_uv(lado, sentido, traseira)
    espelhado = s_uv < 0
    beta = TERRA_ANGULO_GRAUS if espelhado else -TERRA_ANGULO_GRAUS
    rad = math.radians(beta)
    cosseno, seno = math.cos(rad), math.sin(rad)

    def girar(ponto):
        return (ponto[0] * cosseno - ponto[1] * seno, ponto[0] * seno + ponto[1] * cosseno)

    ja_l, jb_l, jc_l, jd_l = quatro_barras_mod.pivos_locais(0.0, espelhado)
    meio_l = ((jb_l[0] + jc_l[0]) / 2.0, (jb_l[1] + jc_l[1]) / 2.0)
    meio_girado = girar(meio_l)
    ja_uv = (DISTANCIA_CANECO_BORDA_MM - meio_girado[0], -meio_girado[1])
    pivos = {}
    for chave, local in (('J_A', ja_l), ('J_B', jb_l), ('J_C', jc_l), ('J_D', jd_l)):
        girado = girar(local)
        u, v = ja_uv[0] + girado[0], ja_uv[1] + girado[1]
        pivos[chave] = (borda + dentro * u, yv + para_armario * v, float(centro_z))
    pivos['espelhado'] = espelhado
    pivos['beta_graus'] = beta
    return pivos


def _caixas_procedurais(caixa_porta, lado, centro_z, traseira, sentido='FORA'):
    """{código da parte: caixa} das 5 partes da dobradiça articulada procedural, em mm, ou `None`.

    O copo fica no verso da folha (boca no verso, fundo 12,7 mm para dentro da folha); a placa fica parada
    na lateral, no fim do braço; o braço vai do fundo do copo ao centro da placa e fica parado (é a terra do
    4-barras, junto com a placa). Os elos têm os pivôs do 4-barras como cantos opostos (`calibracao_quatro_barras`):
    elo 2 entre J_A e J_B, elo 3 entre J_D e J_C. `None` quando não cabe: folha mais estreita que o copo
    (39,75 mm) ou armário raso demais para a placa — o bloco único voltava `[]` no mesmo caso.
    """
    (x0, y0, z0), (x1, y1, z1) = caixa_porta
    esquerda = lado != DIREITA
    borda = x0 if esquerda else x1
    dentro = 1.0 if esquerda else -1.0
    yv = y0 if traseira else y1
    para_dentro = -1.0 if traseira else 1.0
    if (x1 - x0) < DISTANCIA_CANECO_BORDA_MM + CANECO_ARTICULADO_MM / 2.0:
        return None
    # Alcance da boca do copo ao fim da placa (Blum: 80,73 − 13,5 = 67,23), encurtado na frente quando
    # o armário é raso demais para a placa inteira — o bloco único encurtava o braço do mesmo jeito.
    alcance = COMPRIMENTO_TOTAL_MM - COPO_PROFUNDIDADE_MM
    if not traseira:
        alcance = min(alcance, max(0.0, -yv - 5.0))
    if alcance <= 0.0:
        return None

    def faixa_z(meia_altura):
        return max(z0, centro_z - meia_altura), min(z1, centro_z + meia_altura)

    raio = CANECO_ARTICULADO_MM / 2.0
    copo_z = faixa_z(raio)
    placa_z = faixa_z(PLACA_ALTURA_MM / 2.0)
    braco_z = faixa_z(BRACO_ALTURA_MM / 2.0)
    elo_2_z = faixa_z(ELO_2_ALTURA_MM / 2.0)
    elo_3_z = faixa_z(ELO_3_ALTURA_MM / 2.0)
    if copo_z[1] <= copo_z[0] or placa_z[1] <= placa_z[0] or braco_z[1] <= braco_z[0] \
            or elo_2_z[1] <= elo_2_z[0] or elo_3_z[1] <= elo_3_z[0]:
        return None
    ax = borda + dentro * DISTANCIA_CANECO_BORDA_MM
    copo_y = sorted((yv, yv - para_dentro * COPO_PROFUNDIDADE_MM))
    copo = _caixa(ax - raio, ax + raio, copo_y[0], copo_y[1], copo_z[0], copo_z[1])
    placa_x = sorted((borda, borda + dentro * PLACA_ESPESSURA_MM))
    placa_y = sorted((yv + para_dentro * (alcance - PLACA_PROFUNDIDADE_MM),
                      yv + para_dentro * alcance))
    placa = _caixa(placa_x[0], placa_x[1], placa_y[0], placa_y[1], placa_z[0], placa_z[1])
    braco_x = sorted((borda, borda + dentro * BRACO_LARGURA_MM))
    pino_placa_y = (placa_y[0] + placa_y[1]) / 2.0
    # O braço vai do fundo do copo ao centro da placa e fica parado: é a terra do 4-barras.
    braco_y = sorted((yv - para_dentro * COPO_PROFUNDIDADE_MM, pino_placa_y))
    braco = _caixa(braco_x[0], braco_x[1], braco_y[0], braco_y[1], braco_z[0], braco_z[1])
    # Os elos têm os pivôs do 4-barras como cantos opostos da caixa (a caixa é o envelope do elo).
    pivos = calibracao_quatro_barras(caixa_porta, lado, sentido, traseira, centro_z)
    ja, jb, jc, jd = pivos['J_A'], pivos['J_B'], pivos['J_C'], pivos['J_D']
    elo_2 = _caixa(min(ja[0], jb[0]), max(ja[0], jb[0]), min(ja[1], jb[1]), max(ja[1], jb[1]),
                   elo_2_z[0], elo_2_z[1])
    elo_3 = _caixa(min(jd[0], jc[0]), max(jd[0], jc[0]), min(jd[1], jc[1]), max(jd[1], jc[1]),
                   elo_3_z[0], elo_3_z[1])
    return {DOBRADICA_PLACA: placa, DOBRADICA_COPO: copo, DOBRADICA_BRACO: braco,
            DOBRADICA_ELO_2: elo_2, DOBRADICA_ELO_3: elo_3}


def _parte(nome, lado, caixa, espessura, graus, dados, ancora=None, traseira=False,
           ferragem=None, movel=None, curso=None, eixo=None, conjunto=None):
    """Uma dobradiça: `papel` vazio e o papel em `ferragem`, fora do plano de chapa.

    `ancora` é o centro do caneco Ø35 no referencial do armário (só nos modelos Hettich medidos):
    é ela que posiciona a malha, não a bbox — ver `ancora_caneco`. `traseira` marca a dobradiça
    da porta de trás da ilha dupla-face: o `build` usa a variante da malha espelhada em Y.
    Nas partes da articulada procedural, `ferragem` é o código da parte (`DOBRADICA_PLACA`,
    `DOBRADICA_COPO`, `DOBRADICA_BRACO`, `DOBRADICA_ELO_2` ou `DOBRADICA_ELO_3`), `movel`/`curso`/
    `eixo` são os da parte (placa e braço são imóveis, com curso 0); o resto mantém os valores do
    bloco único.
    """
    return {'papel': '', 'ferragem': DOBRADICA if ferragem is None else ferragem, 'nome': nome,
            'box': caixa, 'espessura': espessura, 'material': 'FERRAGEM',
            'movel': True if movel is None else movel,
            'curso': graus if curso is None else curso,
            'eixo': 'GIRO' if eixo is None else eixo, 'lado': lado,
            'conjunto': caixa if conjunto is None else conjunto,
            'dobradica_tipo': dados['tipo'], 'dobradica_angulo': dados['angulo'],
            'dobradica_tecnologia': dados['tecnologia'], 'caneco_mm': dados['caneco_mm'],
            'ancora': ancora, 'traseira': traseira}


def _pecas_procedurais(caixa_porta, lado, indice, graus, dados, traseira, sentido='FORA'):
    """[dict] das dobradiças articuladas procedurais de uma folha, em milímetros, de baixo para cima.

    Sem malha (entradas `null` do registro: RETA_95, RETA_155 e a genérica): cada dobradiça vira 5
    partes — placa e braço parados na lateral (a terra do 4-barras), copo no verso da folha (o
    acoplador) e os dois elos articulando entre os pivôs — na ordem placa, copo, braço, elo 2, elo 3.
    `[]` quando não cabe (folha mais estreita que o copo ou armário raso demais para a placa), como o
    bloco único voltava `[]` quando o braço não cabia.
    """
    (x0, y0, z0), (x1, y1, z1) = caixa_porta
    altura = z1 - z0
    if altura <= 0.0 or (x1 - x0) <= 0.0:
        return []
    nome_folha = f"porta traseira {indice}" if traseira else f"porta {indice}"
    rotulos = ((DOBRADICA_PLACA, 'Placa', False, 0.0),
               (DOBRADICA_COPO, 'Copo', True, graus),
               (DOBRADICA_BRACO, 'Braço', False, 0.0),
               (DOBRADICA_ELO_2, 'Elo 2', True, graus),
               (DOBRADICA_ELO_3, 'Elo 3', True, graus))
    itens = []
    for numero, centro in enumerate(alturas(altura), start=1):
        caixas = _caixas_procedurais(caixa_porta, lado, z0 + centro, traseira, sentido)
        if caixas is None:
            return []
        envelope = _caixa(min(c[0][0] for c in caixas.values()), max(c[1][0] for c in caixas.values()),
                          min(c[0][1] for c in caixas.values()), max(c[1][1] for c in caixas.values()),
                          min(c[0][2] for c in caixas.values()), max(c[1][2] for c in caixas.values()))
        for ferragem, rotulo, movel, curso in rotulos:
            caixa = caixas[ferragem]
            itens.append(_parte(f"{rotulo} da dobradiça {numero} da {nome_folha}", lado, caixa,
                                caixa[1][0] - caixa[0][0], graus, dados, None, traseira,
                                ferragem=ferragem, movel=movel, curso=curso, conjunto=envelope))
    return itens


def pecas(caixa_porta, lado, indice, graus=portas_mod.ABERTURA_GRAUS, tipo=RETA, angulo=ANGULO_PADRAO,
          tecnologia=SOFT_CLOSE, caneco=CANECO_PADRAO_MM, fixacao=CLICK, traseira=False,
          sentido='FORA'):
    """[dict] das dobradiças de uma folha de porta, em milímetros, de baixo para cima.

    `caixa_porta` é a caixa da folha no referencial do armário e `lado` é a aresta da dobradiça
    (`ESQUERDA`/`DIREITA`). O copo fica no verso da porta (a face voltada para o interior do
    armário) e o braço entra no armário; a espessura do modelo vai da aresta da dobradiça para
    dentro da folha. `graus` é o curso de abertura da animação (95° do `portas`); `angulo` é o
    ângulo máximo da dobradiça escolhida no catálogo. `sentido` é o sentido bruto do spec
    (`porta_sentido`): calibra os pivôs do 4-barras (a traseira espelha por dentro, ver
    `calibracao_quatro_barras`).
    Sem malha (entradas `null` do registro), cada dobradiça vira 5 dicts — placa, copo, braço, elo 2
    e elo 3 — na ordem placa, copo, braço, elo 2, elo 3 (ver `_pecas_procedurais`); com malha Hettich,
    1 dict por dobradiça, como antes.
    `traseira` é a folha de trás da ilha dupla-face: o verso dela é o `y0` da caixa (não o `y1`), então
    a âncora e a caixa espelham em Y — o copo fica dentro da folha e o braço entra no armário, como na
    frente — e o nome vira "da porta traseira M", para a dobradiça pertencer à folha dela.
    """
    (x0, y0, z0), (x1, y1, z1) = caixa_porta
    altura, largura_folha = z1 - z0, x1 - x0
    if altura <= 0.0 or largura_folha <= 0.0:
        return []
    dados = modelo_dobradica(tipo, angulo, tecnologia, caneco, fixacao)
    modelo_het = hettich(tipo, angulo)
    if modelo_het is None:
        # Sem malha: a articulada procedural, em 5 partes (o bloco único era 1 dict por dobradiça).
        return _pecas_procedurais(caixa_porta, lado, indice, graus, dados, traseira, sentido)
    nome_folha = f"porta traseira {indice}" if traseira else f"porta {indice}"
    itens = []
    for numero, centro in enumerate(alturas(altura), start=1):
        # Malha medida: a caixa é a bbox Hettich posicionada pela âncora do caneco.
        ancora = ancora_caneco(caixa_porta, lado, z0 + centro, traseira)
        caixa = _caixa_hettich(ancora, lado, modelo_het, traseira)
        espessura = caixa[1][0] - caixa[0][0]
        itens.append(_parte(f"Dobradiça {numero} da {nome_folha}", lado,
                            caixa, espessura, graus, dados, ancora, traseira))
    return itens
