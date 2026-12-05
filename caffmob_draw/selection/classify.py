"""Tipo do objeto selecionado, para todas as bibliotecas (T001; D-09, RN-01).

Dado um objeto, `classify(obj)` devolve `Classified(kind, obj, root, library)`:
- `kind`: o que o usuário selecionou (ver KINDS);
- `obj`: o objeto que representa o tipo (a frente, a porta de ambiente, a parede…);
- `root`: o módulo dono (para frente e peça interna) ou o próprio objeto;
- `library`: FRAMELESS, FACE_FRAME, CLOSETS, BTM (módulo rápido/camada nova) ou HB (estrutura do ambiente).

A precedência segue RN-01: frente e peça antes do módulo, módulo antes da parede. Isso importa porque gabinetes são
filhos da parede e subir pela hierarquia passa por ela (mesma razão da exclusão em `operators/ops_general.py`).
Só usa `.get()`, `.parent` e atributos simples, então funciona com objetos simulados nos testes.
"""

from collections import namedtuple
from ..data.i18n import N_

Classified = namedtuple('Classified', 'kind obj root library')

ANNOTATION, FRONT, PART, MODULE = 'ANNOTATION', 'FRONT', 'PART', 'MODULE'
ROOM_DOOR, WINDOW, GEOMETRY, OBSTACLE = 'ROOM_DOOR', 'WINDOW', 'GEOMETRY', 'OBSTACLE'
WALL, FLOOR, CEILING, OTHER = 'WALL', 'FLOOR', 'CEILING', 'OTHER'
KINDS = (ANNOTATION, FRONT, PART, MODULE, ROOM_DOOR, WINDOW, GEOMETRY, OBSTACLE, WALL, FLOOR, CEILING, OTHER)

KIND_LABELS = {
    ANNOTATION: N_("Cota / anotação"), FRONT: N_("Frente"), PART: N_("Peça"), MODULE: N_("Módulo"), ROOM_DOOR: N_("Porta"),
    WINDOW: N_("Janela"), GEOMETRY: N_("Geometria"), OBSTACLE: N_("Obstáculo"), WALL: N_("Parede"), FLOOR: N_("Piso"),
    CEILING: N_("Teto"), OTHER: N_("Objeto"),
}
LIBRARY_LABELS = {'FRAMELESS': N_("Frameless"), 'FACE_FRAME': N_("Face frame"), 'CLOSETS': N_("Closets"),
                  'BTM': N_("Módulo rápido"), 'HB': N_("Ambiente"), 'AUTHORED': N_("Armário autoral"),
                  'MOBI': N_("CAFF MOBI")}

MODULE_TAGS = (
    ('IS_AUTHORED_CABINET', 'AUTHORED'),
    ('IS_FRAMELESS_CABINET_CAGE', 'FRAMELESS'),
    ('IS_FACE_FRAME_CABINET_CAGE', 'FACE_FRAME'),
    ('IS_FACE_FRAME_PRODUCT_CAGE', 'FACE_FRAME'),
    ('IS_CLOSET_STARTER_CAGE', 'CLOSETS'),
)
FRONT_TAGS = ('IS_DOOR_FRONT', 'IS_DRAWER_FRONT', 'IS_PULLOUT_FRONT', 'IS_FLIP_UP_DOOR', 'IS_CABINET_FRONT')
FRONT_ROLES = frozenset({'DOOR', 'DRAWER_FRONT', 'PULLOUT_FRONT', 'TILT_OUT', 'FRONT_PIVOT',
                         'CLOSET_DOOR_FRONT', 'CLOSET_DRAWER_FRONT'})


def recorded_opening_kind(obj):
    """'DOOR' ou 'WINDOW' pelo tipo gravado na abertura da camada nova, ou None sem registro.

    A abertura da biblioteca grava o tipo em `btm_opening_real.kind` (o popover) e o cortador da ferramenta
    de corte em `btm_opening.opening_type` (o opening_builder); o padrão de `opening_type` é 'DOOR', então
    ele só vale quando o tipo real não foi gravado — sem esta precedência a janela da biblioteca resolvia
    `detail='DOOR'` (e a porta da biblioteca, `kind='WINDOW'`).
    """
    real = getattr(obj, 'btm_opening_real', None)
    kind = getattr(real, 'kind', 'NONE') if real is not None else 'NONE'
    if kind == 'WINDOW':
        return 'WINDOW'
    if kind in ('DOOR', 'DOUBLE_DOOR', 'OPEN_DOOR'):
        return 'DOOR'
    opening = getattr(obj, 'btm_opening', None)
    tipo = getattr(opening, 'opening_type', '') if opening is not None else ''
    return tipo if tipo in ('DOOR', 'WINDOW') else None


def btm_kind(obj):
    """Tipo da camada nova (`btm_plane.object_kind`) só quando foi gravado de propósito; senão "".

    O enum tem padrão 'WALL' em todo objeto: sem esta checagem, qualquer objeto sem marcação passava por parede
    (BUG-20261007-TBY3).
    """
    plane = getattr(obj, 'btm_plane', None)
    if plane is None:
        return ''
    is_set = getattr(plane, 'is_property_set', None)
    if is_set is not None and not is_set('object_kind'):
        return ''
    return getattr(plane, 'object_kind', '')


_btm_kind = btm_kind


def module_library(obj):
    """Biblioteca se `obj` é a raiz de um módulo; senão None."""
    for tag, library in MODULE_TAGS:
        if obj.get(tag):
            return library
    if _btm_kind(obj) == 'MODULE':
        return 'BTM'
    return None


def _is_front(obj):
    # 067 D-25 (RF-102): frente só pela tag ou pelo papel gravado; o sufixo do nome não conta mais (M-08 gravou o
    # papel nas portas antigas do módulo rápido).
    return any(obj.get(tag) for tag in FRONT_TAGS) or obj.get('hb_part_role') in FRONT_ROLES


def _ancestors(obj):
    current = obj
    while current is not None:
        yield current
        current = current.parent


def module_root(obj):
    """Raiz do módulo que contém `obj` (ou o próprio), com a biblioteca; (None, None) se não houver."""
    for node in _ancestors(obj):
        library = module_library(node)
        if library:
            return node, library
    return None, None


def _mobi_door(node):
    """A abertura do CAFF MOBI é porta pelo tipo da entidade do documento (`caffmob_entidade_v2`)."""
    import json
    try:
        return json.loads(node.get('caffmob_entidade_v2') or '{}').get('tipo') == 'DOOR'
    except (TypeError, ValueError):
        return False


def opening_of_cutter(obj, objects=None):
    """Abertura dona do cortador de parede (`Corte_<uid>`), ou None.

    O cortador é um objeto de mundo (sem pai, para não fechar o ciclo parede → boolean → cortador → abertura →
    parede) e guarda de quem ele é em `btm_opening` (`operators/doors_windows._caixa_de_corte`). `objects` é o
    mapa nome → objeto (por padrão `bpy.data.objects`); sem a abertura (apagada ou nome órfão), None.
    """
    if obj is None or not obj.get('IS_WALL_CUTTER'):
        return None
    nome = obj.get('btm_opening')
    if not nome or nome == getattr(obj, 'name', None):
        return None
    if objects is None:
        try:
            import bpy  # type: ignore
            objects = bpy.data.objects
        except (ImportError, AttributeError):
            return None
    try:
        abertura = objects.get(nome)
    except (AttributeError, ReferenceError, TypeError):
        return None
    if abertura is None:
        return None
    from . import component
    return abertura if component.is_opening_root(abertura) else None


def classify(obj):
    if obj is None:
        return None
    if obj.get('IS_2D_ANNOTATION'):
        # O símbolo de giro e os textos da porta são peças do vão (a seleção por componente marca o vão inteiro):
        # a anotação filha da abertura resolve para a abertura; a cota solta continua sendo anotação.
        from . import component
        for node in _ancestors(obj):
            if node is not obj and component.is_opening_root(node):
                break
        else:
            return Classified(ANNOTATION, obj, obj, 'HB')

    # Feature 021 (T018; RF-11, RN-10): proxy de parede rebaixada (<parede>_Rebaixada) resolve para a parede original.
    from . import lowered_wall_core
    if lowered_wall_core.is_lowered_wall_proxy(obj):
        import bpy  # type: ignore
        orig = lowered_wall_core.resolve_lowered_wall(obj, bpy.data.objects)
        if orig is not None:
            lib = 'MOBI' if orig.get('caffmob_tipo') == 'parede' else 'HB'
            return Classified(WALL, orig, orig, lib)

    root, library = module_root(obj)
    if root is not None:
        # Frente: o primeiro ancestral (até o módulo) que é frente.
        for node in _ancestors(obj):
            if node is root:
                break
            if _is_front(node):
                return Classified(FRONT, node, root, library)
        if obj is root:
            return Classified(MODULE, root, root, library)
        return Classified(PART, obj, root, library)

    for node in _ancestors(obj):
        # O cortador de parede (`Corte_<uid>`) é o que o clique na porta atinge primeiro: a caixa de mundo envolve
        # o vão e passa da face da parede. Ele guarda a abertura em `btm_opening`, então resolve para ela — sem
        # isso o clique selecionava só o cortador e o painel mostrava um objeto solto.
        abertura = opening_of_cutter(node)
        if abertura is not None:
            return classify(abertura)
        # 067 onda 8 (RN-17, D-41): parede e abertura vindas do documento do CAFF MOBI. A peça (`abertura_peca`)
        # sobe até a raiz da abertura por este laço.
        mobi = node.get('caffmob_tipo')
        if mobi == 'abertura':
            return Classified(ROOM_DOOR if _mobi_door(node) else WINDOW, node, node, 'MOBI')
        if mobi == 'parede':
            return Classified(WALL, node, node, 'MOBI')
        if node.get('IS_ENTRY_DOOR_BP'):
            return Classified(ROOM_DOOR, node, node, 'HB')
        if node.get('IS_WINDOW_BP'):
            return Classified(WINDOW, node, node, 'HB')
        kind = _btm_kind(node)
        if kind == 'OPENING':
            registrado = recorded_opening_kind(node)
            return Classified(ROOM_DOOR if registrado == 'DOOR' else WINDOW, node, node, 'BTM')
        if kind == 'GEOMETRY':
            return Classified(GEOMETRY, node, node, 'BTM')
        if node.get('IS_OBSTACLE') or node.get('IS_SOFFIT_BP'):
            return Classified(OBSTACLE, node, node, 'HB')
        if node.get('IS_WALL_BP') or kind == 'WALL' or node.get('IS_FLOOR_BP') or kind == 'FLOOR' \
                or node.get('IS_CEILING_BP'):
            # BUG-20261204-PISO: no Blender o móvel apoiado no piso fica **filho** dele, e o laço de ancestrais
            # classificava a cama como piso — ela saía da colisão, do Mover Sobre, do redimensionar e do espelhar.
            # Piso, parede e teto só valem para **eles mesmos**: o que está apoiado neles é objeto solto (OTHER).
            if node is not obj:
                break
            if node.get('IS_WALL_BP'):
                return Classified(WALL, node, node, 'HB')
            if kind == 'WALL':
                return Classified(WALL, node, node, 'BTM')
            if node.get('IS_FLOOR_BP') or kind == 'FLOOR':
                return Classified(FLOOR, node, node, 'HB' if node.get('IS_FLOOR_BP') else 'BTM')
            return Classified(CEILING, node, node, 'HB')
    return Classified(OTHER, obj, obj, '')


def free_group(obj):
    """Grupo de peças de topo (`btm_group`) que contém `obj`: SketchUp importado, item da biblioteca de objetos."""
    top = None
    for node in _ancestors(obj):
        data = getattr(node, 'btm_group', None)
        if data is not None and getattr(data, 'is_group', False):
            top = node
    return top


BODY_TYPES = frozenset({'MESH', 'CURVE', 'FONT'})


def movable_root(obj):
    """Objeto que se move no "Mover Sobre" (RN-05): o módulo para frentes e peças; geometria e obstáculo; para o
    objeto solto, o item da biblioteca de objetos, o grupo de peças (SketchUp) ou ele mesmo, se tiver corpo
    (BUG-20261022-7KFP); None para parede, piso, teto, porta, janela, cota, câmera, luz e empty sem grupo."""
    info = classify(obj)
    if info is None:
        return None
    if info.kind in (FRONT, PART, MODULE, GEOMETRY, OBSTACLE):
        return info.root
    if info.kind == OTHER:
        for node in _ancestors(obj):
            if getattr(getattr(node, 'btm_object_item', None), 'is_item', False):
                return node
        group = free_group(obj)
        if group is not None:
            return group
        return obj if getattr(obj, 'type', None) in BODY_TYPES else None
    return None


def move_over_denial(obj):
    """Motivo (msgid) de `obj` não poder ser arrastado no "Mover Sobre"; None se pode."""
    if obj is None or movable_root(obj) is not None:
        return None
    if classify(obj).kind == OTHER:
        return N_("Câmera, luz e objeto sem corpo não se movem no Mover Sobre.")
    return N_("Parede, piso, teto, porta, janela e cota não se movem no Mover Sobre.")


def reference_root(obj):
    """Objeto que pode ser referência (B) no "Mover Sobre": tudo que é movível e também paredes."""
    info = classify(obj)
    if info is None:
        return None
    if info.kind == WALL:
        return info.obj
    return movable_root(obj)
