"""Folha composta autoral, configuração fechada e prévia reversível (066, T054)."""

import bpy  # type: ignore

from ..data.i18n import tr

from ..collision import guard
from ..selection import component_select
from ..stable_id import new_uid
from ..inspection.adapters.aggregate_leaf import front_for_object
from . import apply, group, leaf
from .ops_members import owner_of, set_member
from .props import HINGE_ITEMS, MOTION_ITEMS, SLIDE_ITEMS, SWING_ITEMS


def leaf_of(obj):
    front = front_for_object(obj, bpy.context.scene) if obj else None
    return front.obj if front else None


def validate(objects, owner, pivot=None, closed_pose=False):
    if not owner or not owner.get('IS_AUTHORED_CABINET'):
        raise ValueError("Selecione membros de um armário autoral")
    if not closed_pose:
        raise ValueError("Confirme explicitamente a pose fechada")
    if any(a in b.children_recursive for a in objects for b in objects if a != b):
        raise ValueError("Selecione as peças ou o conjunto, sem repetir descendentes")
    if not objects or any(o == owner or owner_of(o) != owner for o in objects):
        raise ValueError("Todos os membros móveis devem ter o mesmo dono")
    for obj in objects:
        existing = leaf_of(obj)
        if existing and leaf.current_fraction(existing) > 1e-6:
            raise ValueError("Feche a folha antes de configurar")
        if obj.btm_member.role == 'FIXED_FRONT':
            raise ValueError("Retire a parte fixa da seleção móvel")
    if pivot is not None and (pivot in objects or pivot.type != 'EMPTY' or pivot == owner or owner_of(pivot) != owner):
        raise ValueError("O pivô deve ser um controle deste armário")


@guard.suspended()
def configure(objects, owner, construction='PANEL', motion='SWING', hinge='LEFT', swing_sign='OUT',
              max_angle=95, slide_dir='POS_X', travel_mm=500, pivot=None, closed_pose=False):
    objects = list(objects)
    validate(objects, owner, pivot, closed_pose)
    existing = list(dict.fromkeys(leaf_of(o) for o in objects))
    if len(existing) == 1 and existing[0] is not None:
        obj = existing[0]
    elif len(objects) == 1:
        obj = objects[0]
    else:
        # Não cria um segundo grupo ao reconfigurar: a descoberta acima sobe das peças até a folha.
        obj = group.create_group(objects, name='Folha composta')
        set_member(obj, owner, 'LEAF_PART')
    obj.btm_aggregate.construction = construction
    if construction == 'FIXED':
        obj.btm_aggregate.is_aggregate = False
        obj.btm_aggregate.kind = 'AGGREGATE'
        for part in [obj] + list(obj.children_recursive):
            set_member(part, owner, 'FIXED_FRONT', reparent=False)
        return obj
    for part in [obj] + list(obj.children_recursive):
        set_member(part, owner, 'LEAF_PART', reparent=False)
    if pivot is not None:
        obj['btm_leaf_manual_base'] = list(leaf.base_from_pivot(pivot, owner))
        obj.btm_aggregate.pivot = pivot
    leaf.make_leaf(obj, owner, motion, hinge, swing_sign, max_angle, slide_dir, travel_mm / 1000)
    set_member(leaf.pivot_of(obj), owner, 'HARDWARE', reparent=False)
    return obj


class Snapshot:
    """Estado anterior da montagem: a prévia só cria grupos/pivôs e altera estas propriedades."""

    def __init__(self):
        self.objects = set(bpy.data.objects)
        self.state = []
        self.selected = set(bpy.context.selected_objects)
        self.active = bpy.context.view_layer.objects.active
        for obj in self.objects:
            agg = obj.btm_aggregate
            attrs = {}
            for prop in agg.bl_rna.properties:
                if prop.identifier == 'rna_type' or prop.is_readonly:
                    continue
                value = getattr(agg, prop.identifier)
                attrs[prop.identifier] = tuple(value) if getattr(prop, 'is_array', False) else value
            self.state.append((obj, obj.parent, obj.matrix_parent_inverse.copy(), obj.matrix_basis.copy(), attrs,
                               obj.btm_member.owner, obj.btm_member.role, obj.btm_member.uid,
                               {k: obj[k].to_list() if hasattr(obj[k], 'to_list') else obj[k]
                                for k in (leaf.REST_KEY, leaf.OPEN_KEY, 'btm_leaf_base', 'btm_leaf_manual_base')
                                if k in obj}))

    @guard.suspended()
    @component_select.suspended()
    def restore(self):
        for obj, parent, inverse, basis, attrs, owner, role, uid, custom in self.state:
            for key, value in attrs.items():
                apply._write(obj, key, value)
            obj.btm_member.owner, obj.btm_member.role, obj.btm_member.uid = owner, role, uid
            obj.parent = parent
            obj.matrix_parent_inverse = inverse
            obj.matrix_basis = basis
            for key in (leaf.REST_KEY, leaf.OPEN_KEY, 'btm_leaf_base', 'btm_leaf_manual_base'):
                if key in custom:
                    obj[key] = custom[key]
                elif key in obj:
                    del obj[key]
        for obj in set(bpy.data.objects) - self.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for obj in self.objects:
            obj.select_set(obj in self.selected)
        bpy.context.view_layer.objects.active = self.active
        bpy.context.view_layer.update()


_live = {}


def _preview(self, context):
    self = _live.get(self.preview_token)
    if self is None:
        return
    self._snapshot.restore()
    self.preview_error = ''
    try:
        obj = self._configure()
        if self.construction != 'FIXED':
            obj.btm_aggregate.open_value = self.preview
        context.view_layer.update()
    except ValueError as exc:
        self.preview_error = str(exc)
        self._snapshot.restore()


TIPOS_PORTA = (
    ('GIRO', "Giro", "Porta de giro, dobradiça lateral, até 90°"),
    ('BASCULANTE', "Basculante", "Porta basculante, abre para cima até 102°"),
    ('CORRER', "Correr", "Porta de correr, desliza na horizontal"),
    ('VIDRO', "Vidro", "Porta de vidro com perfil de alumínio"),
    ('SEM_PORTA', "Sem porta", "Remove a porta e deixa o vão aberto"),
    ('SANFONADA', "Sanfonada", "A folha dobra em duas partes no trilho superior e recolhe na lateral"),
    ('CAMARAO', "Camarão", "Folhas articuladas que dobram e correm no trilho, liberando o vão"),
    ('ESCAMOTEAVEL', "Escamoteável", "A folha gira 90° e some no bolso lateral do armário"),
    ('PIVOTANTE', "Pivotante", "A folha gira no eixo central, sem dobradiça lateral"),
)

CORES_VIDRO = (
    ('INCOLOR', "Incolor", ""),
    ('BRONZE', "Bronze", ""),
    ('PRETO', "Preto", ""),
)


def folhas_de(obj):
    """[folha] do objeto ativo (ele próprio ou as folhas da árvore dele)."""
    if obj is None:
        return []
    if obj.btm_aggregate.kind == 'LEAF':
        return [obj]
    return [o for o in obj.children_recursive if o.btm_aggregate.kind == 'LEAF']


def _vidro_tingido(chave, cor):
    """Vidro tingido (bronze/preto) a partir do vidro incolor do `openings.materials`."""
    from ..openings import materials
    for mat in bpy.data.materials:
        if mat.get(materials.TAG) == chave:
            return mat
    base = materials.get('GLASS')
    mat = base.copy()
    mat.name = 'Vidro ' + cor.lower()
    mat[materials.TAG] = chave
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is not None:
        if cor == 'BRONZE':
            bsdf.inputs['Base Color'].default_value = (0.55, 0.42, 0.28, 1.0)
        else:
            bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.05, 1.0)
            bsdf.inputs['Alpha'].default_value = 0.55
    return mat


def _aplicar_vidro(folha, perfil_mm, cor_vidro):
    """Troca o painel da folha por vidro e marca o perfil e a cor (o perfil de alumínio fica).

    Na folha dobrada, o vidro entra também no painel da segunda metade.
    """
    from ..openings import materials
    vidro = materials.get('GLASS') if cor_vidro == 'INCOLOR' else _vidro_tingido('GLASS_' + cor_vidro, cor_vidro)
    alvos = [folha] + list(folha.children_recursive)
    alvos += [o for o in bpy.data.objects if o.get('btm_painel_dobra') == folha.name]
    for obj in alvos:
        if obj.type != 'MESH':
            continue
        for i, slot in enumerate(obj.data.materials):
            if slot is None:
                continue
            nome = (slot.name or '').lower()
            if 'alum' in nome or 'metal' in nome or 'ferrag' in nome:
                continue
            obj.data.materials[i] = vidro
    folha['btm_vidro_perfil_mm'] = float(perfil_mm)
    folha['btm_vidro_cor'] = cor_vidro


def _trocar_tipo(folha, tipo, perfil_mm, cor_vidro):
    """Troca o tipo da folha; devolve o que foi feito ('giro'|'basculante'|'correr'|'vidro'|'removida'|
    'sanfonada'|'camarao'|'escamoteavel'|'pivotante').

    Sanfonada/camarão (127): a folha vira FOLD e é dividida em duas metades articuladas — a sanfonada
    só dobra (o pivô fica parado) e a camarão dobra e desliza metade da largura no trilho. A
    escamoteável gira 90° e some no bolso (o curso é a largura da folha). A pivotante gira no eixo
    central da folha, até 110°.
    """
    if tipo == 'SEM_PORTA':
        leaf.remove_pivot(folha)
        for obj in sorted([folha] + list(folha.children_recursive),
                          key=lambda o: len(list(o.parent_recursive)) if hasattr(o, 'parent_recursive') else 0,
                          reverse=True):
            bpy.data.objects.remove(obj, do_unlink=True)
        return 'removida'
    if tipo == 'VIDRO':
        _aplicar_vidro(folha, perfil_mm, cor_vidro)
        return 'vidro'
    agg = folha.btm_aggregate
    # Fecha pela fração real do pivô (`current_fraction`), não pelo `open_value` do painel: o
    # `apply_fraction` (animação, teste) grava só o `btm_open_fraction` do pivô, e trocar o tipo
    # com a folha aberta faria o `make_leaf` gravar a pose aberta como fechada (127).
    if leaf.current_fraction(folha) > 0.0:
        agg.open_value = 0.0
        leaf.apply_fraction(folha, 0.0)
    # A largura sai antes do `remove_pivot` (ele apaga a pose fechada): na folha dobrada vale
    # a largura total guardada, não a da metade que ficou na folha.
    largura = float(folha.get('btm_folha_largura_total') or 0.0)
    if largura <= 0.0:
        try:
            lo, hi = leaf.leaf_box(folha)
            largura = hi.x - lo.x
        except (AttributeError, TypeError, ValueError):
            largura = 0.0
    parent = agg.parent_ref
    leaf.remove_pivot(folha)
    # O `remove_pivot` devolve a folha à pose fechada pela matriz local; o `make_leaf` abaixo lê
    # a `matrix_world` para gravar a pose fechada — sem atualizar o depsgraph ela ainda é a da
    # pose aberta (a folha foi fechada pelo `apply_fraction` logo acima) e a pose fechada
    # gravada sairia girada 90° (127: a caixa da folha trocava largura por espessura).
    bpy.context.view_layer.update()
    if tipo == 'GIRO':
        leaf.make_leaf(folha, parent, motion='SWING', hinge='LEFT', max_angle=90.0)
    elif tipo == 'BASCULANTE':
        leaf.make_leaf(folha, parent, motion='SWING', hinge='TOP', max_angle=102.0)
    elif tipo == 'CORRER':
        leaf.make_leaf(folha, parent, motion='SLIDE', slide_dir='POS_X', travel=0.5)
    elif tipo == 'SANFONADA':
        leaf.make_leaf(folha, parent, motion='FOLD', hinge='LEFT', max_angle=90.0, fold_slide=0.0)
        leaf.make_fold(folha, parent)
    elif tipo == 'CAMARAO':
        leaf.make_leaf(folha, parent, motion='FOLD', hinge='LEFT', max_angle=90.0,
                       fold_slide=largura / 2.0)
        leaf.make_fold(folha, parent)
    elif tipo == 'ESCAMOTEAVEL':
        leaf.make_leaf(folha, parent, motion='POCKET', hinge='LEFT', max_angle=90.0, travel=largura)
    elif tipo == 'PIVOTANTE':
        leaf.make_leaf(folha, parent, motion='SWING', hinge='CENTER', max_angle=110.0)
    return tipo.lower()


class BTM_OT_PortaTipo(bpy.types.Operator):
    """Troca rápida do tipo de porta (giro, basculante 102°, correr, vidro, sem porta, sanfonada,
    camarão, escamoteável, pivotante) — 126, 2026-12-10; 127 acrescenta os quatro últimos."""
    bl_idname = 'caffmob_draw.porta_tipo'
    bl_label = "Tipo de porta"
    bl_options = {'REGISTER', 'UNDO'}

    tipo: bpy.props.EnumProperty(name="Tipo", items=TIPOS_PORTA)  # type: ignore
    perfil_mm: bpy.props.FloatProperty(name="Espessura do perfil (mm)", default=45.0, min=10.0, max=100.0)  # type: ignore
    cor_vidro: bpy.props.EnumProperty(name="Cor do vidro", items=CORES_VIDRO)  # type: ignore

    @classmethod
    def poll(cls, context):
        return bool(folhas_de(context.active_object))

    def invoke(self, context, _event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        self.layout.prop(self, 'tipo')
        if self.tipo == 'VIDRO':
            self.layout.prop(self, 'perfil_mm')
            self.layout.prop(self, 'cor_vidro')

    def execute(self, context):
        folhas = folhas_de(context.active_object)
        if not folhas:
            self.report({'WARNING'}, tr("Selecione um armário com porta"))
            return {'CANCELLED'}
        feitos = [_trocar_tipo(f, self.tipo, self.perfil_mm, self.cor_vidro) for f in folhas]
        context.view_layer.update()
        self.report({'INFO'}, tr("Tipo de porta trocado em {} folha(s): {}").format(
            len(folhas), ', '.join(sorted(set(feitos)))))
        return {'FINISHED'}


class BTM_OT_AuthoredLeaf(bpy.types.Operator):
    """Configura os membros móveis como uma única folha deste armário"""
    bl_idname = 'caffmob_draw.authored_leaf'
    bl_label = "Definir porta deste armário"
    bl_options = {'REGISTER', 'UNDO'}

    construction: bpy.props.EnumProperty(name="Construção", items=[
        ('PANEL', "Chapa", ''), ('GLASS', "Vidro", ''), ('GLASS_FRAMED', "Vidro com perfil", ''),
        ('FIXED', "Frente fixa", '')])  # type: ignore
    motion: bpy.props.EnumProperty(name="Movimento", items=MOTION_ITEMS)  # type: ignore
    hinge: bpy.props.EnumProperty(name="Eixo", items=HINGE_ITEMS)  # type: ignore
    swing_sign: bpy.props.EnumProperty(name="Sentido", items=SWING_ITEMS)  # type: ignore
    max_angle: bpy.props.FloatProperty(name="Ângulo máximo", default=95, min=1, max=180)  # type: ignore
    slide_dir: bpy.props.EnumProperty(name="Sentido", items=SLIDE_ITEMS)  # type: ignore
    travel_mm: bpy.props.FloatProperty(name="Curso (mm)", default=500, min=1)  # type: ignore
    pivot: bpy.props.StringProperty(name="Pivô existente")  # type: ignore
    closed_pose: bpy.props.BoolProperty(name="Esta é a pose fechada", default=False)  # type: ignore
    preview_token: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    preview_error: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    preview: bpy.props.FloatProperty(name="Prévia", min=0, max=1, update=_preview)  # type: ignore

    @classmethod
    def poll(cls, context):
        # (067 D-08) Habilitado só onde executa; o motivo aparece na dica do botão.
        from ..target import capabilities, snapshot
        return capabilities.poll(cls, 'authored_leaf', snapshot.current(context))

    def _configure(self):
        objects = getattr(self, '_objects', list(bpy.context.selected_objects))
        owner = owner_of(objects[0]) if objects else None
        return configure(objects, owner, **{key: getattr(self, key) for key in (
            'construction', 'motion', 'hinge', 'swing_sign', 'max_angle', 'slide_dir', 'travel_mm', 'pivot',
            'closed_pose') if key != 'pivot'}, pivot=bpy.data.objects.get(self.pivot))

    def invoke(self, context, event):
        self._objects = list(context.selected_objects)
        owner = owner_of(context.object)
        try:
            validate(self._objects, owner, closed_pose=True)
        except ValueError as exc:
            self.report({'ERROR'}, tr(str(exc)))
            return {'CANCELLED'}
        existing = leaf_of(context.object)
        if existing:
            for key in ('construction', 'motion', 'hinge', 'swing_sign', 'max_angle', 'slide_dir'):
                setattr(self, key, getattr(existing.btm_aggregate, key))
            self.travel_mm = existing.btm_aggregate.travel * 1000
            self.pivot = leaf.pivot_of(existing).name if 'btm_leaf_manual_base' in existing else ''
        self._snapshot = Snapshot()
        self.preview_token = new_uid()
        _live[self.preview_token] = self
        return context.window_manager.invoke_props_dialog(self, width=500)

    def draw(self, context):
        self.layout.prop_search(self, 'pivot', bpy.data, 'objects')
        for key in ('construction', 'closed_pose'):
            self.layout.prop(self, key)
        if self.construction != 'FIXED':
            self.layout.prop(self, 'motion')
            for key in (('hinge', 'swing_sign', 'max_angle') if self.motion == 'SWING' else ('slide_dir', 'travel_mm')):
                self.layout.prop(self, key)
            self.layout.prop(self, 'preview', slider=True)
            if self.preview_error:
                self.layout.label(text=tr(self.preview_error), icon='ERROR')

    def execute(self, context):
        _live.pop(self.preview_token, None)
        if hasattr(self, '_snapshot'):
            self._snapshot.restore()
        try:
            self._configure()
        except ValueError as exc:
            self.report({'ERROR'}, tr(str(exc)))
            return {'CANCELLED'}
        return {'FINISHED'}

    def cancel(self, context):
        _live.pop(self.preview_token, None)
        if hasattr(self, '_snapshot'):
            self._snapshot.restore()


class BTM_OT_AuthoredLeavesOpen(bpy.types.Operator):
    """Abre ou fecha somente as folhas do armário ativo"""
    bl_idname = 'caffmob_draw.authored_leaves_open'
    bl_label = "Abrir/fechar portas deste armário"
    bl_options = {'REGISTER', 'UNDO'}
    opening: bpy.props.FloatProperty(name="Abertura", min=0, max=1, default=1)  # type: ignore

    @classmethod
    def poll(cls, context):
        # (067 D-08) Habilitado só onde executa; o motivo aparece na dica do botão.
        from ..target import capabilities, snapshot
        return capabilities.poll(cls, 'authored_leaves_open', snapshot.current(context))

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        owner = owner_of(context.object)
        if owner is None:
            return {'CANCELLED'}
        for obj in context.scene.objects:
            if obj.btm_member.owner == owner and obj.btm_aggregate.is_aggregate and obj.btm_aggregate.kind == 'LEAF':
                obj.btm_aggregate.open_value = self.opening
        return {'FINISHED'}


classes = (BTM_OT_AuthoredLeaf, BTM_OT_AuthoredLeavesOpen, BTM_OT_PortaTipo)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for op in list(_live.values()):
        op.cancel(bpy.context)
    _live.clear()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
