"""Seção MCP da barra lateral (guia MCP na janela do addon).

Estado do servidor, escolha da porta (com "Usar porta livre") e o texto de
instruções para o agente, com o botão de copiar. O ligar/desligar e a porta
escrevem nas MESMAS preferências do toggle ("Servidor MCP" nas preferências
do addon): o `update` delas liga/desliga/reinicia o servidor — a guia não
tem estado próprio.
"""

import bpy  # type: ignore

from ..data.i18n import tr
from ..mcp_server.protocolo import PORTA_PADRAO


def _prefs(context):
    """Preferências do addon, ou None quando não há entrada em `preferences.addons`."""
    addon = context.preferences.addons.get((__package__ or '').rsplit('.', 1)[0])
    return getattr(addon, 'preferences', None)


def _porta_para_instrucoes(context):
    """A porta real do servidor ligado, senão a da preferência, senão a padrão."""
    from .. import mcp_server
    porta = mcp_server.porta_ativa()
    if porta is not None:
        return porta
    prefs = _prefs(context)
    if prefs is not None:
        return int(prefs.mcp_server_porta)
    return PORTA_PADRAO


def draw(layout, context):
    """Conteúdo da seção MCP: estado, porta e instruções para o agente."""
    from .. import mcp_server

    box = layout.box()
    box.label(text=tr("Servidor MCP"), icon='CONSOLE')
    if mcp_server.esta_ativo():
        box.label(text=tr("Ligado em 127.0.0.1:{}").format(mcp_server.porta_ativa()), icon='CHECKMARK')
    else:
        box.label(text=tr("Desligado"), icon='X')
    prefs = _prefs(context)
    if prefs is None:
        box.label(text=tr("Preferências do addon indisponíveis."), icon='ERROR')
    else:
        box.prop(prefs, "mcp_server_ativo", text=tr("Servidor MCP"))
        linha = box.row(align=True)
        linha.prop(prefs, "mcp_server_porta", text=tr("Porta"))
        linha.operator("caffmob_draw.mcp_usar_porta_livre", text=tr("Usar porta livre"), icon='FILE_REFRESH')
    box.label(text=tr("Ligado, qualquer programa neste computador pode executar"))
    box.label(text=tr("código Python dentro do Blender — ligue só enquanto for usar."))
    linha = box.row(align=True)
    linha.operator("caffmob.mcp_remote_window", text=tr("Controle Remoto"), icon='CONSOLE')
    linha.operator("caffmob.annaai_window", text=tr("AnnaAi"), icon='COMMUNITY')

    caixa = layout.box()
    caixa.label(text=tr("Instruções para o agente"), icon='TEXT')
    caixa.label(text=tr("Copie e cole no agente: conexão, as 14 ferramentas e a regra de trava."))
    caixa.label(text=tr("Trava: use só as ferramentas do MCP quando houver uma para a tarefa;"))
    caixa.label(text=tr("sem ferramenta, pode inventar — e diga o que inventou."))
    caixa.operator("caffmob_draw.mcp_copiar_instrucoes", text=tr("Copiar instruções"), icon='COPYDOWN')


class BTM_OT_MCPUsarPortaLivre(bpy.types.Operator):
    """Escolhe uma porta livre e grava na preferência (9877 quando livre)."""

    bl_idname = "caffmob_draw.mcp_usar_porta_livre"
    bl_label = "Usar porta livre"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from ..mcp_server import instrucoes
        prefs = _prefs(context)
        if prefs is None:
            self.report({'ERROR'}, tr("Preferências do addon indisponíveis"))
            return {'CANCELLED'}
        try:
            porta = instrucoes.escolher_porta_livre(preferida=int(prefs.mcp_server_porta))
        except (ValueError, OSError) as erro:
            self.report({'ERROR'}, str(erro))
            return {'CANCELLED'}
        prefs.mcp_server_porta = porta  # o update reinicia o servidor, se estiver ligado
        self.report({'INFO'}, tr("Porta livre escolhida: {}").format(porta))
        return {'FINISHED'}


def copiar_para_area_de_transferencia(context, texto):
    """Escreve na área de transferência do Blender.

    Separado para o teste poder capturar o texto: sem janela (Blender em segundo
    plano) o `clipboard` aceita o valor mas não o devolve na leitura — só com
    janela ele vira a área de transferência do sistema.
    """
    context.window_manager.clipboard = texto


class BTM_OT_MCP_CopiarInstrucoes(bpy.types.Operator):
    """Copia as instruções do agente (porta real, 14 ferramentas e regra de trava)."""

    bl_idname = "caffmob_draw.mcp_copiar_instrucoes"
    bl_label = "Copiar instruções"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from ..mcp_server import instrucoes
        texto = instrucoes.texto_instrucoes(_porta_para_instrucoes(context))
        copiar_para_area_de_transferencia(context, texto)
        self.report({'INFO'}, tr("Instruções copiadas ({} caracteres)").format(len(texto)))
        return {'FINISHED'}


classes = (BTM_OT_MCPUsarPortaLivre, BTM_OT_MCP_CopiarInstrucoes)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
