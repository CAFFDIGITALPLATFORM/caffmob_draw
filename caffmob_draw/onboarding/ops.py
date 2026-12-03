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


def desenhar_menu(layout, context):
    estado = store.carregar(context)
    layout.label(text=ui.resumo(estado), icon='INFO')
    if not estado.ativo:
        layout.label(text=tr(state.MENSAGEM_GRATUITO))
    layout.separator()
    layout.operator('caffmob.onboarding_contribuir', text=tr('Contribuir'), icon='FUND')
    layout.operator('caffmob.onboarding_bug', text=tr('Relatar um bug'), icon='ERROR')
    if estado.ativo:
        layout.label(text=tr('Premium ativo'), icon='CHECKMARK')
    else:
        layout.operator('caffmob.onboarding_premium', text=tr('Ativar chave premium'), icon='KEY_HLT')
    layout.separator()
    layout.operator('caffmob.onboarding_continuar', text=tr('Continuar'), icon='CHECKMARK')


class BTM_OT_Onboarding(bpy.types.Operator):
    """Abrir a tela inicial do CAFFMob Draw (030)."""

    bl_idname = 'caffmob.onboarding'
    bl_label = 'CAFFMob Draw'

    def invoke(self, context, event):
        context.window_manager.popup_menu(lambda menu, ctx: desenhar_menu(menu.layout, ctx), title=tr('CAFFMob Draw'))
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


def agendar_startup():
    """Abre a tela inicial uma vez por sessão, se a preferência estiver ligada."""
    global _TIMER
    if _TIMER is not None or getattr(bpy.app, 'background', False):
        return False

    def _abrir():
        global _TIMER
        _TIMER = None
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
