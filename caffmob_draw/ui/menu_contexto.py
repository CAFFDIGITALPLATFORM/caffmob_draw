"""Menu do objeto na viewport (Leonardo, 2026-12-09 11:01 -03, PR 2).

Ao clicar num objeto na viewport 3D, o menu aparece sozinho, sem abrir o painel N e sem rolar: os
campos do objeto selecionado (o painel "Armário em L" para o L; "Medidas do componente" para um
componente) e as ações Mover, Fixar e as demais que hoje só existem no N-panel.

Mecanismo: um diálogo de propriedades (`invoke_props_dialog`, o mesmo dos diálogos de Renderização
e de Luz que o addon já usa) — ele não consome os eventos da viewport, então a órbita e a
navegação 3D continuam funcionando com ele aberto. A abertura automática é ouvida pelo `msgbus`
na chave `(LayerObjects, "active")` (a mesma que abre a seção Selecionado da sidebar) e adiada
por um timer de 0,15 s, para não abrir no meio de uma seleção em rajada; o diálogo só abre quando
o objeto ativo é um armário em L ou um componente, e só uma vez por seleção — fechar com OK/Esc
não reabre até a seleção mudar de objeto. A abertura automática pode ser desligada no próprio
menu (cena, `btm_menu_contexto_auto`); reabrir é pelo botão direito ("Menu do objeto").

O diálogo desenha os campos do objeto ATIVO no momento do desenho (não um instantâneo da
abertura), então trocar a seleção com ele aberto atualiza o conteúdo; sem objeto válido, mostra o
estado vazio em vez de um contorno que parece móvel. Em `--background` não há janela: o timer não
abre nada e o operador recusa o `invoke`.
"""

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from bpy.app.handlers import persistent  # type: ignore

from ..data.i18n import tr

LARGURA_DIALOGO = 380
ATRASO_AUTO_S = 0.15
# Cota inferior padrão do aéreo (ALTURAS_Z['WALL'] em `galeria_v2`): o Fixar pendura o aéreo na
# altura de projeto, não o derruba no piso.
ALTURA_AEREO_MM = 1500.0

_OWNER = object()
_dialogo_aberto = False
_ultimo_mostrado = ""


def _ativo(context):
    """Objeto ativo da camada, ou None."""
    camada = getattr(context, 'view_layer', None)
    return camada.objects.active if camada is not None else None


def _raiz_l_de(obj):
    """Raiz do armário em L do objeto (a própria raiz ou o dono da peça), ou None."""
    if obj is None:
        return None
    from ..armario_v2 import build as build_mod

    raiz = build_mod.raiz_de(obj)
    if raiz is None:
        return None
    if str(getattr(raiz.btm_armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    return raiz


def conteudo_menu(obj):
    """Conteúdo do menu para o objeto, ou None quando ele não tem menu.

    Devolve {'tipo': 'L'|'COMPONENTE', 'titulo': str, 'raiz': obj|None, 'objeto': obj,
    'acoes': [(chave, idname, rotulo, icone), ...]}. Só decide; não desenha nem abre nada, então
    é chamável do `poll`, do botão direito e dos testes.
    """
    raiz = _raiz_l_de(obj)
    if raiz is not None:
        return {'tipo': 'L', 'titulo': tr("Armário em L"), 'raiz': raiz, 'objeto': obj,
                'acoes': [('MOVER', 'caffmob.armario_v2_place_choose', tr("Mover"), 'ORIENTATION_VIEW'),
                          ('FIXAR', 'caffmob.menu_contexto_fixar', tr("Fixar no piso/parede"),
                           'SNAP_FACE'),
                          ('EDITOR', 'caffmob.cabinet_editor', tr("Abrir editor de armário"),
                           'MOD_BUILD')]}
    from ..selection import medidas as medidas_mod

    if medidas_mod._e_componente(obj):
        acoes = [('MOVER', 'caffmob.move_over_toggle', tr("Mover"), 'ORIENTATION_VIEW'),
                 ('FIXAR', 'caffmob.menu_contexto_fixar', tr("Fixar no piso"), 'SNAP_FACE'),
                 ('RETEXTURIZAR', 'caffmob.object_retexture_finish', tr("Retexturizar"),
                  'MATERIAL')]
        # Grudar numa face só aparece quando o componente aceita (o mesmo que o botão direito).
        from ..stick.ops_stick import stickable as stickable_fn

        if stickable_fn(obj):
            acoes.insert(2, ('GRUDAR', 'caffmob.stick_to_face', tr("Grudar numa face"),
                             'SNAP_FACE'))
        # "Aplicar na seleção" não está aqui: já vem no desenho das medidas (`medidas.draw`).
        return {'tipo': 'COMPONENTE', 'titulo': tr("Medidas do componente"), 'raiz': None,
                'objeto': obj, 'acoes': acoes}
    return None


def deve_mostrar(obj):
    """O objeto tem menu (é o que a abertura automática pergunta)."""
    return conteudo_menu(obj) is not None


def _min_z_mundo(obj):
    """Menor Z mundial da caixa do objeto (malha ou filhos), ou None sem geometria."""
    pontos = []
    if obj.type == 'MESH':
        pontos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    elif obj.type == 'EMPTY':
        for filho in obj.children_recursive:
            if filho.type == 'MESH':
                pontos += [filho.matrix_world @ Vector(canto) for canto in filho.bound_box]
    if not pontos:
        return None
    return min(ponto.z for ponto in pontos)


def _fixar_componente_no_piso(obj):
    """Desce o componente até a base da caixa tocar o piso (z = 0); devolve False sem geometria."""
    min_z = _min_z_mundo(obj)
    if min_z is None:
        return False
    if abs(min_z) < 0.001:
        return True
    obj.matrix_world = Matrix.Translation((0.0, 0.0, -min_z)) @ obj.matrix_world
    return True


def _desenhar_auto(layout, context):
    """Interruptor da abertura automática (vive na cena; padrão ligado)."""
    cena = getattr(context, 'scene', None)
    if cena is not None:
        layout.prop(cena, 'btm_menu_contexto_auto', text=tr("Mostrar ao clicar num objeto"))


class BTM_OT_MenuContexto(bpy.types.Operator):
    """Menu do objeto selecionado, na viewport (sem abrir o painel N)"""

    bl_idname = "caffmob.menu_contexto"
    bl_label = "Menu do objeto"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return conteudo_menu(_ativo(context)) is not None

    def invoke(self, context, event):
        global _dialogo_aberto, _ultimo_mostrado
        if context.window is None:
            return {'CANCELLED'}
        _dialogo_aberto = True
        obj = _ativo(context)
        _ultimo_mostrado = obj.name if obj is not None else ""
        return context.window_manager.invoke_props_dialog(self, width=LARGURA_DIALOGO)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        obj = _ativo(context)
        info = conteudo_menu(obj)
        if info is None:
            layout.label(text=tr("Selecione um armário em L ou um componente"), icon='INFO')
            _desenhar_auto(layout, context)
            return
        layout.label(text=info['titulo'],
                     icon='DRIVER_DISTANCE' if info['tipo'] == 'COMPONENTE' else 'MESH_GRID')
        if info['tipo'] == 'L':
            from ..armario_v2 import panel as panel_mod

            panel_mod.desenhar_campos_l(layout, info['raiz'])
        else:
            cena = getattr(context, 'scene', None)
            if cena is not None and not getattr(cena, 'btm_component_select', False):
                layout.label(text=tr("Seleção por componente desligada"), icon='INFO')
                layout.prop(cena, 'btm_component_select', text=tr("Seleção por componente"))
            from ..selection import medidas as medidas_mod

            medidas_mod.draw(layout, context)
        caixa = layout.box()
        caixa.label(text=tr("Ações"), icon='TOOL_SETTINGS')
        for _chave, idname, rotulo, icone in info['acoes']:
            caixa.operator(idname, text=rotulo, icon=icone)
        _desenhar_auto(layout, context)

    def execute(self, context):
        global _dialogo_aberto, _ultimo_mostrado
        _dialogo_aberto = False
        _ultimo_mostrado = ""
        return {'FINISHED'}

    def cancel(self, context):
        global _dialogo_aberto, _ultimo_mostrado
        _dialogo_aberto = False
        _ultimo_mostrado = ""


class BTM_OT_MenuContextoFixar(bpy.types.Operator):
    """Fixa o objeto no piso (e na parede, para o armário em L)"""

    bl_idname = "caffmob.menu_contexto_fixar"
    bl_label = "Fixar no piso/parede"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return conteudo_menu(_ativo(context)) is not None

    def execute(self, context):
        info = conteudo_menu(_ativo(context))
        if info is None:
            return {'CANCELLED'}
        if info['tipo'] == 'L':
            raiz = info['raiz']
            grupo = raiz.caff_l_cabinet
            tipo = str(getattr(raiz.btm_cabinet, 'cabinet_type', 'BASE') or 'BASE').upper()
            # O aéreo não desce para o piso: pendura na altura de projeto e só encosta na parede.
            if tipo == 'WALL':
                grupo.cota_inferior = ALTURA_AEREO_MM
                grupo.afastamento_parede = 0.0
                self.report({'INFO'}, tr("Aéreo fixado na parede (altura 1500 mm)"))
            else:
                grupo.cota_inferior = 0.0
                grupo.afastamento_parede = 0.0
                self.report({'INFO'}, tr("Armário em L fixado no piso e na parede"))
            return {'FINISHED'}
        if _fixar_componente_no_piso(info['objeto']):
            self.report({'INFO'}, tr("Componente fixado no piso"))
            return {'FINISHED'}
        self.report({'WARNING'}, tr("Não consegui fixar este componente no piso"))
        return {'CANCELLED'}


def on_active_changed(*_args):
    """O ativo mudou: agenda a abertura (o `msgbus` não pode abrir o diálogo direto)."""
    try:
        bpy.app.timers.register(_tique_auto, first_interval=ATRASO_AUTO_S)
    except (ValueError, RuntimeError, TypeError):
        pass


def _tique_auto():
    """Abre o menu quando a seleção nova é um L ou um componente; senão, não faz nada."""
    context = bpy.context
    if _dialogo_aberto:
        return None
    if context.window is None:
        return None
    cena = getattr(context, 'scene', None)
    if cena is not None and not getattr(cena, 'btm_menu_contexto_auto', True):
        return None
    obj = _ativo(context)
    if obj is None or obj.name == _ultimo_mostrado:
        return None
    if conteudo_menu(obj) is None:
        return None
    try:
        bpy.ops.caffmob.menu_contexto('INVOKE_DEFAULT')
    except (RuntimeError, AttributeError, TypeError):
        return None
    return None


classes = (BTM_OT_MenuContexto, BTM_OT_MenuContextoFixar)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if not hasattr(bpy.types.Scene, 'btm_menu_contexto_auto'):
        bpy.types.Scene.btm_menu_contexto_auto = bpy.props.BoolProperty(  # type: ignore
            name=tr("Mostrar menu ao clicar num objeto"), default=True,
            description=tr("Abrir sozinho o menu do objeto ao clicar nele na viewport"))
    bpy.msgbus.clear_by_owner(_OWNER)
    bpy.msgbus.subscribe_rna(key=(bpy.types.LayerObjects, "active"), owner=_OWNER, args=(),
                             notify=on_active_changed)
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)


@persistent
def _on_load_post(*_args):
    """A assinatura some quando outro arquivo é aberto; refaz no `load_post` (como a sidebar)."""
    bpy.msgbus.clear_by_owner(_OWNER)
    bpy.msgbus.subscribe_rna(key=(bpy.types.LayerObjects, "active"), owner=_OWNER, args=(),
                             notify=on_active_changed)


def unregister():
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
    bpy.msgbus.clear_by_owner(_OWNER)
    if hasattr(bpy.types.Scene, 'btm_menu_contexto_auto'):
        delattr(bpy.types.Scene, 'btm_menu_contexto_auto')
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
