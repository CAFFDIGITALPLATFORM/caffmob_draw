"""BOM do armario v2 (spec 7): chapas, fita de borda, ferragens e acessorios.

Python puro, milimetros na entrada. Trabalha sobre as pecas que o Gerar deixou na cena (cada uma ja traz
comprimento_mm, largura_mm, espessura_mm, material e as quatro fitas), entao o BOM sai do que existe de verdade e nao
de uma segunda conta.
"""

CHAPA_COMPRIMENTO, CHAPA_LARGURA = 2750.0, 1850.0
APROVEITAMENTO = 0.72              # estimativa conservadora da area util de uma chapa
QUEBRA_FITA = 0.10                 # margem de quebra da fita (spec 7)
FITA_LARGURA = 22.0
ESP_FINA, ESP_GROSSA = 0.45, 1.0   # fita fina de selagem e fita grossa de frente
PARAFUSOS_POR_FRENTE = 4
MINIFIX_POR_MODULO = 4
MINIFIX_POR_PRATELEIRA = 4


def chapas(partes):
    """[{espessura, material, m2}] das chapas de MDF, somadas por espessura e material."""
    area = {}
    for peca in partes:
        esp = float(peca.get('espessura_mm') or 0.0)
        comp = float(peca.get('comprimento_mm') or 0.0)
        larg = float(peca.get('largura_mm') or 0.0)
        material = str(peca.get('material') or '')
        if esp <= 0.0 or comp <= 0.0 or larg <= 0.0 or material.upper() == 'FERRAGEM':
            continue      # ferragem (corredica, dobradica) nao e chapa de MDF
        chave = (round(esp, 1), material)
        area[chave] = area.get(chave, 0.0) + (comp * larg) / 1000000.0
    return [{'espessura': chave[0], 'material': chave[1], 'm2': round(valor, 3)}
            for chave, valor in sorted(area.items())]


def chapas_estimadas(m2):
    """Numero estimado de chapas (2750 x 1850) para uma metragem quadrada liquida."""
    util = (CHAPA_COMPRIMENTO * CHAPA_LARGURA) / 1000000.0 * APROVEITAMENTO
    if util <= 0.0:
        return 0
    return max(1, int(round(float(m2) / util + 0.4999)))


def fitas(partes):
    """[{largura, espessura, metros}] da fita de borda, com a margem de quebra."""
    metros = {}
    for peca in partes:
        comp = float(peca.get('comprimento_mm') or 0.0) / 1000.0
        larg = float(peca.get('largura_mm') or 0.0) / 1000.0
        if comp <= 0.0 or larg <= 0.0:
            continue
        bordas = ((peca.get('fita_l1'), comp, ESP_GROSSA), (peca.get('fita_l2'), comp, ESP_FINA),
                  (peca.get('fita_w1'), larg, ESP_FINA), (peca.get('fita_w2'), larg, ESP_FINA))
        for ativa, tamanho, esp in bordas:
            if not ativa:
                continue
            chave = (FITA_LARGURA, esp)
            metros[chave] = metros.get(chave, 0.0) + tamanho
    return [{'largura': chave[0], 'espessura': chave[1], 'metros': round(valor * (1.0 + QUEBRA_FITA), 2)}
            for chave, valor in sorted(metros.items())]


def ferragens(n_gavetas=0, n_portas=0, n_prateleiras=0, oculta=False):
    """[{code, name, quantity, unit}] da ferragem de montagem e do movimento do modulo."""
    linhas = []
    if n_gavetas:
        linhas.append({'code': 'CORREDICA', 'name': 'Par de corredicas', 'quantity': int(n_gavetas), 'unit': 'par'})
    if n_gavetas and oculta:
        linhas.append({'code': 'CLIP_ACOPLAMENTO', 'name': 'Clips de acoplamento e regulagem',
                       'quantity': int(n_gavetas), 'unit': 'par'})
    frentes = int(n_gavetas) + int(n_portas)
    if frentes:
        linhas.append({'code': 'PARAFUSO_FRENTE', 'name': 'Parafuso de frente 3,5 x 25 mm',
                       'quantity': frentes * PARAFUSOS_POR_FRENTE, 'unit': 'un'})
    minifix = MINIFIX_POR_MODULO + int(n_prateleiras) * MINIFIX_POR_PRATELEIRA
    linhas.append({'code': 'MINIFIX', 'name': 'Minifix (tambor + pino + bucha)', 'quantity': minifix, 'unit': 'kit'})
    linhas.append({'code': 'TAPA_FURO', 'name': 'Tapa-furo na cor da caixaria', 'quantity': minifix, 'unit': 'un'})
    return linhas


def acessorios(spec, n_gavetas=0, area_gavetas_m2=0.0, metros_perfil_led=0.0):
    """[{code, name, quantity, unit}] dos acessorios internos opcionais (spec 7).

    O `KIT_LED` é o kit genérico com sensor do `acessorio_led` antigo; o perfil da fita do nicho entra à parte, em
    metros (`PERFIL_LED`), sem duplicar o kit.
    """
    from . import nicho as nicho_mod
    from . import relevo as relevo_mod

    linhas = []
    if getattr(spec, 'acessorio_tapete', False) and area_gavetas_m2 > 0.0:
        linhas.append({'code': 'TAPETE', 'name': 'Tapete antiderrapante (fundo das gavetas)',
                       'quantity': round(area_gavetas_m2, 2), 'unit': 'm2'})
    if getattr(spec, 'acessorio_divisor', False) and n_gavetas:
        linhas.append({'code': 'DIVISOR_TALHERES', 'name': 'Divisor de talheres sob medida',
                       'quantity': int(n_gavetas), 'unit': 'un'})
    if getattr(spec, 'acessorio_led', False):
        linhas.append({'code': 'KIT_LED', 'name': 'Kit de iluminacao LED com sensor', 'quantity': 1, 'unit': 'kit'})
    if getattr(spec, 'led_ativo', False):
        linhas.extend(nicho_mod.linhas_bom(metros_perfil_led))
    if getattr(spec, 'acessorio_lixeira', False):
        linhas.append({'code': 'LIXEIRA', 'name': 'Lixeira embutida', 'quantity': 1, 'unit': 'un'})
    # Frentes especiais da galeria (032, Pacote E).
    if getattr(spec, 'pistao', False):
        # Pistão da basculante: 2 unidades por folha. Modelo definido por Leonardo (2026-12-04):
        # Blum Aventos HK/HL (item 3Gav+1B 800 mm, Imagem 2 dos Altos).
        linhas.append({'code': 'PISTAO_BASCULANTE', 'name': 'Pistão Blum Aventos HK/HL para porta basculante',
                       'quantity': 2, 'unit': 'un'})
    if getattr(spec, 'bifold', False):
        n_folhas = max(2, int(getattr(spec, 'porta_folhas', 2) or 2))
        linhas.append({'code': 'DOBRADICA_BIFOLD', 'name': 'Dobradiça intermediária bifold',
                       'quantity': n_folhas - 1, 'unit': 'un'})
    if getattr(spec, 'borda_aluminio', False):
        from . import spec as spec_mod

        n_folhas = max(1, int(getattr(spec, 'porta_folhas', 1) or 1))
        folha_largura = spec_mod.largura_interna(spec) / n_folhas
        perimetro = 2.0 * (folha_largura + spec_mod.altura_interna(spec)) / 1000.0 * n_folhas
        # Perfil de alumínio nos 4 LADOS da porta (proteção/acabamento, áreas úmidas), filete visível
        # 2–8 mm, canto meia-esquadria 45° — não é só "moldura perimetral na frente".
        filete = float(getattr(spec, 'borda_aluminio_filete_mm', 4.0) or 4.0)
        linhas.append({'code': 'BORDA_ALUMINIO',
                       'name': (f"Perfil de alumínio nos 4 lados da porta "
                                f"(filete {filete:g} mm, meia-esquadria 45°)"),
                       'quantity': round(perimetro, 2), 'unit': 'm'})
    # Relevo das frentes perfiladas (032, decisão 13): o material extra do quadro/miolo — o miolo
    # bicolor e as réguas do Country são chapas a mais, porque a folha conta a área inteira no plano
    # de chapas.
    linhas.extend(relevo_mod.linhas_bom(spec))
    return linhas
