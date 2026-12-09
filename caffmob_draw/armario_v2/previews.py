"""Miniaturas embutidas da galeria v2 (previews pré-gerados, nada em tempo de execução).

Coleção `bpy.utils.previews` carregada sob demanda de `armario_v2/thumbnails/<id>.png` (o padrão de
`cabinet_editor/previews.py`). Os PNGs são gerados uma vez pelo gerador reproduzível
(`tests/gerar_previews_galeria.py`) e viajam dentro do pacote — a galeria nunca renderiza ao abrir.
Sem a imagem, quem desenha usa o ícone nativo. `unregister` remove a coleção.

Leitura (fix 2026-12-09): a galeria lê `caminho_leitura` — o mais novo entre o PNG embutido e o
render do usuário em cache — e não só o embutido: depois de `regenerar_previews` o PNG novo
aparece sem reabrir nem reinstalar. Quem invalida a coleção é `limpar()` (o `regenerar_previews`
chama), porque remover a coleção dentro do desenho não é seguro — o desenho só lê.
"""

import os

import bpy  # type: ignore
import bpy.utils.previews  # type: ignore

PASTA = os.path.join(os.path.dirname(__file__), "thumbnails")
_colecao = [None]


def _pacote():
    return (__package__ or 'caffmob_draw.armario_v2').rsplit('.', 1)[0]


def caminho_cache(modelo_id):
    """PNG em cache do usuário (`extension_path_user/thumbnails/<id>.png`), ou '' sem cache."""
    pasta = bpy.utils.extension_path_user(_pacote(), path='thumbnails', create=False)
    caminho = os.path.join(pasta, str(modelo_id) + '.png')
    return caminho if os.path.isfile(caminho) else ''


def caminho(modelo_id):
    """Caminho do PNG embutido do modelo (`armario_v2/thumbnails/<id>.png`)."""
    return os.path.join(PASTA, str(modelo_id) + ".png")


def tem(modelo_id):
    """True quando o PNG embutido do modelo existe."""
    return os.path.isfile(caminho(modelo_id))


def caminho_leitura(modelo_id):
    """PNG a mostrar: o mais novo entre o cache do usuário e o embutido no pacote, ou ''.

    O cache antigo (render preto da 1.49.0) não pode esconder o embutido novo da versão instalada —
    e o render novo do usuário (pós-`regenerar_previews`) não pode perder para o embutido velho:
    vence a data de modificação, não a origem.
    """
    em_cache = caminho_cache(modelo_id)
    embutido = caminho(modelo_id)
    tem_cache = bool(em_cache)
    tem_embutido = os.path.isfile(embutido)
    if tem_cache and tem_embutido:
        try:
            if os.path.getmtime(em_cache) >= os.path.getmtime(embutido):
                return em_cache
        except OSError:
            return em_cache
        return embutido
    if tem_cache:
        return em_cache
    return embutido if tem_embutido else ""


def carregar(modelo_id):
    """ImagePreview carregado do PNG a mostrar (`caminho_leitura`), ou None se não há PNG.

    Em `--background` o preview carrega (pixels e `image_size` válidos), mas o `icon_id` fica 0:
    o Blender só aloca ícones com janela real — com janela, o mesmo caminho devolve o ícone.
    O preview já carregado de outro caminho fica como está até `limpar()` (o desenho não remove
    coleção): o `regenerar_previews` limpa e o próximo desenho carrega o PNG novo.
    """
    caminho_png = caminho_leitura(modelo_id)
    if not caminho_png:
        return None
    if _colecao[0] is None:
        _colecao[0] = bpy.utils.previews.new()
    colecao = _colecao[0]
    if modelo_id not in colecao:
        colecao.load(modelo_id, caminho_png, 'IMAGE')
    return colecao[modelo_id]


def icon_id(modelo_id):
    """`icon_value` da miniatura `modelo_id`, ou 0 se o PNG não existe (ou sem janela)."""
    previo = carregar(modelo_id)
    return previo.icon_id if previo is not None else 0


def limpar():
    """Descarta a coleção de previews (o próximo desenho recarrega do `caminho_leitura`).

    Chamado pelo `regenerar_previews` depois de re-renderizar, para o PNG novo aparecer sem
    reabrir; `unregister` usa o mesmo caminho.
    """
    if _colecao[0] is not None:
        bpy.utils.previews.remove(_colecao[0])
        _colecao[0] = None


def register():
    pass


def unregister():
    limpar()
