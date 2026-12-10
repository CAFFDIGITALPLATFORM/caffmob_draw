"""Geração das malhas do armário v2 (feature 017, T020; RN-19, RN-24, D-02, RF-17).

`pecas` monta a lista de chapas em **milímetros** sem tocar no Blender: cada item traz papel, componente do Padrão de
Dimensões, nome, a caixa no referencial do armário, espessura, veio, fitas, `movel`, `curso` e eixo. `gerar` converte a
caixa para metros (divisão por 1000 num único ponto, `MM`) e cria uma malha por chapa na coleção do armário, filha da
raiz vazia, com `btm_armario_parte` preenchido — a fonte do corte (RN-24) e do alvo da animação (RN-10).

Referencial, o mesmo de `cabinet_editor.structure.layout`: X centrado na largura, Y de `−profundidade` (frente) a 0
(trás), Z de 0 (piso) a `altura`.

O `bpy`, o `bmesh` e o `mathutils` entram por import tardio, só nas funções que criam dados na cena: `pecas` — e o
módulo — continuam importáveis fora do Blender, e o teste puro da lista de chapas roda sem simular nada.

O fundo segue a fixação (RN-15): em canal fica entre as chapas da caixa e recua da face de trás sem consumir
profundidade; sobreposto usa as medidas externas. Os quatro acabamentos viram materiais próprios, com vidro e alumínio
em materiais separados (RF-17).

A corrediça (RN-08, D-19) segue as caixas de `corredica.pecas`: com o OBJ do anexo disponível, o `gerar` importa o
arquivo uma vez, guarda as malhas e instancia o conjunto por gaveta e por lado; sem o arquivo, as mesmas três partes
saem como caixas equivalentes. Em qualquer dos casos a peça tem `papel` vazio e `ferragem` preenchida, então continua
fora do plano de chapa (RF-19) e a gaiola é reconhecida pela animação (RN-10).

A dobradiça (026) segue o mesmo caminho com `dobradica.pecas` e o `assets/hinges/dobradica.obj` do anexo: cada folha
de porta de abrir recebe as dobradiças na aresta dela (`ferragem = 'DOBRADICA'`), fora do plano de chapa, e a animação
as gira no pivô da folha dona.
"""

import json
import math
import os
from pathlib import Path

from . import assets_ferragens as assets_mod
from . import corredica as corredica_mod
from . import puxadores as puxadores_mod
from . import base as base_mod
from . import tamponamento as tamponamento_mod
from . import usinagem as usinagem_mod
from . import exibicao as exibicao_mod
from . import cantos as cantos_mod
from . import dobradica as dobradica_mod
from . import gavetas as gavetas_mod
from . import misto as misto_mod
from . import nicho as nicho_mod
from . import portas as portas_mod
from . import relevo as relevo_mod
from . import spec as spec_mod
from . import vaos as vaos_mod

MM = 0.001

COLECAO = "Marcenaria"
COLECAO_LEGADA = "CAFFMob Armário v2"
RAIZ = "Armário v2"

# Corrediça do anexo (RN-08, D-19) e dobradiça (026): os OBJ são importados uma vez e as malhas ficam guardadas
# por caminho.
OBJ_CORREDICA = ('assets', 'slides', 'slide-st48-0200-0.obj')
OBJ_DOBRADICA = ('assets', 'hinges', 'dobradica.obj')
ROTACAO_MODELO = -math.pi / 2.0     # deita o conjunto: comprimento em Y, altura em Z
_modelos = {}

# Componente do Padrão de Dimensões de cada papel (`data/dimension_schema.py`), para casar com o corte.
COMPONENTES = {
    'LATERAL': 'LAT',
    'BASE_INF': 'BAS',
    'BASE_SUP': 'BAS',
    'DIVISORIA': 'DIV',
    'PRATELEIRA': 'PRAT',
    'FUNDO': 'FUN_INF',
    'FRENTE_GAVETA': 'FRE_GAV_INT',
    'PORTA': 'POR',
    'FOLHA': 'POR',
    'CONTRA_FRENTE': 'TRA',
    'PECA_TRAS': 'TRA',
    # Caixa da gaveta (spec §4.2): as peças internas da gaveta entram no plano de corte com o componente do papel.
    'GAV_LATERAL': 'LAT',
    'GAV_CFRE': 'TRA',
    'GAV_TRAS': 'TRA',
    'GAV_FUNDO': 'FUN_INF',
    # Tamponamento (spec 1.2): entra no corte como chapa normal.
    'ENG_LAT': 'LAT',
    'ENG_SUP': 'BAS',
    'ENG_BASE': 'BAS',
    # Régua frontal do gaveteiro (item B, 2026-12-09): travessa no topo da frente, fecha o vão entre a
    # primeira gaveta e o tampo; entra no corte como travessa.
    'REGUA_FRONTAL': 'TRA',
}
FITA_FRENTE = (True, False, False, False)
SEM_FITA = (False, False, False, False)

# Caixa da gaveta (spec §4.2): a caixa é 40 mm mais baixa que a frente e o fundo fica 10 mm acima da base (canal).
CAIXA_DESCONTO = 40.0
FUNDO_GAVETA_SUBIDA = 10.0
CAIXA_INTERNA_RECUO = 20.0    # recuo da gaveta oculta atras do gavetao/porta (dobradica e puxador)

ACABAMENTOS = {
    'MADEIRADO': (0.72, 0.53, 0.34, 1.0),
    # O branco é o acabamento padrão dos armários (RF-17) e é o mesmo tom da textura: MDF branco quente.
    'BRANCO': (238 / 255.0, 238 / 255.0, 235 / 255.0, 1.0),
    'CINZA': (0.52, 0.54, 0.56, 1.0),
    'PRETO': (0.05, 0.05, 0.06, 1.0),
}
ACABAMENTO_PADRAO = 'BRANCO'


def _peca(papel, nome, box, espessura, *, veio='NONE', fitas=SEM_FITA, material='CHAPA',
          movel=False, curso=0.0, eixo='Y', origem_uid=''):
    """Uma chapa em mm. `origem_uid` é o `uid` da divisão/prateleira do armário que a gerou (029).

    O `uid` da peça na cena é estrutural (`raiz/PAPEL/índice`) e não serve para achar a linha do armário que a
    editou; a origem vai num campo próprio, para o editor ligar a peça clicada à divisória certa.
    """
    return {'papel': papel, 'componente': COMPONENTES.get(papel, 'ESP'), 'nome': nome, 'box': box,
            'espessura': espessura, 'veio': veio, 'fitas': fitas, 'material': material,
            'movel': movel, 'curso': curso, 'eixo': eixo, 'origem_uid': origem_uid}


def _caixa(x0, x1, y0, y1, z0, z1):
    return ((x0, y0, z0), (x1, y1, z1))


def pecas(spec, divisoes=(), lista_gavetas=(), lista_internos=()):
    """[dict] das chapas do armário em milímetros, na ordem em que entram na cena e no corte."""
    largura, altura, profundidade = spec.largura, spec.altura, spec.profundidade
    x0, x1 = -largura / 2.0, largura / 2.0
    y_frente, y_tras = -profundidade, 0.0
    esq = spec.espessura_lateral if spec.lateral_esq_ativa else 0.0
    dir_ = spec.espessura_lateral if spec.lateral_dir_ativa else 0.0
    inf = spec.espessura_base_inferior if spec.base_inf_ativa else 0.0
    sup = spec.espessura_base_superior if spec.base_sup_ativa else 0.0
    base_passante = spec.tipo_montagem == spec_mod.BASE_PASSANTE
    comprimentos = spec_mod.carcass_lengths(spec)
    z_lateral = spec_mod.lateral_offset_z(spec)
    x_interno0 = x0 + esq
    z_interno0 = inf
    # RN-06: com a deslizante apoiada por dentro, o trilho come a profundidade — divisórias, prateleiras, gavetas e
    # internos recuam e encurtam nesse tanto, e as chapas da caixa ficam como estão.
    recuo = portas_mod.recuo_por_papel(spec.deslizante_ativa, spec.deslizante_base, spec.trilho_profundidade)
    recuo_gaveta = corredica_mod.recuo(spec)
    itens = []

    # Cantos da galeria (032, Pacote E): L e oblíquo têm carcaça própria (prismas, `cantos.py`); o CR é
    # retangular e usa a caixa normal. O `quadro` é o referencial que a carcaça de canto compartilha.
    canto = str(getattr(spec, 'corner_kind', 'NONE') or 'NONE').upper()
    quadro = {'x0': x0, 'x1': x1, 'y_frente': y_frente, 'y_tras': y_tras, 'altura': altura,
              'esq': esq, 'dir_': dir_, 'inf': inf, 'sup': sup, 'esp_porta': spec.espessura_porta,
              'esp_lateral': spec.espessura_lateral, 'lat_esq': spec.lateral_esq_ativa,
              'lat_dir': spec.lateral_dir_ativa, 'base_inf': spec.base_inf_ativa,
              'base_sup': spec.base_sup_ativa, 'fundo': spec.fundo_ativo,
              'porta': spec.porta_ativa and not spec.deslizante_ativa,
              # Folga superior das folhas: o painel cego do CR usa a mesma (`cantos.faixa_frente`, B6).
              'folga_sup': float(getattr(spec, 'folga_superior', gavetas_mod.FOLGA))}
    # No L, a frente útil é o braço da frente (y=−A): a carcaça (`carcassa_l`) não usa o `y_frente`
    # do quadro, mas a testa de ajuste sim — e o resto das seções usa `y_frente_frente` abaixo.
    # Com a profundidade total P, rodapé, tamponamento, travessas, divisórias, internos e gavetas
    # sairiam para a sala pelo vão morto.
    prof_frente = cantos_mod.medida_a(spec) if canto == 'L' else profundidade
    y_frente_frente = -prof_frente
    if canto == 'L':
        quadro['y_frente'] = y_frente_frente
    if canto == 'L':
        itens.extend(cantos_mod.carcassa_l(spec, quadro))
    elif canto == 'OBLIQUE':
        itens.extend(cantos_mod.carcassa_obliquo(spec, quadro))
    elif canto == 'CONCAVO':
        itens.extend(cantos_mod.carcassa_concavo(spec, quadro))
    elif canto == 'CURVO':
        itens.extend(cantos_mod.carcassa_curvo(spec, quadro))
    else:
        # Caixa (RN-04): laterais na altura da montagem; bases entre elas ou por cima, conforme a montagem.
        if spec.lateral_esq_ativa:
            itens.append(_peca('LATERAL', "Lateral esquerda",
                               _caixa(x0, x0 + esq, y_frente, y_tras, z_lateral, z_lateral + comprimentos['LEFT']),
                               esq, veio='VERTICAL', fitas=FITA_FRENTE))
        if spec.lateral_dir_ativa:
            itens.append(_peca('LATERAL', "Lateral direita",
                               _caixa(x1 - dir_, x1, y_frente, y_tras, z_lateral, z_lateral + comprimentos['RIGHT']),
                               dir_, veio='VERTICAL', fitas=FITA_FRENTE))
        if spec.base_inf_ativa:
            bx0, bx1 = (x0, x1) if base_passante else (x_interno0, x1 - dir_)
            itens.append(_peca('BASE_INF', "Base inferior", _caixa(bx0, bx1, y_frente, y_tras, 0.0, inf), inf,
                               veio='HORIZONTAL', fitas=FITA_FRENTE))
        if spec.base_sup_ativa:
            tx0, tx1 = (x0, x1) if base_passante else (x_interno0, x1 - dir_)
            itens.append(_peca('BASE_SUP', "Base superior", _caixa(tx0, tx1, y_frente, y_tras, altura - sup, altura), sup,
                               veio='HORIZONTAL', fitas=FITA_FRENTE))

        # Fundo (RN-15): em canal entre as chapas da caixa; sobreposto nas medidas externas. O recuo afasta da face de trás.
        if spec.fundo_ativo:
            medidas = spec_mod.fundo(spec)
            t_fundo = spec.espessura_fundo
            if spec.fundo_fixacao == spec_mod.SOBREPOSTO:
                fx0, fx1, fz0, fz1 = x0, x1, 0.0, altura
            else:
                fx0, fx1, fz0, fz1 = x_interno0, x1 - dir_, inf, altura - sup
            fy1 = -medidas['recuo']
            itens.append(_peca('FUNDO', "Fundo", _caixa(fx0, fx1, fy1 - t_fundo, fy1, fz0, fz1), t_fundo))

    # Base do módulo (spec 1.1): rodapé e sarrafos ficam abaixo de z = 0, então o corpo continua começando em 0.
    # No L a base fica sob o braço da frente (`y_frente_frente`); a segunda perna fica sem rodapé
    # (limite conhecido — o mockup é aéreo e não cobre a base do balcão em L).
    for peca in base_mod.pecas(spec, x0, x1, y_frente_frente, y_tras, altura, x_interno0, dir_):
        # Curvo (127): o rodapé reto furaria a frente em arco — o balcão curvo nasce sem rodapé
        # frontal (as bases em prisma chegam ao piso); o rodapé em arco fica para a próxima.
        if canto == 'CURVO' and peca['papel'] == 'RODAPE':
            continue
        itens.append(_peca(peca["papel"], peca["nome"], peca["box"], peca["espessura"]))

    # Tamponamento por face (spec 1.2): chapas por fora da caixa, com o avanço frontal do spec.
    for peca in tamponamento_mod.pecas(spec, x0, x1, y_frente_frente, y_tras, altura):
        itens.append(_peca(peca["papel"], peca["nome"], peca["box"], peca["espessura"],
                           veio="VERTICAL" if peca["papel"] == "ENG_LAT" else "HORIZONTAL",
                           fitas=FITA_FRENTE))

    # Testa de ajuste da galeria (032, Pacote E): chapa lateral fora da caixa, no lado do canto.
    itens.extend(cantos_mod.testa_ajuste(spec, quadro))

    # Contra-frente e peça de trás (RN-04, D-22): travessa de 90 mm entre as laterais, no topo interno, uma na face
    # da frente e outra na face de trás. A orientação decide em que eixo ficam os 90 mm.
    topo_travessa = altura - sup
    for papel, nome, medidas, ativa, na_frente in (
            ('CONTRA_FRENTE', "Contra-frente", spec_mod.contra_frente(spec), spec.contra_frente_ativa, True),
            ('PECA_TRAS', "Peça de trás", spec_mod.peca_de_tras(spec), spec.peca_tras_ativa, False)):
        if not ativa:
            continue
        t_travessa = medidas['espessura']
        if medidas['em_pe']:
            dy, dz = t_travessa, medidas['altura']
        else:
            dy, dz = medidas['altura'], t_travessa
        if na_frente:
            py0 = y_frente_frente + puxadores_mod.recuo_travessa(spec)     # spec 5: a gola recua a travessa
        else:
            py0 = y_tras - (spec.espessura_fundo if spec.fundo_ativo else 0.0) - dy
        itens.append(_peca(papel, nome, _caixa(x_interno0, x1 - dir_, py0, py0 + dy,
                                               topo_travessa - dz, topo_travessa),
                           t_travessa, veio='HORIZONTAL', fitas=FITA_FRENTE if na_frente else SEM_FITA))

    # Divisórias e prateleiras: o caminho do vão diz onde a peça começa (RN-12). A peça ocupa o vão
    # INTEIRO (P2 da análise do vídeo do editor, 2026-12-08): a prateleira, a largura do vão; a divisória
    # vertical, a altura do vão. O conteúdo (internos, gavetas, portas) continua na primeira célula.
    # Oblíquo (032, Pacote E): prateleiras, divisórias e internos recuam o chanfro para não furar a
    # porta diagonal.
    y_frente_util = y_frente_frente + (cantos_mod.corte_do_obliquo(spec) if canto == 'OBLIQUE' else 0.0)
    regioes = vaos_mod.regioes(divisoes, spec)
    vaos_inteiros = vaos_mod.regioes_inteiras(divisoes, spec)
    for divisao in divisoes:
        regiao = vaos_inteiros.get(divisao.vao)
        if regiao is None:
            continue
        reg_x, reg_z, reg_largura, reg_altura = regiao
        py0 = y_frente_util + divisao.recuo_frente + recuo['DIVISORIA']
        py1 = y_tras - divisao.recuo_tras
        if divisao.eixo == vaos_mod.VERTICAL:
            # Curvo (127): sem divisória vertical — o vão é um só arco e a divisória reta furaria
            # a porta curva.
            if canto == 'CURVO':
                continue
            px = x_interno0 + reg_x + divisao.posicao
            itens.append(_peca('DIVISORIA', "Divisória" if divisao.tipo != vaos_mod.ESPACADOR else "Distanciador",
                               _caixa(px, px + divisao.espessura, py0, py1,
                                      z_interno0 + reg_z, z_interno0 + reg_z + reg_altura),
                               divisao.espessura, veio='VERTICAL', fitas=FITA_FRENTE, origem_uid=divisao.uid))
        else:
            # Nicho (032): o recuo frontal da prateleira é automático — 15 mm no geral, 35 mm com LED lateral —
            # porque o `ops.divisoes_do_armario` zera os recuos gravados e a prateleira encostaria no perfil.
            if getattr(spec, 'nicho', False):
                posicao_led = spec.led_posicao if getattr(spec, 'led_ativo', False) else nicho_mod.PRAT_FRENTE
                py0 = (y_frente_frente + max(divisao.recuo_frente, nicho_mod.recuo_frontal_minimo(posicao_led))
                       + recuo['DIVISORIA'])
            pz = z_interno0 + reg_z + divisao.posicao
            if canto == 'L':
                # Prateleira em L do mockup: o prisma recuado (não o retângulo do vão, que furaria o
                # vão morto e sairia para a sala). A origem é a da divisão (bug 043).
                pontos_prat = cantos_mod.pontos_prateleira_l(
                    largura, profundidade, cantos_mod.medida_a(spec), cantos_mod.medida_b(spec),
                    divisao.espessura, getattr(spec, 'corner_side', 'ESQ'))
                itens.append(cantos_mod._peca_prisma(
                    'PRATELEIRA', "Prateleira", pontos_prat, pz, pz + divisao.espessura,
                    divisao.espessura, veio='HORIZONTAL', fitas=FITA_FRENTE,
                    origem_uid=divisao.uid))
            elif canto == 'CURVO':
                # Prateleira curva (127): o prisma de quarto de disco insetado — o retângulo do vão
                # furaria o arco e a lateral.
                pontos_prat = cantos_mod.pontos_prateleira_curvo(spec, quadro)
                itens.append(cantos_mod._peca_prisma(
                    'PRATELEIRA', "Prateleira", pontos_prat, pz, pz + divisao.espessura,
                    divisao.espessura, veio='HORIZONTAL', fitas=FITA_FRENTE,
                    origem_uid=divisao.uid))
            else:
                itens.append(_peca('PRATELEIRA', "Prateleira",
                                   _caixa(x_interno0 + reg_x, x_interno0 + reg_x + reg_largura, py0, py1,
                                          pz, pz + divisao.espessura),
                                   divisao.espessura, veio='HORIZONTAL', fitas=FITA_FRENTE, origem_uid=divisao.uid))

    # Internos: prateleira na altura escolhida dentro do vão (RN-13).
    for interno in lista_internos:
        regiao = regioes.get(interno.vao)
        if regiao is None:
            continue
        reg_x, reg_z, reg_largura, _reg_altura = regiao
        pz = z_interno0 + reg_z + interno.altura
        t_interno = spec.espessura_prateleira
        itens.append(_peca('PRATELEIRA', interno.tipo.capitalize(),
                           _caixa(x_interno0 + reg_x, x_interno0 + reg_x + reg_largura,
                                  y_frente_util + recuo['INTERNO'], y_tras, pz, pz + t_interno),
                           t_interno, veio='HORIZONTAL', fitas=FITA_FRENTE))

    # Frentes e caixa das gavetas (spec 3.2): folgas superior, inferior e entre frentes configuraveis; a montagem
    # decide a largura — sobreposta cobre as laterais, embutida fica no vao com recuo perimetral.
    folga_sup = quadro['folga_sup']
    folga_inf = float(getattr(spec, 'folga_inferior', gavetas_mod.FOLGA))
    folga_entre = puxadores_mod.folga_entre(spec)          # spec 5: a gola abre a folga para 30 mm
    desconto_puxador = puxadores_mod.desconto(spec)      # spec 5: o perfil de aluminio encurta a frente
    recuo_lat = float(getattr(spec, 'recuo_lateral_frente', 0.0))
    sobreposta = str(getattr(spec, 'frente_montagem', '')).upper() == 'SOBREPOSTA'
    topo = altura - sup - folga_sup
    # Módulo misto (spec 3.1): com portas abaixo, o bloco de gavetas encosta no topo do vão.
    porta_abaixo = bool(getattr(spec, 'porta_abaixo_das_gavetas', False))
    # Misto lado a lado (Leonardo, 2026-12-04): as frentes de gaveta saem do vão da coluna de gavetas
    # (a da direita); a sobreposta não pode cobrir o módulo inteiro e invadir a coluna das portas.
    misto = bool(getattr(spec, 'misto_lado_a_lado', False))
    preenchido = {}
    ultimo = {}
    topos_frente = {}       # vão -> (x_frente, largura_frente, topo da frente mais alta): vira a régua frontal
    for gaveta in lista_gavetas:
        regiao = regioes.get(gaveta.vao)
        if regiao is None:
            continue
        reg_x, reg_z, reg_largura, _reg_altura = regiao
        base = preenchido.get(gaveta.vao, 0.0)
        interna = bool(getattr(gaveta, 'interna', False)) and gaveta.vao in ultimo
        if interna:
            # Gaveta oculta (spec 3.1): mesma faixa do gavetao/porta a frente e nao consome altura do vao.
            pz = ultimo[gaveta.vao]
        else:
            if porta_abaixo:                       # empilha de cima para baixo
                pz = z_interno0 + reg_z + _reg_altura - folga_sup - gaveta.altura - base
            else:
                pz = z_interno0 + reg_z + folga_inf + base
            preenchido[gaveta.vao] = base + gaveta.altura + folga_entre
            ultimo[gaveta.vao] = pz
        t_frente = spec.espessura_porta
        px0 = x_interno0 + reg_x                  # vao: e dele que sai a caixa da gaveta
        if sobreposta and not misto:
            x_frente, largura_frente = x0 + recuo_lat, (x1 - x0) - 2.0 * recuo_lat
        else:
            x_frente, largura_frente = px0 + recuo_lat, reg_largura - 2.0 * recuo_lat
        altura_frente = max(60.0, gaveta.altura - desconto_puxador)
        if not interna:
            topo_frente = min(pz + altura_frente, topo)
            itens.append(_peca('FRENTE_GAVETA', f"Frente da gaveta {gaveta.indice + 1}",
                               _caixa(x_frente, x_frente + largura_frente, y_frente_frente - t_frente + recuo_gaveta,
                                      y_frente_frente + recuo_gaveta, pz, topo_frente),
                               t_frente, veio='HORIZONTAL', fitas=FITA_FRENTE, movel=True,
                               curso=prof_frente * 0.72, eixo='Y'))
            anterior = topos_frente.get(gaveta.vao)
            if anterior is None or topo_frente > anterior[2]:
                topos_frente[gaveta.vao] = (x_frente, largura_frente, topo_frente)
        fundo = prof_frente - recuo_gaveta - (CAIXA_INTERNA_RECUO if interna else 0.0)
        itens.extend(_caixa_da_gaveta(gaveta, spec, px0, pz, reg_largura, fundo))

    # Régua frontal do gaveteiro (item B, 2026-12-09): o bloco de gavetas nunca chega ao topo do vão
    # (`topo = altura - sup - folga_sup`) e a base superior fica recuada atrás do plano das frentes, então
    # entre a primeira frente e o tampo ficava um vão escuro (no GEISE: frente até 881, base a partir de
    # 885 — 4 mm de vão + 15 mm de borda recuada lendo como buraco). A régua fecha o vão: mesma largura e
    # mesmo plano das frentes, do topo da frente mais alta até o topo do armário. Só vale para vão com
    # frente visível — gaveta oculta atrás de porta não ganha régua (a porta cobre a frente).
    for x_frente, largura_frente, topo_frente in topos_frente.values():
        if altura - topo_frente < 1.0:
            continue
        itens.append(_peca('REGUA_FRONTAL', "Régua frontal",
                           _caixa(x_frente, x_frente + largura_frente, y_frente_frente - t_frente + recuo_gaveta,
                                  y_frente_frente + recuo_gaveta, topo_frente, altura),
                           t_frente, veio='HORIZONTAL', fitas=FITA_FRENTE))

    # Módulo misto (spec 3.1): com a opção ligada, as portas de abrir ficam abaixo do bloco de gavetas.
    topo_porta = topo
    if getattr(spec, 'porta_abaixo_das_gavetas', False):
        frentes_gaveta = [p['box'][0][2] for p in itens if p['papel'] == 'FRENTE_GAVETA']
        if frentes_gaveta:
            topo_porta = max(z_interno0, min(frentes_gaveta) - folga_entre)

    # Portas de abrir e folhas deslizantes são exclusivas (RN-14). A faixa da frente sai do canto (032,
    # Pacote E): o CR tira o vão cego (com painel fixo) e o oblíquo tira o chanfro.
    x_porta0, x_porta1, painel_cego = cantos_mod.faixa_frente(spec, quadro)
    if misto and lista_gavetas:
        # Misto lado a lado: as portas ocupam só a coluna das portas. O vão das gavetas é o `.b` da
        # divisória quando elas ficam à direita; quando ficam à esquerda, ele herda o caminho do pai
        # e a coluna das portas é a célula irmã `.b`.
        vao_gavetas = str(getattr(lista_gavetas[0], 'vao', '') or '')
        if '.' in vao_gavetas:
            celula_portas = regioes.get(vao_gavetas.rsplit('.', 1)[0])
        else:
            celula_portas = regioes.get(vao_gavetas + '.b')
        if celula_portas is not None:
            x_porta0 = x_interno0 + celula_portas[0]
            x_porta1 = x_porta0 + celula_portas[2]
            painel_cego = None
    comprimento_frente = x_porta1 - x_porta0
    # Dobradiça da porta do misto (Leonardo, 2026-12-04): com a opção em PADRAO (padrão) vale a
    # dobradiça do armário; EXTERNA/DIVISORIA resolvem o lado relativo à coluna das portas. Fora do
    # misto nada muda.
    dobradica_porta = spec.porta_dobradica
    if misto and lista_gavetas:
        dobradica_porta = misto_mod.dobradica_efetiva(
            getattr(spec, 'misto_lado', 'DIREITA'), getattr(spec, 'misto_dobradica', 'PADRAO'),
            spec.porta_dobradica)
    if painel_cego is not None:
        itens.append(_peca('PORTA', "Porta cega (fixa)", painel_cego, spec.espessura_porta,
                           veio='VERTICAL', fitas=SEM_FITA, movel=False))
    # No L não há portas na face da frente (y=−A): as duas portas do mockup (uma por braço, nas
    # faces voltadas para o vão) já saíram da `carcassa_l` — a faixa da frente aqui seria porta
    # sobre o fundo. Bifold, basculante, deslizante e dupla-face também não valem no L. No curvo
    # (127) vale o mesmo: a porta curva da `carcassa_curvo` já ocupa a frente inteira.
    if canto not in ('L', 'CURVO') and spec.porta_ativa and not spec.deslizante_ativa:
        if getattr(spec, 'bifold', False):
            # Bifold (032): folhas articuladas de largura igual, 180° sobre a vizinha.
            folhas = portas_mod.folhas_bifold(comprimento_frente, spec.porta_folhas,
                                              espessura=spec.espessura_porta, material='MDF')
            cursor = x_porta0
            for folha in folhas:
                caixa_folha = _caixa(cursor, cursor + folha.largura, y_frente - folha.espessura, y_frente,
                                     z_interno0, topo_porta)
                itens.append(_peca('PORTA', f"Folha bifold {folha.indice + 1}", caixa_folha,
                                   folha.espessura, veio='VERTICAL', fitas=SEM_FITA, movel=True,
                                   curso=folha.graus, eixo='GIRO'))
                itens.extend(dobradica_mod.pecas(caixa_folha, folha.dobradica, folha.indice + 1, folha.graus,
                                                 tipo=getattr(spec, 'dobradica_tipo', 'RETA'),
                                                 angulo=getattr(spec, 'dobradica_angulo', 110),
                                                 tecnologia=getattr(spec, 'dobradica_tecnologia', 'SOFT_CLOSE'),
                                                 caneco=getattr(spec, 'dobradica_caneco', 35),
                                                 fixacao=getattr(spec, 'dobradica_fixacao', 'CLICK'),
                                                 sentido=getattr(spec, 'porta_sentido', 'FORA')))
                cursor += folha.largura
        elif getattr(spec, 'basculante', False):
            # Basculante (032): uma folha só, no vão inteiro da frente, de eixo no topo. O pistão vai
            # para o BOM (`bom.acessorios`); a folha abre para cima (curso negativo).
            caixa_folha = _caixa(x_porta0, x_porta1, y_frente - spec.espessura_porta, y_frente,
                                 z_interno0, topo_porta)
            itens.append(_peca('PORTA', "Porta basculante", caixa_folha, spec.espessura_porta,
                               veio='VERTICAL', fitas=SEM_FITA, movel=True, curso=-110.0, eixo='GIRO'))
        else:
            folhas = portas_mod.portas_de_abrir(comprimento_frente, spec.porta_folhas,
                                                dobradica=dobradica_porta,
                                                espessura=spec.espessura_porta, material='MDF',
                                                sentido=getattr(spec, 'porta_sentido', 'FORA'))
            cursor = x_porta0
            for folha in folhas:
                caixa_folha = _caixa(cursor, cursor + folha.largura, y_frente - folha.espessura, y_frente,
                                     z_interno0, topo_porta)
                itens.append(_peca('PORTA', f"Porta {folha.indice + 1}", caixa_folha,
                                   folha.espessura, veio='VERTICAL', fitas=SEM_FITA, movel=True,
                                   curso=folha.graus, eixo='GIRO'))
                # Dobradiças da folha (026, catálogo v2 031): ferragem no verso da porta, fora do plano de chapa.
                itens.extend(dobradica_mod.pecas(caixa_folha, folha.dobradica, folha.indice + 1, folha.graus,
                                                 tipo=getattr(spec, 'dobradica_tipo', 'RETA'),
                                                 angulo=getattr(spec, 'dobradica_angulo', 110),
                                                 tecnologia=getattr(spec, 'dobradica_tecnologia', 'SOFT_CLOSE'),
                                                 caneco=getattr(spec, 'dobradica_caneco', 35),
                                                 fixacao=getattr(spec, 'dobradica_fixacao', 'CLICK'),
                                                 sentido=getattr(spec, 'porta_sentido', 'FORA')))
                cursor += folha.largura
        # Dupla-face (032): as portas traseiras espelham as da frente, sem fundo (só porta de abrir). O sentido
        # da folha NÃO é gravado na peça — o giro sai das props da raiz na animação e no arco do overlay, e lá
        # a traseira espelha o sentido da frente (`sentido_efetivo`): com a frente em FORA, a traseira também
        # abre para fora, do lado dela. O sentido bruto do spec vai para `dobradica.pecas` só para calibrar os
        # pivôs do 4-barras (a traseira espelha por dentro, ver `calibracao_quatro_barras`). A dobradiça fica
        # na mesma aresta em X; o copo e o braço espelham em Y (`dobradica.pecas(traseira=True)`): o verso da
        # folha traseira é o `y0` da caixa, então a âncora é o `y0` e o braço entra no armário no sentido −Y.
        if getattr(spec, 'dupla_face', False) and not getattr(spec, 'bifold', False) \
                and not getattr(spec, 'basculante', False):
            folhas_tras = portas_mod.portas_de_abrir(comprimento_frente, spec.porta_folhas,
                                                     dobradica=dobradica_porta,
                                                     espessura=spec.espessura_porta, material='MDF')
            cursor = x_porta0
            for folha in folhas_tras:
                caixa_folha = _caixa(cursor, cursor + folha.largura, 0.0, folha.espessura,
                                     z_interno0, topo_porta)
                itens.append(_peca('PORTA', f"Porta traseira {folha.indice + 1}", caixa_folha,
                                   folha.espessura, veio='VERTICAL', fitas=SEM_FITA, movel=True,
                                   curso=folha.graus, eixo='GIRO'))
                itens.extend(dobradica_mod.pecas(caixa_folha, folha.dobradica, folha.indice + 1, folha.graus,
                                                 tipo=getattr(spec, 'dobradica_tipo', 'RETA'),
                                                 angulo=getattr(spec, 'dobradica_angulo', 110),
                                                 tecnologia=getattr(spec, 'dobradica_tecnologia', 'SOFT_CLOSE'),
                                                 caneco=getattr(spec, 'dobradica_caneco', 35),
                                                 fixacao=getattr(spec, 'dobradica_fixacao', 'CLICK'),
                                                 traseira=True,
                                                 sentido=getattr(spec, 'porta_sentido', 'FORA')))
                cursor += folha.largura
    elif canto not in ('L', 'CURVO') and spec.deslizante_ativa:
        folhas = portas_mod.folhas_deslizantes(comprimento_frente, spec.deslizante_folhas,
                                               sobreposicao=spec.deslizante_sobreposicao,
                                               material=spec.deslizante_material,
                                               espessura=spec.espessura_folha)
        material = 'VIDRO' if spec.deslizante_material == 'VIDRO' else (
            'ALUMINIO' if spec.deslizante_material == 'ALUMINIO' else 'CHAPA')
        for folha in folhas:
            px = x_porta0 + folha.indice * (folha.largura - spec.deslizante_sobreposicao)
            py1 = y_frente - folha.indice * (folha.espessura + 2.0)
            itens.append(_peca('FOLHA', f"Folha {folha.indice + 1}",
                               _caixa(px, px + folha.largura, py1 - folha.espessura, py1, z_interno0, topo),
                               folha.espessura, veio='VERTICAL', fitas=SEM_FITA, material=material,
                               movel=True, curso=folha.largura * 0.8, eixo='X'))
    # Relevo das frentes perfiladas (032, decisão 13): a folha nasce com a malha do relevo na própria
    # peça — a caixa continua sendo a da folha plana (é ela que o corte e o BOM leem). Só vale para a
    # folha fina em Y sem malha própria (a porta diagonal do oblíquo e a porta lateral do canto em L
    # ficam sem relevo); a folha traseira da dupla-face recebe o relevo no seu lado visível.
    for peca in itens:
        if peca['papel'] in ('PORTA', 'FRENTE_GAVETA') and peca.get('vertices') is None:
            malha = relevo_mod.malha_da_folha(getattr(spec, 'frente_estilo', 'RETA'), peca['box'],
                                              peca['espessura'],
                                              desenho_country=getattr(spec, 'frente_country_desenho', 'Z'))
            if malha is not None:
                peca['vertices'], peca['faces'] = malha
    # Usinagens CNC (spec 6): canal do fundo, furos da linha de 32, rebaixo da oculta e duplagem.
    alturas = [round((p['box'][0][2] + p['box'][1][2]) / 2.0, 1) for p in itens
               if p['papel'] == 'FRENTE_GAVETA']
    usinagem_mod.aplicar(itens, spec, alturas)
    return itens


def _caixa_da_gaveta(gaveta, spec, x0, z0, largura, profundidade):
    """Chapas da caixa da gaveta, com as medidas de `gavetas.chapas` (RN-09).

    A caixa fica atrás da frente e recua `FOLGA` de cada lateral. Separadores verticais ficam nas divisas das colunas
    e os horizontais nas das linhas; os quatro afastadores vão no topo das faces, cada um no seu lado. Tudo é
    aproximação de posicionamento — a medida de corte sai de `gavetas.chapas`, não daqui.
    """
    t_frente = spec.espessura_porta
    espessura = spec.espessura_gaveta
    codigo_corredica = getattr(spec, 'corredica', '')
    dados_corredica = corredica_mod.modelo(codigo_corredica)
    folga = float(dados_corredica['folga'])          # spec §4.1: folga lateral da caixa por modelo de corrediça
    largura_caixa = largura - folga
    disponivel = profundidade - t_frente             # profundidade útil atrás da frente
    comprimento = float(getattr(spec, 'corredica_comprimento', 0.0) or 0.0) \
        or corredica_mod.comprimento_nominal(codigo_corredica, disponivel)
    comprimento = min(comprimento, disponivel)
    if largura_caixa <= 0.0 or comprimento <= 0.0:
        return []
    x0, x1 = x0 + folga / 2.0, x0 + largura - folga / 2.0
    # Y vai de −profundidade (frente) a 0 (trás): a caixa fica atrás da frente e recua do fundo o que sobra do
    # comprimento nominal da corrediça (vão de passagem de fiação).
    y0 = -disponivel
    y1 = y0 + comprimento
    # A caixa é mais baixa que a frente (spec §4.2): sobram folga em cima e espaço para a corrediça embaixo.
    h_caixa = max(60.0, gaveta.altura - CAIXA_DESCONTO)
    z0, z1 = z0, z0 + h_caixa
    curso = profundidade * 0.72
    idx = gaveta.indice + 1
    t_fundo = spec.espessura_fundo
    fundo_subida = float(dados_corredica.get('fundo_subida', FUNDO_GAVETA_SUBIDA))
    saida = []
    # Caixa da gaveta (spec §4.2): duas laterais, contra-frente, traseira e fundo. Antes a gaveta saía só com a frente,
    # os afastadores e a corrediça — sem estas peças não existe plano de corte da gaveta (bug de 2026-12-04).
    # No sistema de lateral metálica slim (`laterais_mdf = False`) as laterais de MDF não entram no corte: a caixa tem
    # só contra-frente, traseira e fundo, e o kit metálico vai na lista de ferragens (spec §4.1).
    if dados_corredica.get('laterais_mdf', True):
        for nome_lado, xa, xb in (("Lateral esquerda", x0, x0 + espessura), ("Lateral direita", x1 - espessura, x1)):
            saida.append(_peca('GAV_LATERAL', f"{nome_lado} da gaveta {idx}",
                               _caixa(xa, xb, y0, y1, z0, z1), espessura, veio='HORIZONTAL', fitas=FITA_FRENTE,
                               movel=True, curso=curso, eixo='Y'))
    saida.append(_peca('GAV_CFRE', f"Contra-frente da gaveta {idx}",
                       _caixa(x0 + espessura, x1 - espessura, y0, y0 + espessura, z0, z1), espessura,
                       veio='HORIZONTAL', fitas=FITA_FRENTE, movel=True, curso=curso, eixo='Y'))
    saida.append(_peca('GAV_TRAS', f"Traseira da gaveta {idx}",
                       _caixa(x0 + espessura, x1 - espessura, y1 - espessura, y1, z0, z1), espessura,
                       veio='HORIZONTAL', fitas=FITA_FRENTE, movel=True, curso=curso, eixo='Y'))
    saida.append(_peca('GAV_FUNDO', f"Fundo da gaveta {idx}",
                       _caixa(x0 + espessura, x1 - espessura, y0 + espessura, y1 - espessura,
                              z0 + fundo_subida, z0 + fundo_subida + t_fundo), t_fundo,
                       movel=True, curso=curso, eixo='Y'))
    pecas_caixa = gavetas_mod.chapas(gaveta, largura_caixa, comprimento, espessura)
    verticais = [p for p in pecas_caixa if p['papel'] == 'SEPARADOR' and p['nome'].startswith('Separador vertical')]
    horizontais = [p for p in pecas_caixa if p['papel'] == 'SEPARADOR' and p['nome'].startswith('Separador horizontal')]
    colunas = max(1, int(gaveta.separador_colunas))
    linhas = max(1, int(gaveta.separador_linhas))
    for indice, separador in enumerate(verticais):
        px = x0 + (indice + 1) * largura_caixa / colunas
        esp = separador['espessura']
        saida.append(_peca('SEPARADOR', f"{separador['nome']} da gaveta {idx}",
                           _caixa(px - esp / 2.0, px + esp / 2.0, y0 + espessura, y1 - espessura,
                                  z0 + espessura, z1),
                           esp, movel=True, curso=curso, eixo='Y'))
    for indice, separador in enumerate(horizontais):
        pz = z0 + (indice + 1) * h_caixa / linhas
        esp = separador['espessura']
        saida.append(_peca('SEPARADOR', f"{separador['nome']} da gaveta {idx}",
                           _caixa(x0 + espessura, x1 - espessura, y0 + espessura, y1 - espessura,
                                  pz - esp / 2.0, pz + esp / 2.0),
                           esp, movel=True, curso=curso, eixo='Y'))
    for afastador in pecas_caixa:
        if afastador['papel'] != 'AFASTADOR':
            continue
        comprimento, largura_ta = afastador['comprimento'], afastador['largura']
        esp = afastador['espessura']
        if afastador['lado'] == 'frente':
            caixa = _caixa(x0, x0 + comprimento, y0, y0 + esp, z1 - largura_ta, z1)
        elif afastador['lado'] == 'tras':
            caixa = _caixa(x0, x0 + comprimento, y1 - esp, y1, z1 - largura_ta, z1)
        elif afastador['lado'] == 'esq':
            caixa = _caixa(x0, x0 + esp, y0, y0 + comprimento, z1 - largura_ta, z1)
        else:
            caixa = _caixa(x1 - esp, x1, y0, y0 + comprimento, z1 - largura_ta, z1)
        saida.append(_peca('AFASTADOR', f"{afastador['nome']} da gaveta {idx}", caixa, esp,
                           movel=True, curso=curso, eixo='Y'))
    # A geometria 3D da corrediça existe só para a telescópica (assets/slides) e para a Quadro V6
    # (malha do usuário, por lado); nos outros modelos o kit vai para a lista de ferragens e a caixa já
    # sai com a folga e o comprimento do modelo (spec §4.1). A H45 usa a mesma geometria telescópica
    # do anexo ST48. Sem a malha do usuário, a Quadro usa a caixa de reserva procedural, sem erro.
    if gaveta.corredica_3d and str(codigo_corredica or '').upper() in (
            '', corredica_mod.TELESCOPICA, corredica_mod.TELESCOPICA_H45):
        saida.extend(corredica_mod.pecas(_caixa(x0, x1, y0, y1, z0, z1), curso=curso, indice=idx))
    if gaveta.corredica_3d and str(codigo_corredica or '').upper() == corredica_mod.OCULTA_QUADRO:
        saida.extend(corredica_mod.pecas_quadro(_caixa(x0, x1, y0, y1, z0, z1), comprimento,
                                                curso=curso, indice=idx, fundo_subida=fundo_subida))
    return saida


def medidas_de_corte(item):
    """(comprimento, largura) de corte da chapa: os dois eixos que não são a espessura da caixa."""
    (px0, py0, pz0), (px1, py1, pz1) = item['box']
    vao = [px1 - px0, py1 - py0, pz1 - pz0]
    fino = min(range(3), key=lambda i: vao[i])
    return tuple(vao[i] for i in range(3) if i != fino)


def _material(nome, cor, roughness=0.45, metallic=0.0, textura=False):
    import bpy  # type: ignore

    material = bpy.data.materials.get(nome)
    if material is None:
        material = bpy.data.materials.new(nome)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF') if material.node_tree else None
    if bsdf is not None:
        bsdf.inputs['Base Color'].default_value = cor
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = metallic
        if 'Transmission Weight' in bsdf.inputs and cor[3] < 1.0:
            bsdf.inputs['Transmission Weight'].default_value = 1.0 - cor[3]
    material.diffuse_color = cor
    if textura:
        from . import textura_padrao
        # 024: a chapa nasce com a textura do acabamento (branco é o padrão), não com cor chapada.
        textura_padrao.aplicar(material, textura)
    return material


def materiais(acabamento):
    """{'CHAPA', 'VIDRO', 'ALUMINIO'} do acabamento escolhido (RF-17); só a chapa leva a textura (024, RN-01)."""
    acabamento = str(acabamento or ACABAMENTO_PADRAO).upper()
    cor = ACABAMENTOS.get(acabamento, ACABAMENTOS[ACABAMENTO_PADRAO])
    from . import textura_padrao
    # O branco é o padrão dos armários e tem textura própria; o bege claro é o outro tom com textura.
    tom = acabamento if acabamento in textura_padrao.tons() else ''
    return {
        'CHAPA': _material(f"Armário v2 {acabamento.lower()}", cor, textura=tom),
        'VIDRO': _material("Armário v2 vidro", (0.82, 0.88, 0.90, 0.25), roughness=0.05),
        'ALUMINIO': _material("Armário v2 alumínio", (0.72, 0.73, 0.75, 1.0), roughness=0.3, metallic=1.0),
    }


def colecao(scene):
    """Coleção de Marcenaria na cena, criada na primeira geração (feature 021, RN-06)."""
    from ..data import layers

    return layers.ensure_marcenaria(scene)


def e_raiz(obj):
    """O objeto é a raiz vazia do armário v2 (flag explícita `btm_armario_v2_root` ou coleção legada)."""
    if obj is None or obj.type != 'EMPTY':
        return False
    if obj.get('btm_armario_v2_root'):
        return True
    return any(c.name == COLECAO_LEGADA for c in obj.users_collection)


def raiz_de(obj):
    """Raiz do armário v2 acima de `obj` (ela inclusive), ou `None`."""
    while obj is not None:
        if e_raiz(obj):
            return obj
        obj = obj.parent
    return None


def criar_raiz(scene, nome=RAIZ):
    """Raiz vazia do armário na camada `Marcenaria`; as peças nascem filhas dela."""
    import bpy  # type: ignore

    vazio = bpy.data.objects.new(nome, None)
    vazio.empty_display_type = 'PLAIN_AXES'
    vazio.empty_display_size = 0.05
    vazio['btm_armario_v2_root'] = True
    colecao(scene).objects.link(vazio)
    if getattr(vazio, 'btm_armario', None) is not None:
        vazio.btm_armario.gerado = False
    return vazio


def limpar(root):
    """Remove as peças geradas (filhas com `btm_armario_parte`), sem tocar no resto da cena."""
    import bpy  # type: ignore

    from . import led as led_mod

    led_mod.remover_sistema(root)
    for filho in list(root.children):
        if getattr(filho, 'btm_armario_parte', None) is None:
            continue
        malha = filho.data if filho.type == 'MESH' else None
        bpy.data.objects.remove(filho, do_unlink=True)
        if malha is not None and malha.users == 0:
            bpy.data.meshes.remove(malha)


def _uv_metros(malha):
    """UV por face em metros: 1 unidade de UV = 1 m (018, T010, RN-08, D-02; 024, T007, RN-03).

    Cada face recebe o mapa do seu tipo — EXTERNA, INTERNA ou FITA — pela regra de `face_uv_core`, em vez do antigo
    “eixo dominante” que não distinguia dentro de fora. A escala real da textura continua no `Mapping` do material
    (`1 / tamanho em metros`), então trocar a textura não exige refazer o UV. O layer é `UVMap`, o mesmo nome que o
    resto do pacote usa e que o UV Editor mostra.
    """
    from . import face_uv_core

    camada = malha.uv_layers.new(name=face_uv_core.LAYER_UV)
    minimo = [min(vertice.co[i] for vertice in malha.vertices) for i in range(3)]
    maximo = [max(vertice.co[i] for vertice in malha.vertices) for i in range(3)]
    caixa = (tuple(minimo), tuple(maximo))
    for poligono in malha.polygons:
        normal = poligono.normal
        for indice in poligono.loop_indices:
            co = malha.vertices[malha.loops[indice].vertex_index].co
            camada.data[indice].uv = face_uv_core.uv_metros(caixa, normal, co)
    return camada


def _malha_poligono(nome, vertices_mm, faces):
    """Malha de prisma em metros, a partir de vértices em milímetros no referencial do armário.

    É o que desenha as bases em L/obliquo e a porta diagonal: o `from_pydata` recebe os vértices já em
    metros (o `build._malha` de caixa faz o mesmo por baixo, com `bmesh`). Sem UV em metros aqui — o
    prisma herda o material da peça, como a caixa de reserva.
    """
    import bpy  # type: ignore

    malha = bpy.data.meshes.new(nome)
    vertices = [(float(x) * MM, float(y) * MM, float(z) * MM) for x, y, z in vertices_mm]
    malha.from_pydata(vertices, [], [tuple(face) for face in faces])
    malha.update()
    _uv_metros(malha)
    return malha


def _malha(nome, box):
    """Malha de caixa em metros, com UV em metros e normais recalculadas (RAG: seção BMesh do guia do projeto)."""
    import bmesh  # type: ignore
    import bpy  # type: ignore

    (px0, py0, pz0), (px1, py1, pz1) = box
    tamanho = [max(px1 - px0, 1e-5), max(py1 - py0, 1e-5), max(pz1 - pz0, 1e-5)]
    centro = [((px0 + px1) / 2.0) * MM, ((py0 + py1) / 2.0) * MM, ((pz0 + pz1) / 2.0) * MM]
    malha = bpy.data.meshes.new(nome)
    bm = bmesh.new()
    try:
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=[tamanho[i] * MM for i in range(3)], verts=bm.verts)
        bmesh.ops.translate(bm, vec=centro, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(malha)
    finally:
        bm.free()
    malha.update()
    _uv_metros(malha)
    return malha


def _caminho_obj():
    """Caminho do OBJ da corrediça dentro do pacote da extensão."""
    return Path(__file__).resolve().parents[1].joinpath(*OBJ_CORREDICA)


def _modelo_corredica():
    """Conjunto do OBJ importado uma vez, com as malhas e a caixa de cada parte em metros, ou `None` sem o arquivo.

    O OBJ vem em milímetros e com o comprimento em Z: o import aplica o milímetro (`global_scale`) e o conjunto é
    deitado por `ROTACAO_MODELO`, para o comprimento correr em Y e a altura em Z, como nas caixas de `corredica`.
    As malhas ficam com usuário falso (sobrevivem ao salvamento e são compartilhadas pelas instâncias) e os objetos
    do import são removidos, então nada sobra na cena. O resultado é guardado por caminho de arquivo.
    """
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore

    caminho = str(_caminho_obj())
    guardado = _modelos.get(caminho)
    if guardado is not None:
        if all(nome in bpy.data.meshes for nome in guardado['malhas']):
            return guardado
        _modelos.pop(caminho, None)
    if not os.path.exists(caminho):
        _modelos[caminho] = None
        return None
    rotacao = Matrix.Rotation(ROTACAO_MODELO, 4, 'X')
    antes = set(bpy.data.objects)
    try:
        bpy.ops.wm.obj_import(filepath=caminho, forward_axis='Y', up_axis='Z', global_scale=MM)
    except RuntimeError:
        _modelos[caminho] = None
        return None
    novos = [obj for obj in bpy.data.objects if obj not in antes and obj.type == 'MESH']
    itens = []
    for obj in novos:
        ferragem = corredica_mod.papel_do_objeto(obj.name)
        if ferragem is None:
            continue
        # O `global_scale` do import vai para a matriz do objeto, não para os vértices: sem assar a matriz na malha, a
        # peça que o `gerar` reaproveita volta em milímetros — trilho de 200 m em vez de 200 mm (bug de 2026-12-04).
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)
        cantos = [rotacao @ Vector(v.co) for v in obj.data.vertices]
        if not cantos:
            continue
        minimo = Vector([min(canto[i] for canto in cantos) for i in range(3)])
        maximo = Vector([max(canto[i] for canto in cantos) for i in range(3)])
        obj.data.use_fake_user = True
        itens.append((obj.data.name, ferragem, minimo, maximo))
    for obj in novos:
        bpy.data.objects.remove(obj, do_unlink=True)
    if not itens:
        _modelos[caminho] = None
        return None
    modelo = {
        'itens': itens,
        'malhas': [item[0] for item in itens],
        'minimo': Vector([min(item[2][i] for item in itens) for i in range(3)]),
        'maximo': Vector([max(item[3][i] for item in itens) for i in range(3)]),
        'rotacao': ROTACAO_MODELO,
    }
    _modelos[caminho] = modelo
    return modelo


def _caminho_obj_dobradica():
    """Caminho do OBJ da dobradiça dentro do pacote da extensão."""
    return Path(__file__).resolve().parents[1].joinpath(*OBJ_DOBRADICA)


def _modelo_dobradica():
    """Dobradiça do OBJ importado uma vez, com as malhas e a caixa de cada parte em metros, ou `None`.

    O arquivo já vem em metros e com Z para cima (27,2 × 87,8 × 52,2 mm), então o import não escala nem gira: a
    caixa de `dobradica` é a mesma do modelo. As malhas ficam com usuário falso (sobrevivem ao salvamento e são
    compartilhadas pelas instâncias) e os objetos do import são removidos, então nada sobra na cena. A porta
    traseira da ilha dupla-face tem a variante `*_TRASEIRA`: giro de 180° em torno de X pelo CENTRO da caixa —
    a bbox não muda, então o alinhamento pela bbox e o `modelo['minimo']` não se mexem; só o copo e o braço
    trocam de ponta em Y (o copo fica na folha, o braço entra no armário).
    """
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore

    caminho = str(_caminho_obj_dobradica())
    guardado = _modelos.get(caminho)
    if guardado is not None:
        if all(nome in bpy.data.meshes for nome in guardado['malhas']):
            return guardado
        _modelos.pop(caminho, None)
    if not os.path.exists(caminho):
        _modelos[caminho] = None
        return None
    antes = set(bpy.data.objects)
    try:
        bpy.ops.wm.obj_import(filepath=caminho, forward_axis='Y', up_axis='Z', global_scale=1.0)
    except RuntimeError:
        _modelos[caminho] = None
        return None
    novos = [obj for obj in bpy.data.objects if obj not in antes and obj.type == 'MESH']
    itens = []
    for obj in novos:
        # Mesmo cuidado da corrediça: assar a matriz do import na malha antes de guardar (bug de 2026-12-04).
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)
        cantos = [Vector(v.co) for v in obj.data.vertices]
        if not cantos:
            continue
        minimo = Vector([min(canto[i] for canto in cantos) for i in range(3)])
        maximo = Vector([max(canto[i] for canto in cantos) for i in range(3)])
        obj.data.use_fake_user = True
        # Variante TRASEIRA (ilha dupla-face): giro de 180° em torno de X pelo centro da caixa — a bbox
        # é a mesma, então o alinhamento pela bbox não se mexe; o copo (ponta de Y baixo, X 27,2 mm) vai
        # para a ponta da folha e o braço (ponta de Y alto, X 15,4 mm) entra no armário.
        centro = (minimo + maximo) / 2.0
        virada = obj.data.copy()
        virada.transform(Matrix.Translation(centro) @ Matrix.Rotation(math.pi, 4, 'X')
                         @ Matrix.Translation(-centro))
        virada.use_fake_user = True
        for rotulo, malha in (('ESQUERDA', obj.data), ('DIREITA', obj.data),
                              ('ESQUERDA_TRASEIRA', virada), ('DIREITA_TRASEIRA', virada)):
            itens.append((malha.name, dobradica_mod.DOBRADICA, minimo, maximo, rotulo))
    for obj in novos:
        bpy.data.objects.remove(obj, do_unlink=True)
    if not itens:
        _modelos[caminho] = None
        return None
    modelo = {
        'itens': itens,
        'malhas': [item[0] for item in itens],
        'minimo': Vector([min(item[2][i] for item in itens) for i in range(3)]),
        'maximo': Vector([max(item[3][i] for item in itens) for i in range(3)]),
        'rotacao': 0.0,
    }
    _modelos[caminho] = modelo
    return modelo


def _modelo_dobradica_hettich(caminho):
    """Dobradiça Hettich medida (malha do pacote ou do usuário), com as duas variantes de lado, ou `None`.

    O arquivo vem em milímetros (`global_scale` MM) e com a origem no centro da boca do caneco Ø35.
    O modelo guarda duas variantes da malha: a original (DIREITA) e a girada 180° em torno do eixo do
    caneco (Y) para a ESQUERDA — o mesmo gesto de virar a dobradiça para usar do outro lado; a malha é
    simétrica em Z, então o giro não desloca nada e as normais ficam certas (rotação própria).
    `origem='caneco'`: o alinhamento usa a âncora do item, não a bbox — alinhar pela bbox deslocaria
    o caneco ~5 mm em X, ~5 mm em Y e ~7,5 mm em Z. A porta traseira da ilha dupla-face tem mais duas
    variantes (`DIREITA_TRASEIRA`/`ESQUERDA_TRASEIRA`): giro de 180° em torno de X, pela origem — o
    copo continua no verso da folha e o braço passa a entrar no armário no sentido −Y, como a caixa
    espelhada de `dobradica._caixa_hettich(traseira=True)`; a simetria em Z cobre o giro também aqui.
    """
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore

    caminho = str(caminho)
    chave = ('hettich', caminho)
    guardado = _modelos.get(chave)
    if guardado is not None:
        if all(nome in bpy.data.meshes for nome in guardado['malhas']):
            return guardado
        _modelos.pop(chave, None)
    if not os.path.exists(caminho):
        _modelos[chave] = None
        return None
    antes = set(bpy.data.objects)
    try:
        bpy.ops.wm.obj_import(filepath=caminho, forward_axis='Y', up_axis='Z', global_scale=MM)
    except RuntimeError:
        _modelos[chave] = None
        return None
    novos = [obj for obj in bpy.data.objects if obj not in antes and obj.type == 'MESH']
    itens, malhas = [], []
    for obj in novos:
        # Mesmo cuidado da corrediça: assar a matriz do import na malha antes de guardar (bug de 2026-12-04).
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)
        obj.data.use_fake_user = True
        # Variante ESQUERDA: giro de 180° em torno de Y (eixo do caneco), pela origem. Variantes
        # TRASEIRA (ilha dupla-face): giro de 180° em torno de X, pela origem — o copo fica no verso
        # da folha traseira e o braço entra no armário no sentido −Y.
        girada_y = obj.data.copy()
        girada_y.transform(Matrix.Rotation(math.pi, 4, 'Y'))
        girada_y.use_fake_user = True
        girada_x = obj.data.copy()
        girada_x.transform(Matrix.Rotation(math.pi, 4, 'X'))
        girada_x.use_fake_user = True
        girada_xy = obj.data.copy()
        girada_xy.transform(Matrix.Rotation(math.pi, 4, 'X'))
        girada_xy.transform(Matrix.Rotation(math.pi, 4, 'Y'))
        girada_xy.use_fake_user = True
        for rotulo, malha in (('DIREITA', obj.data), ('ESQUERDA', girada_y),
                              ('DIREITA_TRASEIRA', girada_x), ('ESQUERDA_TRASEIRA', girada_xy)):
            cantos = [Vector(v.co) for v in malha.vertices]
            if not cantos:
                continue
            minimo = Vector([min(canto[i] for canto in cantos) for i in range(3)])
            maximo = Vector([max(canto[i] for canto in cantos) for i in range(3)])
            itens.append((malha.name, dobradica_mod.DOBRADICA, minimo, maximo, rotulo))
            malhas.append(malha.name)
    for obj in novos:
        bpy.data.objects.remove(obj, do_unlink=True)
    if not itens:
        _modelos[chave] = None
        return None
    modelo = {
        'itens': itens,
        'malhas': malhas,
        'minimo': Vector([min(item[2][i] for item in itens) for i in range(3)]),
        'maximo': Vector([max(item[3][i] for item in itens) for i in range(3)]),
        'rotacao': 0.0,
        'origem': 'caneco',
    }
    _modelos[chave] = modelo
    return modelo


def _modelo_corredica_quadro(caminho_esquerda, caminho_direita):
    """Par da Quadro V6 dividido por lado (malha medida do pacote ou do usuário), ou `None`.

    Cada lado é um OBJ só (a malha do lado inteiro, 3 sólidos fundidos): o modelo guarda um item por
    lado, com `origem='ancora'` — o alinhamento usa a âncora do item (face externa + face frontal +
    topo) e a âncora local da malha (`corredica.QUADRO_ANCORA_LOCAL`), não a bbox.
    """
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore

    chave = ('quadro', str(caminho_esquerda), str(caminho_direita))
    guardado = _modelos.get(chave)
    if guardado is not None:
        if all(nome in bpy.data.meshes for nome in guardado['malhas']):
            return guardado
        _modelos.pop(chave, None)
    itens, malhas = [], []
    for lado, caminho in (('ESQUERDA', caminho_esquerda), ('DIREITA', caminho_direita)):
        caminho = str(caminho)
        if not os.path.exists(caminho):
            _modelos[chave] = None
            return None
        antes = set(bpy.data.objects)
        try:
            bpy.ops.wm.obj_import(filepath=caminho, forward_axis='Y', up_axis='Z', global_scale=MM)
        except RuntimeError:
            _modelos[chave] = None
            return None
        novos = [obj for obj in bpy.data.objects if obj not in antes and obj.type == 'MESH']
        for obj in novos:
            # Mesmo cuidado da corrediça: assar a matriz do import na malha antes de guardar (bug de 2026-12-04).
            obj.data.transform(obj.matrix_world)
            obj.matrix_world = Matrix.Identity(4)
            obj.data.use_fake_user = True
            cantos = [Vector(v.co) for v in obj.data.vertices]
            if not cantos:
                continue
            minimo = Vector([min(canto[i] for canto in cantos) for i in range(3)])
            maximo = Vector([max(canto[i] for canto in cantos) for i in range(3)])
            itens.append((obj.data.name, corredica_mod.CORREDICA_QUADRO, minimo, maximo, lado))
            malhas.append(obj.data.name)
        for obj in novos:
            bpy.data.objects.remove(obj, do_unlink=True)
    if not itens:
        _modelos[chave] = None
        return None
    modelo = {
        'itens': itens,
        'malhas': malhas,
        'minimo': Vector([min(item[2][i] for item in itens) for i in range(3)]),
        'maximo': Vector([max(item[3][i] for item in itens) for i in range(3)]),
        'rotacao': 0.0,
        'origem': 'ancora',
        'ancora_local': dict(corredica_mod.QUADRO_ANCORA_LOCAL),
    }
    _modelos[chave] = modelo
    return modelo


def _modelo_dobradica_da_lista(lista, pasta_usuario):
    """Modelo da dobradiça da lista: Hettich (malha medida) quando a configuração tem uma, senão o anexo.

    A malha Hettich é usada quando a origem é 'usuario' (pasta do usuário) ou 'repo' (pacote,
    `assets/ferragens/`): sem o arquivo em lugar nenhum, a configuração Hettich (RETA_110, CURVA_110,
    RETA_165) volta ao anexo antigo, cuja origem é o canto mínimo da bbox — carregar o anexo como
    Hettich desalinharia o caneco.
    """
    for item in lista:
        if item.get('ferragem') != dobradica_mod.DOBRADICA:
            continue
        tipo = item.get('dobradica_tipo', 'RETA')
        angulo = item.get('dobradica_angulo', 110)
        origem, _artigo = assets_mod.origem_da_dobradica(tipo, angulo, pasta_usuario=pasta_usuario)
        if origem in ('usuario', 'repo'):
            caminho = assets_mod.arquivo_da_dobradica(tipo, angulo, pasta_usuario=pasta_usuario)
            modelo = _modelo_dobradica_hettich(caminho)
            if modelo is not None:
                return modelo
        return _modelo_dobradica()
    return _modelo_dobradica()


def _modelo_quadro_da_lista(lista, pasta_usuario):
    """Modelo da Quadro V6 da lista: os dois lados do nominal usado, ou `None` (fallback procedural).

    Um nominal por armário: todas as gavetas partilham a profundidade, então os itens da lista têm o
    mesmo nominal; com nominais misturados, devolve `None` em vez de carregar o comprimento errado.
    """
    nominais = {item.get('comprimento_nominal')
                for item in lista if item.get('ferragem') == corredica_mod.CORREDICA_QUADRO}
    if len(nominais) != 1:
        return None
    comprimento = next(iter(nominais))
    caminhos = {lado: assets_mod.arquivo_da_corredica_quadro(comprimento, lado, pasta_usuario=pasta_usuario)
                for lado in corredica_mod.LADOS}
    if not all(caminhos.values()):
        return None
    return _modelo_corredica_quadro(caminhos['ESQUERDA'], caminhos['DIREITA'])


def _modelos_das_ferragens(lista, pasta_usuario=None):
    """{ferragem: modelo do OBJ} das ferragens que a lista usa; vazio quando não há nenhuma ou falta o arquivo.

    A pasta do usuário é resolvida aqui (uma vez por geração) e passada aos resolvedores; sem ela, só os
    assets do pacote são usados — o comportamento antigo.
    """
    ferragens = {item.get('ferragem') for item in lista if item.get('ferragem')}
    modelos = {}
    if pasta_usuario is None:
        pasta_usuario = assets_mod.pasta_usuario_ferragens()
    if ferragens & set(corredica_mod.FERRAGENS):
        modelo = _modelo_corredica()
        if modelo is not None:
            for codigo in corredica_mod.FERRAGENS:
                modelos[codigo] = modelo
    if corredica_mod.CORREDICA_QUADRO in ferragens:
        modelo = _modelo_quadro_da_lista(lista, pasta_usuario)
        if modelo is not None:
            modelos[corredica_mod.CORREDICA_QUADRO] = modelo
    if dobradica_mod.DOBRADICA in ferragens:
        modelo = _modelo_dobradica_da_lista(lista, pasta_usuario)
        if modelo is not None:
            modelos[dobradica_mod.DOBRADICA] = modelo
    return modelos


def _objetos_da_peca(dados, modelos):
    """[(nome, malha, deslocamento, rotação)] de uma peça: a malha do modelo importado ou a caixa de reserva.

    A ferragem alinha o conjunto do OBJ pela caixa de referência (`conjunto`), então as partes que o arquivo traz
    ficam na posição relativa entre si: na corrediça, o trilho interno e as gaiolas em relação ao trilho externo;
    na dobradiça, o braço e o copo em relação à caixa dela. Modelos com variante por lado (Hettich, Quadro)
    guardam o lado no item e só a variante do item é usada; a dobradiça da porta traseira da ilha dupla-face
    usa a variante `*_TRASEIRA` (malha espelhada em Y), escolhida pelo `traseira` do item.

    Alinhamento por origem, quando o modelo a define: `caneco` (Hettich) usa a âncora do item — o centro do
    caneco Ø35, que é a origem da malha; `ancora` (Quadro) usa a âncora do item menos a âncora local da malha.
    Sem âncora (ou sem origem no modelo), volta ao alinhamento pela bbox, como antes. Sem arquivo, o núcleo de
    cada ferragem já devolve as caixas equivalentes.
    """
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore

    ferragem = dados.get('ferragem')
    modelo = (modelos or {}).get(ferragem) if ferragem else None
    if modelo is not None:
        escolhidas = [item for item in modelo['itens'] if item[1] == ferragem]
        lado = dados.get('lado')
        rotulo = f"{lado}_TRASEIRA" if dados.get('traseira') else lado
        com_rotulo = [item for item in escolhidas if len(item) > 4 and item[4] == rotulo]
        if com_rotulo:
            escolhidas = com_rotulo
        if escolhidas:
            origem = modelo.get('origem', 'bbox')
            if origem == 'caneco' and dados.get('ancora') is not None:
                # A origem da malha é o centro do caneco: o deslocamento é a âncora (mm → m).
                deslocamento = Vector(dados['ancora']) * MM
            elif origem == 'ancora' and dados.get('ancora') is not None:
                local = (modelo.get('ancora_local') or {}).get(lado)
                if local is not None:
                    deslocamento = (Vector(dados['ancora']) - Vector(local)) * MM
                else:
                    deslocamento = None
            else:
                deslocamento = None
            if deslocamento is None:
                (x0, y0, z0), _ = dados.get('conjunto') or dados['box']
                alvo = Vector((x0 * MM, y0 * MM, z0 * MM))
                deslocamento = alvo - modelo['minimo']
            objetos = []
            for numero, item in enumerate(escolhidas):
                nome_malha = item[0]
                # O número fica antes do sufixo " da gaveta N", que é o que agrupa a peça na animação.
                nome = dados['nome'] if len(escolhidas) == 1 else dados['nome'].replace(
                    ' da gaveta ', f' {numero + 1} da gaveta ')
                objetos.append((nome, bpy.data.meshes[nome_malha], deslocamento.copy(), modelo['rotacao']))
            return objetos
    if dados.get('vertices') is not None:
        # Peça prismática (032, Pacote E): L, oblíquo e porta diagonal — a malha é o polígono, não a caixa.
        return [(dados['nome'], _malha_poligono(dados['nome'], dados['vertices'], dados['faces']),
                 None, None)]
    return [(dados['nome'], _malha(dados['nome'], dados['box']), None, None)]


def _materiais_das_pecas(root):
    """{uid: material gravado} das peças atuais, lido antes de refazer (018, T011; D-11).

    `BTM_PG_ArmarioParte.material` guarda a chave do acabamento da malha (`CHAPA`, `VIDRO`, `ALUMINIO`) — é o que o
    plano de corte lê — ou o nome de um material do arquivo, quando a peça recebeu um.
    """
    escolhidos = {}
    for filho in list(root.children):
        grupo = getattr(filho, 'btm_armario_parte', None)
        if grupo is None or not grupo.material:
            continue
        escolhidos[str(grupo.uid or filho.name)] = str(grupo.material)
    return escolhidos


def _veios_das_pecas(root):
    """{uid: (veio, grain_angle)} das peças atuais, lido antes de refazer (item 6, 2026-12-09 15:43 -03).

    O ajuste manual de veio vive nos metadados da peça: a regeneração recria as malhas do zero, então sem
    esta leitura o Gerar reescrevia o padrão do construtor por cima do ajuste do usuário — o veio voltava
    como estava ao salvar pelo editor.
    """
    veios = {}
    for filho in list(root.children):
        grupo = getattr(filho, 'btm_armario_parte', None)
        if grupo is None:
            continue
        veios[str(grupo.uid or filho.name)] = (str(grupo.veio or 'NONE'),
                                               float(grupo.grain_angle or 0.0))
    return veios


def _veio_funcional(dados):
    """Veio padrão da peça nova pelo papel (Seção 1); rodapé/vista/engrosso seguem o maior comprimento."""
    from ..texture_library import grain_core as grain_core_mod
    regra = grain_core_mod.orientacao_funcional(dados.get('papel') or '')
    if regra == 'MAIOR_COMPRIMENTO':
        caixa = dados.get('box')
        if caixa is None:
            return 'NONE'
        (px0, py0, pz0), (px1, py1, pz1) = caixa
        vao = [px1 - px0, py1 - py0, pz1 - pz0]
        fino = min(range(3), key=lambda i: vao[i])
        plano = [i for i in range(3) if i != fino]
        maior = max(plano, key=lambda i: vao[i])
        return 'VERTICAL' if maior == 2 else 'HORIZONTAL'
    return regra


def _material_da_peca(dados, mapa, escolhido=''):
    """(material, rótulo) da chapa: o material escolhido na peça vence o acabamento do spec (D-11).

    Nome que não existe mais no arquivo volta ao acabamento do spec, sem aviso: a escolha some junto com o material.
    """
    import bpy  # type: ignore

    material = bpy.data.materials.get(str(escolhido or ''))
    if material is not None:
        return material, material.name
    if dados.get('ferragem'):
        return mapa['ALUMINIO'], dados['material']
    return mapa.get(dados['material'], mapa['CHAPA']), dados['material']


def _ajuste_da_peca(root, objeto):
    """Ajuste manual gravado no armário para esta peça (uid + papel + nome), ou None (023, T020)."""
    armario = getattr(root, 'btm_armario', None)
    if armario is None:
        return None
    parte = objeto.btm_armario_parte
    for ajuste in armario.ajustes:
        if ajuste.uid == parte.uid and ajuste.papel == parte.papel and ajuste.nome == objeto.name:
            return ajuste
    return None


AJUSTE_LIMITE_M = 5.0          # peça dentro de um armário não anda 5 m: acima disso o ajuste é milímetro antigo


def _ajuste_em_metros(valor):
    """Deslocamento do ajuste em metros, tolerando arquivo gravado em milímetros (BUG-20261204-AJST).

    O arraste da prévia chega em mm e o campo do ajuste é distância (metros). Arquivos editados antes da correção
    guardaram 21,4 e 234,6 onde se liam 21,4 m e 234,6 m — a prateleira ia para 157 m de altura e a caixa de seleção
    do componente virava um retângulo de 18 m por 157 m. Valor absurdo é lido como milímetro, e o Gerar conserta.
    """
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return 0.0
    return numero * 0.001 if abs(numero) > AJUSTE_LIMITE_M else numero


def _fora_do_armario(loc, spec, folga=1.0):
    """Peça a mais de `folga` metro da caixa do armário: o ajuste é inválido (unidade trocada) e não se aplica."""
    return (abs(loc.x) > spec.largura / 1000.0 + folga
            or abs(loc.y) > spec.profundidade / 1000.0 + folga
            or loc.z < -folga
            or loc.z > spec.altura / 1000.0 + folga)


PAPEIS_DA_CAIXA = ('LATERAL', 'BASE_INF', 'BASE_SUP', 'FUNDO', 'RODAPE', 'PES', 'RODIZIO',
                   'CONTRA_FRENTE', 'PECA_TRAS', 'TRAVESSA', 'TAMPONAMENTO')


def _deslocamento_da_copia(objeto, spec, folga_mm=20.0):
    """Deslocamento em X que deixa a cópia ao lado da peça, sem encostar e dentro do vão; `None` quando não cabe.

    BUG-20261204-CHOC: a duplicata nascia com 20 mm fixos em X — em cima da original, no caso da prateleira de
    largura inteira. Agora anda a própria largura mais a folga, e sem lugar ao lado ela não é criada.
    """
    from mathutils import Vector  # type: ignore
    cantos = [objeto.location + Vector(canto) for canto in objeto.bound_box]     # metros, referencial do armário
    esquerda, direita = min(c.x for c in cantos), max(c.x for c in cantos)
    passo = (direita - esquerda) + float(folga_mm) * MM
    meia = spec_mod.largura_interna(spec) / 2000.0
    if direita + passo <= meia + 1e-6:
        return passo
    if esquerda - passo >= -meia - 1e-6:
        return -passo
    return None


def _clamp_no_interior(objeto, spec):
    """Devolve para o vão interno a peça que o ajuste empurrou para fora; devolve (dx, dz) aplicados.

    BUG-20261204-AJST: a prateleira arrastada 21,4 mm em X vazava para fora da lateral. As chapas da caixa, o rodapé
    e as travessas ocupam a largura inteira de propósito e ficam de fora do recorte.
    """
    from mathutils import Vector  # type: ignore
    parte = getattr(objeto, 'btm_armario_parte', None)
    if parte is not None and (parte.papel or '') in PAPEIS_DA_CAIXA:
        return 0.0, 0.0
    cantos = [objeto.location + Vector(canto) for canto in objeto.bound_box]
    meia = spec_mod.largura_interna(spec) / 2000.0
    altura = spec_mod.altura_interna(spec) / 1000.0
    xmin, xmax = min(c.x for c in cantos), max(c.x for c in cantos)
    zmin, zmax = min(c.z for c in cantos), max(c.z for c in cantos)
    dx = dz = 0.0
    if xmax > meia:
        dx -= xmax - meia
    elif xmin < -meia:
        dx += -meia - xmin
    if zmax > altura:
        dz -= zmax - altura
    elif zmin < 0.0:
        dz += -zmin
    if dx or dz:
        objeto.location.x += dx
        objeto.location.z += dz
    return dx, dz


def _deslocamento_origem_em_metros(root):
    """Deslocamento do origin guardado no spec (mm, referencial local da raiz), em metros.

    Zero quando o armário nunca teve o origin movido — o `gerar` de sempre não muda nada.
    Sessão antiga sem o campo registrado devolve zero em vez de quebrar o Gerar.
    """
    from mathutils import Vector  # type: ignore

    armario = getattr(root, 'btm_armario', None)
    if armario is None:
        return Vector((0.0, 0.0, 0.0))
    return Vector((float(getattr(armario, 'origem_dx_mm', 0.0) or 0.0),
                   float(getattr(armario, 'origem_dy_mm', 0.0) or 0.0),
                   float(getattr(armario, 'origem_dz_mm', 0.0) or 0.0))) / 1000.0


def gerar(root, spec, divisoes=(), lista_gavetas=(), lista_internos=()):
    """Refaz as chapas do armário a partir do spec e devolve [objetos] na cena."""
    import bpy  # type: ignore
    from mathutils import Matrix  # type: ignore

    destino = (root.users_collection or (bpy.context.scene.collection,))[0]
    escolhidos = _materiais_das_pecas(root)
    veios = _veios_das_pecas(root)
    limpar(root)
    mapa = materiais(spec.acabamento)
    lista = pecas(spec, divisoes, lista_gavetas, lista_internos)
    modelos = _modelos_das_ferragens(lista)
    objetos = []
    for indice, dados in enumerate(lista):
        uid = f"{root.name}/{dados.get('ferragem') or dados['papel']}/{indice}"
        material, rotulo = _material_da_peca(dados, mapa, escolhidos.get(uid, ""))
        for nome, malha, deslocamento, rotacao in _objetos_da_peca(dados, modelos):
            objeto = bpy.data.objects.new(nome, malha)
            destino.objects.link(objeto)
            objeto.parent = root
            objeto.matrix_parent_inverse = Matrix.Identity(4)
            if deslocamento is not None:
                objeto.location = deslocamento
                objeto.rotation_euler = (rotacao or 0.0, 0.0, 0.0)
            # Deslocamento do origin (Leonardo, 2026-12-09 12:12 -03): as peças nascem deslocadas de
            # -offset, então a geometria fica parada no mundo quando o origin sai do centro — e a
            # regeneração não devolve o origin para o centro. Sem offset guardado, zero: nada muda.
            objeto.location -= _deslocamento_origem_em_metros(root)
            # Slot None (material liberado por `batch_remove` depois de um render, ex.: a malha
            # compartilhada das corrediças) não pode quebrar o Gerar: o Blender o ignora no
            # depsgraph; aqui ele só é pulado na comparação.
            if material.name not in [slot.name for slot in objeto.data.materials if slot is not None]:
                objeto.data.materials.append(material)
            parte = objeto.btm_armario_parte
            parte.papel = dados['papel']
            parte.ferragem = dados.get('ferragem') or 'NENHUMA'
            parte.componente = dados.get('componente') or 'ESP'
            if dados.get('ferragem'):
                parte.comprimento_mm = parte.largura_mm = 0.0      # ferragem não tem medida de corte
            else:
                parte.comprimento_mm, parte.largura_mm = medidas_de_corte(dados)
            parte.espessura_mm = dados['espessura']
            parte.material = rotulo
            parte.veio = dados.get('veio') or 'NONE'
            anterior = veios.get(uid)
            if anterior is not None:
                # Ajuste manual de veio sobrevive à regeneração (nunca reescreve o UV manual por cima).
                parte.veio, parte.grain_angle = anterior
            elif parte.veio == 'NONE':
                # Peça nova sem veio do construtor: o padrão funcional pelo papel (Seção 1).
                parte.veio = _veio_funcional(dados)
            parte.fita_l1, parte.fita_l2, parte.fita_w1, parte.fita_w2 = dados.get('fitas') or SEM_FITA
            parte.uid = uid
            parte.origem = dados.get('origem_uid') or ''
            parte.movel = dados['movel']
            parte.curso_mm = dados['curso']
            if hasattr(parte, 'usinagens'):      # sessao antiga, sem o campo registrado, nao pode quebrar o Gerar
                parte.usinagens = json.dumps(dados.get('usinagens') or [], ensure_ascii=False)
            parte.eixo = dados['eixo']
            # As edições em lote (mover/espelhar/apagar) sobrevivem ao Gerar: o ajuste gravado no armário é
            # reaplicado em cada peça recriada, casando uid + papel + nome para não cair na peça errada (T020).
            ajuste = _ajuste_da_peca(root, objeto)
            if ajuste is not None and ajuste.removida:
                # A malha fresca da peça removida vira órfã se ficar: remove junto quando ninguém
                # mais a usa (a compartilhada das ferragens tem fake-user e fica).
                malha = objeto.data
                bpy.data.objects.remove(objeto, do_unlink=True)
                if malha is not None and malha.users == 0:
                    bpy.data.meshes.remove(malha)
                continue
            if ajuste is not None:
                cofre = (objeto.location.copy(), float(objeto.scale.x))
                if ajuste.espelho_x:                 # reflexo em torno de x = 0, não do pivô do objeto
                    objeto.location.x = -objeto.location.x
                    objeto.scale.x = -1.0
                objeto.location.x += _ajuste_em_metros(ajuste.dx)
                objeto.location.y += _ajuste_em_metros(ajuste.dy)
                objeto.location.z += _ajuste_em_metros(ajuste.dz)
                if _fora_do_armario(objeto.location, spec):
                    # Rede de segurança (BUG-20261204-AJST): ajuste que joga a peça para fora do armário é
                    # descartado em vez de deixar a peça a 157 m e a caixa de seleção gigante.
                    objeto.location, objeto.scale.x = cofre
                else:
                    dx_clamp, dz_clamp = _clamp_no_interior(objeto, spec)
                    if dx_clamp or dz_clamp:
                        # O clamp mudou o deslocamento real da peça: o ajuste tem que dizer a mesma coisa,
                        # senão o próximo Gerar empurra a peça para fora de novo e o spec discorda da cena
                        # (pendência "movimento fora do vão"). O valor gravado é normalizado para metros
                        # (`_ajuste_em_metros`), para o ajuste antigo em milímetros não voltar a valer metros.
                        ajuste.dx = _ajuste_em_metros(ajuste.dx) + dx_clamp
                        ajuste.dz = _ajuste_em_metros(ajuste.dz) + dz_clamp
            objetos.append(objeto)
    # Feature 026: duplicata manual de uma peça. O ajuste guarda o uid/nome de origem; o Gerar recria a peça e
    # acrescenta uma cópia deslocada, em vez de perder a duplicata na próxima geração.
    armario = getattr(root, 'btm_armario', None)
    if armario is not None:
        for ajuste in armario.ajustes:
            if not ajuste.duplicada:
                continue
            origem = next((obj for obj in objetos if getattr(obj, 'btm_armario_parte', None) is not None
                           and obj.btm_armario_parte.uid == ajuste.uid and obj.name == ajuste.nome), None)
            if origem is None:
                continue
            copia = origem.copy()
            copia.data = origem.data.copy()
            destino.objects.link(copia)
            copia.parent = root
            copia.matrix_parent_inverse = Matrix.Identity(4)
            copia.name = origem.name + " (cópia)"
            deslocamento = _deslocamento_da_copia(origem, spec)
            if deslocamento is None:
                bpy.data.objects.remove(copia, do_unlink=True)     # BUG-20261204-CHOC: sem lugar, sem gêmea em cima
                continue
            copia.location.x += deslocamento
            objetos.append(copia)
        armario.gerado = True
    # Nicho com LED (032): o sistema LED é refeito junto com as chapas, a partir do mesmo spec e da mesma lista.
    from . import led as led_mod

    objetos.extend(led_mod.aplicar_led(root, spec, lista))
    # Vista de conferencia (spec 8.2): montado ou raio-X, aplicada nas pecas recem-geradas.
    exibicao_mod.aplicar_vista(root, getattr(spec, 'vista', ''))
    # O giro do veio é reaplicado nas peças com textura de imagem: a regeneração recriou os objetos e o
    # `btm_grain_rot` nasce vazio — sem isto o veio voltava ao padrão do UV na próxima abertura, mesmo com
    # o metadado preservado acima.
    try:
        bpy.context.view_layer.update()
    except (AttributeError, RuntimeError):
        pass
    for objeto in objetos:
        try:
            from ..texture_library import grain as grain_mod

            if objeto.type == 'MESH' and grain_mod.image_materials(objeto):
                grain_mod.sync(objeto)
        except (AttributeError, RuntimeError, TypeError, ValueError):
            continue
    return objetos
