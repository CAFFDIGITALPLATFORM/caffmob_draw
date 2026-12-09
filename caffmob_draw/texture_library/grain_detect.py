"""Detecção automática da direção do veio numa imagem (Seção 2, 2026-12-09 15:43 -03). Python puro + numpy.

O veio são linhas de continuidade: a intensidade varia perpendicular a elas. Gradientes centrais (o Sobel sem
o `scipy`, que o Blender não traz): veio vertical (linhas em pé) varia ao longo de X, então a energia do
gradiente em X domina; veio horizontal varia ao longo de Y. A amostra é reduzida para no máximo 512 px no
maior lado e cortada nas bordas, para a detecção não pesar nem ler etiqueta/margem da foto.

A padronização canônica é 0°: toda textura no banco tem o veio no sentido horizontal (eixo U = comprimento
da chapa); a imagem importada com veio vertical detectado gira 90° internamente antes de ir para a biblioteca.
"""

import numpy as np

_LADO_MAX = 512


def _cinza(amostra):
    """Matriz 2D float da luminância (aceita 2D ou RGB/RGBA)."""
    arr = np.asarray(amostra, dtype=np.float64)
    if arr.ndim == 3:
        arr = arr[..., :3].mean(axis=2)
    if arr.ndim != 2:
        raise ValueError("amostra precisa ser 2D ou RGB(A)")
    return arr


def _reduzir(arr):
    """Amostra reduzida (no máximo `_LADO_MAX` no maior lado) com o miolo de 80% (fora bordas)."""
    altura, largura = arr.shape
    passo = max(1, int(np.ceil(max(altura, largura) / _LADO_MAX)))
    arr = arr[::passo, ::passo]
    altura, largura = arr.shape
    corte_y, corte_x = int(altura * 0.1), int(largura * 0.1)
    return arr[corte_y:altura - corte_y or None, corte_x:largura - corte_x or None]


def detectar_direcao(amostra, margem=0.15):
    """('H' | 'V' | None, confiança 0..1): direção do veio na amostra (array 2D ou RGB/RGBA).

    'V' = linhas em pé (o veio corre na altura da imagem); 'H' = linhas deitadas. None quando os dois
    gradientes empatam (sem veio legível: liso, ruído ou xadrez) — aí vale o palpite pelo tamanho.
    """
    try:
        arr = _reduzir(_cinza(amostra))
    except (TypeError, ValueError):
        return None, 0.0
    if arr.shape[0] < 4 or arr.shape[1] < 4:
        return None, 0.0
    gx = arr[:, 2:] - arr[:, :-2]
    gy = arr[2:, :] - arr[:-2, :]
    energia_x = float(np.mean(gx * gx))
    energia_y = float(np.mean(gy * gy))
    maior = max(energia_x, energia_y)
    if maior <= 1e-12:
        return None, 0.0
    confianca = abs(energia_x - energia_y) / maior
    if confianca <= margem:
        return None, confianca
    return ('V' if energia_x > energia_y else 'H'), confianca


def normalizar_para_horizontal(amostra):
    """(amostra, detectado): gira 90° quando o veio detectado é vertical — o banco guarda tudo a 0°.

    Sem veio detectado, devolve a amostra como está. A rotação é de 90° exatos (a direção da linha não
    depende do sentido), então tanto faz girar para um lado ou para o outro.
    """
    direcao, _confianca = detectar_direcao(amostra)
    if direcao == 'V':
        return np.rot90(np.asarray(amostra), k=1), 'V'
    return np.asarray(amostra), direcao


def detectar_imagem_pil(imagem):
    """Detecta o veio numa imagem PIL (`Image.open`); devolve (direção, confiança)."""
    return detectar_direcao(np.asarray(imagem))


def detectar_imagem_blender(image):
    """Detecta o veio numa `bpy.types.Image`: lê os pixels (RGBA float) e usa a luminância."""
    largura, altura = int(image.size[0]), int(image.size[1])
    if largura <= 0 or altura <= 0 or largura * altura > 2048 * 2048:
        return None, 0.0
    pixels = np.asarray(image.pixels[:], dtype=np.float64)
    arr = pixels.reshape((altura, largura, 4))[:, :, :3].mean(axis=2)
    return detectar_direcao(arr)
