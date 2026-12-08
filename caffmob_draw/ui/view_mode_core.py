"""Modo de vista Sólido · Textura com o interruptor Linhas (feature 010, T011; RN-06, D-05; 027, RF-03).

`settings` traduz o estado da cena nos valores de `View3DShading` que a vista recebe. Linhas não usa mais o wireframe
do Blender (cor do tema e espessura fixa): quem desenha as arestas pretas engrossadas é `overlays/arestas.py`, ligado
pela mesma `Scene.btm_view_lines` — e, com o Linhas ligado, a vista fica com o fundo branco (`background_type`
VIEWPORT, cor branca). Com o Linhas desligado o fundo volta ao que a vista tinha antes (THEME quando nunca houve
outro) e nenhuma aresta aparece: nem as nossas nem o wireframe do Blender. Voltar a Sólido devolve o `color_type`
que a vista tinha antes de Textura.
"""

from ..data.i18n import N_, tr

MODES = (('SOLID', N_("Sólido")), ('TEXTURE', N_("Textura")))

COR_FUNDO_BRANCO = (1.0, 1.0, 1.0)
COR_FUNDO_PADRAO = (0.05, 0.05, 0.05)  # fundo do tema do Blender


def settings(mode, lines, previous_color, previous_bg_type='', previous_bg_color=None):
    color = 'TEXTURE' if mode == 'TEXTURE' else (previous_color if previous_color and previous_color != 'TEXTURE'
                                                 else 'MATERIAL')
    # Linhas ligado: fundo branco; desligado, o fundo volta ao que a vista tinha antes.
    if lines:
        bg_type, bg_color = 'VIEWPORT', COR_FUNDO_BRANCO
    else:
        bg_type = previous_bg_type if previous_bg_type else 'THEME'
        bg_color = tuple(previous_bg_color) if previous_bg_color is not None else COR_FUNDO_PADRAO
    # A vista liga/desliga o wireframe do Blender e as arestas próprias pela mesma `lines`: os dois nunca somam.
    return {'shading_type': 'SOLID', 'color_type': color, 'show_wireframes': False, 'edges': bool(lines),
            'background_type': bg_type, 'background_color': bg_color}


def label(mode, lines):
    if mode == 'TEXTURE':
        return tr("Textura com linha") if lines else tr("Textura")
    return tr("Sólido com linha") if lines else tr("Sólido")
