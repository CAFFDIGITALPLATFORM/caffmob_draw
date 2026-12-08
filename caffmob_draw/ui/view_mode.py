"""Modo de vista Sólido · Textura e o interruptor Linhas (feature 010, T023; RN-06, D-05; 027, RF-03).

O estado fica na cena (vai junto com o arquivo): `Scene.btm_view_mode`, `btm_view_lines` e o `color_type` que a vista
tinha antes de Textura (`btm_view_prev_color`). O fundo branco do fundo claro também guarda o que a vista tinha
antes (`btm_view_prev_bg_type`, `btm_view_prev_bg_color`) e devolve ao trocar para escuro. Mudar qualquer um aplica
em todas as vistas 3D abertas; um `load_post` reaplica ao abrir o arquivo (a preferência de fundo vale sobre o fundo
salvo no arquivo). Os valores vêm de `view_mode_core.settings`; as arestas pretas engrossadas do interruptor Linhas
são desenhadas por `overlays/arestas.py`, que lê a mesma `btm_view_lines`. Ao entrar em Textura, as texturas do
MOBI ainda pendentes (cor chapada até baixar) são retomadas.
"""

import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore

from . import view_mode_core as core


def _spaces(context):
    wm = context.window_manager if context else bpy.context.window_manager
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        yield space


def _redraw():
    wm = getattr(bpy.context, 'window_manager', None)
    if wm is None:
        return
    for window in wm.windows:
        if window.screen is None:
            continue
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def _fundo_branco(space):
    """A vista já está no fundo branco do fundo claro: não sobrescreve o fundo anterior salvo."""
    return (space.shading.background_type == 'VIEWPORT'
            and tuple(space.shading.background_color) == (1.0, 1.0, 1.0))


def _fundo_viewport(context):
    """'CLARO' ou 'ESCURO' da preferência do add-on; 'CLARO' sem preferência (testes, arquivo novo)."""
    try:
        pacote = __package__.rsplit('.', 1)[0]
        addon = context.preferences.addons.get(pacote) if context is not None else None
        valor = getattr(getattr(addon, 'preferences', None), 'fundo_viewport', 'CLARO')
    except Exception:  # noqa: BLE001 - preferência ausente nunca pode quebrar a vista
        valor = 'CLARO'
    return valor if valor in ('CLARO', 'ESCURO') else 'CLARO'


def _resolver_texturas_pendentes(context):
    """Textura ligada: retoma as texturas do MOBI ainda pendentes (cor chapada até baixar)."""
    try:
        from ..mobi import materiais_v2
        materiais_v2.baixar_pendentes(context.scene.collection)
    except Exception:  # noqa: BLE001 - textura pendente nunca pode quebrar a vista
        pass


def apply(context, scene=None):
    scene = scene or context.scene
    fundo = _fundo_viewport(context)
    for space in _spaces(context):
        if scene.btm_view_mode == 'TEXTURE' and space.shading.color_type != 'TEXTURE':
            scene.btm_view_prev_color = space.shading.color_type
        if fundo == 'CLARO' and not _fundo_branco(space):
            scene.btm_view_prev_bg_type = space.shading.background_type
            scene.btm_view_prev_bg_color = space.shading.background_color
        values = core.settings(scene.btm_view_mode, scene.btm_view_lines, scene.btm_view_prev_color,
                               scene.btm_view_prev_bg_type, scene.btm_view_prev_bg_color, fundo=fundo)
        if space.shading.type in ('WIREFRAME', 'SOLID'):
            space.shading.type = values['shading_type']
        space.shading.color_type = values['color_type']
        space.shading.background_type = values['background_type']
        space.shading.background_color = values['background_color']
        space.overlay.show_wireframes = values['show_wireframes']      # as arestas são as nossas, não as do Blender
    if scene.btm_view_mode == 'TEXTURE':
        _resolver_texturas_pendentes(context)


def _update(self, context):
    apply(context, self)
    _redraw()


@persistent
def _on_load(_dummy):
    """Abrir o arquivo: a preferência de fundo vale sobre o fundo salvo no arquivo."""
    scene = bpy.context.scene
    if scene is not None and hasattr(scene, 'btm_view_mode'):
        apply(bpy.context, scene)


def register():
    bpy.types.Scene.btm_view_mode = bpy.props.EnumProperty(
        name="Modo de vista", items=[(key, label, "") for key, label in core.MODES], default='SOLID',
        update=_update)
    bpy.types.Scene.btm_view_lines = bpy.props.BoolProperty(
        name="Linhas", description="Mostra as arestas de todos os objetos sobre a vista", default=False, update=_update)
    bpy.types.Scene.btm_view_prev_color = bpy.props.StringProperty(default="")
    bpy.types.Scene.btm_view_prev_bg_type = bpy.props.StringProperty(default="")
    bpy.types.Scene.btm_view_prev_bg_color = bpy.props.FloatVectorProperty(
        name="Fundo anterior da vista", subtype='COLOR', size=3, default=(0.05, 0.05, 0.05))  # type: ignore
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    for name in ('btm_view_prev_bg_color', 'btm_view_prev_bg_type', 'btm_view_prev_color', 'btm_view_lines',
                 'btm_view_mode'):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)
