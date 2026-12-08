"""Biblioteca CAFFMob no topo da viewport (feature 012, incremento I3).

- `props`: estado de sessão (`WindowManager.btm_library`);
- `categories_core`, `categories`: categorias fixas e do usuário;
- `models_core`: modelos prontos (catálogo em `data/library_models.json`);
- `layout_core`, `draw`, `ops_click`: painel desenhado sempre e clique por keymap;
- `ops_search`, `ops_drag`: busca digitada e arraste de textura ou bloco para a cena (feature 014);
- `popover`: conteúdo da categoria (reserva desde a feature 014, T040); `ops_categories`: Criar categoria; `ops_cabinet`: Criar armário.
"""


def _modules():
    from . import (draw, ops_cabinet, ops_categories, ops_click, ops_detail, ops_drag, ops_loose, ops_replace,
                   ops_search, popover, props)
    return (props, popover, ops_categories, ops_cabinet, ops_replace, ops_detail, ops_click, ops_search, ops_drag,
            ops_loose, draw)


def register():
    for module in _modules():
        module.register()


def unregister():
    for module in reversed(_modules()):
        module.unregister()
