"""Ícones no viewport, estilo Corona Render (Leonardo, 2026-12-09; teste 115).

Dois botões de ícone no cabeçalho da View3D (caminho simples e robusto, sem
draw handler GPU próprio):

- Sol e Céu (ícone LIGHT_SUN): revela a barra lateral (N) na aba "CAFFMob Draw",
  onde vive o painel Sol e Céu (`sol_ceu.py`).
- Controle Remoto / Remote Control (ícone CONSOLE): abre a janela do Controle
  Remoto do MCP (`mcp_remote.py`).

O painel Sol e Céu em si vive em `sol_ceu.py`; este módulo só põe os ícones no
cabeçalho e o operador que revela o painel. O desenho do cabeçalho é registrado
com `VIEW3D_HT_header.append` e removido no `unregister()`.
"""

import bpy  # type: ignore

from .data.i18n import tr

CATEGORIA_PAINEL = "CAFFMob Draw"


class CAFFMOB_OT_mostrar_painel_sol_ceu(bpy.types.Operator):
    """Revela a barra lateral da View3D na aba do painel Sol e Céu."""

    bl_idname = "caffmob.mostrar_painel_sol_ceu"
    bl_label = "Mostrar painel Sol e Céu"
    bl_description = "Abre a barra lateral (N) na aba do painel Sol e Céu"
    bl_options = {'REGISTER'}

    def execute(self, context):
        area = context.area
        if area is None or area.type != 'VIEW_3D':
            area = next((a for a in context.screen.areas if a.type == 'VIEW_3D'),
                        None) if context.screen else None
        if area is None:
            self.report({'WARNING'}, tr("Sem viewport 3D aberta para mostrar o painel"))
            return {'CANCELLED'}
        espaco = area.spaces.active
        espaco.show_region_ui = True
        regiao_ui = next((r for r in area.regions if r.type == 'UI'), None)
        if regiao_ui is not None:
            try:
                regiao_ui.active_panel_category = CATEGORIA_PAINEL
            except (TypeError, AttributeError, ValueError):
                pass
        area.tag_redraw()
        return {'FINISHED'}


def _desenhar_cabecalho_view3d(self, context):
    """Dois ícones no cabeçalho da View3D: Sol e Céu + Controle Remoto."""
    layout = self.layout
    layout.operator("caffmob.mostrar_painel_sol_ceu", text="", icon='LIGHT_SUN')
    layout.operator("caffmob.mcp_remote_window", text="", icon='CONSOLE')


classes = (CAFFMOB_OT_mostrar_painel_sol_ceu,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.append(_desenhar_cabecalho_view3d)


def unregister():
    try:
        bpy.types.VIEW3D_HT_header.remove(_desenhar_cabecalho_view3d)
    except ValueError:
        pass
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
