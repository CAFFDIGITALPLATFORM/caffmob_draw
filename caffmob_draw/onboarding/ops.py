"""Operadores nativos da tela inicial do CAFFMob Draw (030, T027).

O menu é um popup nativo: contribuir e relatar bug abrem o MOBI no navegador;
ativar premium valida a chave no núcleo. Nenhum segredo do Stripe passa por aqui.
"""

import bpy  # type: ignore

from ..data.i18n import tr
from ..premium import store
from . import state, ui

_TIMER = None


def _prefs(context):
    addon = context.preferences.addons.get((__package__ or '').rsplit('.', 1)[0])
    return getattr(addon, 'preferences', None)


def _base(context):
    prefs = _prefs(context)
    return getattr(prefs, 'mobi_url', 'https://mobi.caff.digital') or 'https://mobi.caff.digital'


def desenhar_menu(layout, context, boas_vindas=None):
    # `ui` espera um `EstadoInicial` (`.premium`, `.base_url`); o que o disco
    # guarda é um `EstadoPremium` (`.ativo`). Sem a conversão, `ui.resumo`
    # levanta `AttributeError: 'EstadoPremium' object has no attribute 'premium'`
    # ao abrir a tela inicial (o toque em "Mostrar tela inicial ao abrir").
    premium = store.carregar(context)
    estado = state.montar_estado(premium=premium.ativo, chave=premium.chave,
                                 base_url=_base(context))
    if boas_vindas is not None:
        versao, linhas = boas_vindas
        layout.label(text=tr("Bem-vindo ao CAFFMob Draw {}!".format(versao)), icon='INFO')
        for linha in linhas[:8]:
            texto = linha.strip()
            if not texto:
                continue
            if len(texto) > 90:
                texto = texto[:89] + "…"
            layout.label(text=texto)
        layout.separator()
    layout.label(text=ui.resumo(estado), icon='INFO')
    if not estado.premium:
        layout.label(text=tr(state.MENSAGEM_GRATUITO))
    layout.separator()
    layout.operator('caffmob.onboarding_contribuir', text=tr('Contribuir'), icon='FUND')
    layout.operator('caffmob.onboarding_bug', text=tr('Relatar um bug'), icon='ERROR')
    if estado.premium:
        layout.label(text=tr('Premium ativo'), icon='CHECKMARK')
    else:
        layout.operator('caffmob.onboarding_premium', text=tr('Ativar chave premium'), icon='KEY_HLT')
    layout.separator()
    layout.operator('caffmob.onboarding_continuar', text=tr('Continuar'), icon='CHECKMARK')


class BTM_OT_Onboarding(bpy.types.Operator):
    """Abrir a tela inicial do CAFFMob Draw (030)."""

    bl_idname = 'caffmob.onboarding'
    bl_label = 'CAFFMob Draw'

    versao_novidades: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    changelog_novidades: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    def invoke(self, context, event):
        boas_vindas = None
        if self.versao_novidades:
            boas_vindas = (self.versao_novidades, self.changelog_novidades.splitlines())
        context.window_manager.popup_menu(
            lambda menu, ctx: desenhar_menu(menu.layout, ctx, boas_vindas), title=tr('CAFFMob Draw'))
        return {'FINISHED'}


class BTM_OT_OnboardingContribuir(bpy.types.Operator):
    """Abrir a contribuição pública no MOBI."""

    bl_idname = 'caffmob.onboarding_contribuir'
    bl_label = 'Contribuir'

    def execute(self, context):
        try:
            bpy.ops.wm.url_open(url=state.url_contribuicao(_base(context)))
        except RuntimeError as erro:
            self.report({'ERROR'}, str(erro))
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_OnboardingBug(bpy.types.Operator):
    """Abrir o formulário público de bug no MOBI."""

    bl_idname = 'caffmob.onboarding_bug'
    bl_label = 'Relatar um bug'

    def execute(self, context):
        try:
            bpy.ops.wm.url_open(url=state.url_bug(_base(context)))
        except RuntimeError as erro:
            self.report({'ERROR'}, str(erro))
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_OnboardingPremium(bpy.types.Operator):
    """Validar e ativar uma chave premium no núcleo."""

    bl_idname = 'caffmob.onboarding_premium'
    bl_label = 'Ativar chave premium'

    chave: bpy.props.StringProperty(name='Chave premium')  # type: ignore

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=430)

    def draw(self, context):
        self.layout.label(text=tr('Cole a chave recebida por e-mail.'))
        self.layout.prop(self, 'chave', text='')

    def execute(self, context):
        resultado = store.ativar(context, _base(context), self.chave, timeout=8)
        if resultado.valido:
            self.report({'INFO'}, tr('Premium ativado.'))
            return {'FINISHED'}
        self.report({'ERROR'}, resultado.erro or tr('Chave inválida ou revogada.'))
        return {'CANCELLED'}


class BTM_OT_OnboardingContinuar(bpy.types.Operator):
    """Fechar a tela inicial e voltar ao fluxo normal."""

    bl_idname = 'caffmob.onboarding_continuar'
    bl_label = 'Continuar'

    def execute(self, context):
        return {'FINISHED'}


classes = (
    BTM_OT_Onboarding,
    BTM_OT_OnboardingContribuir,
    BTM_OT_OnboardingBug,
    BTM_OT_OnboardingPremium,
    BTM_OT_OnboardingContinuar,
)


def register():
    for cls in classes:
        if not cls.is_registered:
            bpy.utils.register_class(cls)
    agendar_startup()


def unregister():
    cancelar_startup()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)


def versao_atual():
    """Versão do manifesto instalado (a mesma que o updater compara)."""
    from ..updater import versao_local

    return versao_local()


def novidades_da_versao(versao):
    """Linhas das novidades da versão: seção do CHANGELOG do pacote, ou o resumo embutido."""
    import os

    caminho = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'CHANGELOG.md')
    try:
        with open(caminho, encoding='utf-8') as arquivo:
            linhas = state.extrair_secao_changelog(versao, arquivo.read())
    except OSError:
        linhas = []
    if linhas:
        return [linha for linha in linhas if linha.strip()][:8]
    return state.novidades_da_versao(versao)


def verificar_boas_vindas(context):
    """(mostrar, versão, linhas): decide se as boas-vindas aparecem nesta abertura.

    Separado da abertura do popup e da gravação para ser testável sem janela: o
    teste cobre a decisão; a abertura em si é a UI real do Leonardo.
    """
    prefs = _prefs(context)
    if prefs is None:
        return False, '', []
    versao = versao_atual()
    vista = getattr(prefs, 'versao_boas_vindas', '')
    if not state.precisa_mostrar_boas_vindas(versao, vista):
        return False, versao, []
    return True, versao, novidades_da_versao(versao)


def registrar_boas_vindas(context, versao):
    """Grava a versão como já vista (chamado depois que o popup abriu)."""
    prefs = _prefs(context)
    if prefs is not None and versao:
        prefs.versao_boas_vindas = versao


def agendar_startup():
    """Abre a tela inicial uma vez por sessão, se a preferência estiver ligada."""
    global _TIMER
    if _TIMER is not None or getattr(bpy.app, 'background', False):
        return False

    def _abrir():
        global _TIMER
        _TIMER = None
        try:
            mostrar, versao, linhas = verificar_boas_vindas(bpy.context)
        except Exception as erro:  # noqa: BLE001 - startup nunca pode falhar por causa disso
            print('[CAFFMob] não foi possível verificar as boas-vindas:', erro)
            mostrar, versao, linhas = False, '', []
        if mostrar:
            try:
                bpy.ops.caffmob.onboarding('INVOKE_DEFAULT', versao_novidades=versao,
                                           changelog_novidades="\n".join(linhas))
                registrar_boas_vindas(bpy.context, versao)
            except Exception as erro:  # noqa: BLE001 - startup nunca pode falhar por causa do menu
                print('[CAFFMob] não foi possível abrir as boas-vindas:', erro)
            return None
        prefs = _prefs(bpy.context)
        if prefs is not None and getattr(prefs, 'mostrar_tela_inicial', True):
            try:
                bpy.ops.caffmob.onboarding('INVOKE_DEFAULT')
            except Exception as erro:  # noqa: BLE001 - startup nunca pode falhar por causa do menu
                print('[CAFFMob] não foi possível abrir a tela inicial:', erro)
        return None

    _TIMER = _abrir
    bpy.app.timers.register(_abrir, first_interval=1.5)
    return True


def cancelar_startup():
    global _TIMER
    if _TIMER is not None:
        try:
            bpy.app.timers.unregister(_TIMER)
        except Exception:
            pass
        _TIMER = None
