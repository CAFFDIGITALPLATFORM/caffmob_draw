"""Operadores de agregado (feature 003, T048; RF-12, RF-13, RF-18, D-12).

Converter (malhas selecionadas + pai ativo), desconverter, mover arrastando no plano da face (com limite) e apagar
um pai perguntando se os agregados vão junto.
"""

import bpy  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from mathutils import Vector, geometry  # type: ignore

from ..data.i18n import tr
from . import apply, convert, limits, props

_addon_keymaps = []


def _selected_meshes(context):
    from . import group
    parent = context.active_object
    return parent, [o for o in context.selected_objects if o is not parent
                    and (o.type in group.MEMBER_TYPES or group.is_group(o))]      # grupo de peças (feature 007)


def _aggregates(context):
    return [o for o in context.selected_objects if getattr(o, 'btm_aggregate', None) is not None
            and o.btm_aggregate.is_aggregate]


class BTM_OT_AggregateConvert(bpy.types.Operator):
    """Converte as malhas selecionadas em agregados do objeto ativo (selecione o pai por último)"""
    bl_idname = "caffmob.aggregate_convert"
    bl_label = "Converter em agregado"
    bl_options = {'REGISTER', 'UNDO'}

    face: bpy.props.EnumProperty(
        name="Face", items=[('AUTO', "Mais próxima", "")] + [(f, limits.FACE_LABELS[f], "") for f in limits.FACES],
        default='AUTO')  # type: ignore

    @classmethod
    def poll(cls, context):
        parent, meshes = _selected_meshes(context)
        return parent is not None and bool(meshes)

    def execute(self, context):
        parent, meshes = _selected_meshes(context)
        done = []
        for obj in meshes:
            reason = convert.can_convert(obj, parent)
            if reason:
                self.report({'WARNING'}, f"{obj.name}: {reason}")
                continue
            face = convert.convert(obj, parent, None if self.face == 'AUTO' else self.face)
            done.append(f"{obj.name} ({tr(limits.FACE_LABELS[face])})")
        if not done:
            return {'CANCELLED'}
        for obj in context.selected_objects:
            obj.select_set(False)
        meshes[0].select_set(True)
        context.view_layer.objects.active = meshes[0]
        self.report({'INFO'}, tr("Agregado(s) de {}: ").format(parent.name) + ", ".join(done))
        return {'FINISHED'}


class BTM_OT_LeafConvert(bpy.types.Operator):
    """Converte a malha selecionada em folha de porta do objeto ativo, com barra de abertura (selecione o pai por
    último)"""
    bl_idname = "caffmob.leaf_convert"
    bl_label = "Converter em folha de porta"
    bl_options = {'REGISTER', 'UNDO'}

    motion: bpy.props.EnumProperty(name="Movimento", items=props.MOTION_ITEMS, default='SWING')  # type: ignore
    hinge: bpy.props.EnumProperty(name="Eixo", items=props.HINGE_ITEMS, default='LEFT')  # type: ignore
    swing_sign: bpy.props.EnumProperty(name="Sentido", items=props.SWING_ITEMS, default='OUT')  # type: ignore
    max_angle: bpy.props.FloatProperty(name="Ângulo máximo", default=90.0, min=1.0, max=180.0)  # type: ignore
    slide_dir: bpy.props.EnumProperty(name="Sentido", items=props.SLIDE_ITEMS, default='POS_X')  # type: ignore
    travel: bpy.props.FloatProperty(name="Curso", default=0.5, min=0.001, subtype='DISTANCE',
                                    unit='LENGTH')  # type: ignore

    @classmethod
    def poll(cls, context):
        parent, meshes = _selected_meshes(context)
        return parent is not None and len(meshes) == 1

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "motion", expand=True)
        if self.motion == 'SWING':
            layout.prop(self, "hinge")
            layout.prop(self, "swing_sign")
            layout.prop(self, "max_angle")
        else:
            layout.prop(self, "slide_dir")
            layout.prop(self, "travel")

    def execute(self, context):
        from . import leaf
        parent, meshes = _selected_meshes(context)
        obj = meshes[0]
        reason = convert.can_convert(obj, parent)
        if reason:
            self.report({'WARNING'}, reason)
            return {'CANCELLED'}
        leaf.make_leaf(obj, parent, self.motion, self.hinge, self.swing_sign, self.max_angle, self.slide_dir,
                       self.travel)
        for other in context.selected_objects:
            other.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        self.report({'INFO'}, tr("{} virou folha de porta de {}; use a barra Abertura").format(obj.name, parent.name))
        return {'FINISHED'}


class BTM_OT_AggregateUnconvert(bpy.types.Operator):
    """Desfaz a conversão: tira recortes e folha e devolve o objeto como estava"""
    bl_idname = "caffmob.aggregate_unconvert"
    bl_label = "Desconverter"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(_aggregates(context))

    def execute(self, context):
        count = sum(1 for obj in _aggregates(context) if convert.unconvert(obj))
        self.report({'INFO'}, tr("{} objeto(s) desconvertido(s)").format(count))
        return {'FINISHED'}


class BTM_OT_AggregateMove(bpy.types.Operator):
    """Arrasta o agregado no plano da face do pai; ele para na borda (Esc ou botão direito cancela)"""
    bl_idname = "caffmob.aggregate_move"
    bl_label = "Mover agregado"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return (context.area is not None and context.area.type == 'VIEW_3D' and obj is not None
                and getattr(obj, 'btm_aggregate', None) is not None and obj.btm_aggregate.is_aggregate)

    def _plane(self):
        agg = self.obj.btm_aggregate
        parent = agg.parent_ref
        n, sign, ua, va = limits.face_axes(agg.face)
        box = apply.parent_box(self.obj)
        point = Vector((0.0, 0.0, 0.0))
        point[n] = box[1][n] if sign > 0 else box[0][n]
        normal = Vector((0.0, 0.0, 0.0))
        normal[n] = sign
        world = parent.matrix_world
        return world @ point, (world.to_3x3() @ normal).normalized(), ua, va

    def _hit(self, context, event):
        region, rv3d = context.region, context.region_data
        coord = (event.mouse_region_x, event.mouse_region_y)
        origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
        direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
        plane_co, plane_no, _ua, _va = self._plane()
        return geometry.intersect_line_plane(origin, origin + direction, plane_co, plane_no)

    def invoke(self, context, event):
        self.obj = context.active_object
        agg = self.obj.btm_aggregate
        self.start = (agg.u, agg.v)
        self.anchor = self._hit(context, event)
        if self.anchor is None:
            self.report({'WARNING'}, "Gire a vista para enxergar a face do pai")
            return {'CANCELLED'}
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set(tr("Mover agregado  |  Clique: confirmar  |  Botão direito/Esc: cancelar"))
        return {'RUNNING_MODAL'}

    def _finish(self, context):
        context.workspace.status_text_set(None)

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            hit = self._hit(context, event)
            if hit is not None:
                agg = self.obj.btm_aggregate
                parent_inv = agg.parent_ref.matrix_world.inverted()
                delta = parent_inv @ hit - parent_inv @ self.anchor
                _n, _s, ua, va = limits.face_axes(agg.face)
                agg.u = self.start[0] + delta[ua]          # o update aplica o limite (RN-08)
                agg.v = self.start[1] + delta[va]
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            self._finish(context)
            return {'FINISHED'}
        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            agg = self.obj.btm_aggregate
            agg.u, agg.v = self.start
            self._finish(context)
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


class BTM_OT_DeleteWithAggregates(bpy.types.Operator):
    """Apaga os objetos selecionados com tudo que está abaixo deles; se tiverem agregados, pergunta se eles vão junto"""
    bl_idname = "caffmob.delete_with_aggregates"
    bl_label = "Apagar"
    bl_options = {'REGISTER', 'UNDO'}

    with_aggregates: bpy.props.BoolProperty(
        name="Apagar também os agregados", default=True,
        description="Desligado: os agregados ficam soltos na mesma posição")  # type: ignore

    @classmethod
    def poll(cls, context):
        # Feature 011 (D-05): também quando algum selecionado tem descendentes, para apagar o componente inteiro.
        # Parede HB é sempre daqui (remove_wall, questions.md pergunta 5); piso e teto seguem no Delete do Blender.
        from ..selection import component
        return context.mode == 'OBJECT' and any(
            o.get('IS_WALL_BP') or (o.children and component.deletes_subtree(o)) or _children_aggregates(o)
            or _stuck_children(o) for o in context.selected_objects)

    def invoke(self, context, event):
        if not any(_children_aggregates(o) for o in context.selected_objects):
            return self.execute(context)        # só elementos filhos grudados: soltam no lugar, sem pergunta
        return context.window_manager.invoke_props_dialog(self, title="O objeto tem agregados")

    def draw(self, context):
        count = sum(len(_children_aggregates(o)) for o in context.selected_objects)
        self.layout.label(text=tr("{} agregado(s) presos aos objetos selecionados.").format(count))
        self.layout.prop(self, "with_aggregates")

    def execute(self, context):
        delete_components(list(context.selected_objects), keep_aggregates=not self.with_aggregates)
        return {'FINISHED'}


def delete_components(targets, keep_aggregates=False):
    """Apaga `targets` com a subárvore inteira, de baixo para cima (feature 011, D-05 e D-06).

    Itens grudados são soltos no lugar; com `keep_aggregates`, os agregados próprios voltam a ser objetos soltos.
    Vãos de porta e janela tiram o furo (booleano) da parede; recortes de agregados saem junto. O que fica e era
    filho de algo que sai é solto com a matriz de mundo preservada. Parede HB sai por `remove_wall` (pergunta 5).
    """
    from ..operators.doors_windows import boolean_da_abertura
    from ..selection import component
    _release_stuck_children(targets)
    walls = [t.name for t in targets if t.get('IS_WALL_BP')]
    targets = [t for t in targets if not t.get('IS_WALL_BP')]
    plan = component.delete_plan(targets, keep_aggregates=keep_aggregates)
    if keep_aggregates:
        for target in targets:
            for agg in component.own_aggregates(target):
                convert.unconvert(agg)
    for opening in plan.openings:
        wall = opening.parent
        if wall is not None and wall.get('IS_WALL_BP'):
            for mod in boolean_da_abertura(wall, opening):
                cortador = mod.object
                wall.modifiers.remove(mod)
                # A caixa `Corte_*` é da abertura e ficaria órfã na cena (BUG-20261204-ORFAO): sai junto.
                # Cortador avulso da ferramenta de corte (sem abertura) não passa por aqui.
                if (cortador is not None and cortador is not opening
                        and cortador.get('IS_WALL_CUTTER') and cortador.name in bpy.data.objects):
                    bpy.data.objects.remove(cortador, do_unlink=True)
    for obj in plan.remove:
        agg = getattr(obj, 'btm_aggregate', None)
        cutter = agg.cutter if agg is not None else None
        if cutter is not None and cutter.name in bpy.data.objects and cutter not in plan.remove:
            bpy.data.objects.remove(cutter, do_unlink=True)
    alive = [obj for obj in plan.remove if obj.name in bpy.data.objects]
    if alive:
        _keep_children_in_place(alive)
        bpy.data.batch_remove(alive)      # feature 012: em lote; um a um custava segundos com centenas de peças
    _remove_walls(walls)


def _keep_children_in_place(removing):
    """Filho que fica de um objeto que sai é solto na mesma posição (BUG-20261011-7DHT)."""
    names = {obj.name for obj in removing}
    for obj in removing:
        for child in list(obj.children):
            if child.name not in names:
                matrix = child.matrix_world.copy()
                child.parent = None
                child.matrix_world = matrix


def _remove_walls(names):
    """Parede HB pelo `remove_wall` (filhos no lugar, `KEEP_WITH_WALL` sai junto) e remitra das vizinhas."""
    from ..operators import ops_wall_extras
    neighbors = set()
    for name in names:
        wall = bpy.data.objects.get(name)
        if wall is not None:
            neighbors.update(ops_wall_extras.remove_wall(wall))
    ops_wall_extras._remiter(neighbors - set(names))


def _stuck_children(obj):
    """Itens grudados neste objeto (feature 004, D-07)."""
    from ..stick import apply as stick_apply
    try:
        return stick_apply.stuck_items(obj)
    except ReferenceError:
        return []


def _release_stuck_children(targets):
    """Antes de apagar um hospedeiro, solta cada elemento filho no lugar e avisa (RF-15, RN-08)."""
    from ..stick import link
    from ..ui import save_feedback
    names = {o.name for o in targets}
    for host in targets:
        for item in _stuck_children(host):
            if item.name in names:
                continue
            st = item.btm_stick
            if st.orig_parent is not None and st.orig_parent.name in names:
                st.orig_parent = None
            link.release(item)
            save_feedback.show(tr("Vínculo perdido: {}").format(item.name))


def _children_aggregates(obj):
    """Agregados próprios abaixo de `obj`; a folha da porta, da janela ou da esquadria é peça delas (feature 011)."""
    from ..selection import component
    try:
        return component.own_aggregates(obj)
    except ReferenceError:
        return []


classes = (BTM_OT_AggregateConvert, BTM_OT_LeafConvert, BTM_OT_AggregateUnconvert, BTM_OT_AggregateMove, BTM_OT_DeleteWithAggregates)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm else None
    if kc is not None:
        km = kc.keymaps.new(name='Object Mode', space_type='EMPTY')
        for key in ('X', 'DEL'):
            # Só age quando a seleção tem agregados (poll); senão o Delete do Blender segue normal.
            kmi = km.keymap_items.new(BTM_OT_DeleteWithAggregates.bl_idname, key, 'PRESS', head=True)
            _addon_keymaps.append((km, kmi))


def unregister():
    for km, kmi in _addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    _addon_keymaps.clear()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
