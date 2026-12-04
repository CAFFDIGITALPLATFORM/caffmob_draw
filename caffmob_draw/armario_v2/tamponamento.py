"""Tamponamento (engrossamento externo) por face (spec 1.2).

Python puro, em milimetros, no referencial do armario: X centrado na largura, Y de -profundidade (frente) a 0
(tras) e Z de 0 (piso do corpo) a altura. A base do movel fica abaixo de z = 0 e o tamponamento da base acompanha.

Cada face ligada gera uma chapa por fora da caixa:

- laterais: cobrem a lateral inteira, da base tamponada ao topo tamponado, com o avanco frontal do spec;
- topo: chapa deitada por cima, no comprimento total (laterais + 2 espessuras quando as laterais tambem sao tamponadas);
- base: chapa deitada por baixo, no mesmo comprimento.
"""

ESPESSURA_PADRAO = 18.0
AVANCO_PADRAO = 0.0

FACES = (('tamponamento_lat_esq', 'ENG_LAT', "Laterais esquerda"),
         ('tamponamento_lat_dir', 'ENG_LAT', "Lateral direita"),
         ('tamponamento_topo', 'ENG_SUP', "Tampo superior"),
         ('tamponamento_base', 'ENG_BASE', "Base inferior"))


def espessura(spec):
    """Espessura do tamponamento em milimetros (15, 18, 25 ou 36 engrossado)."""
    return float(getattr(spec, 'tamponamento_espessura', 0.0) or ESPESSURA_PADRAO)


def avanco(spec):
    """Avanco frontal do tamponamento: 0 faceado com a caixa, 20 cobrindo a espessura das frentes."""
    return float(getattr(spec, 'tamponamento_avanco', 0.0) or AVANCO_PADRAO)


def ativa(spec, campo):
    return bool(getattr(spec, campo, False))


def pecas(spec, x0, x1, y_frente, y_tras, altura):
    """[dict] das chapas de tamponamento ligadas, no referencial do armario."""
    e = espessura(spec)
    av = avanco(spec)
    esq, dir_ = ativa(spec, 'tamponamento_lat_esq'), ativa(spec, 'tamponamento_lat_dir')
    topo, base = ativa(spec, 'tamponamento_topo'), ativa(spec, 'tamponamento_base')
    if not any((esq, dir_, topo, base)):
        return []
    y_f = y_frente - av                     # frente avancada (ou faceada)
    z_inf = -e if base else 0.0             # a lateral desce ate a base do tamponamento
    z_sup = altura + e if topo else altura
    largura_total = (x1 - x0) + (e if esq else 0.0) + (e if dir_ else 0.0)
    x_total0 = x0 - (e if esq else 0.0)
    saida = []
    if esq:
        saida.append({'papel': 'ENG_LAT', 'nome': 'Tamponamento lateral esquerda', 'espessura': e,
                      'box': ((x0 - e, y_f, z_inf), (x0, y_tras, z_sup))})
    if dir_:
        saida.append({'papel': 'ENG_LAT', 'nome': 'Tamponamento lateral direita', 'espessura': e,
                      'box': ((x1, y_f, z_inf), (x1 + e, y_tras, z_sup))})
    if topo:
        saida.append({'papel': 'ENG_SUP', 'nome': 'Tamponamento do tampo', 'espessura': e,
                      'box': ((x_total0, y_f, altura), (x_total0 + largura_total, y_tras, altura + e))})
    if base:
        saida.append({'papel': 'ENG_BASE', 'nome': 'Tamponamento da base', 'espessura': e,
                      'box': ((x_total0, y_f, -e), (x_total0 + largura_total, y_tras, 0.0))})
    return saida
