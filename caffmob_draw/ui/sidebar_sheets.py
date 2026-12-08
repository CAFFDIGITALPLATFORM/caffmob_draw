"""Aba própria "Chapas e Peças" da barra lateral (reorganização do painel N, 2026-12-08).

A Chapa do Padrão de Dimensões e as Geometrias (Placa/Caixa) saíram da seção Construir do menu "CAFFMob Draw" e
ganharam a categoria própria da janela do addon. Os ids dos grupos ('build_sheets', 'geometry') continuam os mesmos,
então o estado aberto/fechado de cada um é preservado (M-01: nenhum id antigo muda).
"""

import bpy  # type: ignore

from ..data.i18n import N_
from .sidebar import group_scope

CATEGORIA = "Chapas e Peças"


class BTM_PT_Sheets(bpy.types.Panel):
    bl_label = "Chapas e Peças"
    bl_idname = "BTM_PT_sheets"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORIA
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return getattr(context.window_manager, 'btm_sidebar', None) is not None

    def draw(self, context):
        layout = self.layout
        with group_scope(layout, context, 'build_sheets', N_("Chapas e peças"), 'MESH_PLANE') as sheets:
            if sheets is not None:
                row = sheets.row(align=True)
                row.scale_y = 1.2
                row.operator("caffmob.geometry_sheet", text=N_("Chapa"), icon='MESH_PLANE')
                with group_scope(sheets, context, 'geometry', N_("Geometrias"), 'MESH_CUBE') as body:
                    if body is not None:
                        row = body.row(align=True)
                        row.operator("caffmob.geometry_create", text=N_("Placa"), icon='MESH_PLANE').kind = 'PLACA'
                        row.operator("caffmob.geometry_create", text=N_("Caixa"), icon='MESH_CUBE').kind = 'CAIXA'


classes = (BTM_PT_Sheets,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
