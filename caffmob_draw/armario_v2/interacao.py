"""Interação do editor de armário v2 portada do mockup PySide6 (adendo RF-PY-01 a RF-PY-12).

Núcleo puro, importável sem `bpy`. O mockup guardava estas contas no `Core` e nos `QGraphicsView`: snap de 10 mm,
maior vão livre, distância até a peça vizinha e o commit de uma cota com margem de segurança. O app Qt em si não entra
no addon — o Blender 5.2 não embarca PySide6 —, mas o **comportamento** dele entra: é esta a parte corrigida que o
editor antigo não tinha.

Convenção de posição: `vaos.Divisao.posicao` é o início da peça dentro do vão (em mm), e a peça ocupa
`posicao .. posicao + espessura`. As distâncias devolvidas são sempre livres (já descontadas as vizinhas), como as
cotas `vleft`/`vright`/`sbot`/`stop` do mockup.
"""

from dataclasses import replace

from ..data.i18n import tr
from . import vaos as vaos_mod

PASSO = 10.0            # snap do mockup (`state.passo`)
MARGEM = 40.0           # margem mínima de cada lado no commit de uma cota
ZOOM_MIN, ZOOM_MAX = 0.25, 8.0
ZOOM_FATOR = 1.15
PAN_MAXIMO = 4000.0     # px de deslocamento máximo de uma vista

VERTICAL, HORIZONTAL = vaos_mod.VERTICAL, vaos_mod.HORIZONTAL

# Aba do construtor coerente com o papel da peça clicada (RF-PY-04).
ABAS_POR_PAPEL = {
    'LATERAL': 'ESTRUTURA',
    'BASE_INF': 'ESTRUTURA',
    'BASE_SUP': 'ESTRUTURA',
    'DIVISORIA': 'DIVISOES',
    'PRATELEIRA': 'DIVISOES',
    'SEPARADOR': 'DIVISOES',
    'FRENTE_GAVETA': 'GAVETAS',
    'AFASTADOR': 'GAVETAS',
    'PORTA': 'PORTAS',
    'FOLHA': 'DESLIZANTES',
    'FUNDO': 'FUNDOS',
}

LADOS = ('esq', 'dir', 'baixo', 'cima')


def snap(valor, passo=PASSO):
    """Valor arredondado para o múltiplo de `passo` mais próximo (10 mm por padrão)."""
    valor = float(valor)
    if passo <= 0.0:
        return valor
    return round(valor / passo) * passo


def zoom_atual(zoom, passos=1):
    """Zoom depois de `passos` giros de roda, preso a `ZOOM_MIN .. ZOOM_MAX`."""
    fator = ZOOM_FATOR ** int(passos)
    return max(ZOOM_MIN, min(ZOOM_MAX, float(zoom) * fator))


def pan_atual(pan, delta, limite=PAN_MAXIMO):
    """Deslocamento da vista depois de `delta` pixels, preso a `±limite`."""
    return max(-limite, min(limite, float(pan) + float(delta)))


def aba_do_papel(papel):
    """Aba do construtor que combina com a peça escolhida, ou None quando o papel não tem aba própria."""
    return ABAS_POR_PAPEL.get(str(papel or '').upper())


def _no_vao(divisoes, vao, eixo):
    return sorted((d for d in divisoes if d.vao == vao and d.eixo == eixo), key=lambda d: d.posicao)


def _espessura_de(divisao, spec):
    """Espessura gravada na divisão; zero quando não há (a peça é um plano)."""
    return float(getattr(divisao, 'espessura', 0.0) or 0.0)


def medida_do_vao(divisoes, spec, vao, eixo):
    """Largura (eixo vertical) ou altura (eixo horizontal) do vão inteiro, em mm."""
    largura, altura = vaos_mod.regiao_do_vao(list(divisoes), spec, vao)
    return float(largura if eixo == VERTICAL else altura)


def faixas_livres(divisoes, spec, vao, eixo):
    """[(início, fim)] dos espaços livres do vão, em mm, já descontadas as peças."""
    total = medida_do_vao(divisoes, spec, vao, eixo)
    faixas = []
    inicio = 0.0
    for divisao in _no_vao(divisoes, vao, eixo):
        corte = min(max(float(divisao.posicao), inicio), total)
        if corte - inicio > 1e-9:
            faixas.append((inicio, corte))
        inicio = corte + _espessura_de(divisao, spec)
    if total - inicio > 1e-9:
        faixas.append((inicio, total))
    return faixas


def maior_vao_livre(divisoes, spec, vao, eixo, espessura):
    """(posição, tamanho) da peça nova no maior espaço livre do vão, ou None (RF-PY-10).

    A posição sai no meio do maior vão livre, com snap de 10 mm, e nunca a menos de `MARGEM` das bordas — a mesma
    conta do "adicionar prateleira" do mockup.
    """
    faixas = faixas_livres(divisoes, spec, vao, eixo)
    if not faixas:
        return None
    inicio, fim = max(faixas, key=lambda faixa: faixa[1] - faixa[0])
    espessura = float(espessura)
    if (fim - inicio) - espessura < 2.0 * MARGEM:
        return None
    menor = inicio + MARGEM
    maior = fim - MARGEM - espessura
    meio = snap((inicio + fim) / 2.0 - espessura / 2.0)
    return max(menor, min(maior, meio)), (fim - inicio)


def _limites(divisoes, spec, alvo):
    """(início do espaço, fim do espaço, total) em volta da peça `alvo`, no eixo dela."""
    ordenadas = _no_vao(divisoes, alvo.vao, alvo.eixo)
    total = medida_do_vao(divisoes, spec, alvo.vao, alvo.eixo)
    posicao = ordenadas.index(alvo)
    inicio = 0.0 if posicao == 0 else float(ordenadas[posicao - 1].posicao) + _espessura_de(ordenadas[posicao - 1],
                                                                                           spec)
    fim = total if posicao == len(ordenadas) - 1 else float(ordenadas[posicao + 1].posicao)
    return inicio, fim, total


def distancias_adjacentes(divisoes, spec, uid):
    """{'esq','dir'} da divisória vertical ou {'baixo','cima'} da horizontal (RF-PY-09).

    Dicionário vazio quando o uid não existe; os dois lados quando a peça tem vizinha dos dois lados.
    """
    alvo = next((d for d in divisoes if d.uid == uid), None)
    if alvo is None:
        return {}
    inicio, fim, _total = _limites(divisoes, spec, alvo)
    antes = max(0.0, float(alvo.posicao) - inicio)
    depois = max(0.0, fim - (float(alvo.posicao) + _espessura_de(alvo, spec)))
    if alvo.eixo == VERTICAL:
        return {'esq': antes, 'dir': depois}
    return {'baixo': antes, 'cima': depois}


def posicao_com_distancia(divisoes, spec, uid, lado, distancia):
    """(lista nova, divisão movida) com a cota `lado` valendo `distancia` mm (RF-PY-09).

    O commit respeita as vizinhas e a margem de `MARGEM` mm de cada lado; o valor sai com snap de 10 mm. Levanta
    `ValueError` quando não há espaço para a margem — nada é alterado nesse caso.
    """
    if lado not in LADOS:
        raise ValueError(tr("Lado de cota desconhecido: {}").format(lado))
    alvo = next((d for d in divisoes if d.uid == uid), None)
    if alvo is None:
        raise ValueError(tr("Peça não encontrada: {}").format(uid))
    inicio, fim, _total = _limites(divisoes, spec, alvo)
    espessura = _espessura_de(alvo, spec)
    if (fim - inicio) - espessura < 2.0 * MARGEM:
        raise ValueError(tr("Vão de {} mm não comporta a margem de {} mm").format(f"{fim - inicio:g}",
                                                                                  f"{MARGEM:g}"))
    menor, maior = inicio + MARGEM, fim - MARGEM - espessura
    if lado in ('esq', 'baixo'):
        nova = inicio + float(distancia)
    else:
        nova = fim - float(distancia) - espessura
    nova = max(menor, min(maior, snap(nova)))
    return [replace(d, posicao=nova) if d.uid == uid else d for d in divisoes], replace(alvo, posicao=nova)


def lado_do_eixo(eixo, primeiro=True):
    """Lado de cota que corresponde ao eixo da peça: ('esq','dir') na vertical, ('baixo','cima') na horizontal."""
    if eixo == VERTICAL:
        return 'esq' if primeiro else 'dir'
    return 'baixo' if primeiro else 'cima'
