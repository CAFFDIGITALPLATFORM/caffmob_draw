"""Operadores do Editor de AREA (item 1, V1): abrir, modal de interação, OK/Cancelar.

Abre a face da parede selecionada numa janela própria 2D (Image Editor): a base em amarelo, a
região em vermelho. Arrastar um vértice move o vértice; clicar numa aresta seleciona a aresta e
arrastar move a aresta; a roda do mouse dá zoom e o botão do meio desloca a vista. OK guarda a
região na parede (`btm_area_region`) e materializa o contorno na face; Cancelar descarta.
"""

import bpy  # type: ignore

from ... import hb_types
from ...canvas2d import gestures, window
from ...canvas2d.view import distance_point_segment
from ...data.i18n import tr
from . import apply as apply_mod
from . import props
from .model import DESLOCAMENTO_PADRAO_MM, Regiao

TIMER_STEP = 0.1
RAIO_VERTICE_PX = 10.0
RAIO_ARESTA_PX = 6.0


def _inverter_roda(context):
    """Preferência do Blender "inverter o zoom pela roda"."""
    try:
        return bool(context.preferences.inputs.invert_zoom_wheel)
    except AttributeError:
        return False


def _parede_ativa(context):
    """Parede (Home Builder 5) do objeto ativo, ou None."""
    ativo = getattr(context, 'active_object', None)
    if ativo is None or not ativo.get('IS_WALL_BP'):
        return None
    if not hb_types.GeoNodeWall(ativo).has_modifier():
        return None
    return ativo


def _medidas_parede_mm(parede):
    """(comprimento, altura, altura final) da parede, em mm."""
    muro = hb_types.GeoNodeWall(parede)
    return (float(muro.get_input('Length')) * 1000.0,
            float(muro.get_input('Height')) * 1000.0,
            float(muro.get_input('End Height')) * 1000.0)


class BTM_OT_WallAreaEditor(bpy.types.Operator):
    """Abre o Editor de AREA na parede selecionada: a face em 2D com a região editável"""
    bl_idname = "caffmob_draw.wall_area_editor"
    bl_label = "Editar AREA da parede"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return (not bpy.app.background and context.window is not None
                and props.session() is None and _parede_ativa(context) is not None)

    def execute(self, context):
        parede = _parede_ativa(context)
        if parede is None:
            self.report({'WARNING'}, tr("Selecione uma parede para editar a AREA."))
            return {'CANCELLED'}
        comprimento, altura, final = _medidas_parede_mm(parede)
        regiao = Regiao.de_json(parede.get(apply_mod.PROP_REGIAO, ""), comprimento, altura, final)
        if regiao is None:
            regiao = Regiao.inicial(comprimento, altura, final)
        props.start(props.Sessao(parede.name, regiao))
        try:
            win, area, region = window.open_editor(context)
        except RuntimeError as exc:
            props.end()
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        with context.temp_override(window=win, area=area, region=region):
            bpy.ops.caffmob_draw.wall_area_modal('INVOKE_DEFAULT')
        return {'FINISHED'}


class BTM_OT_WallAreaModal(bpy.types.Operator):
    """Interação do Editor de AREA"""
    bl_idname = "caffmob_draw.wall_area_modal"
    bl_label = "Editor de AREA"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    _timer = None

    def invoke(self, context, event):
        if props.session() is None:
            return {'CANCELLED'}
        self.arraste = None
        self.pan = None
        self.tab_ready = False
        self._timer = context.window_manager.event_timer_add(TIMER_STEP, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context, apply_changes):
        s = props.session()
        if s is not None and apply_changes:
            apply_mod.aplicar(context, s)
        if self._timer is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None
        if s is not None:
            window.close_later(s.window_ptr, s.area_ptr, s.restore_area_type)
            props.end()

    def cancel(self, context):
        self._end(context, False)

    def _local(self, context, event):
        _win, area, region = window.editor_area(context)
        if region is None:
            return None, None
        if self.arraste is None and self.pan is None and window.over_side_panel(
                area, event.mouse_x, event.mouse_y):
            return None, None             # painel lateral: os botões e campos recebem o evento
        return region, (event.mouse_x - region.x, event.mouse_y - region.y)

    def _mundo_mm(self, s, pixel):
        """Ponto do mouse em mm na face."""
        x, y = s.view.to_world(pixel)
        return (x * 1000.0, y * 1000.0)

    def _hit_vertice(self, s, pixel):
        view = s.view
        for k, p in enumerate(s.regiao.pontos):
            q = view.to_screen((p[0] / 1000.0, p[1] / 1000.0))
            if abs(pixel[0] - q[0]) <= RAIO_VERTICE_PX and abs(pixel[1] - q[1]) <= RAIO_VERTICE_PX:
                return k
        return None

    def _hit_aresta(self, s, pixel):
        view = s.view
        mundo = view.to_world(pixel)
        melhor, melhor_dist = None, RAIO_ARESTA_PX / max(view.scale, 1e-6)
        for i in range(len(s.regiao.pontos)):
            p0, p1 = s.regiao.aresta(i)
            dist = distance_point_segment(mundo, (p0[0] / 1000.0, p0[1] / 1000.0),
                                          (p1[0] / 1000.0, p1[1] / 1000.0))
            if dist < melhor_dist:
                melhor, melhor_dist = i, dist
        return melhor

    def modal(self, context, event):
        s = props.session()
        if s is None:
            self._end(context, False)
            return {'CANCELLED'}
        if s.request == 'ok':
            try:
                self._end(context, True)
            except (ValueError, RuntimeError) as exc:
                s.request, s.erro = None, str(exc)
                self.report({'ERROR'}, s.erro)
                s.redraw()
                return {'RUNNING_MODAL'}
            self.report({'INFO'}, tr("AREA aplicada: {:.2f} m² na parede {}.").format(
                s.regiao.area_m2(), s.parede_nome))
            return {'FINISHED'}
        if s.request == 'cancel':
            self._end(context, False)
            return {'CANCELLED'}
        if event.type == 'TIMER':
            if not self.tab_ready:
                _win, area, _region = window.editor_area(context)
                self.tab_ready = window.focus_editor_tab(area)
            return {'PASS_THROUGH'}
        if event.type == 'ESC' and event.value == 'PRESS':
            self._end(context, False)
            return {'CANCELLED'}
        if event.type == 'MIDDLEMOUSE':
            if event.value == 'PRESS':
                self.pan = (event.mouse_x, event.mouse_y)
                return {'RUNNING_MODAL'}
            if event.value == 'RELEASE':
                self.pan = None
                return {'RUNNING_MODAL'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            _region, pixel = self._local(context, event)
            if pixel is not None and s.view is not None:
                s.view.zoom(gestures.wheel_factor(event.type == 'WHEELUPMOUSE',
                                                  _inverter_roda(context)), pixel)
                s.redraw()
            return {'RUNNING_MODAL'}
        region, pixel = self._local(context, event)
        if region is None or pixel is None:
            return {'PASS_THROUGH'}
        if event.type == 'MOUSEMOVE':
            if self.pan is not None and s.view is not None:
                s.view.pan(event.mouse_x - self.pan[0], event.mouse_y - self.pan[1])
                self.pan = (event.mouse_x, event.mouse_y)
                s.redraw()
                return {'RUNNING_MODAL'}
            if self.arraste is not None:
                ponto = self._mundo_mm(s, pixel)
                if self.arraste[0] == 'vertice':
                    s.regiao.mover_vertice(self.arraste[1], ponto)
                else:
                    delta = (ponto[0] - self.arraste[2][0], ponto[1] - self.arraste[2][1])
                    s.regiao.mover_aresta(self.arraste[1], delta)
                    self.arraste = ('aresta', self.arraste[1], ponto)
                s.erro = ""
                s.redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            k = self._hit_vertice(s, pixel)
            if k is not None:
                s.vertice_selecionado = k
                s.aresta_selecionada = k
                self.arraste = ('vertice', k)
                s.redraw()
                return {'RUNNING_MODAL'}
            i = self._hit_aresta(s, pixel)
            if i is not None:
                s.aresta_selecionada = i
                s.vertice_selecionado = None
                self.arraste = ('aresta', i, self._mundo_mm(s, pixel))
                s.redraw()
                return {'RUNNING_MODAL'}
            s.vertice_selecionado = None
            s.redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self.arraste = None
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class BTM_OT_WallAreaOk(bpy.types.Operator):
    """Aplica a AREA na parede"""
    bl_idname = "caffmob_draw.wall_area_ok"
    bl_label = "OK"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        s = props.session()
        if s is None:
            return {'CANCELLED'}
        ok, motivo = s.regiao.validar()
        if not ok:
            s.erro = motivo
            self.report({'ERROR'}, motivo)
            s.redraw()
            return {'CANCELLED'}
        s.request = 'ok'
        return {'FINISHED'}


class BTM_OT_WallAreaCancel(bpy.types.Operator):
    """Fecha o editor sem aplicar a AREA"""
    bl_idname = "caffmob_draw.wall_area_cancel"
    bl_label = "Cancelar"
    bl_options = {'REGISTER', 'INTERNAL'}

    def invoke(self, context, event):
        s = props.session()
        if s is not None and s.suja():
            return context.window_manager.invoke_confirm(
                self, event, title="Descartar alterações",
                message="Descartar as alterações e fechar o editor?",
                confirm_text="Descartar", icon='WARNING')
        return self.execute(context)

    def execute(self, context):
        s = props.session()
        if s is not None:
            s.request = 'cancel'
        return {'FINISHED'}


class BTM_OT_WallAreaRecriar(bpy.types.Operator):
    """Volta a região ao retângulo recuado do deslocamento das bordas da face"""
    bl_idname = "caffmob_draw.wall_area_recriar"
    bl_label = "Recriar retângulo"
    bl_options = {'REGISTER', 'INTERNAL'}

    deslocamento_mm: bpy.props.FloatProperty(  # type: ignore
        name="Deslocamento (mm)", default=DESLOCAMENTO_PADRAO_MM, min=0.0, max=2000.0)

    def invoke(self, context, event):
        s = props.session()
        if s is not None:
            self.deslocamento_mm = s.regiao.deslocamento_mm
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        self.layout.prop(self, "deslocamento_mm")

    def execute(self, context):
        s = props.session()
        if s is None:
            return {'CANCELLED'}
        s.regiao.recriar_retangulo(self.deslocamento_mm)
        s.aresta_selecionada = 0
        s.vertice_selecionado = None
        s.erro = ""
        s.redraw()
        return {'FINISHED'}


class BTM_OT_WallAreaFit(bpy.types.Operator):
    """Enquadra a face da parede na janela"""
    bl_idname = "caffmob_draw.wall_area_fit"
    bl_label = "Enquadrar"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        s = props.session()
        if s is not None and s.view is not None:
            regiao = s.regiao
            s.view.fit(((0.0, 0.0), (regiao.comprimento_mm / 1000.0,
                                     max(regiao.altura_mm, regiao.altura_final_mm) / 1000.0)),
                       margin=0.15)
            s.redraw()
        return {'FINISHED'}


classes = (BTM_OT_WallAreaEditor, BTM_OT_WallAreaModal, BTM_OT_WallAreaOk, BTM_OT_WallAreaCancel,
           BTM_OT_WallAreaRecriar, BTM_OT_WallAreaFit)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
