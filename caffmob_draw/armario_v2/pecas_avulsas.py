"""Peças avulsas da galeria (032, Pacote E): tampos e componentes soltos.

Python puro, em milímetros, no mesmo referencial do armário (X centrado, Y de -profundidade/frente a 0/trás,
Z de 0 para cima). Uma peça avulsa **não** é um armário v2: nasce como objeto de malha solto na cena
(`galeria_v2.inserir_peca_avulsa`), sem BOM de chapas e sem construtor — o usuário edita as medidas no
operador de inserção.

Medidas: o tampo Linear usa os padrões de mercado (1200 × 600 × 18 mm, parametrizáveis no operador); os
componentes usam a medida exata da spec (18 × 100 × 2100 mm). As demais medidas são hipóteses de trabalho,
documentadas em cada item (a spec só lista os nomes):

- tampo em L: perna principal 1200 × 600 e segunda perna 600 × 300 (profundidade total 900 mm);
- tampo oblíquo: chanfro de 300 mm por face (o mesmo do canto oblíquo, `cantos.CHANFRO_MM`);
- tampo chanfrado ("Chanf"): chanfro pequeno, de 150 mm, num canto frontal;
- tampo diagonal ("Diag"): a ponta do tampo termina em diagonal de 45° ao longo de toda a profundidade;
- componente "Lateral": a mesma chapa 18 × 100 × 2100, corrida ao longo de Y (vista lateral) em vez de X.
"""

from . import cantos as cantos_mod

# Padrões de mercado do tampo avulso e medida exata da spec para os componentes.
TAMPO_COMPRIMENTO_PADRAO = 1200.0
TAMPO_PROFUNDIDADE_PADRAO = 600.0
TAMPO_ESPESSURA_PADRAO = 18.0
TAMPO_L_SEGUNDA_PERNA = 300.0
CHANFRO_PEQUENO_MM = 150.0
COMPONENTE_ESPESSURA = 18.0
COMPONENTE_ALTURA = 100.0
COMPONENTE_COMPRIMENTO = 2100.0

# Registro das peças avulsas: (id, rótulo, aba, tipo, comprimento, profundidade, espessura).
PECAS = (
    ('tampo_linear', "Tampo Linear", 'tampos', 'tampo_linear',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampo_l', "Tampo Canto em L", 'tampos', 'tampo_l',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO + TAMPO_L_SEGUNDA_PERNA, TAMPO_ESPESSURA_PADRAO),
    ('tampo_obliquo', "Tampo Canto Oblíquo", 'tampos', 'tampo_obliquo',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampo_chanf_esq', "Tampo Chanfro Esquerdo", 'tampos', 'tampo_chanf_esq',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampo_chanf_dir', "Tampo Chanfro Direito", 'tampos', 'tampo_chanf_dir',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampo_diag_esq', "Tampo Diagonal Esquerdo", 'tampos', 'tampo_diag_esq',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampo_diag_dir', "Tampo Diagonal Direito", 'tampos', 'tampo_diag_dir',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('componente_linear', "Componente Linear 18×100×2100", 'componentes', 'componente_linear',
     COMPONENTE_COMPRIMENTO, COMPONENTE_ESPESSURA, COMPONENTE_ALTURA),
    ('componente_lateral', "Componente Lateral 18×100×2100", 'componentes', 'componente_lateral',
     COMPONENTE_COMPRIMENTO, COMPONENTE_ESPESSURA, COMPONENTE_ALTURA),
)


def peca_por_id(peca_id):
    """Linha do registro pela `id`, ou `None`."""
    for peca in PECAS:
        if peca[0] == peca_id:
            return peca
    return None


def _caixa(nome, box, espessura):
    """Peça-caixa: mesmo formato de `build._peca` (só os campos que a inserção avulsa usa)."""
    return {'nome': nome, 'box': box, 'espessura': espessura, 'vertices': None, 'faces': None}


def _prisma(nome, pontos_xy, z0, z1, espessura):
    """Peça-prisma: a malha é o polígono e a `box` é o envolvente."""
    vertices, faces = cantos_mod.prisma(pontos_xy, z0, z1)
    return {'nome': nome, 'box': cantos_mod.caixa_envolvente(pontos_xy, z0, z1), 'espessura': espessura,
            'vertices': vertices, 'faces': faces}


def geometria(peca_id, comprimento=None, profundidade=None, espessura=None):
    """[peças] da peça avulsa (caixas ou prismas, em milímetros), ou `[]` sem `peca_id` conhecido.

    `comprimento`/`profundidade`/`espessura` substituem os padrões do registro quando informados.
    """
    registro = peca_por_id(peca_id)
    if registro is None:
        return []
    _id, rotulo, _aba, tipo, comp_padrao, prof_padrao, esp_padrao = registro
    comp = float(comprimento) if comprimento else float(comp_padrao)
    prof = float(profundidade) if profundidade else float(prof_padrao)
    esp = float(espessura) if espessura else float(esp_padrao)
    x0, x1 = -comp / 2.0, comp / 2.0
    if tipo == 'tampo_linear':
        return [_caixa(rotulo, ((x0, -prof, 0.0), (x1, 0.0, esp)), esp)]
    if tipo == 'tampo_l':
        # Perna principal inteira + segunda perna atrás, sem sobrepor (o tampo em L é a união das duas).
        segunda = TAMPO_L_SEGUNDA_PERNA
        return [_caixa(rotulo + " (perna principal)",
                       ((x0, -TAMPO_PROFUNDIDADE_PADRAO, 0.0), (x1, 0.0, esp)), esp),
                _caixa(rotulo + " (segunda perna)",
                       ((x0, 0.0, 0.0), (x0 + TAMPO_PROFUNDIDADE_PADRAO, segunda, esp)), esp)]
    if tipo == 'tampo_obliquo':
        pontos = cantos_mod.pontos_obliquo(comp, prof, cantos_mod.CHANFRO_MM, 'ESQ')
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo in ('tampo_chanf_esq', 'tampo_chanf_dir'):
        lado = 'ESQ' if tipo.endswith('_esq') else 'DIR'
        pontos = cantos_mod.pontos_obliquo(comp, prof, CHANFRO_PEQUENO_MM, lado)
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo in ('tampo_diag_esq', 'tampo_diag_dir'):
        # A ponta termina em diagonal de 45° ao longo de toda a profundidade.
        if tipo.endswith('_esq'):
            pontos = [(x0, -prof), (x1, -prof), (x1, 0.0), (x0 + prof, 0.0)]
        else:
            pontos = [(x0, -prof), (x1, -prof), (x1 - prof, 0.0), (x0, 0.0)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo == 'componente_linear':
        # Chapa em pé: 2100 mm ao longo de X, 18 mm de espessura (Y), 100 mm de altura (Z).
        return [_caixa(rotulo, ((-comp / 2.0, -prof, 0.0), (comp / 2.0, 0.0, esp)), prof)]
    if tipo == 'componente_lateral':
        # A mesma chapa, corrida ao longo de Y (vista lateral).
        return [_caixa(rotulo, ((-prof, -comp, 0.0), (0.0, 0.0, esp)), prof)]
    return []
