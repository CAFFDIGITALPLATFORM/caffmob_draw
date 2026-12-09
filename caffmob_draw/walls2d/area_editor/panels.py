"""Painéis da região lateral do Editor de AREA (item 1, V1).

Só aparecem na área do Image Editor marcada como editor (`window.is_editor_area`):
- Deslocamento: o recuo da região a partir da face + "Recriar retângulo";
- Aresta selecionada: Corda, Ângulo Absoluto, Ângulo Relativo, Ângulo do Arco, Flecha, Raio, Área;
- Forma Base: Comprimento, Largura, X, Y da região;
- Confirmar: OK / Cancelar.
"""

import bpy  # type: ignore

from ...data.i18n import tr
from . import props, window

# Aba da janela própria do editor (como a do MCP e a do Sol e Céu): o `bl_category` sai de uma
# constante do módulo, não de literal — o teste de identidade (`test_uma_aba_so`) só admite a aba
# "CAFFMob Draw" e a do Editor de Paredes como literais; as janelas próprias usam constante.
CATEGORIA = "Editor de AREA"


class _EditorPanel:
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = CATEGORIA

    @classmethod
    def poll(cls, context):
        return window.is_editor_area(context)


class BTM_PT_WallAreaDeslocamento(_EditorPanel, bpy.types.Panel):
    bl_label = "Deslocamento"
    bl_idname = "BTM_PT_wall_area_deslocamento"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        s = props.session()
        if s is None:
            return
        layout.label(text=tr("Recuo da região a partir da face: {} mm").format(
            int(round(s.regiao.deslocamento_mm))))
        layout.operator("caffmob_draw.wall_area_recriar", text=tr("Recriar retângulo…"), icon='MESH_PLANE')
        layout.operator("caffmob_draw.wall_area_fit", text=tr("Enquadrar"), icon='ZOOM_ALL')


class BTM_PT_WallAreaAresta(_EditorPanel, bpy.types.Panel):
    bl_label = "Aresta selecionada"
    bl_idname = "BTM_PT_wall_area_aresta"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        s = props.session()
        if s is None:
            return
        dados = s.regiao.dados_aresta(s.aresta_selecionada)
        layout.label(text=tr("Corda: {} mm").format(int(round(dados['corda_mm']))))
        layout.label(text=tr("Ângulo Absoluto: {:.2f}°").format(dados['angulo_absoluto']))
        layout.label(text=tr("Ângulo Relativo: {:.2f}°").format(dados['angulo_relativo']))
        layout.label(text=tr("Ângulo do Arco: {:.2f}°").format(dados['angulo_arco']))
        layout.label(text=tr("Flecha: {} mm").format(int(round(dados['flecha_mm']))))
        layout.label(text=tr("Raio: {} mm").format(int(round(dados['raio_mm']))))
        layout.label(text=tr("Área: {:.2f} m²").format(dados['area_m2']))
        layout.label(text=tr("Arestas retas (v1): arco, flecha e raio valem 0"), icon='INFO')


class BTM_PT_WallAreaBase(_EditorPanel, bpy.types.Panel):
    bl_label = "Forma Base"
    bl_idname = "BTM_PT_wall_area_base"
    bl_order = 2

    def draw(self, context):
        layout = self.layout
        s = props.session()
        if s is None:
            return
        regiao = s.regiao
        layout.label(text=tr("Comprimento: {} mm").format(int(round(regiao.comprimento_mm))))
        layout.label(text=tr("Largura: {} mm").format(
            int(round(max(regiao.altura_mm, regiao.altura_final_mm)))))
        x, y = regiao.bbox()
        layout.label(text=tr("X: {:.1f} mm").format(x))
        layout.label(text=tr("Y: {:.1f} mm").format(y))


class BTM_PT_WallAreaConfirmar(_EditorPanel, bpy.types.Panel):
    bl_label = "Confirmar"
    bl_idname = "BTM_PT_wall_area_confirmar"
    bl_order = 3

    def draw(self, context):
        layout = self.layout
        s = props.session()
        if s is None:
            return
        if s.erro:
            layout.label(text=s.erro, icon='ERROR')
        linha = layout.row(align=True)
        linha.operator("caffmob_draw.wall_area_ok", text=tr("OK"), icon='CHECKMARK')
        linha.operator("caffmob_draw.wall_area_cancel", text=tr("Cancelar"), icon='X')


classes = (BTM_PT_WallAreaDeslocamento, BTM_PT_WallAreaAresta, BTM_PT_WallAreaBase,
           BTM_PT_WallAreaConfirmar)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
