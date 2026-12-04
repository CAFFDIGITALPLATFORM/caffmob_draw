"""Portas de abrir e folhas deslizantes do armário v2 (feature 017, T017; RN-06, RN-10, RN-14).

Python puro, em milímetros. As portas de abrir dividem o comprimento entre 1 e 4 folhas, com a dobradiça à esquerda,
à direita ou alternada, e cada folha abre 95° no sentido da própria dobradiça. As folhas deslizantes seguem a fórmula
do mockup: `(comprimento + (n − 1) × sobreposição) / n`.

As duas famílias são exclusivas (RN-14). O recuo por papel (RN-06) é o que a porta deslizante com base por dentro
impõe: divisórias, prateleiras, gavetas e internos perdem a profundidade do trilho; laterais e bases continuam na
profundidade total. Com a base na frente, nada recua.

Sentido de abertura da porta de giro (044, direção do armário): `FORA` é o sentido normal da dobradiça — a folha gira
para fora do armário, para o ambiente; `DENTRO` inverte o sinal do giro e a folha gira para dentro do armário (ao
animar, ela varre o interior). O sinal sai de `sinal_de_giro`: esquerda abre para −95° e direita para +95° no `FORA`,
e o contrário no `DENTRO`. A direção completa da folha é (lado da dobradiça, sentido): os quatro lados de
`armario_v2.direcao.DIRECOES`, o mesmo modelo das aberturas (`openings/direcao.py`).
"""

from dataclasses import dataclass

ABERTURA_GRAUS = 95.0
SOBREPOSICAO_PADRAO = 30.0
MATERIAIS = ('MDF', 'VIDRO', 'ALUMINIO')
ESQUERDA, DIREITA, ALTERNADA = 'ESQUERDA', 'DIREITA', 'ALTERNADA'
DENTRO, FRENTE = 'DENTRO', 'FRENTE'
# Sentido de abertura da porta de giro (044): para fora (ambiente) ou para dentro (armário).
FORA, SENTIDO_DENTRO = 'FORA', 'DENTRO'
SENTIDOS = (FORA, SENTIDO_DENTRO)

# Papéis que recuam na profundidade do trilho e papéis que não recuam nunca (RN-06).
PAPEIS_RECUADOS = ('DIVISORIA', 'PRATELEIRA', 'GAVETA', 'INTERNO')
PAPEIS_FIXOS = ('LATERAL', 'BASE_INF', 'BASE_SUP')


@dataclass(frozen=True)
class Folha:
    """Uma folha de porta ou de deslizante: largura, dobradiça, sentido de abertura, espessura e material."""

    indice: int
    largura: float
    dobradica: str
    sentido: float
    graus: float
    espessura: float
    material: str
    dobravel: bool = False        # bifold: a folha articula com a vizinha (dobradiça intermediária)


def _validar_material(material):
    if material not in MATERIAIS:
        raise ValueError(f"Material de folha desconhecido: {material}")


def sinal_de_giro(lado, sentido=FORA):
    """Sinal do giro da folha de porta de abrir: −1 à esquerda e +1 à direita no sentido para fora (044).

    `DENTRO` inverte o sinal: a folha gira para dentro do armário em vez de para o ambiente. É o mesmo sinal que a
    animação (`anim._deslocamento_de`) aplica ao curso de 95°.
    """
    if lado not in (ESQUERDA, DIREITA):
        raise ValueError(f"Dobradiça desconhecida: {lado}")
    if sentido not in SENTIDOS:
        raise ValueError(f"Sentido de abertura desconhecido: {sentido}")
    base = -1.0 if lado == ESQUERDA else 1.0
    return base if sentido == FORA else -base


def portas_de_abrir(comprimento, folhas, dobradica=ALTERNADA, espessura=15.0, material='MDF', sentido=FORA):
    """Folhas de porta de abrir: largura igual entre elas e sentido oposto na dobradiça alternada (RF-13).

    `sentido` (044) é o sentido de abertura de todas as folhas: `FORA` (padrão, para o ambiente) ou `DENTRO` (para
    dentro do armário, com o sinal do giro invertido).
    """
    folhas = int(folhas)
    if folhas < 1:
        raise ValueError("A porta precisa de pelo menos uma folha")
    if dobradica not in (ESQUERDA, DIREITA, ALTERNADA):
        raise ValueError(f"Dobradiça desconhecida: {dobradica}")
    if sentido not in SENTIDOS:
        raise ValueError(f"Sentido de abertura desconhecido: {sentido}")
    _validar_material(material)
    largura = float(comprimento) / folhas
    resultado = []
    for indice in range(folhas):
        if dobradica == ALTERNADA:
            lado = ESQUERDA if indice % 2 == 0 else DIREITA
        else:
            lado = dobradica
        resultado.append(Folha(indice, largura, lado, sinal_de_giro(lado, sentido), ABERTURA_GRAUS,
                               float(espessura), material))
    return resultado


def folhas_deslizantes(comprimento, folhas, sobreposicao=SOBREPOSICAO_PADRAO, material='MDF', espessura=15.0):
    """Folhas deslizantes de 2 a 4, com sobreposição e sentidos alternados (RN-14)."""
    folhas = int(folhas)
    if not 2 <= folhas <= 4:
        raise ValueError("A porta deslizante tem de 2 a 4 folhas")
    _validar_material(material)
    largura = (float(comprimento) + (folhas - 1) * float(sobreposicao)) / folhas
    return [Folha(indice, largura, '', -1.0 if indice % 2 == 0 else 1.0, 0.0, float(espessura), material)
            for indice in range(folhas)]


def folhas_bifold(comprimento, folhas=2, espessura=15.0, material='MDF'):
    """Folhas articuladas (bifold, 032 Pacote E): 2 a 4 folhas de largura igual, dobradiça alternada entre elas.

    Hipótese de trabalho (a spec não define "2P"/"3P" no bifold): 2P = 1 par articulado (2 folhas),
    3P = 3 folhas (um par + uma folha). Cada folha dobra 180° sobre a vizinha; a articulação entre folhas
    vai para o BOM como dobradiça intermediária (`bom.acessorios`).
    """
    folhas = int(folhas)
    if not 2 <= folhas <= 4:
        raise ValueError("A porta bifold tem de 2 a 4 folhas")
    _validar_material(material)
    largura = float(comprimento) / folhas
    resultado = []
    for indice in range(folhas):
        lado = ESQUERDA if indice % 2 == 0 else DIREITA
        resultado.append(Folha(indice, largura, lado, -1.0 if lado == ESQUERDA else 1.0, 180.0,
                               float(espessura), material, True))
    return resultado


def exclusividade(porta_ativa, deslizante_ativa):
    """`True` quando as duas famílias estão ativas juntas; lista vazia quando não há conflito (RN-14)."""
    return True if porta_ativa and deslizante_ativa else []


def recuo_por_papel(deslizante_ativa, base, trilho):
    """Recuo em mm de cada papel na profundidade, conforme a base da deslizante (RN-06)."""
    recuo = float(trilho) if deslizante_ativa and base == DENTRO else 0.0
    valores = {papel: 0.0 for papel in PAPEIS_FIXOS}
    valores.update({papel: recuo for papel in PAPEIS_RECUADOS})
    return valores
