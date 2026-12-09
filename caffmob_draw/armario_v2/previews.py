"""Miniaturas embutidas da galeria v2 (previews pré-gerados, nada em tempo de execução).

Coleção `bpy.utils.previews` carregada sob demanda de `armario_v2/thumbnails/<id>.png` (o padrão de
`cabinet_editor/previews.py`). Os PNGs são gerados uma vez pelo gerador reproduzível
(`tests/gerar_previews_galeria.py`) e viajam dentro do pacote — a galeria nunca renderiza ao abrir.
Sem a imagem, quem desenha usa o ícone nativo. `unregister` remove a coleção.
"""

import os

import bpy  # type: ignore
import bpy.utils.previews  # type: ignore

PASTA = os.path.join(os.path.dirname(__file__), "thumbnails")
_colecao = [None]


def caminho(modelo_id):
    """Caminho do PNG embutido do modelo (`armario_v2/thumbnails/<id>.png`)."""
    return os.path.join(PASTA, str(modelo_id) + ".png")


def tem(modelo_id):
    """True quando o PNG embutido do modelo existe."""
    return os.path.isfile(caminho(modelo_id))


def carregar(modelo_id):
    """ImagePreview carregado do PNG embutido, ou None se o PNG não existe.

    Em `--background` o preview carrega (pixels e `image_size` válidos), mas o `icon_id` fica 0:
    o Blender só aloca ícones com janela real — com janela, o mesmo caminho devolve o ícone.
    """
    caminho_png = caminho(modelo_id)
    if not os.path.isfile(caminho_png):
        return None
    if _colecao[0] is None:
        _colecao[0] = bpy.utils.previews.new()
    colecao = _colecao[0]
    if modelo_id not in colecao:
        colecao.load(modelo_id, caminho_png, 'IMAGE')
    return colecao[modelo_id]


def icon_id(modelo_id):
    """`icon_value` da miniatura embutida `modelo_id`, ou 0 se o PNG não existe (ou sem janela)."""
    previo = carregar(modelo_id)
    return previo.icon_id if previo is not None else 0


def register():
    pass


def unregister():
    if _colecao[0] is not None:
        bpy.utils.previews.remove(_colecao[0])
        _colecao[0] = None
