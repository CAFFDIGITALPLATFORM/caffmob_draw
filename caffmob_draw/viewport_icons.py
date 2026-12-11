"""Ícones no viewport, estilo Corona Render (Leonardo, 2026-12-09; teste 115).

Dois botões de ícone no cabeçalho da View3D (caminho simples e robusto, sem
draw handler GPU próprio):

- Sol e Céu (ícone LIGHT_SUN): abre a janela própria do Sol e Céu (`sol_ceu.py`, item 2, V2),
  com o mesmo conteúdo do painel lateral, numa janela nova (Image Editor, aba "Sol e Céu").
- Controle Remoto / Remote Control (ícone CONSOLE): abre a janela do Controle
  Remoto do MCP (`mcp_remote.py`).

O painel Sol e Céu em si vive em `sol_ceu.py`; este módulo só põe os ícones no
cabeçalho e o operador que abre a janela. O desenho do cabeçalho é registrado
com `VIEW3D_HT_header.append` e removido no `unregister()`.
"""

import bpy  # type: ignore

from .canvas2d import window as janela_editor
from . import sol_ceu
from .data.i18n import tr


class _SessaoJanela:
    """Sessão mínima p/ `canvas2d.window.open_new_window` (só guarda ponteiros)."""

    def __init__(self):
        self.window_ptr = 0
        self.area_ptr = 0
        self.restore_area_type = None


class CAFFMOB_OT_mostrar_painel_sol_ceu(bpy.types.Operator):
    """Abre a janela própria do Sol e Céu (item 2, V2): presets, hora do dia, sol e céu."""

    bl_idname = "caffmob.mostrar_painel_sol_ceu"
    bl_label = "Mostrar painel Sol e Céu"
    bl_description = "Abre a janela do Sol e Céu (presets, hora do dia, sol e céu)"
    bl_options = {'REGISTER'}

    def execute(self, context):
        aberta = janela_editor.open_new_window(
            context, _SessaoJanela(), "Não foi possível abrir uma janela nova para o Sol e Céu.")
        if aberta is None:
            self.report({'WARNING'}, tr("Não foi possível abrir uma janela nova para o Sol e Céu."))
            return {'CANCELLED'}
        _janela, area, _regiao = aberta
        # A aba só existe depois do primeiro desenho: o `focus_tab` direto pode falhar e a
        # janela abrir vazia (o mesmo do MCP, item 3) — o timer tenta de novo até a aba ficar ativa.
        if not janela_editor.focus_tab(area, sol_ceu.CATEGORIA_JANELA):
            janela_editor.focar_aba_retry(area.as_pointer(), sol_ceu.CATEGORIA_JANELA)
        return {'FINISHED'}


def _desenhar_cabecalho_view3d(self, context):
    """Três ícones no cabeçalho da View3D: Sol e Céu + Controle Remoto + AnnaAi."""
    layout = self.layout
    layout.operator("caffmob.mostrar_painel_sol_ceu", text="", icon='LIGHT_SUN')
    layout.operator("caffmob.mcp_remote_window", text="", icon='CONSOLE')
    layout.operator("caffmob.annaai_window", text="", icon='COMMUNITY')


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
