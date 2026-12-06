"""Arrastar o armário aéreo grudado na parede (048/049). Python puro, sem `bpy`.

Reutiliza `measure/cotas.py` (o `slide` que trava no obstáculo e o `compute` das 4 cotas) e a
convenção de referencial da parede (`cotas.Placement`: X ao longo da parede, Z a altura, Y com a
face da parede em 0 e o fundo do módulo em `back_y` negativo).

- `parse_distancia`: o afastamento digitado pelo usuário, em mm por padrão, com a unidade opcional
  depois do número ("50", "50 mm", "5 cm", "0,05 m", "0.05 m"; vírgula ou ponto como decimal).
- `grudar_na_parede`: (Placement, Cotas) do armário com o centro sob o mouse, grudado na parede
  (afastamento fixo, nunca afastado pelo mouse) e travado no obstáculo ou no fim da parede.
- `cotas_dos_cantos`: as 4 cotas do cabeçalho — anterior, posterior, inferior e superior — do canto
  do armário até o obstáculo ou o fim da parede mais próximo.
"""

import math
import re

from ..measure import cotas

LIMITE_PAREDE_M = 0.3          # o mouse gruda na parede até 0,3 m dela (como `parede_mais_proxima_xy`)
_UNIDADES = {'mm': 0.001, 'cm': 0.01, 'dm': 0.1, 'm': 1.0}
_DISTANCIA_RE = re.compile(r'^\s*([0-9]+(?:[.,][0-9]+)?)\s*([a-zA-Z]*)\s*$')


def parse_distancia(texto):
    """Metros do afastamento digitado, ou None quando não dá para ler.

    Sem unidade vale milímetro ("50" = 50 mm); a unidade pode vir grudada ("50mm") ou separada
    ("5 cm"); vírgula ou ponto como decimal ("0,05 m", "0.05 m"). Negativo, vazio, unidade
    desconhecida ou texto com mais de um número não vale.
    """
    if texto is None:
        return None
    achado = _DISTANCIA_RE.match(str(texto))
    if achado is None:
        return None
    numero, unidade = achado.groups()
    try:
        valor = float(numero.replace(',', '.'))
    except ValueError:
        return None
    if valor < 0.0:
        return None
    fator = _UNIDADES.get((unidade or 'mm').lower())
    if fator is None:
        return None
    return valor * fator


def _sobrepoe(x0, largura, z0, altura, obstaculos):
    """Obstáculo na mesma faixa de altura que o intervalo [x0, x0+largura] cruza, ou None."""
    x1, z1 = x0 + largura, z0 + altura
    for ox0, ox1, oz0, oz1 in obstaculos:
        if z0 < oz1 and oz0 < z1 and x0 < ox1 and ox0 < x1:
            return (ox0, ox1, oz0, oz1)
    return None


def desviar_sobreposicao(x0, largura, z0, altura, obstaculos, comprimento):
    """x0 sem cruzar obstáculo: empurra para o lado do centro do vão livre mais próximo.

    Vale para o teleporte (troca de parede, prévia): o `slide` parte da posição atual e, quando a
    posição de chegada já nasce sobre o obstáculo, ele não tem corredor para travar — aqui o
    armário desliza para o lado livre mais próximo em vez de ficar por cima da porta ou do corte.
    """
    for _ in range(len(obstaculos) + 1):
        obstaculo = _sobrepoe(x0, largura, z0, altura, obstaculos)
        if obstaculo is None:
            return min(max(x0, 0.0), max(0.0, comprimento - largura))
        ox0, ox1 = obstaculo[0], obstaculo[1]
        centro = x0 + largura / 2.0
        meio = (ox0 + ox1) / 2.0
        x0 = ox0 - largura if centro < meio else ox1
    return min(max(x0, 0.0), max(0.0, comprimento - largura))


def grudar_na_parede(ponto_mundo, origem_parede, direcao_parede, comprimento, largura, altura, z0,
                     afastamento, obstaculos, teto, x0_atual=None):
    """(Placement, Cotas) do armário grudado na parede sob o mouse, ou None quando longe da parede.

    `ponto_mundo` e `origem_parede` são (x, y) na planta; `direcao_parede` é o unitário ao longo da
    parede. O x do mouse é o CENTRO do armário (a raiz v2 tem X centrado na largura); o `slide`
    trava no obstáculo da mesma faixa de altura ou no fim da parede, e o afastamento fica fixo —
    o mouse nunca afasta o armário da parede. Sem `x0_atual` (teleporte/prévia), a chegada que
    nasce sobre um obstáculo desliza para o lado livre mais próximo.
    """
    px, py = float(ponto_mundo[0]), float(ponto_mundo[1])
    ox, oy = float(origem_parede[0]), float(origem_parede[1])
    dx, dy = float(direcao_parede[0]), float(direcao_parede[1])
    norma = math.hypot(dx, dy)
    if norma < 1e-9 or comprimento <= 0.0 or largura <= 0.0:
        return None
    dx, dy = dx / norma, dy / norma
    ao_longo = (px - ox) * dx + (py - oy) * dy
    perto_x, perto_y = ox + dx * min(max(ao_longo, 0.0), comprimento), oy + dy * min(max(ao_longo, 0.0), comprimento)
    if math.hypot(px - perto_x, py - perto_y) > LIMITE_PAREDE_M:
        return None
    centro = min(max(ao_longo, largura / 2.0), comprimento - largura / 2.0)
    x0_alvo = centro - largura / 2.0
    atual = cotas.Placement(x0_atual if x0_atual is not None else x0_alvo, largura, z0, altura,
                            -float(afastamento))
    x0 = cotas.slide(atual, obstaculos, comprimento, x0_alvo)
    x0 = desviar_sobreposicao(x0, largura, z0, altura, obstaculos, comprimento)
    colocacao = cotas.Placement(x0, largura, z0, altura, -float(afastamento))
    return colocacao, cotas.compute(colocacao, obstaculos, comprimento, teto)


def cotas_dos_cantos(colocacao, obstaculos, comprimento, teto):
    """As 4 cotas (anterior, posterior, inferior, superior) da `Placement` na parede.

    Anterior: da borda esquerda ao obstáculo ou ao início da parede; posterior: da borda direita
    ao obstáculo ou ao fim; inferior: da base ao piso; superior: do topo ao teto. É o `compute`
    de `measure/cotas.py`, com o nome que o cabeçalho do modal usa.
    """
    return cotas.compute(colocacao, obstaculos, comprimento, teto)
