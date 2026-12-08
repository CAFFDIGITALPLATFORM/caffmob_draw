"""Peças soltas da Biblioteca CAFFMob (galeria, categoria "Peças Soltas"). Python puro.

Os grupos (Tampos, Pernas de mesa, Prateleiras, Portas de armário, Componentes) vivem dentro da categoria, para
pegar o armário e cada peça solta na mesma sessão. A inserção não cria nada aqui: a entrada só diz o que inserir
(`ops_detail.inserir_peca_solta` → `caffmob.library_insert_loose`).

Tampos, componentes, pernas de mesa e prateleira espelham `armario_v2/pecas_avulsas.py` (mesmos ids, rótulos e
medidas) — como `technical_core` espelha os 36 tipos de `hb_props_obstacles`: o registro aqui é o que a grade
mostra, e o teste confere que todo id tem geometria lá. A prateleira com LED usa a mesma tábua da prateleira
simples; o LED é acrescentado na inserção. As portas de armário são folhas de verdade (giro única, giro dupla e
deslizante), com o movimento do `aggregates/leaf` — e entram no plano de corte como porta.
"""

from ..data.i18n import N_, tr

# (id do grupo, rótulo), na ordem da grade.
GROUPS = (
    ('tampos', N_("Tampos")),
    ('pernas', N_("Pernas de mesa")),
    ('prateleiras', N_("Prateleiras")),
    ('portas_armario', N_("Portas de armário")),
    ('componentes', N_("Componentes")),
)

# (id, rótulo, grupo, (largura, altura, profundidade) em mm, com LED).
# Tampos e componentes: mesmos ids e medidas de `pecas_avulsas.PECAS` (a altura do tampo é a espessura da chapa;
# a do componente é a altura da peça em pé). Sem abreviações nos rótulos.
LOOSE_ITEMS = (
    # Tampos (17).
    ('tampo_linear', N_("Tampo Linear"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_linear_coluna', N_("Tampo Linear Coluna"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_linear_coluna_central', N_("Tampo Linear Coluna Central"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampo_l', N_("Tampo Canto em L"), 'tampos', (1200.0, 18.0, 900.0), False),
    ('tampos_l_rec', N_("Tampo Canto em L com Recorte"), 'tampos', (1200.0, 18.0, 900.0), False),
    ('tampo_obliquo', N_("Tampo Canto Oblíquo"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_obliquo_rec', N_("Tampo Canto Oblíquo com Recorte"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_concavo', N_("Tampo Côncavo"), 'tampos', (1200.0, 18.0, 900.0), False),
    ('tampos_concavo_rec', N_("Tampo Côncavo com Recorte"), 'tampos', (1200.0, 18.0, 900.0), False),
    ('tampos_linear_duplo', N_("Tampo Linear Duplo"), 'tampos', (1200.0, 18.0, 900.0), False),
    ('tampo_chanf_esq', N_("Tampo Chanfro Esquerdo"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampo_chanf_dir', N_("Tampo Chanfro Direito"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampo_diag_esq', N_("Tampo Diagonal Esquerdo"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampo_diag_dir', N_("Tampo Diagonal Direito"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_diag_esq_2', N_("Tampo Diagonal Esquerda 2"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_diag_dir_2', N_("Tampo Diagonal Direita 2"), 'tampos', (1200.0, 18.0, 600.0), False),
    ('tampos_curvo_cant_esq', N_("Tampo Curvo Canto Esquerdo"), 'tampos', (1200.0, 18.0, 600.0), False),
    # Pernas de mesa (2).
    ('perna_mesa_quadrada', N_("Perna de Mesa Quadrada"), 'pernas', (60.0, 720.0, 60.0), False),
    ('perna_mesa_redonda', N_("Perna de Mesa Redonda"), 'pernas', (60.0, 720.0, 60.0), False),
    # Prateleiras (2).
    ('prateleira', N_("Prateleira"), 'prateleiras', (600.0, 18.0, 300.0), False),
    ('prateleira_led', N_("Prateleira com LED"), 'prateleiras', (600.0, 18.0, 300.0), True),
    # Portas de armário (3): folha de 700 mm de altura e 18 mm de espessura; a única tem 600 mm de largura,
    # a dupla e a deslizante têm 1200 mm (duas folhas).
    ('porta_armario_giro_unica', N_("Porta de Giro Única"), 'portas_armario', (600.0, 700.0, 18.0), False),
    ('porta_armario_giro_dupla', N_("Porta de Giro Dupla"), 'portas_armario', (1200.0, 700.0, 18.0), False),
    ('porta_armario_deslizante', N_("Porta Deslizante"), 'portas_armario', (1200.0, 700.0, 18.0), False),
    # Componentes (10).
    ('componente_linear', N_("Componente Linear 18×100×2100"), 'componentes', (2100.0, 100.0, 18.0), False),
    ('componente_lateral', N_("Componente Lateral 18×100×2100"), 'componentes', (18.0, 100.0, 2100.0), False),
    ('componentes_linear_pedra_metal', N_("Componente Linear Pedra/Metal"), 'componentes',
     (2100.0, 100.0, 18.0), False),
    ('componentes_lateral_pedra_metal', N_("Componente Lateral Pedra/Metal"), 'componentes',
     (18.0, 100.0, 2100.0), False),
    ('componentes_canto_curvo', N_("Componente Canto Curvo"), 'componentes', (600.0, 100.0, 600.0), False),
    ('componentes_cant_curva', N_("Componente Cant Curva"), 'componentes', (150.0, 100.0, 150.0), False),
    # Curvo/côncavo: a profundidade é a da caixa da geometria (95,61 mm = flecha 80 mm + faixa; medida do arco),
    # não o 600 mm do `PECAS` — lá o 600 é a corda do arco, não a profundidade da peça.
    ('componentes_curvo', N_("Componente Curvo"), 'componentes', (600.0, 100.0, 95.61), False),
    ('componentes_concavo', N_("Componente Côncavo"), 'componentes', (600.0, 100.0, 95.61), False),
    ('componentes_gav_curvo', N_("Componente Frente de Gaveta Curva"), 'componentes', (600.0, 300.0, 95.61),
     False),
    ('componentes_gav_concavo', N_("Componente Frente de Gaveta Côncava"), 'componentes', (600.0, 300.0, 95.61),
     False),
)


def groups():
    """[(id do grupo, rótulo)] na ordem da grade."""
    return [(gid, tr(rotulo)) for gid, rotulo in GROUPS]


def group_ids():
    """Ids dos grupos, na ordem da grade."""
    return [gid for gid, _rotulo in GROUPS]


def por_id(loose_id):
    """Entrada da peça solta `loose_id`, ou None."""
    for item in entries():
        if item['loose_id'] == loose_id:
            return item
    return None


def entries(group=None):
    """Entradas da grade da categoria "Peças Soltas": kind='LOOSE', id "BLK:LOOSE:<id>".

    Sem `group`, todos os itens na ordem dos grupos; com ele, só os do grupo.
    """
    saida = []
    for loose_id, nome, grupo, size_mm, led in LOOSE_ITEMS:
        if group is not None and grupo != group:
            continue
        saida.append({"id": "BLK:LOOSE:" + loose_id, "name": tr(nome), "kind": 'LOOSE', "loose_id": loose_id,
                      "group": grupo, "size_mm": size_mm, "led": led, "thumb_file": ""})
    return saida
