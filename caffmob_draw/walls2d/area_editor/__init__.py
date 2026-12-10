"""Editor de AREA (item 1, V1): a região editável sobre a face de uma parede.

- `model`: a região (polígono em mm sobre a face) e os dados da aresta (Python puro, testável fora do Blender)
- `props`: sessão do editor (em memória, uma por vez)
- `window`: janela própria (Image Editor) e desenho da face
- `draw`: o desenho 2D da face e da região
- `panels`: região lateral do editor (Deslocamento, Aresta, Forma Base, Confirmar)
- `apply`: guardar a região na parede e materializar o contorno na face (OK)
- `ops`: abrir, modal de interação, OK/Cancelar
"""


def _modules():
    from . import ops, panels, window
    return (window, panels, ops)


def register():
    for module in _modules():
        module.register()


def unregister():
    for module in reversed(_modules()):
        module.unregister()
