"""Preferências do add-on e estado de sessão do updater (029, T029; data-delta §5).

As preferências persistem nas preferências do Blender (usuário); o estado de sessão vive no `WindowManager` e nada
disso grava geometria, peça ou armário — perder o estado numa sessão nova só repete a pergunta de atualização.
"""

import bpy  # type: ignore
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty  # type: ignore

STATUS = (('OCIOSO', "Ocioso", "Sem verificação em andamento"),
          ('VERIFICANDO', "Verificando", "Consultando o índice oficial"),
          ('BAIXANDO', "Baixando", "Baixando o pacote da atualização"),
          ('VERIFICADO', "Verificado", "Pacote baixado e conferido"),
          ('INSTALANDO', "Instalando", "Trocando a instalação"),
          ('PRONTO', "Pronto", "Atualização instalada; falta reiniciar"),
          ('ERRO', "Erro", "A verificação ou a instalação falhou"))


class BTM_PG_UpdaterPrefs(bpy.types.PropertyGroup):
    """Preferências do updater no add-on (data-delta §5.1)."""

    verificar_no_startup: BoolProperty(  # type: ignore
        name="Verificar atualizações ao abrir o Blender",
        description="Consulta o índice oficial uma vez por sessão e oferece a versão mais nova, se houver",
        default=True)
    canal: EnumProperty(  # type: ignore
        name="Canal",
        description="Canal de publicação consultado; hoje só o índice estável oficial",
        items=[('ESTAVEL', "Estável", "Índice oficial do MOBI")],
        default='ESTAVEL')
    ultima_verificacao: StringProperty(  # type: ignore
        name="Última verificação",
        description="Data e hora da última consulta ao índice (diagnóstico)",
        default='')


class BTM_PG_Updater(bpy.types.PropertyGroup):
    """Estado de sessão do updater (`WindowManager.btm_updater`, data-delta §5.2)."""

    dispensada_versao: StringProperty(default='')  # type: ignore
    disponivel: BoolProperty(default=False)  # type: ignore
    versao_remota: StringProperty(default='')  # type: ignore
    pacote_url: StringProperty(default='')  # type: ignore
    pacote_tamanho: IntProperty(default=0)  # type: ignore
    pacote_hash: StringProperty(default='')  # type: ignore
    baixando: BoolProperty(default=False)  # type: ignore
    bytes_recebidos: IntProperty(default=0)  # type: ignore
    bytes_total: IntProperty(default=0)  # type: ignore
    status: EnumProperty(items=STATUS, default='OCIOSO')  # type: ignore
    erro: StringProperty(default='')  # type: ignore


classes = (BTM_PG_UpdaterPrefs, BTM_PG_Updater)


def prefs(context=None):
    """PropertyGroup das preferências do add-on, ou None fora do Blender/preferência não registrada."""
    contexto = context or bpy.context
    addon = contexto.preferences.addons.get((__package__ or '').split('.')[0])
    return getattr(getattr(addon, 'preferences', None), 'btm_updater', None)


def estado(context=None):
    """PropertyGroup de sessão do `WindowManager`, ou None."""
    return getattr((context or bpy.context).window_manager, 'btm_updater', None)


def guardar_verificacao(pacote, context=None):
    """Copia a verificação para o estado de sessão (versão, url, tamanho e hash do pacote)."""
    grupo = estado(context)
    if grupo is None:
        return None
    grupo.disponivel = bool(pacote and pacote.disponivel)
    grupo.versao_remota = (pacote.versao_remota if pacote else '') or ''
    item = (pacote.item if pacote else None) or {}
    grupo.pacote_url = item.get('url', '')
    grupo.pacote_tamanho = int(item.get('archive_size') or 0)
    grupo.pacote_hash = item.get('archive_hash', '') or ''
    grupo.erro = (pacote.motivo if pacote else '') or ''
    grupo.status = 'VERIFICADO' if grupo.disponivel else ('ERRO' if grupo.erro else 'OCIOSO')
    return grupo


def limpar(context=None):
    grupo = estado(context)
    if grupo is not None:
        grupo.baixando = False
        grupo.bytes_recebidos = 0
        grupo.bytes_total = 0
        grupo.erro = ''
        grupo.status = 'OCIOSO'
    return grupo


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if not hasattr(bpy.types.WindowManager, 'btm_updater'):
        bpy.types.WindowManager.btm_updater = PointerProperty(type=BTM_PG_Updater)  # type: ignore
    prefs_do_addon = getattr(bpy.types, 'BTM_AddonPreferences', None)
    if prefs_do_addon is not None and not hasattr(prefs_do_addon, 'btm_updater'):
        prefs_do_addon.btm_updater = PointerProperty(type=BTM_PG_UpdaterPrefs)  # type: ignore


def unregister():
    prefs_do_addon = getattr(bpy.types, 'BTM_AddonPreferences', None)
    if prefs_do_addon is not None and hasattr(prefs_do_addon, 'btm_updater'):
        del prefs_do_addon.btm_updater
    if hasattr(bpy.types.WindowManager, 'btm_updater'):
        del bpy.types.WindowManager.btm_updater
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
