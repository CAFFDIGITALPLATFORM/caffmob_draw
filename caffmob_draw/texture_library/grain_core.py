"""Conta do veio da textura (feature 067, D-20, D-30; RF-060, RF-061, RF-063). Python puro, sem `bpy`.

O material é um só por textura; o giro é por objeto, no vetor `btm_grain_rot` (Euler XYZ em radianos) que o nó
Attribute (tipo Object) entrega ao Vector Rotate, antes da escala métrica da imagem. Assim a imagem gira sem esticar e
sem mudar o tamanho físico, e uma chapa não muda as irmãs que usam o mesmo material.

A conta: o veio pedido (H ou V) é um eixo da face semântica da chapa (o eixo local de rótulo Largura para H; Altura,
ou Profundidade na chapa deitada, para V). Na projeção BOX, a face de normal `n` usa os outros dois eixos locais como
(u, v) da imagem, na ordem de `BOX_PLANE`; com UV, (u, v) são os eixos 3D medidos na face dominante da malha
(`uv_axes`): nas chapas do armário v2, U corre no maior comprimento do plano (`face_uv_core`), então U pode ser Z
numa porta em pé — supor (X, Y) errava o giro e o veio nascia horizontal (sonda 2026-12-09, item 6). A calibração
diz se o veio da imagem corre em u (H) ou em v (V). Se o eixo do veio da imagem já é o eixo pedido, não gira;
senão, gira 90° em torno da normal da face.
"""

import math

BOX, UV = 'BOX', 'UV'
ZERO = (0.0, 0.0, 0.0)
# (018, T009) O veio aparece em duas grafias: H/V nas peças das bibliotecas, HORIZONTAL/VERTICAL no armário v2.
HV = {'H': 'H', 'HORIZONTAL': 'H', 'V': 'V', 'VERTICAL': 'V'}
# Projeção BOX do Blender 5.2: eixos locais (u, v) da imagem na face de normal n, medidos por render no protótipo T008
# (`tests/blender_067_proto_veio_box.py`): face X → (Z, Y), face Y → (X, Z), face Z → (Y, X). Com UV, (X, Y).
BOX_PLANE = {0: (2, 1), 1: (0, 2), 2: (1, 0)}
UV_PLANE = (0, 1)


def normalize(grain):
    """'H' ou 'V' do veio, aceitando as duas grafias do projeto; None quando a peça não tem veio."""
    return HV.get(str(grain or '').upper())


def grain_axis(grain, fields):
    """Eixo local do veio pedido. `fields` = {eixo: 'WIDTH' | 'HEIGHT' | 'DEPTH'} dos dois eixos da face."""
    axis = normalize(grain)
    if axis is None:
        return None
    for label in (('WIDTH',) if axis == 'H' else ('HEIGHT', 'DEPTH')):
        for eixo, field in fields.items():
            if field == label:
                return eixo
    return None


def total_angle(grain, angle=0.0):
    """Ângulo visual do veio em graus: 0 no horizontal, 90 no vertical, mais o ângulo livre da peça (D-05)."""
    return (90.0 if normalize(grain) == 'V' else 0.0) + float(angle or 0.0)


def direction(grain, angle=0.0):
    """'H' ou 'V' do corte pelo múltiplo de 90 mais próximo do veio visual; 'NONE' sem enum e sem ângulo (RN-10)."""
    if normalize(grain) is None and not angle:
        return 'NONE'
    total = total_angle(grain, angle) % 180.0
    return 'H' if total < 45.0 or total >= 135.0 else 'V'


def rotation(grain, thickness_axis, fields, image_axis='H', projection=BOX, angle=0.0, uv_axes=None):
    """Euler (x, y, z) do veio na face da chapa: a conta do enum mais o ângulo livre, na normal da face.

    `angle` é em graus e soma ao giro do enum (D-05), então o veio visual acompanha o de corte; sem a espessura
    medida não há normal, e aí não há giro. Com UV, `uv_axes` é (eixo 3D de U, eixo 3D de V) na face dominante
    da malha; sem ele vale a suposição antiga (u = X, v = Y), que erra nas chapas do armário v2.
    """
    normal = 2 if projection == UV else thickness_axis
    if normal is None:
        return ZERO
    giro = 0.0
    axis = grain_axis(grain, fields)
    if axis is not None and thickness_axis is not None:
        if projection == UV and uv_axes is not None:
            # O mapa UV da peça manda: o veio da imagem corre em u (H) ou em v (V); se o eixo 3D desse
            # eixo UV não é o eixo pedido, gira 90° no plano UV.
            image = 0 if image_axis != 'V' else 1
            if uv_axes[image] != axis:
                giro = math.pi / 2.0
        else:
            u, v = UV_PLANE if projection == UV else BOX_PLANE[normal]
            image = u if image_axis != 'V' else v
            if image != axis and axis != normal:
                giro = math.pi / 2.0
    out = [0.0, 0.0, 0.0]
    out[normal] = giro + math.radians(float(angle or 0.0))
    return tuple(out)


# Orientação funcional do veio por papel da peça (Seção 1, 2026-12-09 15:43 -03): a regra é a função da peça,
# nunca as medidas — esticar um balcão de 400 para 1200 mm não inverte o veio. "Frentes" verticais (15:30) são
# PORTAS; frente de gaveta (FRENTE, FRENTE_GAVETA) é o caso separado, horizontal.
VEIO_VERTICAL_PAPEIS = frozenset({'LATERAL', 'DIVISORIA', 'PORTA', 'FUNDO', 'ENG_LAT'})
VEIO_HORIZONTAL_PAPEIS = frozenset({'BASE_INF', 'BASE_SUP', 'PRATELEIRA', 'TRAVESSA', 'FRENTE_GAVETA',
                                    'FRENTE', 'TAMPO', 'GAV_LATERAL', 'GAV_CFRE', 'GAV_TRAS'})
# Rodapé, vista e engrosso: veio sempre paralelo ao maior comprimento da peça (resolve quem tem a caixa).
VEIO_MAIOR_COMPRIMENTO_PAPEIS = frozenset({'RODAPE', 'VISTA', 'ENGROSSO'})


def orientacao_funcional(papel):
    """Veio padrão do papel: 'VERTICAL', 'HORIZONTAL', 'MAIOR_COMPRIMENTO' ou 'NONE' (sem regra)."""
    papel = str(papel or '').upper()
    if papel in VEIO_VERTICAL_PAPEIS:
        return 'VERTICAL'
    if papel in VEIO_HORIZONTAL_PAPEIS:
        return 'HORIZONTAL'
    if papel in VEIO_MAIOR_COMPRIMENTO_PAPEIS:
        return 'MAIOR_COMPRIMENTO'
    return 'NONE'


def legacy_rotated():
    """A variante `<nome> ROTATED` girava o Mapping 90° em Z (M-05)."""
    return (0.0, 0.0, math.pi / 2.0)


def calibration_from_size(width_px, height_px):
    """Palpite inicial da calibração pela proporção da imagem: em pé, veio V; deitada ou quadrada, H (editável)."""
    try:
        return 'V' if float(height_px) > float(width_px) else 'H'
    except (TypeError, ValueError):
        return 'H'
