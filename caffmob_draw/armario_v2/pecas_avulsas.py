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
  rodapé frontal e o lateral — é outra peça, não duplicata do Canto Curvo.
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
    # Tampos "Rec" / Duplo / Diag 2 / Curvo (032, tabelas transcritas — Imagem 7): os ids são os do índice
    # (`catalogo_galeria.py`), para `galeria_v2.inserir_peca_avulsa` encontrá-los direto.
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
}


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


def geometria(peca_id, comprimento=None, profundidade=None, espessura=None, **parametros):
    """[peças] da peça avulsa (caixas ou prismas, em milímetros), ou `[]` sem `peca_id` conhecido.

    `comprimento`/`profundidade`/`espessura` substituem os padrões do registro quando informados;
    `parametros` substitui os padrões de `PARAMETROS` (recorte, raio, lado, etc.).
    """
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
    return []
