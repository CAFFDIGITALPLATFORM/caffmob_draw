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
- tampo "Rec": recorte reto de concordância/encaixe — no L, chanfro de 100 mm no vértice interno (faixa
  20–150 mm); no oblíquo, recortes de 50 mm nas extremidades frontais; no linear, degrau de 150 mm para a
  coluna (na extremidade) ou em U de 150 × 150 mm (central);
- tampo Linear Duplo: duas chapas — preparo 600 mm na frente + refeição 300 mm atrás (profundidade total
  900 mm), para bancada de ilha;
- tampo "Diag 2": diagonal em dois segmentos (quebra a 35% da profundidade, ângulos ~32°/55°);
- tampo Curvo Canto Esquerdo: quina frontal esquerda arredondada, raio 150 mm (faixa 30–300 mm);
- componente Canto Curvo: rodapé curvo convexo de raio amplo (600 mm), 90°, acompanha módulos arredondados;
- componente Cant Curva: peça de canto curvo compacto, raio fechado (150 mm), 90°, concordância entre o
  rodapé frontal e o lateral — é outra peça, não duplicata do Canto Curvo;
- tampo côncavo: o L com a borda interna em arco côncavo de raio 600 mm (corda 600 mm, flecha 80 mm) no
  lugar da borda interna reta; o Rec tem ombros retos de 100 mm nas extremidades e o arco só no meio;
- componente curvo/côncavo: faixa em arco de corda 600 mm e flecha 80 mm (raio 601,25 mm), 18 mm de
  espessura e 100 mm de altura; o curvo abaúla para frente (+Y) e o côncavo para trás (−Y); as frentes
  de gaveta usam o mesmo arco com 300 mm de altura;
- componente linear/lateral em pedra/metal: a mesma chapa 18×100×2100 mm, com material pedra (cinza,
  rugosidade 0,4) ou metal (metálico, rugosidade 0,25) — o material é parâmetro (padrão pedra) e a
  galeria aplica o material procedural na inserção.
- perna de mesa: pé em pé, seção 60×60 mm e altura 720 mm (altura padrão de mesa, 720–750 mm); a
  redonda é o mesmo pé em cilindro de Ø60 mm;
- prateleira: chapa horizontal solta 600×300×18 mm, no piso (o usuário levanta para a altura); a
  prateleira com LED usa esta mesma tábua e o LED é acrescentado na inserção (`library_panel/ops_loose`).
"""

import math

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
# Perna de mesa (hipótese de trabalho: a spec só lista o nome) e prateleira solta.
PERNA_MESA_LADO_MM = 60.0
PERNA_MESA_DIAMETRO_MM = 60.0
PERNA_MESA_ALTURA_MM = 720.0
PRATELEIRA_LARGURA_MM = 600.0
PRATELEIRA_PROFUNDIDADE_MM = 300.0
PRATELEIRA_ESPESSURA_MM = 18.0
# Arco côncavo do tampo (raio 600 mm) e ombros retos do Rec (100 mm); faixa curva dos componentes:
# corda 600 mm e flecha 80 mm — o raio sai de R = (flecha² + (corda/2)²) / (2·flecha) = 601,25 mm.
TAMPO_CONCAVO_RAIO_MM = 600.0
TAMPO_CONCAVO_RECORTE_MM = 100.0
ARCO_CORDA_MM = 600.0
ARCO_FLECHA_MM = 80.0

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
    # Tampos "Rec" / Duplo / Diag 2 / Curvo (032, tabelas transcritas — Imagem 7): os ids são os da
    # Biblioteca (`library_panel/loose_core.py`), para `galeria_v2.inserir_peca_avulsa` encontrá-los direto.
    ('tampos_linear_coluna', "Tampo Linear Coluna", 'tampos', 'tampos_linear_coluna',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampos_linear_coluna_central', "Tampo Linear Coluna Central", 'tampos', 'tampos_linear_coluna_central',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampos_l_rec', "Tampo Canto em L com Recorte", 'tampos', 'tampos_l_rec',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO + TAMPO_L_SEGUNDA_PERNA, TAMPO_ESPESSURA_PADRAO),
    ('tampos_obliquo_rec', "Tampo Canto Oblíquo com Recorte", 'tampos', 'tampos_obliquo_rec',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampos_linear_duplo', "Tampo Linear Duplo", 'tampos', 'tampos_linear_duplo',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO + 300.0, TAMPO_ESPESSURA_PADRAO),
    ('tampos_diag_esq_2', "Tampo Diagonal Esquerda 2", 'tampos', 'tampos_diag_esq_2',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampos_diag_dir_2', "Tampo Diagonal Direita 2", 'tampos', 'tampos_diag_dir_2',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    ('tampos_curvo_cant_esq', "Tampo Curvo Canto Esquerdo", 'tampos', 'tampos_curvo_cant_esq',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO, TAMPO_ESPESSURA_PADRAO),
    # Rodapés curvos (032, tabelas transcritas — Imagem 8): Canto Curvo e Cant Curva são peças diferentes.
    ('componentes_canto_curvo', "Componente Canto Curvo", 'componentes', 'componentes_canto_curvo',
     600.0, 600.0, COMPONENTE_ALTURA),
    ('componentes_cant_curva', "Componente Cant Curva", 'componentes', 'componentes_cant_curva',
     150.0, 150.0, COMPONENTE_ALTURA),
    # Tampos côncavos (032, tabelas transcritas — Imagem 7): o L com a borda interna em arco.
    ('tampos_concavo', "Tampo Côncavo", 'tampos', 'tampos_concavo',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO + TAMPO_L_SEGUNDA_PERNA, TAMPO_ESPESSURA_PADRAO),
    ('tampos_concavo_rec', "Tampo Côncavo com Recorte", 'tampos', 'tampos_concavo_rec',
     TAMPO_COMPRIMENTO_PADRAO, TAMPO_PROFUNDIDADE_PADRAO + TAMPO_L_SEGUNDA_PERNA, TAMPO_ESPESSURA_PADRAO),
    # Componentes em pedra/metal e curvos (032, tabelas transcritas — Imagem 8).
    ('componentes_linear_pedra_metal', "Componente Linear Pedra/Metal", 'componentes',
     'componentes_linear_pedra_metal', COMPONENTE_COMPRIMENTO, COMPONENTE_ESPESSURA, COMPONENTE_ALTURA),
    ('componentes_lateral_pedra_metal', "Componente Lateral Pedra/Metal", 'componentes',
     'componentes_lateral_pedra_metal', COMPONENTE_COMPRIMENTO, COMPONENTE_ESPESSURA, COMPONENTE_ALTURA),
    ('componentes_curvo', "Componente Curvo", 'componentes', 'componentes_curvo',
     ARCO_CORDA_MM, ARCO_CORDA_MM, COMPONENTE_ALTURA),
    ('componentes_concavo', "Componente Côncavo", 'componentes', 'componentes_concavo',
     ARCO_CORDA_MM, ARCO_CORDA_MM, COMPONENTE_ALTURA),
    ('componentes_gav_curvo', "Componente Frente de Gaveta Curva", 'componentes', 'componentes_gav_curvo',
     ARCO_CORDA_MM, ARCO_CORDA_MM, 300.0),
    ('componentes_gav_concavo', "Componente Frente de Gaveta Côncava", 'componentes',
     'componentes_gav_concavo', ARCO_CORDA_MM, ARCO_CORDA_MM, 300.0),
    # Pernas de mesa (galeria, categoria "Peças Soltas"): pé em pé, seção 60×60 mm e altura 720 mm
    # (altura padrão de mesa, 720–750 mm); a redonda é o mesmo pé em cilindro de Ø60 mm.
    ('perna_mesa_quadrada', "Perna de Mesa Quadrada", 'pernas', 'perna_mesa_quadrada',
     PERNA_MESA_LADO_MM, PERNA_MESA_LADO_MM, PERNA_MESA_ALTURA_MM),
    ('perna_mesa_redonda', "Perna de Mesa Redonda", 'pernas', 'perna_mesa_redonda',
     PERNA_MESA_DIAMETRO_MM, PERNA_MESA_DIAMETRO_MM, PERNA_MESA_ALTURA_MM),
    # Prateleira solta (galeria, categoria "Peças Soltas"): chapa horizontal 600×300×18 mm; a
    # prateleira com LED usa esta mesma tábua e o LED é acrescentado na inserção.
    ('prateleira', "Prateleira", 'prateleiras', 'prateleira',
     PRATELEIRA_LARGURA_MM, PRATELEIRA_PROFUNDIDADE_MM, PRATELEIRA_ESPESSURA_MM),
)

# Parâmetros extras por peça (032, tabelas transcritas): padrões do catálogo; `geometria()` aceita os mesmos
# nomes como argumentos e o operador usa os padrões. Valores fora da faixa da tabela são limitados.
PARAMETROS = {
    # Coluna na extremidade traseira (canto), recorte em degrau de 150 × 150 mm; lado ESQ ou DIR.
    'tampos_linear_coluna': {'recorte_mm': 150.0, 'lado': 'ESQ'},
    # Coluna no meio da borda traseira: recorte em U de 150 (largura) × 150 (profundidade) mm.
    'tampos_linear_coluna_central': {'recorte_mm': 150.0, 'recuo_mm': 150.0},
    # Chanfro reto no vértice interno do L: 100 mm (faixa da tabela: 20–150 mm).
    'tampos_l_rec': {'recorte_mm': 100.0},
    # Recortes de encaixe de 50 mm nas duas extremidades frontais do oblíquo.
    'tampos_obliquo_rec': {'recorte_mm': 50.0},
    # Dupla profundidade: preparo 600 + refeição `prof_tras_mm` (300 mm) = 900 mm no total.
    'tampos_linear_duplo': {'prof_tras_mm': 300.0},
    # Diagonal em dois segmentos: a quebra fica a 35% da profundidade (ângulos ~32°/55°).
    'tampos_diag_esq_2': {'quebra_fracao': 0.35},
    'tampos_diag_dir_2': {'quebra_fracao': 0.35},
    # Quina frontal esquerda arredondada: raio 150 mm (faixa da tabela: 30–300 mm).
    'tampos_curvo_cant_esq': {'raio_mm': 150.0},
    # Rodapé curvo convexo de raio amplo: acompanha módulos/bancadas arredondadas.
    'componentes_canto_curvo': {'raio_mm': 600.0, 'espessura_mm': COMPONENTE_ESPESSURA},
    # Peça de canto curvo compacto, raio fechado de concordância 90° entre rodapé frontal e lateral.
    'componentes_cant_curva': {'raio_mm': 150.0, 'espessura_mm': COMPONENTE_ESPESSURA},
    # Tampo côncavo: arco de raio 600 mm na borda interna do L (corda 600 mm, flecha 80 mm).
    'tampos_concavo': {'raio_mm': TAMPO_CONCAVO_RAIO_MM},
    # Rec: ombros retos de 100 mm nas extremidades e o arco só no meio.
    'tampos_concavo_rec': {'raio_mm': TAMPO_CONCAVO_RAIO_MM, 'recorte_mm': TAMPO_CONCAVO_RECORTE_MM},
    # Pedra/metal: o material é parâmetro (padrão pedra); a inserção aceita 'METAL'.
    'componentes_linear_pedra_metal': {'material': 'PEDRA'},
    'componentes_lateral_pedra_metal': {'material': 'PEDRA'},
    # Faixa em arco: corda 600 mm, flecha 80 mm (raio 601,25 mm), 18 mm de espessura.
    'componentes_curvo': {'corda_mm': ARCO_CORDA_MM, 'flecha_mm': ARCO_FLECHA_MM,
                          'espessura_mm': COMPONENTE_ESPESSURA},
    'componentes_concavo': {'corda_mm': ARCO_CORDA_MM, 'flecha_mm': ARCO_FLECHA_MM,
                            'espessura_mm': COMPONENTE_ESPESSURA},
    'componentes_gav_curvo': {'corda_mm': ARCO_CORDA_MM, 'flecha_mm': ARCO_FLECHA_MM,
                              'espessura_mm': COMPONENTE_ESPESSURA},
    'componentes_gav_concavo': {'corda_mm': ARCO_CORDA_MM, 'flecha_mm': ARCO_FLECHA_MM,
                                'espessura_mm': COMPONENTE_ESPESSURA},
}


def peca_por_id(peca_id):
    """Linha do registro pela `id`, ou `None`."""
    for peca in PECAS:
        if peca[0] == peca_id:
            return peca
    return None


def _caixa(nome, box, espessura, material='CHAPA'):
    """Peça-caixa: mesmo formato de `build._peca` (só os campos que a inserção avulsa usa)."""
    return {'nome': nome, 'box': box, 'espessura': espessura, 'vertices': None, 'faces': None,
            'material': material}


def _prisma(nome, pontos_xy, z0, z1, espessura, material='CHAPA'):
    """Peça-prisma: a malha é o polígono e a `box` é o envolvente."""
    vertices, faces = cantos_mod.prisma(pontos_xy, z0, z1)
    return {'nome': nome, 'box': cantos_mod.caixa_envolvente(pontos_xy, z0, z1), 'espessura': espessura,
            'vertices': vertices, 'faces': faces, 'material': material}


def geometria(peca_id, comprimento=None, profundidade=None, espessura=None, **parametros):
    """[peças] da peça avulsa (caixas ou prismas, em milímetros), ou `[]` sem `peca_id` conhecido.

    `comprimento`/`profundidade`/`espessura` substituem os padrões do registro quando informados;
    `parametros` substitui os padrões de `PARAMETROS` (recorte, raio, lado, material, etc.). Cada peça
    carrega o campo 'material' ('CHAPA' por padrão; 'PEDRA'/'METAL' nas peças de pedra/metal).
    """
    registro = peca_por_id(peca_id)
    if registro is None:
        return []
    material = str(parametros.pop('material', '') or '').upper()
    if material not in ('PEDRA', 'METAL', 'CHAPA'):
        material = str(PARAMETROS.get(peca_id, {}).get('material', 'CHAPA') or 'CHAPA').upper()
    pecas = _geometria(peca_id, comprimento, profundidade, espessura, **parametros)
    for peca in pecas:
        peca['material'] = material
    return pecas


def _geometria(peca_id, comprimento=None, profundidade=None, espessura=None, **parametros):
    """Geometria da peça avulsa sem o carimbo do material (quem carimba é `geometria`)."""
    registro = peca_por_id(peca_id)
    if registro is None:
        return []
    _id, rotulo, _aba, tipo, comp_padrao, prof_padrao, esp_padrao = registro
    comp = float(comprimento) if comprimento else float(comp_padrao)
    prof = float(profundidade) if profundidade else float(prof_padrao)
    esp = float(espessura) if espessura else float(esp_padrao)
    params = dict(PARAMETROS.get(tipo, {}))
    params.update(parametros or {})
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
    if tipo == 'tampos_linear_coluna':
        # Recorte em degrau para a coluna no canto traseiro (ESQ por padrão; DIR espelha).
        rec = min(max(float(params.get('recorte_mm', 150.0)), 0.0), min(comp, prof))
        if str(params.get('lado', 'ESQ')).upper() == 'DIR':
            pontos = [(x0, -prof), (x1, -prof), (x1, -rec), (x1 - rec, -rec), (x1 - rec, 0.0), (x0, 0.0)]
        else:
            pontos = [(x0, -prof), (x1, -prof), (x1, 0.0), (x0 + rec, 0.0), (x0 + rec, -rec), (x0, -rec)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo == 'tampos_linear_coluna_central':
        # Recorte em U no meio da borda traseira: largura `recorte_mm`, profundidade `recuo_mm`.
        rec = min(max(float(params.get('recorte_mm', 150.0)), 0.0), comp)
        recuo = min(max(float(params.get('recuo_mm', 150.0)), 0.0), prof)
        u0, u1 = -rec / 2.0, rec / 2.0
        pontos = [(x0, -prof), (x1, -prof), (x1, 0.0), (u1, 0.0), (u1, -recuo), (u0, -recuo), (u0, 0.0),
                  (x0, 0.0)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo == 'tampos_l_rec':
        # O L é um só prisma: o vértice interno leva chanfro reto de `recorte_mm` (20–150 mm).
        rec = min(max(float(params.get('recorte_mm', 100.0)), 0.0), TAMPO_PROFUNDIDADE_PADRAO)
        segunda = TAMPO_L_SEGUNDA_PERNA
        pontos = [(x0, -TAMPO_PROFUNDIDADE_PADRAO), (x1, -TAMPO_PROFUNDIDADE_PADRAO), (x1, 0.0),
                  (rec, 0.0), (0.0, rec), (0.0, segunda), (x0, segunda)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo == 'tampos_obliquo_rec':
        # Oblíquo com recortes de encaixe de `recorte_mm` nas duas extremidades frontais.
        rec = min(max(float(params.get('recorte_mm', 50.0)), 0.0), cantos_mod.CHANFRO_MM)
        corte = cantos_mod.CHANFRO_MM
        pontos = [(x0 + corte + rec, -prof), (x1 - rec, -prof), (x1 - rec, -prof + rec), (x1, -prof + rec),
                  (x1, 0.0), (x0, 0.0), (x0, -prof + corte), (x0 + corte, -prof), (x0 + corte, -prof + rec),
                  (x0 + corte + rec, -prof + rec)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo == 'tampos_linear_duplo':
        # Duas chapas: preparo na frente (profundidade total − `prof_tras_mm`) e refeição atrás.
        prof_tras = min(max(float(params.get('prof_tras_mm', 300.0)), 0.0), prof)
        prof_frente = prof - prof_tras
        return [_caixa(rotulo + " (preparo)",
                       ((x0, -prof, 0.0), (x1, -prof + prof_frente, esp)), esp),
                _caixa(rotulo + " (refeição)",
                       ((x0, -prof_tras, 0.0), (x1, 0.0, esp)), esp)]
    if tipo in ('tampos_diag_esq_2', 'tampos_diag_dir_2'):
        # Diagonal em dois segmentos: a quebra fica a `quebra_fracao` da profundidade (ângulos ~32°/55°).
        fracao = min(max(float(params.get('quebra_fracao', 0.35)), 0.0), 1.0)
        quebra_y = -prof * (1.0 - fracao)
        if '_esq' in tipo:
            pontos = [(x0, -prof), (x1, -prof), (x1, 0.0), (x0 + prof, 0.0),
                      (x0 + prof * 0.55, quebra_y)]
        else:
            pontos = [(x0, -prof), (x1, -prof), (x1 - prof * 0.55, quebra_y), (x1 - prof, 0.0), (x0, 0.0)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo == 'tampos_curvo_cant_esq':
        # Quina frontal esquerda arredondada: arco de raio `raio_mm` (30–300 mm), 8 segmentos.
        raio = min(max(float(params.get('raio_mm', 150.0)), 0.0), min(comp, prof) / 2.0)
        arco = cantos_mod.pontos_arco(x0 + raio, -prof + raio, raio, 180.0, 270.0, 8)
        pontos = [(x0 + raio, -prof), (x1, -prof), (x1, 0.0), (x0, 0.0)] + arco
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo in ('componentes_canto_curvo', 'componentes_cant_curva'):
        # Anel de 90°: arco externo de raio `raio_mm`, faixa de `espessura_mm`, altura `esp`.
        # A origem fica no centro do arco (o canto), para facilitar o posicionamento.
        raio = float(params.get('raio_mm', comp))
        faixa = min(max(float(params.get('espessura_mm', COMPONENTE_ESPESSURA)), 1.0), raio - 1.0)
        externo = cantos_mod.pontos_arco(0.0, 0.0, raio, 0.0, 90.0, 12)
        interno = cantos_mod.pontos_arco(0.0, 0.0, raio - faixa, 90.0, 0.0, 12)
        return [_prisma(rotulo, externo + interno, 0.0, esp, faixa)]
    if tipo in ('tampos_concavo', 'tampos_concavo_rec'):
        # O L é um só prisma: a borda interna (entre a segunda perna e a ponta direita) leva o arco
        # côncavo de raio `raio_mm` — o centro fica abaixo da corda, então o arco abaúla para trás
        # (+Y). O Rec tem ombros retos de `recorte_mm` nas extremidades e o arco só no meio.
        raio = float(params.get('raio_mm', TAMPO_CONCAVO_RAIO_MM))
        segunda = TAMPO_L_SEGUNDA_PERNA
        prof_leg = TAMPO_PROFUNDIDADE_PADRAO
        if tipo == 'tampos_concavo_rec':
            recorte = min(max(float(params.get('recorte_mm', TAMPO_CONCAVO_RECORTE_MM)), 0.0),
                          (comp - prof_leg) / 2.0 - 1.0)
        else:
            recorte = 0.0
        xa, xb = x0 + prof_leg + recorte, x1 - recorte
        corda = xb - xa
        raio = max(raio, corda / 2.0 + 1.0)
        meio = (xa + xb) / 2.0
        centro_y = -math.sqrt(raio * raio - (corda / 2.0) ** 2)
        ang_xb = math.degrees(math.atan2(-centro_y, xb - meio))
        ang_xa = math.degrees(math.atan2(-centro_y, xa - meio))
        arco = cantos_mod.pontos_arco(meio, centro_y, raio, ang_xb, ang_xa, 8)
        if recorte > 0.0:
            pontos = [(x0, -prof_leg), (x1, -prof_leg), (x1, 0.0)] + arco \
                + [(x0 + prof_leg, 0.0), (x0 + prof_leg, segunda), (x0, segunda)]
        else:
            pontos = [(x0, -prof_leg), (x1, -prof_leg)] + arco \
                + [(x0 + prof_leg, segunda), (x0, segunda)]
        return [_prisma(rotulo, pontos, 0.0, esp, esp)]
    if tipo in ('componentes_linear_pedra_metal', 'componentes_lateral_pedra_metal'):
        # A mesma chapa 18×100×2100 mm do componente linear/lateral (o material sai no campo
        # 'material', carimbado por `geometria` a partir de `PARAMETROS` ou do parâmetro).
        if tipo.endswith('_lateral_pedra_metal'):
            return [_caixa(rotulo, ((-prof, -comp, 0.0), (0.0, 0.0, esp)), prof)]
        return [_caixa(rotulo, ((-comp / 2.0, -prof, 0.0), (comp / 2.0, 0.0, esp)), prof)]
    if tipo in ('componentes_curvo', 'componentes_concavo', 'componentes_gav_curvo',
                'componentes_gav_concavo'):
        # Faixa em arco: corda `corda_mm`, flecha `flecha_mm` (raio 601,25 mm), espessura
        # `espessura_mm` e altura `esp` (100 mm no componente, 300 mm na frente de gaveta). O curvo
        # abaúla para frente (+Y) e o côncavo para trás (−Y).
        corda = float(params.get('corda_mm', ARCO_CORDA_MM))
        flecha = float(params.get('flecha_mm', ARCO_FLECHA_MM))
        faixa = min(max(float(params.get('espessura_mm', COMPONENTE_ESPESSURA)), 1.0), corda / 2.0)
        raio = (flecha * flecha + (corda / 2.0) ** 2) / (2.0 * flecha) if flecha > 0.0 else corda
        meio_angulo = math.degrees(math.asin(min(1.0, (corda / 2.0) / raio)))
        if 'concavo' in tipo:
            centro_y = math.sqrt(max(0.0, raio * raio - (corda / 2.0) ** 2))
            a0, a1 = 270.0 - meio_angulo, 270.0 + meio_angulo
        else:
            centro_y = -math.sqrt(max(0.0, raio * raio - (corda / 2.0) ** 2))
            a0, a1 = 90.0 - meio_angulo, 90.0 + meio_angulo
        externo = cantos_mod.pontos_arco(0.0, centro_y, raio, a0, a1, 12)
        interno = cantos_mod.pontos_arco(0.0, centro_y, raio - faixa, a1, a0, 12)
        return [_prisma(rotulo, externo + interno, 0.0, esp, faixa)]
    if tipo in ('perna_mesa_quadrada', 'perna_mesa_redonda'):
        # Pé de mesa em pé: seção `comp` × `prof` e altura `esp` (720 mm). A quadrada é a caixa; a
        # redonda é o prisma de 24 lados (o círculo sem vértice duplicado na costura).
        if tipo == 'perna_mesa_redonda':
            pontos = _circulo(comp / 2.0)
            return [_prisma(rotulo, pontos, 0.0, esp, esp)]
        return [_caixa(rotulo, ((-comp / 2.0, -prof / 2.0, 0.0), (comp / 2.0, prof / 2.0, esp)), esp)]
    if tipo == 'prateleira':
        # Chapa horizontal solta no piso (o usuário levanta para a altura): largura × profundidade × 18 mm.
        return [_caixa(rotulo, ((x0, -prof, 0.0), (x1, 0.0, esp)), esp)]
    return []


def _circulo(raio_mm, lados=24):
    """Polígono do círculo de raio `raio_mm` (sem repetir o primeiro ponto na costura)."""
    return [(raio_mm * math.cos(2.0 * math.pi * i / lados), raio_mm * math.sin(2.0 * math.pi * i / lados))
            for i in range(lados)]
