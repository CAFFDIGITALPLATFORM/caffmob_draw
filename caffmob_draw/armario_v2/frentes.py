"""Estilos de porta/frente da galeria (032, Pacote E): as 17 frentes da Imagem 9.

Python puro. Cada estilo tem (id, rótulo, descrição, geometria):

- geometria 'plana' = a folha é a chapa plana de sempre; o que muda são acabamento e parâmetros;
- geometria 'perfil_pendente' = a folha precisa de relevo/perfil desenhado na geometria do construtor
  (P3); o estilo já fica registrado no `spec` (`frente_estilo`) com os parâmetros da tabela, mas a
  folha nasce plana até lá — sem inventar que o relevo existe.

Fonte: `_reversa_forward/032-galeria/especificacao-tabelas-transcritas.md`, Imagem 9.
"""

# (id, rótulo, descrição, geometria)
ESTILOS = (
    ('RETA', "Reta", "MDF plano, bordas retas, fitamento perimetral 0,45–2 mm.", 'plana'),
    ('LISA', "Lisa", "Minimalista, sem relevos, bordas levemente boleadas/laqueadas — diferente da Reta.",
     'plana'),
    ('ALMOFADA', "Almofada", "Painel em relevo (almofada central); relevo geométrico pendente (P3).",
     'perfil_pendente'),
    ('FRESADA', "Fresada", "Fresa decorativa na folha; relevo geométrico pendente (P3).", 'perfil_pendente'),
    ('FRESADA_02', "Fresada 02", "Friso duplo / moldura escalonada; relevo geométrico pendente (P3).",
     'perfil_pendente'),
    ('COLONIAL', "Colonial", "Perfil colonial; relevo geométrico pendente (P3).", 'perfil_pendente'),
    ('COLONIAL_02', "Colonial 02", "Arco abatido; relevo geométrico pendente (P3).", 'perfil_pendente'),
    ('COLONIAL_03', "Colonial 03", 'Arco "chapéu de gendarme"; relevo geométrico pendente (P3).',
     'perfil_pendente'),
    ('BICOLOR', "Bicolor", "Quadro externo em um material/cor + miolo central em outro (2 materiais "
     "independentes, quadro 45–80 mm); folha em quadro+miolo pendente (P3).", 'perfil_pendente'),
    ('GOLA_HORIZONTAL', "Gola Horizontal", "Puxador GOLA (horizontal por construção).", 'plana'),
    ('GOLA_VERTICAL', "Gola Vertical", "Puxador GOLA com orientação vertical.", 'plana'),
    ('GOLA_VERTICAL_2L', "Gola Vertical 2L", "Perfil metálico em AMBOS os lados verticais (2 Lados), "
     "estética simétrica.", 'plana'),
    ('BORDA_ALUMINIO', "Borda Alumínio", "Perfil de alumínio nos 4 LADOS da porta (proteção/acabamento, "
     "áreas úmidas), filete visível 2–8 mm, canto meia-esquadria 45°.", 'plana'),
    ('CAVA_HORIZONTAL', "Cava Horizontal", "Puxador CAVA (horizontal por construção).", 'plana'),
    ('CAVA_VERTICAL', "Cava Vertical", "Puxador CAVA com orientação vertical.", 'plana'),
    ('CHANFRADA', "Chanfrada", "Moldura com chanfro interno de 45°; relevo geométrico pendente (P3).",
     'perfil_pendente'),
    ('COUNTRY', "Country", "Travessas em Z ou X; relevo geométrico pendente (P3).", 'perfil_pendente'),
)

# Parâmetros da tabela por estilo (faixas em mm, quando a tabela dá).
PARAMETROS = {
    'RETA': {'fita_borda_min_mm': 0.45, 'fita_borda_max_mm': 2.0},
    'LISA': {'acabamento': 'laca fosca/brilho', 'borda': 'levemente boleada'},
    'BICOLOR': {'quadro_min_mm': 45.0, 'quadro_max_mm': 80.0, 'materiais': 2},
    'BORDA_ALUMINIO': {'filete_min_mm': 2.0, 'filete_max_mm': 8.0, 'canto': 'meia-esquadria 45°'},
    'GOLA_VERTICAL_2L': {'lados': 2, 'simetrica': True},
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
