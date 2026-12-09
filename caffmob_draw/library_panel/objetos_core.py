"""Objetos da Biblioteca CAFFMob (categoria "Objetos", fix 2026-12-09). Python puro.

Migração da seção "Objetos" do painel "Inserir" (agora excluído): os itens da biblioteca de
objetos (feature 009 — portas, janelas, cooktops, mesas, assentos, decoração e outros, com
busca e "Acrescentar à biblioteca") passam a viver na Biblioteca, com as mesmas categorias
do `object_library/catalog.py`. A inserção é a de sempre (`caffmob.object_insert`, que segue
o mouse e confirma na soltura); o arraste da Biblioteca entrega a ela com `from_drag=True`.

As entradas seguem o formato da grade (`draw.block_entries`): id "BLK:OBJECT:<chave>", nome,
`kind` 'OBJECT', `object_key` (a chave "<U|B>:<categoria>:<item_id>"), miniatura (o PNG do
item, quando existe) e tamanho em mm do manifesto.
"""

from ..data.i18n import N_, tr
from ..object_library import catalog as catalog_mod
from ..object_library import item_io


def categorias():
    """[(id, rótulo)] das categorias de objetos, na ordem do catálogo."""
    return [(chave, rotulo) for chave, rotulo, _icone in catalog_mod.CATEGORIES]


def categoria_ids():
    """Ids das categorias de objetos."""
    return [chave for chave, _rotulo, _icone in catalog_mod.CATEGORIES]


def _entrada(item):
    chave = "{}:{}:{}".format('U' if item.user else 'B', item.entry.category, item.entry.item_id)
    tamanho = list(getattr(item.entry, 'size_mm', None) or [0.0, 0.0, 0.0])
    return {"id": "BLK:OBJECT:" + chave, "name": tr(item.entry.name), "kind": 'OBJECT',
            "object_key": chave, "thumb_file": item.thumb or "",
            "category": item.entry.category, "size_mm": (float(tamanho[0]), float(tamanho[1]),
                                                        float(tamanho[2]))}


def entries(categoria=None):
    """Entradas de objetos, opcionalmente só da categoria dada (id do catálogo)."""
    itens, _avisos = item_io.all_items()
    if categoria:
        itens = [item for item in itens if item.entry.category == categoria]
    return [_entrada(item) for item in itens]


def por_chave(chave):
    """Entrada do objeto com a chave dada, ou None."""
    itens, _avisos = item_io.all_items()
    for item in itens:
        entrada = _entrada(item)
        if entrada["object_key"] == chave:
            return entrada
    return None


# Rótulos das ações que migraram do painel "Inserir" para a base da coluna da Biblioteca.
ACAO_MODULO_RAPIDO = N_("Módulo Rápido")
ACAO_IMPORTAR = N_("Importar modelo 3D")
ACAO_ADICIONAR_BIBLIOTECA = N_("Acrescentar à biblioteca")
