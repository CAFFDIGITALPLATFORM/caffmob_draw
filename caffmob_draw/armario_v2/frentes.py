"""Estilos de porta/frente da galeria (032, Pacote E): as 17 frentes da Imagem 9.

Python puro. Cada estilo tem (id, rótulo, descrição, geometria):

- geometria 'plana' = a folha é a chapa plana de sempre; o que muda são acabamento e parâmetros;
- geometria 'perfil' = a folha nasce com o relevo desenhado na própria malha (`relevo.malha_da_folha`)
  e a operação CNC no dado de usinagem (`relevo.usinagem_da_folha`) — decisão 13, os dois lados.

Fonte: `_reversa_forward/032-galeria/especificacao-tabelas-transcritas.md`, Imagem 9.
"""

# (id, rótulo, descrição, geometria)
ESTILOS = (
    ('RETA', "Reta", "MDF plano, bordas retas, fitamento perimetral 0,45–2 mm.", 'plana'),
    ('LISA', "Lisa", "Minimalista, sem relevos, bordas levemente boleadas/laqueadas — diferente da Reta.",
     'plana'),
    ('ALMOFADA', "Almofada", "Painel em relevo (almofada central): moldura 70 mm + painel chanfrado "
     "no plano da face.", 'perfil'),
    ('FRESADA', "Fresada", "Fresa decorativa na folha: rebaixo de 5 mm com fresa Ø12 mm, quadro 60 mm.",
     'perfil'),
    ('FRESADA_02', "Fresada 02", "Friso duplo / moldura escalonada: dois passes de fresa (5 mm + "
     "2,5 mm).", 'perfil'),
    ('COLONIAL', "Colonial", "Perfil colonial: moldura escalonada + painel chanfrado.", 'perfil'),
    ('COLONIAL_02', "Colonial 02", "Arco abatido no topo do painel interno (flecha 50 mm).", 'perfil'),
    ('COLONIAL_03', "Colonial 03", 'Arco "chapéu de gendarme" no topo do painel interno (flecha 50 mm).',
     'perfil'),
    ('BICOLOR', "Bicolor", "Quadro externo em um material/cor + miolo central em outro (2 materiais "
     "independentes, quadro 60 mm).", 'perfil'),
    ('GOLA_HORIZONTAL', "Gola Horizontal", "Puxador GOLA (horizontal por construção).", 'plana'),
    ('GOLA_VERTICAL', "Gola Vertical", "Puxador GOLA com orientação vertical.", 'plana'),
    ('GOLA_VERTICAL_2L', "Gola Vertical 2L", "Perfil metálico em AMBOS os lados verticais (2 Lados), "
     "estética simétrica.", 'plana'),
    ('BORDA_ALUMINIO', "Borda Alumínio", "Perfil de alumínio nos 4 LADOS da porta (proteção/acabamento, "
     "áreas úmidas), filete visível 2–8 mm, canto meia-esquadria 45°.", 'plana'),
    ('CAVA_HORIZONTAL', "Cava Horizontal", "Puxador CAVA (horizontal por construção).", 'plana'),
    ('CAVA_VERTICAL', "Cava Vertical", "Puxador CAVA com orientação vertical.", 'plana'),
    ('CHANFRADA', "Chanfrada", "Moldura com chanfro interno de 45°.", 'perfil'),
    ('COUNTRY', "Country", "Travessas em Z ou X sobre o painel (réguas 80 mm, relevo 8 mm).", 'perfil'),
)

# Parâmetros da tabela por estilo (faixas em mm, quando a tabela dá). Os padrões do relevo estão em
# `relevo.py` (mesma fonte: Imagem 9; onde a tabela não dá número, o padrão é hipótese documentada).
PARAMETROS = {
    'RETA': {'fita_borda_min_mm': 0.45, 'fita_borda_max_mm': 2.0},
    'LISA': {'acabamento': 'laca fosca/brilho', 'borda': 'levemente boleada'},
    'ALMOFADA': {'quadro_min_mm': 50.0, 'quadro_max_mm': 90.0, 'quadro_mm': 70.0,
                 'profundidade_rebaixo_mm': 5.0, 'chanfro_mm': 6.0},
    'FRESADA': {'quadro_min_mm': 45.0, 'quadro_max_mm': 80.0, 'quadro_mm': 60.0,
                'profundidade_usinagem_min_mm': 4.0, 'profundidade_usinagem_max_mm': 6.0,
                'profundidade_usinagem_mm': 5.0, 'fresa_mm': 12.0},
    'FRESADA_02': {'quadro_mm': 60.0, 'profundidade_usinagem_mm': 5.0, 'fresa_mm': 12.0,
                   'degrau_mm': 25.0, 'profundidade_degrau_mm': 2.5},
    'COLONIAL': {'quadro_min_mm': 50.0, 'quadro_max_mm': 90.0, 'quadro_mm': 70.0,
                 'profundidade_rebaixo_mm': 5.0, 'chanfro_mm': 6.0,
                 'degrau_mm': 25.0, 'profundidade_degrau_mm': 2.5},
    'COLONIAL_02': {'quadro_mm': 70.0, 'arco': 'abatido', 'arco_flecha_mm': 50.0,
                    'profundidade_rebaixo_mm': 5.0},
    'COLONIAL_03': {'quadro_mm': 70.0, 'arco': 'chapéu de gendarme', 'arco_flecha_mm': 50.0,
                    'profundidade_rebaixo_mm': 5.0},
    'BICOLOR': {'quadro_min_mm': 45.0, 'quadro_max_mm': 80.0, 'quadro_mm': 60.0, 'materiais': 2,
                'miolo_recuo_mm': 2.0},
    'BORDA_ALUMINIO': {'filete_min_mm': 2.0, 'filete_max_mm': 8.0, 'canto': 'meia-esquadria 45°'},
    'GOLA_VERTICAL_2L': {'lados': 2, 'simetrica': True},
    'CHANFRADA': {'quadro_mm': 60.0, 'profundidade_mm': 5.0, 'chanfro_graus': 45.0, 'fresa_mm': 12.0},
    'COUNTRY': {'desenhos': ('Z', 'X', 'DIAGONAL'), 'regua_mm': 80.0, 'relevo_mm': 8.0},
}

VALIDOS = tuple(estilo[0] for estilo in ESTILOS)


def estilo_por_id(estilo_id):
    """Linha do registro pelo id, ou `None`."""
    for estilo in ESTILOS:
        if estilo[0] == estilo_id:
            return estilo
    return None


def geometria_pendente(estilo_id):
    """`True` quando o estilo precisa de relevo/perfil que o construtor ainda não desenha."""
    estilo = estilo_por_id(estilo_id)
    return estilo is not None and estilo[3] == 'perfil_pendente'
