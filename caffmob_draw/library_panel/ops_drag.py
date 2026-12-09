"""Arrastar uma célula da BIBLIOTECA CAFFMOB para a cena (feature 014, T032, T034; RN-10, D-07).

O clique numa célula (`ops_click`) vira este modal depois de 6 px × escala. A miniatura acompanha o cursor.

- **Textura** (T032): na soltura, um ray-cast acha o objeto sob o mouse e `texture_library.apply` aplica a textura
  ao alvo dele (peça, frente, módulo ou objeto). Soltar sobre o painel, no vazio ou numa cota não muda nada e mostra
  um aviso curto. Imagem ainda não baixada entra na fila e é aplicada ao concluir (etapa de desfazer própria).
- **Bloco** (T034, fix 2026-12-09): ao sair do retângulo, o bloco passa para a inserção que segue o mouse e
  confirma na soltura. O módulo salvo e o objeto usam a inserção existente (`from_drag`, T033); o modelo pronto
  (MODEL/PRESET/DOOR/WINDOW) é inserido na hora e passa a seguir o mouse pelo `galeria_v2.reposicionar` — o
  destino real (com o snap de parede) fica visível durante o arraste, e a soltura confirma onde o mouse parou.
  Soltar dentro do painel avisa em vez de cancelar em silêncio.
- Esc ou botão direito cancela. Cada soltura é uma etapa só de desfazer. Cancelar um modelo pronto que já foi
  inserido no acompanhamento apaga o inserido.
"""

import bpy  # type: ignore
import gpu  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from mathutils import Vector, geometry  # type: ignore

from ..data.i18n import N_, tr
from . import detail_core, draw, draw_kit as kit, style, thumbs_gpu

EMPTY_DROP = N_("Solte sobre uma peça, frente, módulo ou objeto")
SOLTOU_NO_PAINEL = N_("Soltou dentro da biblioteca: arraste para fora do painel e solte na cena")
BLOCK_HINT = N_("Solte na cena para inserir")
TEXTURE_HINT = N_("Clique sobre a peça para aplicar a textura")


def _inside(rect, x, y):
    return rect[0] <= x <= rect[0] + rect[2] and rect[1] <= y <= rect[1] + rect[3]


def _entry(context, key):
    state = context.window_manager.btm_library
    for entry in draw.grid_entries(state):
        if draw.entry_key(entry) == key:
            return entry
    if not key.startswith("BLK:"):
        from ..texture_library import catalog
        return catalog.item(key)
    return None


def ray_hit(context, x, y):
    """(objeto, ponto, polígono) sob o pixel da região; (None, piso, -1) quando não acerta geometria."""
    region, rv3d = context.region, context.region_data
    if region is None or rv3d is None:
        return None, None, -1
    origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, (x, y))
    direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, (x, y))
    hit, location, _normal, index, obj, _matrix = context.scene.ray_cast(context.evaluated_depsgraph_get(), origin,
                                                                         direction)
    if hit:
        return obj, location, index
    floor = geometry.intersect_line_plane(origin, origin + direction * 1000.0, Vector((0, 0, 0)), Vector((0, 0, 1)))
    return None, floor, -1


def _face_points(obj, index, region, rv3d):
    """Pontos da face atingida, em pixels da região, para o contorno do alvo."""
    try:
        poly = obj.data.polygons[index]
        pontos = []
        for vi in poly.vertices:
            co = obj.matrix_world @ obj.data.vertices[vi].co
            ponto = view3d_utils.location_3d_to_region_2d(region, rv3d, co)
            if ponto is None:
                return []
            pontos.append((ponto.x, ponto.y))
        return pontos
    except (AttributeError, IndexError, ReferenceError, TypeError):
        return []


class BTM_OT_LibraryDrag(bpy.types.Operator):
    """Arraste uma textura ou um bloco da biblioteca para a cena"""
    bl_idname = "caffmob.library_drag"
    bl_label = "Arrastar da biblioteca"
    bl_options = {'REGISTER', 'UNDO'}

    key: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    start_x: bpy.props.FloatProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    start_y: bpy.props.FloatProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    # Medidas e ambiente definidos no card de detalhe (0 = usa o catálogo, como antes).
    width_mm: bpy.props.FloatProperty(default=0.0, min=0.0, options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    height_mm: bpy.props.FloatProperty(default=0.0, min=0.0, options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    depth_mm: bpy.props.FloatProperty(default=0.0, min=0.0, options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    line: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D' and context.region is not None \
            and context.region.type == 'WINDOW'

    def invoke(self, context, event):
        # O `event` de um operador chamado por outro modal não é confiável: a posição vem das propriedades.
        self.entry = _entry(context, self.key)
        if self.entry is None:
            return {'CANCELLED'}
        self.block = self.key.startswith("BLK:")
        self.pos = (self.start_x, self.start_y)
        self.panel = draw.max_rect(context, context.area)
        self.region = context.region
        self._seguindo = None               # raiz do modelo pronto inserido no acompanhamento (fix 2026-12-09)
        self._mode_anterior = context.window_manager.btm_library.mode
        context.window_manager.btm_library.mode = 'MIN'      # T033: some com o painel durante a aplicação
        draw._selected['id'] = self.key
        self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        context.window.cursor_modal_set('HAND')
        context.area.header_text_set(tr("{}  ·  Esc: cancelar").format(tr(BLOCK_HINT if self.block else TEXTURE_HINT)))
        context.window_manager.modal_handler_add(self)
        draw.tag_redraw(context)
        return {'RUNNING_MODAL'}

    # Miniatura sob o cursor ------------------------------------------------------------------------------------------
    def _draw(self):
        if bpy.context.region != self.region:
            return
        if getattr(self, '_seguindo', None) is not None:
            return                  # o móvel de verdade já está na cena: sem fantasma por cima dele
        s = draw._scale(bpy.context)
        side = 56 * s
        x, y = self.pos[0] + 12 * s, self.pos[1] - side - 12 * s
        kit.shadow(x, y, side, side, style.RADIUS_CELL * s, s)
        kit.rect(x, y, side, side, style.SURFACE_SUNKEN, style.RADIUS_CELL * s)
        path = self.entry.get("thumb_file") if self.block else None
        if not self.block:
            from ..texture_library import catalog
            path = catalog.thumb_path(self.entry)
        tex = thumbs_gpu.texture(self.key, path) if path else None
        if tex is not None:
            kit.image(tex, x, y, side, side, src_size=self.entry.get("px"), dim=0.55)   # prévia fantasma
        elif self.block and self.entry.get("kind") == 'TECHNICAL':
            draw._draw_technical_symbol(self.entry, (x, y, side, side),
                                        (self.region.width, self.region.height), s)
        elif self.block and self.entry.get("kind") == 'LOOSE':
            draw._draw_loose_symbol(self.entry, (x, y, side, side),
                                    (self.region.width, self.region.height), s)
        kit.outline(x, y, side, side, style.ACCENT, (self.region.width, self.region.height), style.RADIUS_CELL * s,
                    2.0)
        if not self.block and not _inside(self.panel, *self.pos):
            from ..texture_library import apply
            obj, _ponto, face = ray_hit(bpy.context, self.pos[0], self.pos[1])
            valido = obj is not None and apply.targets(obj)
            pontos = _face_points(obj, face, self.region, bpy.context.region_data) if valido else []
            if len(pontos) >= 3:
                kit.polyline(pontos + [pontos[0]], style.ACCENT, 2.0 * s,
                             (self.region.width, self.region.height))
                rotulo = tr("Aplicar em: {}").format(obj.name)
                kit.text(rotulo, min(self.pos[0] + 12 * s, self.region.width - 190 * s), self.pos[1] + 10 * s,
                         style.FONT_LABEL * s, style.ACCENT_INK, max_w=180 * s)
            elif obj is not None:
                kit.text(tr("Alvo inválido"), min(self.pos[0] + 12 * s, self.region.width - 120 * s),
                         self.pos[1] + 10 * s, style.FONT_LABEL * s, style.ERROR, max_w=120 * s)
        gpu.state.blend_set('NONE')

    def _cleanup(self, context):
        if self._handle is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            self._handle = None
        estado = getattr(context.window_manager, 'btm_library', None)
        if estado is not None and getattr(self, '_mode_anterior', None) is not None:
            estado.mode = self._mode_anterior                  # T033: restaura o painel
            self._mode_anterior = None
        try:
            context.window.cursor_modal_restore()
            context.area.header_text_set(None)
            draw.tag_redraw(context)
        except (AttributeError, ReferenceError):
            pass

    def cancel(self, context):
        self._cleanup(context)

    # Modal ----------------------------------------------------------------------------------------------------------
    def modal(self, context, event):
        if event.type in ('ESC', 'RIGHTMOUSE') and event.value == 'PRESS':
            if getattr(self, '_seguindo', None) is not None:
                try:
                    bpy.data.objects.remove(self._seguindo, do_unlink=True)
                except (AttributeError, ReferenceError):
                    pass
                self._seguindo = None
            self._cleanup(context)
            return {'CANCELLED'}
        if event.type in ('MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'):
            self.pos = (event.mouse_region_x, event.mouse_region_y)
            context.area.tag_redraw()
            if getattr(self, '_seguindo', None) is not None:
                self._seguir(context)
                return {'RUNNING_MODAL'}
            if self.block and not _inside(self.panel, *self.pos):
                return self._hand_off(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self.pos = (event.mouse_region_x, event.mouse_region_y)
            if getattr(self, '_seguindo', None) is not None:
                self._seguindo = None
                self._cleanup(context)
                return {'FINISHED'}           # confirma onde o mouse parou
            self._cleanup(context)
            return self.drop(context, *self.pos)
        if event.type in ('MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'):
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}

    def _seguir(self, context):
        """Move o armário inserido no acompanhamento para o ponto sob o mouse (regras do insert)."""
        if self._seguindo is None:
            return
        try:
            from ..armario_v2 import galeria_v2
            _obj, ponto, _face = ray_hit(context, self.pos[0], self.pos[1])
            if ponto is not None:
                galeria_v2.reposicionar(context, self._seguindo, ponto)
        except (AttributeError, ReferenceError):
            pass
        context.area.tag_redraw()

    def _hand_off(self, context):
        """Bloco que sai do retângulo: a inserção segue o mouse e confirma na soltura (T033, T034)."""
        entry = self.entry
        if entry["kind"] == 'MODULE':
            self._cleanup(context)
            bpy.ops.caffmob.module_insert('INVOKE_DEFAULT', filepath=entry["blend"], from_drag=True)
            return {'CANCELLED'}                              # a etapa de desfazer é da inserção
        if entry["kind"] == 'OBJECT':
            self._cleanup(context)
            bpy.ops.caffmob.object_insert('INVOKE_DEFAULT', key=entry["object_key"], from_drag=True)
            return {'CANCELLED'}                              # a etapa de desfazer é da inserção
        if entry["kind"] in ('MODEL', 'PRESET', 'DOOR', 'WINDOW'):
            # Modelo pronto (fix 2026-12-09): insere no ponto do mouse e passa a seguir o mouse
            # neste mesmo modal — antes ele só entrava na soltura, sem acompanhar o cursor, e o
            # destino (snap de parede + medida A) era invisível até inserir. O modal continua (sem
            # `_cleanup`: o painel segue escondido até a soltura ou o cancelamento).
            _obj, ponto, _face = ray_hit(context, self.pos[0], self.pos[1])
            if ponto is None:
                self._cleanup(context)
                self.report({'WARNING'}, tr("Não consegui achar o ponto na cena"))
                return {'CANCELLED'}
            resultado = self._drop_model(context, ponto)
            if 'FINISHED' not in resultado:
                self._cleanup(context)
                return {'CANCELLED'}
            raiz = context.view_layer.objects.active
            if raiz is None or getattr(raiz, 'btm_armario', None) is None:
                self._cleanup(context)
                return {'CANCELLED'}
            self._seguindo = raiz
            context.area.header_text_set(tr("Mova para posicionar · Solte para confirmar · Esc cancela"))
            return {'RUNNING_MODAL'}
        self._cleanup(context)
        return {'CANCELLED'}

    def drop(self, context, x, y):
        """Soltura em (x, y) da região (também chamado pelos testes)."""
        if self.block and _inside(self.panel, x, y):
            # Antes cancelava em silêncio: o usuário soltava dentro do retângulo invisível do
            # painel (que some durante o arraste) e nada acontecia, sem motivo (fix 2026-12-09).
            self.report({'WARNING'}, tr(SOLTOU_NO_PAINEL))
            return {'CANCELLED'}                          # voltou para o painel: nada muda
        obj, point, _face = ray_hit(context, x, y)
        if self.block:
            return self._drop_model(context, point)
        from ..texture_library import apply
        if obj is None or not apply.targets(obj):
            self.report({'WARNING'}, tr(EMPTY_DROP))
            return {'CANCELLED'}
        # (067 RF-040) Pergunta onde aplicar; nada muda antes de confirmar, e o download espera o OK.
        bpy.ops.caffmob.finish_drop('INVOKE_DEFAULT', key=self.key, object_name=obj.name)
        return {'CANCELLED'}                              # o passo de Undo é o da aplicação

    def _drop_model(self, context, point):
        if self.entry.get("kind") == 'TECHNICAL':
            from . import ops_detail
            return {'FINISHED'} if ops_detail.inserir_tecnico(context, self.key) else {'CANCELLED'}
        if self.entry.get("kind") == 'LOOSE':
            from . import ops_detail
            return {'FINISHED'} if ops_detail.inserir_peca_solta(context, self.key) else {'CANCELLED'}
        if self.entry.get("kind") == 'OBJECT':
            if point is None:
                self.report({'WARNING'}, tr(EMPTY_DROP))
                return {'CANCELLED'}
            cursor = context.scene.cursor
            before = cursor.location.copy()
            cursor.location = (point.x, point.y, 0.0)
            try:
                result = bpy.ops.caffmob.object_insert('EXEC_DEFAULT', key=self.entry["object_key"])
            finally:
                cursor.location = before
            return {'FINISHED'} if 'FINISHED' in result else {'CANCELLED'}
        if self.entry.get("kind") not in ('MODEL', 'PRESET', 'DOOR', 'WINDOW') or point is None:
            self.report({'WARNING'}, tr(EMPTY_DROP))
            return {'CANCELLED'}
        cursor = context.scene.cursor
        before = cursor.location.copy()
        cursor.location = (point.x, point.y, 0.0)        # no piso; o aéreo sobe para a altura do padrão
        props = detail_core.insert_props(self.width_mm, self.height_mm, self.depth_mm, self.line,
                                         self.entry.get("line", 'COZ'))
        try:
            result = bpy.ops.caffmob.library_insert_model('EXEC_DEFAULT', model_id=self.entry["model"], **props)
        finally:
            cursor.location = before
        return {'FINISHED'} if 'FINISHED' in result else {'CANCELLED'}


classes = (BTM_OT_LibraryDrag,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
