"""Cor da parede: branco ou creme do vídeo de referência (frente 2, §7 da análise).

Puro (sem `bpy`): as cores em sRGB medidas no vídeo e a conversão para linear, que é o que o
`Base Color` do material usa. Branco puro sobre fundo branco some; o creme pálido é a "outra cor"
admitida pelo Leonardo e a alternativa recomendada quando o fundo está branco.
"""

NOME_MATERIAL_PAREDE = "CAFFMob Parede"
NOME_MATERIAL_PISO = "CAFFMob Piso"

# Faixa medida no vídeo (amostragem por região no quadro original 1872x1080; JPEG e iluminação dão
# faixas, não valores exatos): parede da direita #E8EBE0 a #F7F8EB. O meio da faixa é #EFF1E5.
CREME_SRGB = (0.937, 0.945, 0.898)
BRANCO_SRGB = (1.0, 1.0, 1.0)
# Piso quase branco do vídeo (#FEFFFB); um pouco abaixo do branco puro para não sumir no branco.
PISO_SRGB = (0.96, 0.96, 0.95)

OPCOES = (('BRANCO', "Branco", "Parede branca"),
          ('CREME', "Creme", "Creme pálido do vídeo de referência"))

CORES_SRGB = {'BRANCO': BRANCO_SRGB, 'CREME': CREME_SRGB}


def srgb_para_linear(valor):
    """sRGB (0..1) para linear, como o Blender guarda o `Base Color`."""
    return valor / 12.92 if valor <= 0.04045 else ((valor + 0.055) / 1.055) ** 2.4


def cor_linear(opcao):
    """(r, g, b) linear da opção; branco quando a opção é desconhecida."""
    srgb = CORES_SRGB.get(str(opcao or '').upper(), BRANCO_SRGB)
    return tuple(srgb_para_linear(valor) for valor in srgb)


def cor_piso_linear():
    """(r, g, b) linear do piso (e do teto, que compartilha o material)."""
    return tuple(srgb_para_linear(valor) for valor in PISO_SRGB)
