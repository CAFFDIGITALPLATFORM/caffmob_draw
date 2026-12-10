"""Dados do agregado e da folha de porta convertida (feature 003, T008; data-delta §1, D-12 a D-19).

Feature 007 (T003): `contact_kind` (abrir ou fechar), `free_travel` (curso livre até a esquadria, teto do `travel`)
e `rest_overlap` (sobreposição dos montantes no arquivo, para o batente de fechar).

Os `update` delegam para os módulos de aplicação (import tardio). `_guard` evita recursão quando a aplicação
grava de volta o valor ajustado ao limite (RN-08).
"""

import bpy  # type: ignore

from . import limits

_guard = set()

FACE_ITEMS = [(f, limits.FACE_LABELS[f], "") for f in limits.FACES]
KIND_ITEMS = [('AGGREGATE', "Agregado", "Peça presa ao pai"), ('LEAF', "Folha de porta", "Folha que abre e fecha")]
MOTION_ITEMS = [('SWING', "Giro", "A folha gira em torno de um eixo"),
                ('SLIDE', "Correr", "A folha desliza num trilho"),
                ('DRAWER', "Gaveta", "A gaveta corre em profundidade, para fora da frente"),     # 067 RF-101
                ('FOLD', "Dobra", "A folha dobra em duas partes (sanfonada/camarão)"),          # 127
                ('POCKET', "Escamoteável", "A folha gira 90° e some no bolso do armário")]      # 127
HINGE_ITEMS = [('LEFT', "Esquerda", ""), ('RIGHT', "Direita", ""), ('TOP', "Topo", ""), ('BOTTOM', "Base", ""),
               ('CENTER', "Centro", "Eixo no meio da folha (pivotante)")]                          # 127
SWING_ITEMS = [('OUT', "Para fora", "Abre para o lado da frente"), ('IN', "Para dentro", "Abre para o lado de trás")]
SLIDE_ITEMS = [('POS_X', "Para a direita", ""), ('NEG_X', "Para a esquerda", "")]


def _guarded(name, func):
    def update(self, context):
        obj = self.id_data
        key = (obj.name, name)
        if key in _guard:
            return
        _guard.add(key)
        try:
            func(obj, context)
        finally:
            _guard.discard(key)
    return update


def _position(obj, context):
    from . import apply
    apply.update_position(obj)


def _perforate(obj, context):
    from . import perforate
    perforate.sync(obj)


def _production(obj, context):
    from . import production
    production.sync(obj)


def _open(obj, context):
    from . import leaf
    leaf.update_open(obj, context)


def _reopen(obj, context):
    """Sentido, ângulo ou curso mudou com a folha aberta: fecha e reabre pela varredura (questions.md, pergunta 30)."""
    from . import leaf
    if leaf.pivot_of(obj) is not None and leaf.current_fraction(obj) > 0.0:
        leaf.apply_fraction(obj, 0.0)
    leaf.update_open(obj, context)


def _travel(obj, context):
    agg = obj.btm_aggregate
    if agg.free_travel > 0.0 and agg.travel > agg.free_travel + 1e-6:
        from . import apply
        apply._write(obj, 'travel', agg.free_travel)          # não passa da esquadria (RN-07)
    _reopen(obj, context)


def _leaf_setup(obj, context):
    from . import leaf
    leaf.rebuild_pivot(obj)


class BTM_PG_Aggregate(bpy.types.PropertyGroup):
    is_aggregate: bpy.props.BoolProperty(default=False)  # type: ignore
    kind: bpy.props.EnumProperty(name="Tipo", items=KIND_ITEMS, default='AGGREGATE')  # type: ignore
    parent_ref: bpy.props.PointerProperty(name="Pai", type=bpy.types.Object)  # type: ignore
    face: bpy.props.EnumProperty(name="Face", items=FACE_ITEMS, default='NEG_Y',
                                 update=_guarded('face', _position))  # type: ignore
    u: bpy.props.FloatProperty(name="Horizontal", subtype='DISTANCE', unit='LENGTH',
                               update=_guarded('u', _position))  # type: ignore
    v: bpy.props.FloatProperty(name="Vertical", subtype='DISTANCE', unit='LENGTH',
                               update=_guarded('v', _position))  # type: ignore
    offset: bpy.props.FloatProperty(
        name="Afastamento", subtype='DISTANCE', unit='LENGTH',
        description="Positivo afasta do pai; negativo afunda no pai até a espessura dele",
        update=_guarded('offset', _position))  # type: ignore
    perforate: bpy.props.BoolProperty(
        name="Perfurar", description="Recorta o pai no volume em que o agregado afunda (só no 3D)",
        update=_guarded('perforate', _perforate))  # type: ignore
    real_hole: bpy.props.BoolProperty(
        name="Furo real no plano de corte",
        description="Leva o recorte para a usinagem da peça pai no plano de corte e na exportação de produção",
        update=_guarded('real_hole', _perforate))  # type: ignore
    production_part: bpy.props.BoolProperty(
        name="Peça de produção", description="O agregado entra na lista de peças do plano de corte",
        update=_guarded('production_part', _production))  # type: ignore
    cutter: bpy.props.PointerProperty(type=bpy.types.Object)  # type: ignore
    orig_parent: bpy.props.PointerProperty(type=bpy.types.Object)  # type: ignore
    orig_matrix: bpy.props.FloatVectorProperty(size=16)  # type: ignore
    size: bpy.props.FloatVectorProperty(size=3, subtype='XYZ', unit='LENGTH')  # type: ignore
    rest_offset: bpy.props.FloatVectorProperty(size=3)  # type: ignore
    construction: bpy.props.EnumProperty(name="Construção", items=[
        ('PANEL', "Chapa", ""), ('GLASS', "Vidro", ""), ('GLASS_FRAMED', "Vidro com perfil", ""),
        ('FIXED', "Frente fixa", "")], default='PANEL')  # type: ignore
    # Folha de porta
    leaf_index: bpy.props.IntProperty(default=-1)  # type: ignore
    motion: bpy.props.EnumProperty(name="Movimento", items=MOTION_ITEMS, default='SWING',
                                   update=_guarded('motion', _leaf_setup))  # type: ignore
    hinge: bpy.props.EnumProperty(name="Eixo", items=HINGE_ITEMS, default='LEFT',
                                  update=_guarded('hinge', _leaf_setup))  # type: ignore
    swing_sign: bpy.props.EnumProperty(name="Sentido", items=SWING_ITEMS, default='OUT',
                                       update=_guarded('swing_sign', _reopen))  # type: ignore
    max_angle: bpy.props.FloatProperty(name="Ângulo máximo", default=90.0, min=1.0, max=180.0,
                                       update=_guarded('max_angle', _reopen))  # type: ignore
    slide_dir: bpy.props.EnumProperty(name="Sentido", items=SLIDE_ITEMS, default='POS_X',
                                      update=_guarded('slide_dir', _leaf_setup))  # type: ignore
    travel: bpy.props.FloatProperty(name="Curso", default=0.5, min=0.001, subtype='DISTANCE', unit='LENGTH',
                                    update=_guarded('travel', _travel))  # type: ignore
    fold_slide: bpy.props.FloatProperty(
        name="Deslize da dobra", default=0.0, min=0.0, subtype='DISTANCE', unit='LENGTH',
        description="Quanto o pivô da folha dobrável desliza no trilho ao abrir (camarão: metade da largura; sanfonada: 0)")  # type: ignore
    open_value: bpy.props.FloatProperty(
        name="Abertura", min=0.0, max=1.0, subtype='FACTOR',
        description="0 = fechada; 1 = abertura máxima. Para ao encostar em parede ou objeto",
        update=_guarded('open_value', _open))  # type: ignore
    contact_name: bpy.props.StringProperty(name="Encostou em")  # type: ignore
    contact_kind: bpy.props.EnumProperty(
        items=[('NONE', "Nenhum", ""), ('OPEN', "Abrindo", ""), ('CLOSE', "Fechando", "")],
        default='NONE')  # type: ignore
    free_travel: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', min=0.0)  # type: ignore
    rest_overlap: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH')  # type: ignore
    pivot: bpy.props.PointerProperty(type=bpy.types.Object)  # type: ignore


classes = (BTM_PG_Aggregate,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.btm_aggregate = bpy.props.PointerProperty(type=BTM_PG_Aggregate)


def unregister():
    if hasattr(bpy.types.Object, 'btm_aggregate'):
        del bpy.types.Object.btm_aggregate
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
