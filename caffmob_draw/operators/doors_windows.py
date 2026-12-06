import bpy
import gpu
import blf
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from ..data.i18n import N_, tr
from .. import hb_types, hb_snap, hb_placement, units
import math
from mathutils import Vector
from ..hb_details import GeoNodeText

# Single door swing options: (label, {geo node inputs})
SINGLE_DOOR_SWINGS = [
    (N_('Inside Left'),   {'Swing Inside': True,  'Is Left': True,  'Is Double': False}),
    (N_('Inside Right'),  {'Swing Inside': True,  'Is Left': False, 'Is Double': False}),
    (N_('Outside Left'),  {'Swing Inside': False, 'Is Left': True,  'Is Double': False}),
    (N_('Outside Right'), {'Swing Inside': False, 'Is Left': False, 'Is Double': False}),
]

def _set_back_face(op, back):
    """Inserção numa região da face de trás: o sentido do giro passa a abrir para ela (questions.md, pergunta 22)."""
    if getattr(op, '_back_face', False) == back:
        return
    op._back_face = back
    if getattr(op, 'HAS_SWING', False) and getattr(op, 'swing_obj', None) is not None:
        op.apply_door_swing_type()


# Double door swing options: (label, {geo node inputs})
DOUBLE_DOOR_SWINGS = [
    (N_('Inside'),  {'Swing Inside': True,  'Is Double': True}),
    (N_('Outside'), {'Swing Inside': False, 'Is Double': True}),
]


def _draw_placement_dim_text(x, y, text, color):
    """Draw centered text at screen position for placement dimensions."""
    font_id = 0
    blf.size(font_id, 13)
    blf.color(font_id, *color)
    w, h = blf.dimensions(font_id, text)
    blf.position(font_id, x - w / 2, y - h / 2, 0)
    blf.draw(font_id, text)


def _draw_placement_dimensions(op):
    """GPU draw callback: renders placement preview dimensions for door/window placement.
    Reads live state from the operator every frame."""
    if not getattr(op, '_dims_visible', False):
        return
    wall_obj = getattr(op, 'selected_wall', None)
    if wall_obj is None:
        return
    try:
        if wall_obj.name not in bpy.data.objects:
            return
    except (ReferenceError, AttributeError):
        return

    region = getattr(op, 'region', None)
    if region is None:
        return
    rv3d = region.data
    if rv3d is None:
        return

    placed = op.get_placed_object()
    if placed is None:
        return

    obj_height = op.get_placed_object_height()
    placement_x = op.placement_x
    gap_left = op.gap_left_boundary
    gap_right = op.gap_right_boundary
    z_offset = op.get_two_point_z_offset(bpy.context)
    hide_total = bool(getattr(op, '_hide_total_width_dim', False))
    # In phase 1 of two-point mode the cursor is a single point, not yet
    # a region — treat width as 0 so left/right offsets measure from cursor.
    obj_width = 0.0 if hide_total else op.get_placed_object_width()

    wall = hb_types.GeoNodeWall(wall_obj)
    # Applied walls are no longer parametric - skip dimension drawing.
    if not wall.has_modifier():
        return
    wall_thickness = wall.get_input('Thickness')

    # Wall coordinate system in world space (XY plane)
    wm = wall_obj.matrix_world
    wall_dir = Vector((wm[0][0], wm[1][0])).normalized()
    wall_perp = Vector((wm[0][1], wm[1][1])).normalized()
    wall_origin_2d = Vector((wm[0][3], wm[1][3]))

    # Z position for dim drawing: centered on the placed object
    dim_z_world = wm[2][3] + z_offset + obj_height / 2

    # Front face of the wall (so dims sit just outside the wall body)
    front_offset = wall_thickness

    def world_pt(local_x):
        base_2d = wall_origin_2d + wall_dir * local_x + wall_perp * front_offset
        return Vector((base_2d.x, base_2d.y, dim_z_world))

    placed_left_x = placement_x
    placed_right_x = placement_x + obj_width

    pt_gap_left = world_pt(gap_left)
    pt_placed_left = world_pt(placed_left_x)
    pt_placed_right = world_pt(placed_right_x)
    pt_gap_right = world_pt(gap_right)

    def proj(p):
        return view3d_utils.location_3d_to_region_2d(region, rv3d, p)

    s_gap_left = proj(pt_gap_left)
    s_placed_left = proj(pt_placed_left)
    s_placed_right = proj(pt_placed_right)
    s_gap_right = proj(pt_gap_right)

    if any(s is None for s in (s_gap_left, s_placed_left, s_placed_right, s_gap_right)):
        return

    # Perpendicular offset direction in screen space, away from the wall body
    face_vec = s_gap_right - s_gap_left
    if face_vec.length < 2:
        return
    face_dir_n = face_vec.normalized()
    offset_dir = Vector((-face_dir_n.y, face_dir_n.x))

    # Flip offset_dir if needed so it points away from wall mid-line
    wall_mid_world = Vector((
        wall_origin_2d.x + wall_perp.x * (wall_thickness / 2),
        wall_origin_2d.y + wall_perp.y * (wall_thickness / 2),
        dim_z_world,
    ))
    wall_mid_screen = proj(wall_mid_world)
    if wall_mid_screen is not None:
        face_mid_screen = (s_gap_left + s_gap_right) / 2
        if (wall_mid_screen - face_mid_screen).dot(offset_dir) > 0:
            offset_dir = -offset_dir

    offset_px = 20
    tick_half = 5
    dim_color = (0.0, 0.85, 1.0, 0.85)
    leader_color = (0.0, 0.85, 1.0, 0.3)

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    tick_dir = Vector((-offset_dir.y, offset_dir.x))
    unit_settings = bpy.context.scene.unit_settings

    # Build dim segment list: (distance_meters, screen_from, screen_to)
    segments = []
    left_dist = placed_left_x - gap_left
    right_dist = gap_right - placed_right_x
    width_dist = obj_width

    if left_dist > units.inch(0.5):
        segments.append((left_dist, s_gap_left, s_placed_left))
    if not hide_total and width_dist > units.inch(0.5):
        segments.append((width_dist, s_placed_left, s_placed_right))
    if right_dist > units.inch(0.5):
        segments.append((right_dist, s_placed_right, s_gap_right))

    gpu.state.blend_set('ALPHA')

    for dist, p_from, p_to in segments:
        a = p_from + offset_dir * offset_px
        b = p_to + offset_dir * offset_px

        shader.bind()

        # Leader lines (faint)
        gpu.state.line_width_set(1.0)
        shader.uniform_float("color", leader_color)
        for fp, dp in [(p_from, a), (p_to, b)]:
            batch = batch_for_shader(shader, 'LINES', {"pos": [(fp.x, fp.y), (dp.x, dp.y)]})
            batch.draw(shader)

        # Dim line
        gpu.state.line_width_set(1.5)
        shader.uniform_float("color", dim_color)
        batch = batch_for_shader(shader, 'LINES', {"pos": [(a.x, a.y), (b.x, b.y)]})
        batch.draw(shader)

        # Tick marks
        for p in [a, b]:
            t1 = p + tick_dir * tick_half
            t2 = p - tick_dir * tick_half
            batch = batch_for_shader(shader, 'LINES', {"pos": [(t1.x, t1.y), (t2.x, t2.y)]})
            batch.draw(shader)

        # Text label
        mid = (a + b) / 2 + offset_dir * 12
        text = units.unit_to_string(unit_settings, dist)
        _draw_placement_dim_text(mid.x, mid.y, text, dim_color)

    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


def _sync_opening(context, obj):
    """Feature 010 (RN-01, RN-10): monta ou refaz a porta/janela real dentro da caixa."""
    from ..openings import sync
    try:
        return sync.sync(context, obj)
    except Exception as exc:              # a caixa e o furo continuam valendo mesmo se a montagem falhar
        print(f"CAFFMob Draw: porta/janela real não montada ({exc})")
        return False


def _leaf_to_hole(kind, axis, value):
    """Feature 010 (RN-02): a medida digitada da porta é a da folha; a caixa ganha o marco e a folga."""
    from ..openings import door_core
    if kind not in ('DOOR', 'DOUBLE_DOOR', 'OPEN_DOOR'):
        return value
    double = kind == 'DOUBLE_DOOR'
    if axis == 'X':
        leaf = value / 2.0 if double else value
        return door_core.hole_size(leaf, 0.0, double=double)[0]
    return door_core.hole_size(0.0, value)[1]


def _hole_to_leaf(kind, axis, value):
    from ..openings import door_core
    if kind not in ('DOOR', 'DOUBLE_DOOR', 'OPEN_DOOR'):
        return value
    double = kind == 'DOUBLE_DOOR'
    if axis == 'X':
        leaf = door_core.leaf_size(value, 0.0, double=double)[0]
        return leaf * 2.0 if double else leaf
    return door_core.leaf_size(0.0, value)[1]


def _matriz_mundo_atual(obj):
    """Matriz de mundo a partir das propriedades atuais, sem depender da avaliação do depsgraph.

    `obj.matrix_world` só é recalculada na avaliação — quem chama `cut_wall` logo depois de trocar o pai ou a
    posição (ex.: criar a janela e cortá-la em seguida) leria a matriz velha e o cortador nasceria no lugar
    errado. A base local (`matrix_basis`) já reflete as propriedades atuais; compor com a matriz de mundo
    atual da mãe (que não se mexeu) e a inversa de parentesco reproduz o cálculo do Blender
    (`mãe.matrix_world @ matrix_parent_inverse @ matrix_basis`). Não recursivo: a base da mãe pode não vir
    das propriedades dela (parede com a posição no pai), e a matriz de mundo dela está atual.
    """
    pai = obj.parent
    if pai is None:
        return obj.matrix_basis.copy()
    return pai.matrix_world @ obj.matrix_parent_inverse @ obj.matrix_basis


def _caixa_de_corte(cutting_obj, uid):
    """Caixa de malha do tamanho do vão, filha da abertura: é ela que corta a parede.

    BUG-20261204-CORTE: o operador do boolean era a própria caixa (`GeoNodeCage`) e a malha que ela gera **não
    corta** — o furo nunca abria. A caixa de malha simples, do mesmo tamanho e no mesmo referencial, corta; é a
    mesma ideia da ferramenta de corte de parede. Fica em arame, sem render, e anda junto com a abertura.
    """
    import bpy  # type: ignore
    from .. import stable_id
    largura, espessura, altura = dims_do_vao(cutting_obj)
    nome = "Corte_" + stable_id.short(uid)
    caixa = bpy.data.objects.get(nome)
    malha = caixa.data if caixa is not None else None
    # BUG-20261204-ATOLADA: a caixa do corte ia de 0 a `espessura` em Y, mas a porta é montada **centrada** em Y
    # (marco de -espessura/2 a +espessura/2). O corte pegava só metade da parede (medido: 0,126 de 0,252 m³) e a
    # porta ficava atolada. Agora o corte atravessa a parede inteira: ± uma espessura em Y, e 10 mm abaixo do piso.
    # BUG-20261204-COPLANAR: o teto da caixa era exatamente `+espessura`, coplanar com a face de trás da parede
    # (a parede vai de 0 a `espessura` no referencial da abertura): o boolean EXACT deixava a face de trás
    # inteira cobrindo o vão — o furo era um bolso cego, aberto só na frente. Medido na malha avaliada: os 4
    # pontos de amostra do vão cobertos na face de trás; com 10 mm de folga para além de cada face, os 4 abrem.
    # A folga segue a convenção do `base_z` (-10 mm abaixo do piso).
    margem = 0.01
    fundo = -espessura - margem
    teto = espessura + margem
    base_z = -0.01
    if caixa is None:
        malha = bpy.data.meshes.new(nome)
        caixa = bpy.data.objects.new(nome, malha)
        (cutting_obj.users_collection or (bpy.context.scene.collection,))[0].objects.link(caixa)
    malha = caixa.data
    vertices = [(0.0, fundo, base_z), (largura, fundo, base_z), (largura, teto, base_z), (0.0, teto, base_z),
                (0.0, fundo, altura), (largura, fundo, altura), (largura, teto, altura), (0.0, teto, altura)]
    # BUG-20261204-CORTE-VOLTA: a face inferior estava (0, 1, 2, 3), com normal +Z — para dentro da caixa. A caixa
    # ficava não-variedade (volume assinado menor que largura×espessura×altura) e o boolean EXACT devolvia só as
    # faces internas do vão quando a abertura se movia (a parede avaliada perdia a face frontal e o revestimento
    # não achava mais região coplanar — T083). A face inferior tem normal para fora (-Z): (0, 3, 2, 1).
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    malha.clear_geometry()
    malha.from_pydata(vertices, [], faces)
    malha.update()
    # Sem pai: o cortador filho da abertura (que é filha da parede) fecha um ciclo parede → boolean → cortador →
    # abertura → parede, e o Blender avalia o boolean com matriz inválida (o furo não abria). Em espaço de mundo ele
    # corta; o preço é refazer o corte quando a abertura ou a parede mudar de lugar (`cut_wall` é chamado de novo no
    # aplicar do modal e no "Atualizar portas e janelas").
    caixa.parent = None
    caixa.matrix_world = _matriz_mundo_atual(cutting_obj)
    caixa.display_type = 'WIRE'
    caixa.hide_render = True
    # O cortador é de mundo (sem pai, para não fechar o ciclo da parede): guarda de quem ele é, para o handler
    # `acompanhar_cortes` levá-lo junto quando a abertura for arrastada. O uid não muda quando a abertura é
    # renomeada (o nome sim) — é ele que identifica a dona; o nome fica para os caminhos antigos.
    caixa['btm_opening'] = cutting_obj.name
    caixa['btm_opening_uid'] = uid
    caixa['IS_WALL_CUTTER'] = True            # o mesmo marcador da ferramenta de corte de parede
    caixa['IS_CUTTING_OBJ'] = True
    # Medidas com que a caixa foi construída: o handler `acompanhar_cortes` compara com as atuais e refaz o
    # corte quando a abertura muda de tamanho (T083).
    caixa['btm_cutter_dims'] = [largura, espessura, altura]
    return caixa


def dims_do_vao(abertura):
    """(largura, espessura, altura) do vão, em metros: as entradas da caixa ou a caixa envolvente dela."""
    try:
        from .. import hb_types
        geo = hb_types.GeoNodeCage(abertura)
        if geo.has_modifier():
            largura = float(geo.get_input('Dim X')) or 0.0
            espessura = float(geo.get_input('Dim Y')) or 0.0
            altura = float(geo.get_input('Dim Z')) or 0.0
            if largura > 0.0 and espessura > 0.0 and altura > 0.0:
                return largura, espessura, altura
    except Exception:
        pass
    # Biblioteca (popover.py): a raiz é um Empty sem entrada de Geometry Nodes, mas guarda as
    # medidas do vão (`btm_opening_w`/`btm_opening_h`); a espessura é a da parede hospedeira
    # (ou 0,15 m, a da construção, sem parede ainda). Sem isso o cortador nascia com as medidas
    # padrão (0,8 × 0,15 × 2,1) e a porta do vídeo (800 × 196 × 2157 mm) furava errado.
    try:
        largura = float(abertura.get('btm_opening_w') or 0.0)
        altura = float(abertura.get('btm_opening_h') or 0.0)
        if largura > 0.0 and altura > 0.0:
            espessura = 0.15
            try:
                parede = abertura.btm_opening_real.host_wall
                if parede is not None:
                    espessura = float(hb_types.GeoNodeWall(parede).get_input('Thickness'))
            except Exception:
                pass
            return largura, espessura, altura
    except Exception:
        pass
    dims = tuple(float(valor) for valor in abertura.dimensions)
    return (dims[0] or 0.8), (dims[1] or 0.15), (dims[2] or 2.1)


def hospedar_abertura_na_parede(context, parede, abertura, ponto_mundo):
    """Hospeda a raiz de uma porta/janela da biblioteca na parede e abre o corte nela.

    A porta da biblioteca nasce solta no piso (popover.py): sem pai, sem corte e com rotação 0 —
    o arraste nativo a leva para o meio do cômodo e o modal de arraste nem engaja (o poll pede
    parede e flag). Hospedar é: virar filha da parede, alinhar à direção dela (rotação local 0),
    ficar dentro da espessura (y local 0) e abrir o vão (`cut_wall`, com o cortador `Corte_<uid>`
    e o booleano na parede). A base fica onde estava (piso para a porta, peitoril para a janela).
    Sem parede válida devolve False e a abertura fica solta como antes.
    """
    from .. import hb_types
    try:
        largura, _espessura, _altura = dims_do_vao(abertura)
        geo = hb_types.GeoNodeWall(parede)
        if not geo.has_modifier():
            return False
        comprimento = float(geo.get_input('Length'))
    except Exception:
        return False
    local = parede.matrix_world.inverted() @ Vector(ponto_mundo)
    margem = largura / 2.0
    maximo = max(margem, comprimento - margem)
    x = max(margem, min(maximo, float(local.x)))
    x = round(x / 0.005) * 0.005
    try:
        z_mundo = float(abertura.location.z)
        z_parede = float(parede.matrix_world.translation.z)
    except (AttributeError, ReferenceError):
        z_mundo, z_parede = 0.0, 0.0
    abertura.parent = parede
    abertura.location = (x, 0.0, z_mundo - z_parede)
    abertura.rotation_euler = (0.0, 0.0, 0.0)
    try:
        janela = abertura.btm_opening.opening_type == 'WINDOW'
    except (AttributeError, ReferenceError):
        janela = False
    abertura['IS_WINDOW_BP' if janela else 'IS_ENTRY_DOOR_BP'] = True
    cut_wall(parede, abertura)
    return True


def boolean_da_abertura(wall_obj, opening):
    """Os modificadores BOOLEAN da parede que cortam o vão desta abertura (lista, pode estar vazia).

    Desde BUG-20261204-CORTE o objeto do boolean é a caixa de malha `Corte_<uid8>`, não a própria abertura — mas
    arquivos antigos ainda apontam para a abertura. Casa pelos três sinais (o objeto em si, o nome da caixa ou do
    modificador pelo uid, ou `btm_opening` com o nome da abertura) para nenhum caminho de busca ficar cego quando
    a abertura é renomeada: o uid não muda, o nome sim.
    """
    from .. import stable_id
    uid8 = ""
    try:
        uid8 = stable_id.short(opening.btm_opening_real.uid)
    except Exception:
        pass
    nome_corte = "Corte_" + uid8 if uid8 else ""
    nome_mod = "Boolean_" + uid8 if uid8 else ""
    achados = []
    for mod in wall_obj.modifiers:
        if mod.type != 'BOOLEAN':
            continue
        alvo = mod.object
        if alvo is None:
            continue
        if alvo is opening:
            achados.append(mod)
        elif uid8 and (alvo.name == nome_corte or mod.name == nome_mod):
            achados.append(mod)
        elif alvo.get('IS_WALL_CUTTER') and alvo.get('btm_opening') == opening.name:
            achados.append(mod)
    return achados


def cut_wall(wall_obj, cutting_obj):
    """Corta o vão na parede com um boolean DIFFERENCE (EXACT) pelo objeto cortador; devolve o modificador.

    Função de módulo desde a feature 007 (T004), para a janela importada instalada fora do modal.
    """
    from .. import stable_id
    data = cutting_obj.btm_opening_real
    uid = stable_id.ensure_uid(data)
    if cutting_obj.get('IS_ENTRY_DOOR_BP') or cutting_obj.get('IS_WINDOW_BP'):
        data.host_wall = wall_obj
    # O furo é cortado por uma caixa de malha (a malha da `GeoNodeCage` não corta: BUG-20261204-CORTE).
    cortador = _caixa_de_corte(cutting_obj, uid) if hasattr(cutting_obj, 'btm_opening_real') else cutting_obj
    mod_name = "Boolean_" + stable_id.short(uid)
    matches = boolean_da_abertura(wall_obj, cutting_obj)
    if matches:
        for extra in matches[1:]:
            wall_obj.modifiers.remove(extra)
        matches[0].name = mod_name
        matches[0].object = cortador       # boolean antigo apontava para a própria abertura: migra para a caixa
        return matches[0]
    mod = wall_obj.modifiers.new(name=mod_name, type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = cortador
    mod.solver = 'EXACT'
    cortador.hide_render = True
    return mod


def parede_mais_proxima_xy(context, ponto_mundo, limite=0.3):
    """Parede (IS_WALL_BP, com modificador) mais próxima de `ponto_mundo` na planta, ou None.

    Distância 2D do ponto ao segmento da parede, com folga de `limite` (0,3 m, como na
    colocação): é o fallback quando o raio não acerta a parede direto — tira a tremida na
    borda do vão e deixa o arraste trocar de parede quando o mouse passa para a vizinha.
    Extraído de `WallObjectPlacementMixin.find_nearest_wall_to_cursor` para o arraste da
    porta reutilizar o mesmo cálculo (GAP-ARRASTE-04).
    """
    if ponto_mundo is None:
        return None
    cursor_xy = Vector((ponto_mundo[0], ponto_mundo[1]))
    melhor = None
    melhor_dist = limite
    for obj in context.view_layer.objects:
        if 'IS_WALL_BP' not in obj:
            continue
        wall = hb_types.GeoNodeWall(obj)
        if not wall.has_modifier():
            continue
        wall_length = wall.get_input('Length')
        wm = obj.matrix_world
        wall_origin = Vector((wm[0][3], wm[1][3]))
        wall_dir_2d = Vector((wm[0][0], wm[1][0]))
        if wall_dir_2d.length < 0.0001:
            continue
        wall_dir_2d.normalize()
        # Projeta o cursor no eixo X local da parede, preso ao comprimento
        to_cursor = cursor_xy - wall_origin
        along = to_cursor.dot(wall_dir_2d)
        along_clamped = max(0.0, min(wall_length, along))
        closest = wall_origin + wall_dir_2d * along_clamped
        dist = (cursor_xy - closest).length
        if dist < melhor_dist:
            melhor_dist = dist
            melhor = obj
    return melhor


class WallObjectPlacementMixin(hb_placement.PlacementMixin):
    """
    Extended placement mixin for objects placed on walls (doors, windows, cabinets).
    Adds support for left/right offset and width input.
    """

    # Track which direction offset is measured from
    offset_from_right: bool = False

    # Track if user has explicitly set position (don't follow mouse)
    position_locked: bool = False

    # Wall context
    selected_wall = None
    wall_length: float = 0
    placement_x: float = 0

    # Gap boundaries for offset calculations
    gap_left_boundary: float = 0
    gap_right_boundary: float = 0

    # Placement dimensions GPU draw state
    _dim_draw_handle = None
    _dims_visible = False
    _hide_total_width_dim = False


    def get_view_distance(self, context):
        """Get the current view distance for scaling UI elements."""
        try:
            for area in context.screen.areas:
                if area.type == 'VIEW_3D':
                    for space in area.spaces:
                        if space.type == 'VIEW_3D':
                            return space.region_3d.view_distance
        except Exception:
            pass
        return 10.0

    def create_placement_dimensions(self):
        """Register a GPU draw handler for placement preview dimensions.
        Replaces the legacy GeoNodeDimension scene-object approach."""
        self._dim_draw_handle = None
        self._dims_visible = False
        self._hide_total_width_dim = False
        self._dim_draw_handle = bpy.types.SpaceView3D.draw_handler_add(
            _draw_placement_dimensions, (self,), 'WINDOW', 'POST_PIXEL')

    def update_placement_dimensions(self, context, obj_width, obj_height, wall_thickness, z_offset=0):
        """Mark dimensions as visible. The GPU draw handler reads live state
        from the operator every frame, so the obj_width / obj_height /
        wall_thickness / z_offset arguments are unused — preserved for
        API compatibility with the legacy implementation and with callers."""
        self._dims_visible = True
        self._hide_total_width_dim = False

    def hide_placement_dimensions(self):
        """Hide all placement dimensions."""
        self._dims_visible = False

    def delete_placement_dimensions(self):
        """Remove the GPU draw handler."""
        if getattr(self, '_dim_draw_handle', None) is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(self._dim_draw_handle, 'WINDOW')
            except (ValueError, RuntimeError):
                pass
            self._dim_draw_handle = None
        self._dims_visible = False


    def get_placed_object(self):
        """Override this to return the object being placed."""
        raise NotImplementedError

    def get_placed_object_width(self) -> float:
        """Override this to return the width of the object being placed."""
        raise NotImplementedError

    def set_placed_object_width(self, width: float):
        """Override this to set the width of the object being placed."""
        raise NotImplementedError

    def get_default_typing_target(self):
        """Default to width when user starts typing numbers."""
        return hb_placement.TypingTarget.WIDTH

    def handle_typing_event(self, event) -> bool:
        """Extended to handle arrow keys and W for switching input mode.

        Workflow: type 30 → left arrow → type 5 → Enter
        = set width to 30", then place 5" from left edge.

        Switching modes (arrow keys, W, H) applies the current value
        first, then clears and starts the new input mode.
        """

        if event.value == 'PRESS':
            # Left arrow - apply current value, switch to offset from left
            if event.type == 'LEFT_ARROW':
                self.offset_from_right = False
                if self.placement_state == hb_placement.PlacementState.TYPING and self.typed_value:
                    self.apply_typed_value()
                self.start_typing(hb_placement.TypingTarget.OFFSET_X)
                return True

            # Right arrow - apply current value, switch to offset from right
            if event.type == 'RIGHT_ARROW':
                self.offset_from_right = True
                if self.placement_state == hb_placement.PlacementState.TYPING and self.typed_value:
                    self.apply_typed_value()
                self.start_typing(hb_placement.TypingTarget.OFFSET_RIGHT)
                return True

            # W - apply current value, switch to width
            if event.type == 'W':
                if self.placement_state == hb_placement.PlacementState.TYPING and self.typed_value:
                    self.apply_typed_value()
                self.start_typing(hb_placement.TypingTarget.WIDTH)
                return True

            # H - apply current value, switch to height
            if event.type == 'H':
                if self.placement_state == hb_placement.PlacementState.TYPING and self.typed_value:
                    self.apply_typed_value()
                self.start_typing(hb_placement.TypingTarget.HEIGHT)
                return True

        # Fall back to base typing handler
        return super().handle_typing_event(event)

    def apply_typed_value(self):
        """Apply typed value based on current target."""
        parsed = self.parse_typed_distance()
        if parsed is None:
            self.stop_typing()
            return

        obj = self.get_placed_object()
        if not obj:
            self.stop_typing()
            return

        if self.typing_target == hb_placement.TypingTarget.OFFSET_X:
            # Offset from left
            self.placement_x = parsed
            obj.location.x = parsed
            self.offset_from_right = False
            self.position_locked = True  # Lock position after explicit input

        elif self.typing_target == hb_placement.TypingTarget.OFFSET_RIGHT:
            # Offset from right - calculate X from right edge
            if self.selected_wall:
                obj_width = self.get_placed_object_width()
                self.placement_x = self.wall_length - parsed - obj_width
                obj.location.x = self.placement_x
            self.offset_from_right = True
            self.position_locked = True  # Lock position after explicit input

        elif self.typing_target == hb_placement.TypingTarget.WIDTH:
            self.set_placed_object_width(_leaf_to_hole(self.OPENING_KIND, 'X', parsed))
            # Recalculate position if offset from right
            if self.offset_from_right and self.selected_wall:
                # Keep right edge in same place
                self.update_position_for_width_change()

        elif self.typing_target == hb_placement.TypingTarget.HEIGHT:
            self.set_placed_object_height(_leaf_to_hole(self.OPENING_KIND, 'Z', parsed))

        self.stop_typing()

    def set_placed_object_height(self, height: float):
        """Override this to set height. Default does nothing."""
        pass

    def get_placed_object_height(self) -> float:
        """Override to return the placed object's height (Z dim)."""
        return 0.0

    def set_placed_object_depth(self, depth: float):
        """Override to set the placed object's depth (Y dim, matched to wall thickness)."""
        pass

    def get_two_point_z_offset(self, context) -> float:
        """Override to return the placement Z offset.
        Default 0 (doors). Windows override to props.window_height_from_floor."""
        return 0.0

    def update_position_for_width_change(self):
        """Recalculate X position after width change when offset from right."""
        pass

    def on_typed_value_changed(self):
        """Update preview as user types."""
        if not self.typed_value:
            return

        parsed = self.parse_typed_distance()
        if parsed is None:
            return

        obj = self.get_placed_object()
        if not obj:
            return

        if self.typing_target == hb_placement.TypingTarget.OFFSET_X:
            self.placement_x = parsed
            obj.location.x = parsed

        elif self.typing_target == hb_placement.TypingTarget.OFFSET_RIGHT:
            if self.selected_wall:
                obj_width = self.get_placed_object_width()
                self.placement_x = self.wall_length - parsed - obj_width
                obj.location.x = self.placement_x

        elif self.typing_target == hb_placement.TypingTarget.WIDTH:
            self.set_placed_object_width(_leaf_to_hole(self.OPENING_KIND, 'X', parsed))

        elif self.typing_target == hb_placement.TypingTarget.HEIGHT:
            self.set_placed_object_height(_leaf_to_hole(self.OPENING_KIND, 'Z', parsed))

        # Refresh dimensions after value change
        self.refresh_placement_dimensions()

    def refresh_placement_dimensions(self):
        """Override in subclass to refresh dimensions after typing changes."""
        pass

    def get_offset_display(self, context) -> str:
        """Get formatted offset string showing distance from appropriate edge."""
        unit_settings = context.scene.unit_settings
        obj_width = self.get_placed_object_width()

        if self.offset_from_right:
            offset_from_right = self.wall_length - self.placement_x - obj_width
            return tr("Offset (→): {}").format(units.unit_to_string(unit_settings, offset_from_right))
        else:
            return tr("Offset (←): {}").format(units.unit_to_string(unit_settings, self.placement_x))

    def cut_wall(self, wall_obj, cutting_obj):
        """Add a boolean modifier to the wall to cut a hole for the door/window."""
        return cut_wall(wall_obj, cutting_obj)

    def find_nearest_wall_to_cursor(self, threshold=0.3):
        """Find the closest wall to the current hit location in 2D plan-view
        distance. Used as a fallback when the raycast misses a wall directly,
        which gives placement a softer "snap zone" around each wall and
        eliminates jitter at the wall's edge.

        Returns the wall BP object or None.
        """
        self.get_placed_object()
        return parede_mais_proxima_xy(bpy.context, self.hit_location, threshold)

    # ========== Two-Point Width Mode (D key) ==========

    def init_two_point_state(self):
        """Initialize two-point width mode state. Call from execute()."""
        self.define_width_mode = False
        self.width_start_set = False
        self.width_start_x = 0.0
        self.width_start_wall = None
        self.width_start_gap = (0.0, 0.0)
        self.last_width_direction = 1
        self.width_locked_in_phase2 = False

    def two_point_in_phase1(self) -> bool:
        return self.define_width_mode and not self.width_start_set

    def two_point_in_phase2(self) -> bool:
        return self.define_width_mode and self.width_start_set

    def update_two_point_phase2_position(self, context):
        """Position the placed object using a captured start point + cursor/typed end."""
        if not self.selected_wall:
            return
        placed = self.get_placed_object()
        if placed is None:
            return

        wall = hb_types.GeoNodeWall(self.selected_wall)
        self.wall_length = wall.get_input('Length')
        wall_thickness = wall.get_input('Thickness')
        obj_height = self.get_placed_object_height()
        z_offset = self.get_two_point_z_offset(context)

        # Cursor in wall-local X
        world_loc = Vector(self.hit_location)
        local_loc = self.selected_wall.matrix_world.inverted() @ world_loc
        cursor_x = local_loc.x

        # Direction follows cursor relative to start
        delta = cursor_x - self.width_start_x
        if abs(delta) > 0.001:
            self.last_width_direction = 1 if delta > 0 else -1

        # Width: cursor-driven unless typed value locked it
        if self.width_locked_in_phase2:
            width = self.get_placed_object_width()
        else:
            width = abs(delta)
            width = hb_snap.snap_value_to_grid(width)
            if width < 0.001:
                width = 0.001
            self.set_placed_object_width(width)

        gap_start, gap_end = self.width_start_gap
        max_width = max(0.0, gap_end - gap_start)
        if width > max_width:
            width = max_width
            self.set_placed_object_width(width)

        if self.last_width_direction > 0:
            snap_x = self.width_start_x
        else:
            snap_x = self.width_start_x - width
        snap_x = max(gap_start, min(snap_x, gap_end - width))

        self.placement_x = snap_x
        self.gap_left_boundary = gap_start
        self.gap_right_boundary = gap_end

        placed.parent = self.selected_wall
        placed.location.x = snap_x
        placed.location.y = 0
        placed.location.z = z_offset
        placed.rotation_euler = (0, 0, 0)
        self.set_placed_object_depth(wall_thickness)

        self.update_placement_dimensions(
            context, width, obj_height, wall_thickness, z_offset)

    def update_two_point_phase1_dimensions(self, context):
        """Show gap-relative offset dims at the cursor while picking the start point.
        The placed object itself stays hidden — caller is responsible for that."""
        placed = self.get_placed_object()
        if not self.selected_wall or placed is None:
            self.hide_placement_dimensions()
            return

        wall = hb_types.GeoNodeWall(self.selected_wall)
        self.wall_length = wall.get_input('Length')
        wall_thickness = wall.get_input('Thickness')
        obj_height = self.get_placed_object_height()
        z_offset = self.get_two_point_z_offset(context)

        world_loc = Vector(self.hit_location)
        local_loc = self.selected_wall.matrix_world.inverted() @ world_loc
        cursor_x = hb_snap.snap_value_to_grid(local_loc.x)

        gap_start, gap_end, _ = self.find_placement_gap(
            self.selected_wall, cursor_x, 0.0, exclude_obj=placed,
            object_z_start=z_offset, object_height=obj_height)
        cursor_x = max(gap_start, min(cursor_x, gap_end))

        self.placement_x = cursor_x
        self.gap_left_boundary = gap_start
        self.gap_right_boundary = gap_end

        # Reuse update_placement_dimensions to mark dims visible, then set
        # the hide-total-width flag so the GPU draw handler skips the total
        # width segment (we only want left/right offsets in phase 1).
        self.update_placement_dimensions(
            context, 0.0, obj_height, wall_thickness, z_offset)
        self._hide_total_width_dim = True

    def handle_two_point_phase1_click(self) -> bool:
        """Capture the start point on a left click in phase 1.
        Returns True if the click was consumed (caller should not place)."""
        if not self.two_point_in_phase1():
            return False
        if not self.selected_wall:
            return False
        placed = self.get_placed_object()
        if placed is None:
            return False
        world_loc = Vector(self.hit_location)
        local_loc = self.selected_wall.matrix_world.inverted() @ world_loc
        start_x = hb_snap.snap_value_to_grid(local_loc.x)
        obj_height = self.get_placed_object_height()
        z_offset = self.get_two_point_z_offset(bpy.context)
        gap_start, gap_end, _ = self.find_placement_gap(
            self.selected_wall, start_x, 0.0, exclude_obj=placed,
            object_z_start=z_offset, object_height=obj_height)
        start_x = max(gap_start, min(start_x, gap_end))
        self.width_start_x = start_x
        self.width_start_wall = self.selected_wall
        self.width_start_gap = (gap_start, gap_end)
        self.width_start_set = True
        self.width_locked_in_phase2 = False
        self.last_width_direction = 1
        return True

    def handle_two_point_rmb_undo(self, event) -> bool:
        """Right-click in phase 2 = soft undo (re-pick start). Returns True if handled."""
        if (event.type == 'RIGHTMOUSE' and event.value == 'PRESS'
                and self.two_point_in_phase2()):
            self.width_start_set = False
            self.width_start_wall = None
            self.width_locked_in_phase2 = False
            return True
        return False

    def handle_two_point_d_key(self, event) -> bool:
        """D key toggles two-point width mode. Returns True if handled."""
        if event.type == 'D' and event.value == 'PRESS':
            if self.placement_state != hb_placement.PlacementState.TYPING:
                self.define_width_mode = not self.define_width_mode
                if not self.define_width_mode:
                    self.width_start_set = False
                    self.width_start_wall = None
                    self.width_locked_in_phase2 = False
                return True
        return False

    def maybe_lock_typed_width(self, was_typing_width: bool):
        """Call after handle_typing_event consumed an event. If the user just
        finished typing a WIDTH value while in phase 2, lock the width so the
        cursor only controls direction, not magnitude."""
        if (was_typing_width
                and self.placement_state != hb_placement.PlacementState.TYPING
                and self.two_point_in_phase2()):
            self.width_locked_in_phase2 = True

    # ========== End Two-Point Width Mode ==========


def medidas_iniciais(props, width_prop, height_prop, z_prop):
    """(largura_mm, altura_mm, altura_do_chão_mm) do padrão da cena, para o diálogo abrir preenchido.

    A porta nasce a 0 mm do chão e a janela a `window_height_from_floor` (900 mm). Devolve `-1.0` na altura do chão
    quando o tipo não tem afastamento (porta é sempre no piso).
    """
    largura = round(float(getattr(props, width_prop, 0.0) or 0.0) * 1000.0, 1) if width_prop else 0.0
    altura = round(float(getattr(props, height_prop, 0.0) or 0.0) * 1000.0, 1) if height_prop else 0.0
    chao = round(float(getattr(props, z_prop, 0.0) or 0.0) * 1000.0, 1) if z_prop else 0.0
    return largura, altura, chao


def aplicar_medidas(props, width_prop, height_prop, z_prop, largura_mm, altura_mm, chao_mm):
    """Leva as medidas digitadas no diálogo (mm) para as medidas da cena; devolve o que mudou.

    Valor `<= 0` em largura/altura e `-1` na altura do chão mantêm o padrão (é o caso de quem chama o operador por
    `EXEC_DEFAULT`, sem passar pelo diálogo).
    """
    mudou = {}
    if largura_mm and largura_mm > 0.0 and width_prop and hasattr(props, width_prop):
        props_antes = getattr(props, width_prop)
        setattr(props, width_prop, float(largura_mm) / 1000.0)
        mudou['largura'] = (props_antes, getattr(props, width_prop))
    if altura_mm and altura_mm > 0.0 and height_prop and hasattr(props, height_prop):
        antes = getattr(props, height_prop)
        setattr(props, height_prop, float(altura_mm) / 1000.0)
        mudou['altura'] = (antes, getattr(props, height_prop))
    if chao_mm is not None and chao_mm >= 0.0 and z_prop and hasattr(props, z_prop):
        antes = getattr(props, z_prop)
        setattr(props, z_prop, float(chao_mm) / 1000.0)
        mudou['chao'] = (antes, getattr(props, z_prop))
    return mudou


class _PlaceWallObjectBase(bpy.types.Operator, WallObjectPlacementMixin):
    """Base class for door/window placement operators.

    Not registered. Subclasses configure per-type behavior via class
    attributes; the base class implements the entire modal flow.
    """
    bl_options = {'UNDO'}

    # ===== Per-type configuration (override in subclasses) =====
    OBJECT_NAME = "Object"           # passed to GeoNodeCage.create()
    OPENING_KIND = 'DOOR'            # feature 010: 'DOOR' / 'DOUBLE_DOOR' / 'OPEN_DOOR' / 'WINDOW'
    OBJECT_LABEL = N_("object")          # human label for headers/messages
    BP_FLAG = ""                     # 'IS_ENTRY_DOOR_BP' / 'IS_WINDOW_BP'
    MENU_ID = ""                     # menu shown when clicking the placed object
    WIDTH_PROP_NAME = ""             # 'door_single_width' / 'window_width' / etc.
    HEIGHT_PROP_NAME = ""            # 'door_height' / 'window_height'
    Z_OFFSET_PROP_NAME = None        # None = floor-anchored, else home_builder prop name
    TEXT_KIND = "DOOR"               # GeoNodeText kind: 'DOOR' or 'WINDOW'
    TEXT_NAME = "Object Text"        # GeoNodeText object name
    HAS_SWING = False                # True for single/double door
    SWING_LIST = None                # SINGLE_DOOR_SWINGS / DOUBLE_DOOR_SWINGS / None
    INITIAL_SWING_INPUTS = None      # dict of initial inputs to set on the swing object
    RESET_Z_WHEN_FREE = True         # set z=0 when off-wall (False for window)

    # ===== Diálogo antes do OK (largura, altura e altura do chão) =====
    largura_mm: bpy.props.FloatProperty(name="Largura (mm)", default=0.0, min=0.0, soft_max=6000.0)  # type: ignore
    altura_mm: bpy.props.FloatProperty(name="Altura (mm)", default=0.0, min=0.0, soft_max=3000.0)  # type: ignore
    altura_do_chao_mm: bpy.props.FloatProperty(name="Altura do chão (mm)", default=-1.0, soft_min=0.0,
                                               soft_max=3000.0,
                                               description="0 para a porta no piso; a janela abre em 900 mm")  # type: ignore

    def medidas_do_tipo(self, context):
        """(largura, altura, altura do chão) em mm do padrão da cena, para abrir o diálogo preenchido."""
        return medidas_iniciais(context.scene.home_builder, self.WIDTH_PROP_NAME, self.HEIGHT_PROP_NAME,
                                self.Z_OFFSET_PROP_NAME)

    def invoke(self, context, event):
        largura, altura, chao = self.medidas_do_tipo(context)
        self.largura_mm = self.largura_mm or largura
        self.altura_mm = self.altura_mm or altura
        if self.altura_do_chao_mm < 0.0:
            self.altura_do_chao_mm = chao
        return context.window_manager.invoke_props_dialog(self, width=340)

    def draw(self, context):
        coluna = self.layout.column(align=True)
        coluna.label(text=tr("Medidas da {}").format(tr(self.OBJECT_LABEL)), icon='FULLSCREEN_ENTER')
        coluna.prop(self, 'largura_mm', text="Largura (mm)")
        coluna.prop(self, 'altura_mm', text="Altura (mm)")
        if self.Z_OFFSET_PROP_NAME:
            coluna.prop(self, 'altura_do_chao_mm', text="Altura do chão (mm)")
        else:
            coluna.label(text=tr("Porta no piso: 0 mm do chão"), icon='ANCHOR_BOTTOM')
        coluna.separator()
        coluna.label(text=tr("Depois: clique na parede para fixar, clique de novo para abrir o vão"), icon='INFO')

    # ===== Abstract method implementations (mixin protocol) =====

    def get_placed_object(self):
        return self.placed_obj.obj if self.placed_obj else None

    def get_placed_object_width(self) -> float:
        if self.placed_obj:
            return self.placed_obj.get_input('Dim X')
        return 0.0

    def set_placed_object_width(self, width: float):
        if self.placed_obj:
            self.placed_obj.set_input('Dim X', width)

    def get_placed_object_height(self) -> float:
        if self.placed_obj:
            return self.placed_obj.get_input('Dim Z')
        return 0.0

    def set_placed_object_height(self, height: float):
        if self.placed_obj:
            self.placed_obj.set_input('Dim Z', height)

    def set_placed_object_depth(self, depth: float):
        if self.placed_obj:
            self.placed_obj.set_input('Dim Y', depth)

    def get_two_point_z_offset(self, context) -> float:
        if self.Z_OFFSET_PROP_NAME:
            return getattr(context.scene.home_builder, self.Z_OFFSET_PROP_NAME)
        return 0.0

    # ===== Door swing (no-ops if HAS_SWING is False) =====

    def apply_door_swing_type(self):
        if not self.HAS_SWING or not self.swing_obj:
            return
        swing_label, inputs = self.SWING_LIST[self.door_swing_index]
        for input_name, value in inputs.items():
            if input_name == 'Swing Inside' and getattr(self, '_back_face', False):
                value = not value             # região na face de trás: abre para essa face (011 RN-11)
            self.swing_obj.set_input(input_name, value)

    def cycle_door_swing(self, direction: int):
        if not self.HAS_SWING:
            return
        self.door_swing_index = (self.door_swing_index + direction) % len(self.SWING_LIST)
        self.apply_door_swing_type()

    # ===== Overlay do preview: furo, cotas clicáveis e botão Inserir =====

    def _iniciar_overlay(self):
        """Liga o desenho do furo, das cotas e do botão Inserir (2D, por cima da viewport)."""
        import bpy  # type: ignore
        self._zonas = {}
        self._overlay = bpy.types.SpaceView3D.draw_handler_add(self._desenhar_overlay, (), 'WINDOW',
                                                              'POST_PIXEL')

    def _parar_overlay(self):
        import bpy  # type: ignore
        if getattr(self, '_overlay', None) is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(self._overlay, 'WINDOW')
            except (ValueError, RuntimeError):
                pass
        self._overlay = None
        self._zonas = {}

    def _pontos_do_vao(self, context):
        """(início da parede, fim da parede, aresta esquerda e direita do vão) em 2D da região."""
        from bpy_extras import view3d_utils  # type: ignore
        from mathutils import Vector  # type: ignore
        parede, obj = getattr(self, 'selected_wall', None), self.get_placed_object() if self.placed_obj else None
        if parede is None or obj is None:
            return None
        regiao = context.region
        if regiao is None or context.region_data is None:
            return None
        comprimento = float(self.wall_length or 0.0)
        largura = float(self.get_placed_object_width() or 0.0)
        altura = float(self.get_placed_object_height() or 0.0)
        meio_z = float(obj.location.z) + altura / 2.0
        esquerda_x = float(obj.location.x) - largura / 2.0
        direita_x = float(obj.location.x) + largura / 2.0

        def projetar(x, z=meio_z):
            ponto = parede.matrix_world @ Vector((x, 0.0, z))
            return view3d_utils.location_3d_to_region_2d(regiao, context.region_data, ponto)

        inicio, fim = projetar(0.0), projetar(comprimento)
        esquerda, direita = projetar(esquerda_x), projetar(direita_x)
        if None in (inicio, fim, esquerda, direita):
            return None
        return {'inicio': inicio, 'fim': fim, 'esquerda': esquerda, 'direita': direita,
                'vao_esq': esquerda_x, 'vao_dir': direita_x, 'parede': comprimento, 'largura': largura,
                'z0': float(obj.location.z), 'z1': float(obj.location.z) + altura}

    def _desenhar_overlay(self):
        """Desenha o furo (retângulo), as duas cotas até as extremidades e o botão Inserir; guarda as zonas de clique."""
        try:
            import blf  # type: ignore
            import bpy  # type: ignore
            import gpu  # type: ignore
            from gpu_extras.batch import batch_for_shader  # type: ignore
            contexto = bpy.context
            dados = self._pontos_do_vao(contexto)
            if dados is None:
                return
            shader = gpu.shader.from_builtin('UNIFORM_COLOR')
            shader.bind()
            # Furo: retângulo entre as arestas esquerda e direita, no meio da parede
            altura_tela = max(24.0, min(90.0, abs(dados['direita'].y - dados['esquerda'].y) or 40.0))
            esq, dir_ = dados['esquerda'], dados['direita']
            cantos = [(esq.x, esq.y - 46.0), (dir_.x, dir_.y - 46.0), (dir_.x, dir_.y - 46.0 - altura_tela),
                      (esq.x, esq.y - 46.0 - altura_tela)]
            gpu.state.blend_set('ALPHA')
            gpu.state.line_width_set(1.6)
            shader.uniform_float('color', (1.0, 0.55, 0.1, 0.95))
            batch_for_shader(shader, 'LINE_LOOP', {'pos': [canto for canto in cantos]}).draw(shader)
            gpu.state.line_width_set(1.0)
            blf.size(0, 12)
            # Cotas: da extremidade da parede até a aresta do vão
            zonas = {}
            for nome, referencia, valor in (('COTA_ESQ', dados['inicio'], dados['vao_esq']),
                                            ('COTA_DIR', dados['fim'], dados['parede'] - dados['vao_dir'])):
                meio = ((referencia.x + (esq.x if nome == 'COTA_ESQ' else dir_.x)) / 2.0,
                        referencia.y - 30.0)
                texto = f"{valor * 1000.0:.0f}"
                blf.color(0, 0.95, 0.75, 0.25, 1.0)
                blf.position(0, meio[0] - 8.0, meio[1], 0.0)
                blf.draw(0, texto)
                zonas[nome] = (meio[0] - 14.0, meio[1] - 6.0, meio[0] + 44.0, meio[1] + 16.0)
            # Botão Inserir, abaixo do furo
            base_y = min(ponto[1] for ponto in cantos) - 26.0
            botao = (esq.x, base_y - 18.0, esq.x + 74.0, base_y + 4.0)
            shader.uniform_float('color', (0.20, 0.62, 0.86, 0.85))
            batch_for_shader(shader, 'TRI_FAN', {'pos': [(botao[0], botao[1]), (botao[2], botao[1]),
                                                         (botao[2], botao[3]), (botao[0], botao[3])]}).draw(shader)
            blf.color(0, 1.0, 1.0, 1.0, 1.0)
            blf.position(0, botao[0] + 10.0, botao[1] + 6.0, 0.0)
            blf.draw(0, "Inserir")
            zonas['INSERIR'] = botao
            gpu.state.blend_set('NONE')
            self._zonas = zonas
        except Exception:
            return

    def _zona_no_ponto(self, x, y):
        """'COTA_ESQ', 'COTA_DIR', 'INSERIR' ou None para o ponto de tela."""
        for nome, (x0, y0, x1, y1) in (getattr(self, '_zonas', None) or {}).items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return nome
        return None

    # ===== Object creation =====

    def create_placed_object(self, context):
        """Create the placed object: cage + text + optional swing annotation."""
        props = context.scene.home_builder
        hb_wm = bpy.context.window_manager.home_builder
        add_on_prefs = hb_wm.get_user_preferences(bpy.context)

        self.placed_obj = hb_types.GeoNodeCage()
        self.placed_obj.create(self.OBJECT_NAME)
        if self.BP_FLAG:
            self.placed_obj.obj[self.BP_FLAG] = True
        if self.MENU_ID:
            self.placed_obj.obj['MENU_ID'] = self.MENU_ID
        self.placed_obj.set_input('Dim X', _leaf_to_hole(self.OPENING_KIND, 'X', getattr(props, self.WIDTH_PROP_NAME)))
        self.placed_obj.set_input('Dim Y', props.wall_thickness)
        self.placed_obj.set_input('Dim Z', _leaf_to_hole(self.OPENING_KIND, 'Z', getattr(props, self.HEIGHT_PROP_NAME)))
        self.placed_obj.obj.btm_opening_real.kind = self.OPENING_KIND
        self.placed_obj.obj.color = add_on_prefs.door_window_color
        if props.show_entry_door_and_window_cages:
            self.placed_obj.obj.display_type = 'TEXTURED'
            self.placed_obj.obj.show_in_front = True
        else:
            self.placed_obj.obj.display_type = 'WIRE'

        dim_x = self.placed_obj.var_input('Dim X', 'dim_x')
        dim_y = self.placed_obj.var_input('Dim Y', 'dim_y')
        dim_z = self.placed_obj.var_input('Dim Z', 'dim_z')

        # Optional swing annotation (door subclasses only)
        self.swing_obj = None
        if self.HAS_SWING:
            self.swing_obj = hb_types.GeoNodeDoorSwing()
            self.swing_obj.create('Door Swing Annotation')
            self.swing_obj.obj.parent = self.placed_obj.obj
            self.swing_obj.driver_input("Dim X", 'dim_x', [dim_x])
            self.swing_obj.driver_input("Dim Y", 'dim_y', [dim_y])
            if self.INITIAL_SWING_INPUTS:
                for k, v in self.INITIAL_SWING_INPUTS.items():
                    self.swing_obj.set_input(k, v)

        # Text annotation
        text = GeoNodeText()
        text.create(self.TEXT_NAME, self.TEXT_KIND, props.annotation_text_size)
        text.obj.parent = self.placed_obj.obj
        text.obj.rotation_euler.x = math.radians(90)
        text.driver_location("x", 'dim_x/2', [dim_x])
        text.driver_location("y", 'dim_y/2', [dim_y])
        text.driver_location("z", 'dim_z/2', [dim_z])
        text.set_alignment('CENTER', 'CENTER')

        self.register_placement_object(self.placed_obj.obj)
        self.create_placement_dimensions()

    # ===== Position helpers =====

    def set_position_on_wall(self):
        if not self.selected_wall or not self.placed_obj:
            return

        # Two-point width mode, phase 2: anchored to a captured start point
        if self.two_point_in_phase2() and self.width_start_wall is not None:
            if self.width_start_wall.name in bpy.data.objects:
                self.selected_wall = self.width_start_wall
                self.update_two_point_phase2_position(bpy.context)
                return
            self.width_start_set = False
            self.width_start_wall = None
            self.width_locked_in_phase2 = False

        wall = hb_types.GeoNodeWall(self.selected_wall)
        self.wall_length = wall.get_input('Length')
        wall_thickness = wall.get_input('Thickness')
        obj_width = self.get_placed_object_width()
        obj_height = self.get_placed_object_height()
        z_offset = self.get_two_point_z_offset(bpy.context)

        world_loc = Vector(self.hit_location)
        local_loc = self.selected_wall.matrix_world.inverted() @ world_loc
        cursor_x = local_loc.x

        gap_start, gap_end, snap_x = self.find_placement_gap(
            self.selected_wall, cursor_x, obj_width,
            exclude_obj=self.placed_obj.obj,
            object_z_start=z_offset, object_height=obj_height
        )
        self.gap_left_boundary = gap_start
        self.gap_right_boundary = gap_end

        snap_x = hb_snap.snap_value_to_grid(snap_x)
        snap_x = max(0, min(snap_x, self.wall_length - obj_width))
        self.placement_x = snap_x

        self.placed_obj.obj.parent = self.selected_wall
        self.placed_obj.obj.location.x = snap_x
        self.placed_obj.obj.location.y = 0
        self.placed_obj.obj.location.z = z_offset
        self.placed_obj.obj.rotation_euler = (0, 0, 0)
        self.placed_obj.set_input("Dim Y", wall_thickness)

        self.update_placement_dimensions(
            bpy.context, obj_width, obj_height, wall_thickness, z_offset)

    def set_position_free(self):
        if self.placed_obj and self.hit_location:
            self.placed_obj.obj.parent = None
            self.placed_obj.obj.location = hb_snap.snap_vector_to_grid(Vector(self.hit_location))
            if self.RESET_Z_WHEN_FREE:
                self.placed_obj.obj.location.z = 0
        self.hide_placement_dimensions()

    def refresh_placement_dimensions(self):
        if self.selected_wall and self.placed_obj:
            wall = hb_types.GeoNodeWall(self.selected_wall)
            wall_thickness = wall.get_input('Thickness')
            obj_width = self.get_placed_object_width()
            obj_height = self.get_placed_object_height()
            z_offset = self.get_two_point_z_offset(bpy.context)
            self.update_placement_dimensions(
                bpy.context, obj_width, obj_height, wall_thickness, z_offset)

    # ===== Header text =====

    def update_header(self, context):
        mode_tag = " [2-Point]" if self.define_width_mode else ""
        swing_label = ""
        if self.HAS_SWING and self.SWING_LIST:
            swing_label = self.SWING_LIST[self.door_swing_index][0]
        swing_text = tr(" | Swing: {}").format(tr(swing_label)) if swing_label else ""
        swing_keys = " | \u2191/\u2193 swing" if self.HAS_SWING else ""
        label = tr(self.OBJECT_LABEL)

        if self.placement_state == hb_placement.PlacementState.TYPING:
            target_name = {
                hb_placement.TypingTarget.OFFSET_X: "Offset (\u2190)",
                hb_placement.TypingTarget.OFFSET_RIGHT: "Offset (\u2192)",
                hb_placement.TypingTarget.WIDTH: "Width",
                hb_placement.TypingTarget.HEIGHT: "Height",
            }.get(self.typing_target, "Value")
            text = tr("{}: {}_{} | Enter to confirm | W width | H height | Esc cancel{}").format(target_name, self.typed_value, swing_text, mode_tag)
        elif self.two_point_in_phase2():
            width_str = units.unit_to_string(context.scene.unit_settings, self.get_placed_object_width())
            lock_hint = " [W locked]" if self.width_locked_in_phase2 else ""
            text = tr("{} Click end point | Width: {}{}{} | W: type width | Right-click: re-pick start | D: exit 2-point | Esc cancel").format(mode_tag, width_str, lock_hint, swing_text)
        elif self.two_point_in_phase1():
            text = tr("{} Click start point on wall{} | W: type width | D: exit 2-point | Esc cancel").format(mode_tag, swing_text)
        elif self.selected_wall:
            offset_str = self.get_offset_display(context)
            width_str = units.unit_to_string(context.scene.unit_settings, self.get_placed_object_width())
            passo = (tr("Enter/clique: aplicar") if self.position_locked
                     else tr("Clique: fixar | Enter aplica"))
            text = tr("{} | Width: {}{}{} | \u2190/\u2192 offset | W width | {} | Esc cancel").format(
                offset_str, width_str, swing_text, swing_keys, passo)
        else:
            text = tr("Move over a wall to place {}{} | D: 2-point width | Esc to cancel").format(label, swing_keys)

        hb_placement.draw_header_text(context, text)

    # ===== Operator lifecycle =====

    def execute(self, context):
        # As medidas digitadas no diálogo entram nas medidas da cena antes de criar o preview.
        aplicar_medidas(context.scene.home_builder, self.WIDTH_PROP_NAME, self.HEIGHT_PROP_NAME,
                        self.Z_OFFSET_PROP_NAME, self.largura_mm, self.altura_mm, self.altura_do_chao_mm)
        self.init_placement(context)

        self.placed_obj = None
        self.swing_obj = None
        self.door_swing_index = 0
        self.selected_wall = None
        self.wall_length = 0
        self.placement_x = 0
        self.offset_from_right = False
        self.position_locked = False

        self.init_two_point_state()

        self.create_placed_object(context)
        self.in_region = self.place_in_region(context)

        context.window_manager.modal_handler_add(self)
        self._iniciar_overlay()            # furo, cotas clicáveis e botão Inserir
        return {'RUNNING_MODAL'}

    # ===== Região marcada na parede (feature 011, T019; D-12, RN-11, RN-12) =====

    def place_in_region(self, context):
        """Com uma região marcada (`caffmob.wall_region`), põe o vão nela com as medidas exatas; False = modo de hoje."""
        from ..openings import region_core, region_props
        region, wall = region_props.region_wall(context)
        if region is None:
            return False
        candidate = hb_types.GeoNodeWall(wall)
        if not candidate.has_modifier():
            return False
        others = []
        for child in wall.children:
            if child is not self.placed_obj.obj and (child.get('IS_ENTRY_DOOR_BP') or child.get('IS_WINDOW_BP')):
                cage = hb_types.GeoNodeCage(child)
                x, z = child.location.x, child.location.z
                others.append((x, x + cage.get_input('Dim X'), z, z + cage.get_input('Dim Z')))
        fit = region_core.fit(region.x0, region.x1, region.z0, region.z1, candidate.get_input('Length'),
                              candidate.get_input('Height'), self.OPENING_KIND, others)
        if not fit.ok:
            self.report({'WARNING'}, tr("{}: a inserção segue presa ao cursor").format(
                tr(region_core.REASONS[fit.reason])))
            return False
        thickness = candidate.get_input('Thickness')
        _set_back_face(self, region.side == 'BACK')
        obj = self.placed_obj.obj
        obj.parent = wall
        obj.location = (fit.x, 0.0, fit.sill)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        self.placed_obj.set_input('Dim X', fit.width)
        self.placed_obj.set_input('Dim Y', thickness)
        self.placed_obj.set_input('Dim Z', fit.height)
        self.selected_wall = wall
        self.wall_length = candidate.get_input('Length')
        self.placement_x = fit.x
        self.update_placement_dimensions(context, fit.width, fit.height, thickness, fit.sill)
        unit = context.scene.unit_settings
        hb_placement.draw_header_text(context, tr("Na região: {} × {} | Enter ou clique: confirmar | Esc: cancelar").format(
            units.unit_to_string(unit, fit.width), units.unit_to_string(unit, fit.height)))
        return True

    def confirm_placement(self, context):
        self._parar_overlay()                # o overlay do preview sai antes de abrir o vão
        if self.placed_obj.obj in self.placement_objects:
            self.placement_objects.remove(self.placed_obj.obj)
        self.delete_placement_dimensions()
        self.cut_wall(self.selected_wall, self.placed_obj.obj)
        if getattr(self, 'ONLY_HOLE', False):
            # Abertura só do vão: o furo já está aberto pelo corte; nenhuma esquadria é montada.
            self.placed_obj.obj['btm_so_vao'] = True
        else:
            _sync_opening(context, self.placed_obj.obj)          # porta/janela real (feature 010)
        hb_placement.clear_header_text(context)
        context.window.cursor_set('DEFAULT')
        return {'FINISHED'}

    def modal_in_region(self, context, event):
        if event.value == 'PRESS' and event.type in {'RET', 'NUMPAD_ENTER', 'LEFTMOUSE'}:
            from ..openings import region_props
            region_props.clear(context)
            return self.confirm_placement(context)
        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            self.delete_placement_dimensions()
            self.cancel_placement(context)                   # a região continua marcada
            hb_placement.clear_header_text(context)
            return {'CANCELLED'}
        if hb_snap.event_is_pass_through(event):
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        context.window.cursor_set('CROSSHAIR')

        if event.type == "INBETWEEN_MOUSEMOVE":
            return {'RUNNING_MODAL'}

        # Up/Down arrow - cycle door swing type (only if HAS_SWING)
        if self.HAS_SWING and event.type in {'UP_ARROW', 'DOWN_ARROW'} and event.value == 'PRESS':
            direction = 1 if event.type == 'UP_ARROW' else -1
            self.cycle_door_swing(direction)
            if not self.in_region:
                self.update_header(context)
            return {'RUNNING_MODAL'}

        if self.in_region:
            return self.modal_in_region(context, event)

        # Let mixin handle typing events first; detect finish-of-WIDTH-typing
        # to lock the typed width during two-point phase 2.
        was_typing_width = (
            self.placement_state == hb_placement.PlacementState.TYPING
            and self.typing_target == hb_placement.TypingTarget.WIDTH
        )
        if self.handle_typing_event(event):
            self.maybe_lock_typed_width(was_typing_width)
            self.update_header(context)
            return {'RUNNING_MODAL'}

        # Update snap (hide placed object during raycast)
        self.placed_obj.obj.hide_set(True)
        self.update_snap(context, event)
        self.placed_obj.obj.hide_set(False)

        # Check if we're over a wall
        self.selected_wall = None
        if self.hit_object and 'IS_WALL_BP' in self.hit_object:
            # Only accept the wall if its geo node modifier still exists.
            # Applied walls are static meshes and cannot host doors/windows
            # parametrically.
            candidate = hb_types.GeoNodeWall(self.hit_object)
            if candidate.has_modifier():
                self.selected_wall = self.hit_object
                self.wall_length = candidate.get_input('Length')
        else:
            # 2D proximity fallback: if the raycast missed a wall, snap to the
            # nearest wall in plan-view distance. Eliminates jitter at the
            # wall's edge where the raycast may flicker between wall/floor.
            nearby_wall = self.find_nearest_wall_to_cursor()
            if nearby_wall is not None:
                candidate = hb_types.GeoNodeWall(nearby_wall)
                if candidate.has_modifier():
                    self.selected_wall = nearby_wall
                    self.wall_length = candidate.get_input('Length')

        # Two-point phase 2: pin the wall to the captured start wall so the
        # placed object stays anchored even if the cursor wanders off the wall.
        if self.two_point_in_phase2() and self.width_start_wall is not None:
            if self.width_start_wall.name in bpy.data.objects:
                candidate = hb_types.GeoNodeWall(self.width_start_wall)
                if candidate.has_modifier():
                    self.selected_wall = self.width_start_wall
                    self.wall_length = candidate.get_input('Length')

        # Two-point phase 1: hide the object so the user picks a clean start,
        # but still show the gap-relative offset dimensions.
        in_phase1 = self.two_point_in_phase1()
        if in_phase1:
            self.placed_obj.obj.hide_set(True)
            self.update_two_point_phase1_dimensions(context)

        typing_offset = (self.placement_state == hb_placement.PlacementState.TYPING
                         and self.typing_target in (hb_placement.TypingTarget.OFFSET_X,
                                                    hb_placement.TypingTarget.OFFSET_RIGHT))
        if not typing_offset and not self.position_locked and not in_phase1:
            if self.selected_wall:
                self.set_position_on_wall()
            else:
                self.set_position_free()
                self.position_locked = False

        self.update_header(context)

        # Left click - place (or capture start point in two-point phase 1)
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            # Cota clicável e botão Inserir do overlay (antes de fixar/aplicar)
            zona = self._zona_no_ponto(event.mouse_x, event.mouse_y)
            if zona == 'INSERIR':
                return self.confirm_placement(context)
            if zona in {'COTA_ESQ', 'COTA_DIR'}:
                self.offset_from_right = (zona == 'COTA_DIR')
                self.start_typing(hb_placement.TypingTarget.OFFSET_RIGHT if zona == 'COTA_DIR'
                                  else hb_placement.TypingTarget.OFFSET_X)
                self.update_header(context)
                return {'RUNNING_MODAL'}
            if self.selected_wall:
                if self.handle_two_point_phase1_click():
                    return {'RUNNING_MODAL'}
                if not self.position_locked:
                    # 1º clique: fixa a posição do preview na parede (a régua fica parada para digitar a cota)
                    self.position_locked = True
                    self.update_header(context)
                    return {'RUNNING_MODAL'}
                return self.confirm_placement(context)      # 2º clique: abre o vão e insere
            else:
                self.report({'WARNING'}, tr("{} must be placed on a wall").format(tr(self.OBJECT_LABEL).capitalize()))
                return {'RUNNING_MODAL'}

        # Enter também aplica a abertura já fixada (sem esperar o segundo clique)
        if (event.type in {'RET', 'NUMPAD_ENTER'} and event.value == 'PRESS' and self.selected_wall
                and self.placement_state != hb_placement.PlacementState.TYPING):
            if self.position_locked:
                return self.confirm_placement(context)
            self.position_locked = True
            self.update_header(context)
            return {'RUNNING_MODAL'}

        # Right click in two-point phase 2 = soft undo
        if self.handle_two_point_rmb_undo(event):
            self.update_header(context)
            return {'RUNNING_MODAL'}

        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            self._parar_overlay()
            self.delete_placement_dimensions()
            self.cancel_placement(context)
            hb_placement.clear_header_text(context)
            return {'CANCELLED'}
        if self.handle_two_point_d_key(event):
            self.update_header(context)
            return {'RUNNING_MODAL'}

        if hb_snap.event_is_pass_through(event):
            return {'PASS_THROUGH'}

        return {'RUNNING_MODAL'}


class home_builder_doors_windows_OT_place_door(_PlaceWallObjectBase):
    bl_idname = "caffmob_doors_windows.place_door"
    bl_label = "Place Door"
    bl_description = "Place a door on a wall. Arrow keys for offset direction, W for width, Up/Down for swing type, Escape to cancel"

    OBJECT_NAME = "Door"
    OBJECT_LABEL = N_("door")
    BP_FLAG = "IS_ENTRY_DOOR_BP"
    MENU_ID = "HOME_BUILDER_MT_door_commands"
    WIDTH_PROP_NAME = "door_single_width"
    HEIGHT_PROP_NAME = "door_height"
    TEXT_KIND = "DOOR"
    TEXT_NAME = "Door Text"
    HAS_SWING = True
    SWING_LIST = SINGLE_DOOR_SWINGS


class home_builder_doors_windows_OT_place_double_door(_PlaceWallObjectBase):
    bl_idname = "caffmob_doors_windows.place_double_door"
    bl_label = "Place Double Door"
    bl_description = "Place a double door on a wall. Arrow keys for offset direction, W for width, Up/Down for swing type, Escape to cancel"

    OBJECT_NAME = "Double Door"
    OPENING_KIND = 'DOUBLE_DOOR'
    OBJECT_LABEL = N_("double door")
    BP_FLAG = "IS_ENTRY_DOOR_BP"
    MENU_ID = "HOME_BUILDER_MT_door_commands"
    WIDTH_PROP_NAME = "door_double_width"
    HEIGHT_PROP_NAME = "door_height"
    TEXT_KIND = "DOOR"
    TEXT_NAME = "Door Text"
    HAS_SWING = True
    SWING_LIST = DOUBLE_DOOR_SWINGS
    INITIAL_SWING_INPUTS = {'Is Double': True, 'Swing Inside': True}


class home_builder_doors_windows_OT_place_open_door(_PlaceWallObjectBase):
    bl_idname = "caffmob_doors_windows.place_open_door"
    bl_label = "Place Open Door"
    bl_description = "Place an open doorway on a wall. Arrow keys for offset direction, W for width, Escape to cancel"

    OBJECT_NAME = "Open Door"
    OPENING_KIND = 'OPEN_DOOR'
    OBJECT_LABEL = N_("open door")
    BP_FLAG = "IS_ENTRY_DOOR_BP"
    MENU_ID = "HOME_BUILDER_MT_door_commands"
    WIDTH_PROP_NAME = "door_single_width"
    HEIGHT_PROP_NAME = "door_height"
    TEXT_KIND = "DOOR"
    TEXT_NAME = "Door Text"


class home_builder_doors_windows_OT_place_hole(_PlaceWallObjectBase):
    """Abertura só do vão: abre o furo na parede e não monta esquadria nenhuma"""
    bl_idname = "caffmob_doors_windows.place_hole"
    bl_label = "Place Hole"
    bl_description = "Abre só o vão na parede (sem marco): clique para fixar, clique de novo para abrir"

    OBJECT_NAME = "Hole"
    OPENING_KIND = 'OPEN_DOOR'
    OBJECT_LABEL = N_("abertura")
    BP_FLAG = "IS_ENTRY_DOOR_BP"
    MENU_ID = "HOME_BUILDER_MT_door_commands"
    WIDTH_PROP_NAME = "door_single_width"
    HEIGHT_PROP_NAME = "door_height"
    TEXT_KIND = "DOOR"
    TEXT_NAME = "Door Text"
    ONLY_HOLE = True


class home_builder_doors_windows_OT_place_window(_PlaceWallObjectBase):
    bl_idname = "caffmob_doors_windows.place_window"
    bl_label = "Place Window"
    bl_description = "Place a window on a wall. Arrow keys for offset direction, W for width, Escape to cancel"

    OBJECT_NAME = "Window"
    OPENING_KIND = 'WINDOW'
    OBJECT_LABEL = N_("window")
    BP_FLAG = "IS_WINDOW_BP"
    MENU_ID = "HOME_BUILDER_MT_window_commands"
    WIDTH_PROP_NAME = "window_width"
    HEIGHT_PROP_NAME = "window_height"
    Z_OFFSET_PROP_NAME = "window_height_from_floor"
    TEXT_KIND = "WINDOW"
    TEXT_NAME = "Window Text"
    RESET_Z_WHEN_FREE = False


class home_builder_doors_windows_OT_door_prompts(bpy.types.Operator):
    bl_idname = "caffmob_doors_windows.door_prompts"
    bl_label = "Door Prompts"
    bl_description = "Edit door properties"
    bl_options = {'UNDO'}

    door_width: bpy.props.FloatProperty(name="Width", unit='LENGTH', precision=5)  # type: ignore
    door_height: bpy.props.FloatProperty(name="Height", unit='LENGTH', precision=5)  # type: ignore

    door = None

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get('IS_ENTRY_DOOR_BP')

    def _kind(self):
        from ..openings import sync
        return sync.kind_of(self.door.obj)

    def check(self, context):
        # feature 010: largura e altura da folha; a caixa ganha o marco, e a porta real é refeita
        self.door.set_input('Dim X', _leaf_to_hole(self._kind(), 'X', self.door_width))
        self.door.set_input('Dim Z', _leaf_to_hole(self._kind(), 'Z', self.door_height))
        _sync_opening(context, self.door.obj)
        return True

    def invoke(self, context, event):
        self.door = hb_types.GeoNodeCage(context.object)
        self.door_width = _hole_to_leaf(self._kind(), 'X', self.door.get_input('Dim X'))
        self.door_height = _hole_to_leaf(self._kind(), 'Z', self.door.get_input('Dim Z'))
        wm = context.window_manager
        return wm.invoke_props_dialog(self, width=300)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        box = layout.box()

        row = box.row()
        row.label(text="Width:")
        row.prop(self, 'door_width', text="")

        row = box.row()
        row.label(text="Height:")
        row.prop(self, 'door_height', text="")

        row = box.row()
        row.label(text="Location X:")
        row.prop(self.door.obj, 'location', index=0, text="")


class home_builder_doors_windows_OT_window_prompts(bpy.types.Operator):
    bl_idname = "caffmob_doors_windows.window_prompts"
    bl_label = "Window Prompts"
    bl_description = "Edit window properties"
    bl_options = {'UNDO'}

    window_width: bpy.props.FloatProperty(name="Width", unit='LENGTH', precision=5)  # type: ignore
    window_height: bpy.props.FloatProperty(name="Height", unit='LENGTH', precision=5)  # type: ignore
    height_from_floor: bpy.props.FloatProperty(name="Height From Floor", unit='LENGTH', precision=5)  # type: ignore

    window = None

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get('IS_WINDOW_BP')

    def check(self, context):
        self.window.set_input('Dim X', self.window_width)
        self.window.set_input('Dim Z', self.window_height)
        self.window.obj.location.z = self.height_from_floor
        _sync_opening(context, self.window.obj)              # janela real (feature 010)
        return True

    def invoke(self, context, event):
        self.window = hb_types.GeoNodeCage(context.object)
        self.window_width = self.window.get_input('Dim X')
        self.window_height = self.window.get_input('Dim Z')
        self.height_from_floor = self.window.obj.location.z
        wm = context.window_manager
        return wm.invoke_props_dialog(self, width=300)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        box = layout.box()

        row = box.row()
        row.label(text="Width:")
        row.prop(self, 'window_width', text="")

        row = box.row()
        row.label(text="Height:")
        row.prop(self, 'window_height', text="")

        row = box.row()
        row.label(text="Height From Floor:")
        row.prop(self, 'height_from_floor', text="")

        row = box.row()
        row.label(text="Location X:")
        row.prop(self.window.obj, 'location', index=0, text="")


class home_builder_doors_windows_OT_flip_door_swing(bpy.types.Operator):
    bl_idname = "caffmob_doors_windows.flip_door_swing"
    bl_label = "Abrir para o outro lado"
    bl_description = "Troca o lado da parede para onde a porta abre"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        from ..openings.ops import door_of
        return door_of(context.active_object) is not None

    def execute(self, context):
        from ..openings.ops import door_of
        from ..openings import sync
        door_obj = door_of(context.active_object)
        door_swing = hb_types.GeoNodeObject(sync._swing(door_obj)[0])
        door_swing.set_input('Swing Inside', not bool(door_swing.get_input('Swing Inside')))
        _sync_opening(context, door_obj)
        door_obj.select_set(True)
        context.view_layer.objects.active = door_obj
        return {'FINISHED'}


class home_builder_doors_windows_OT_flip_door_hand(bpy.types.Operator):
    bl_idname = "caffmob_doors_windows.flip_door_hand"
    bl_label = "Trocar dobradiça"
    bl_description = "Troca a dobradiça entre esquerda e direita"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        from ..openings.ops import door_of
        return door_of(context.active_object) is not None

    def execute(self, context):
        from ..openings.ops import door_of
        from ..openings import sync
        door_obj = door_of(context.active_object)
        door_swing = hb_types.GeoNodeObject(sync._swing(door_obj)[0])
        door_swing.set_input('Is Left', not bool(door_swing.get_input('Is Left')))
        _sync_opening(context, door_obj)
        door_obj.select_set(True)
        context.view_layer.objects.active = door_obj
        return {'FINISHED'}


class home_builder_doors_windows_OT_toggle_double_door(bpy.types.Operator):
    bl_idname = "caffmob_doors_windows.toggle_double_door"
    bl_label = "Toggle Double Door"
    bl_description = "Toggle between single and double door"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get('IS_ENTRY_DOOR_BP')

    def execute(self, context):
        door_obj = context.object
        # Find the door swing child
        for child in door_obj.children:
            if 'Door Swing' in child.name:
                door_swing = hb_types.GeoNodeObject(child)
                try:
                    current = door_swing.get_input('Is Double')
                    door_swing.set_input('Is Double', not current)
                    status = "double" if not current else "single"
                    self.report({'INFO'}, tr("Door set to {}").format(status))
                except Exception:
                    self.report({'WARNING'}, "Could not find Is Double input")
                    break
                # Feature 010 (questions.md, pergunta 24): a porta real acompanha a troca simples ↔ dupla.
                door_obj.btm_opening_real.kind = 'DOOR' if current else 'DOUBLE_DOOR'
                _sync_opening(context, door_obj)
                break
        return {'FINISHED'}


class home_builder_doors_windows_OT_delete_door_window(bpy.types.Operator):
    bl_idname = "caffmob_doors_windows.delete_door_window"
    bl_label = "Delete Door/Window"
    bl_description = "Delete the selected door or window"
    bl_options = {'UNDO'}

    object_type: bpy.props.StringProperty(name="Object Type", default='DOOR')  # type: ignore

    @classmethod
    def poll(cls, context):
        if not context.object:
            return False
        return context.object.get('IS_ENTRY_DOOR_BP') or context.object.get('IS_WINDOW_BP')

    def execute(self, context):
        # Feature 011 (D-06): a porta ou janela sai inteira (marco, folhas, ferragens, peças do OBJ instalado), não só
        # os filhos diretos, e o furo da parede sai junto.
        from ..aggregates.ops_aggregate import delete_components
        delete_components([context.object])

        self.report({'INFO'}, tr("{} deleted").format(self.object_type.title()))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Duplicate (copy-and-place) for placed doors / windows
# ---------------------------------------------------------------------------
# Native Shift-D copies a placed door/window object but never runs cut_wall, so
# the wall is never cut for the copy and it doesn't read as an opening. These
# operators instead clone the SELECTED object's edited state (size, mount
# height, and for doors the swing) onto a fresh object and run the normal
# placement modal -- the user drags the copy into position and the left-click
# drop cuts the wall through the same path as a first-time place.

def _copy_geo_value_inputs(src_geo, dst_geo):
    """Copy every parametric (non-geometry) input from one GeoNode object onto
    another, matched by socket name. Geometry sockets and sockets missing on
    either node group are skipped. Clones a placed door/window's edited state
    onto its duplicate."""
    try:
        src_mod = src_geo.obj.modifiers[src_geo.obj.home_builder.mod_name]
        dst_mod = dst_geo.obj.modifiers[dst_geo.obj.home_builder.mod_name]
    except (KeyError, AttributeError, TypeError):
        return
    if not src_mod.node_group or not dst_mod.node_group:
        return
    src_tree = src_mod.node_group.interface.items_tree
    for item in dst_mod.node_group.interface.items_tree:
        if getattr(item, 'item_type', '') != 'SOCKET':
            continue
        if getattr(item, 'in_out', '') != 'INPUT':
            continue
        if getattr(item, 'socket_type', '') == 'NodeSocketGeometry':
            continue
        if item.name not in src_tree:
            continue
        try:
            dst_geo.set_input(item.name, src_geo.get_input(item.name))
        except Exception:
            pass


def _find_door_swing_child(obj):
    """Return the GeoNodeDoorSwing child of a placed door, or None (open doors
    and windows have none)."""
    for child in obj.children:
        hb = getattr(child, 'home_builder', None)
        if hb and (hb.mod_name or '').startswith('GeoNodeDoorSwing'):
            return child
    return None


class _DuplicateWallObjectBase(_PlaceWallObjectBase):
    """Copy-and-place: seed the placement modal from the SELECTED door/window
    instead of scene defaults, preserving its edited size / swing / mount
    height. Drag, height-aware snapping and cut_wall-on-drop are all inherited
    from the place operator. Not registered; concrete subclasses set
    SOURCE_FLAG and inherit a place operator for the per-type config."""
    SOURCE_FLAG = ""   # BP flag the selected source object must carry

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(context.object.get(cls.SOURCE_FLAG))

    def execute(self, context):
        source = context.object
        self._source = hb_types.GeoNodeCage(source)
        self._source_z = source.location.z
        self._source_has_swing = _find_door_swing_child(source) is not None
        return super().execute(context)

    def create_placed_object(self, context):
        # Match the source's swing presence (open-door copy gets no swing) before
        # the fresh object is built, then clone the source's parametric state.
        self.HAS_SWING = self._source_has_swing
        super().create_placed_object(context)
        _copy_geo_value_inputs(self._source, self.placed_obj)
        source_kind = self._source.obj.btm_opening_real.kind
        if source_kind != 'NONE':
            self.placed_obj.obj.btm_opening_real.kind = source_kind
        if self.HAS_SWING and self.swing_obj is not None:
            src_swing = _find_door_swing_child(self._source.obj)
            if src_swing is not None:
                _copy_geo_value_inputs(
                    hb_types.GeoNodeObject(src_swing), self.swing_obj)

    def get_two_point_z_offset(self, context):
        # Mount the copy at the source's height, not the scene default.
        return getattr(self, '_source_z', 0.0)


# IMPORTANT: these inherit only the NON-registered _DuplicateWallObjectBase and
# repeat the per-type config, rather than subclassing the registered place
# operators. Registering an operator that subclasses an already-registered
# operator breaks the PARENT's execute() RNA binding (it makes place_window /
# place_door silently stop working). Keep the config in sync with the matching
# place operator above.
class home_builder_doors_windows_OT_duplicate_window(_DuplicateWallObjectBase):
    bl_idname = "caffmob_doors_windows.duplicate_window"
    bl_label = "Duplicate Window"
    bl_description = "Duplicate the selected window and place the copy on a wall"

    OBJECT_NAME = "Window"
    OPENING_KIND = 'WINDOW'
    OBJECT_LABEL = N_("window")
    BP_FLAG = "IS_WINDOW_BP"
    MENU_ID = "HOME_BUILDER_MT_window_commands"
    WIDTH_PROP_NAME = "window_width"
    HEIGHT_PROP_NAME = "window_height"
    Z_OFFSET_PROP_NAME = "window_height_from_floor"
    TEXT_KIND = "WINDOW"
    TEXT_NAME = "Window Text"
    RESET_Z_WHEN_FREE = False
    SOURCE_FLAG = "IS_WINDOW_BP"


class home_builder_doors_windows_OT_duplicate_door(_DuplicateWallObjectBase):
    bl_idname = "caffmob_doors_windows.duplicate_door"
    bl_label = "Duplicate Door"
    bl_description = "Duplicate the selected door and place the copy on a wall"

    OBJECT_NAME = "Door"
    OBJECT_LABEL = N_("door")
    BP_FLAG = "IS_ENTRY_DOOR_BP"
    MENU_ID = "HOME_BUILDER_MT_door_commands"
    WIDTH_PROP_NAME = "door_single_width"
    HEIGHT_PROP_NAME = "door_height"
    TEXT_KIND = "DOOR"
    TEXT_NAME = "Door Text"
    HAS_SWING = True
    SWING_LIST = SINGLE_DOOR_SWINGS
    SOURCE_FLAG = "IS_ENTRY_DOOR_BP"



classes = (
    home_builder_doors_windows_OT_place_door,
    home_builder_doors_windows_OT_place_double_door,
    home_builder_doors_windows_OT_place_open_door,
    home_builder_doors_windows_OT_place_hole,
    home_builder_doors_windows_OT_place_window,
    home_builder_doors_windows_OT_duplicate_window,
    home_builder_doors_windows_OT_duplicate_door,
    home_builder_doors_windows_OT_door_prompts,
    home_builder_doors_windows_OT_window_prompts,
    home_builder_doors_windows_OT_flip_door_swing,
    home_builder_doors_windows_OT_flip_door_hand,
    home_builder_doors_windows_OT_toggle_double_door,
    home_builder_doors_windows_OT_delete_door_window,
)

def register():
    for cls in classes:
        reg_cls = (cls if cls.is_registered else getattr(bpy.types, cls.__name__, None))
        if reg_cls:
            try:
                bpy.utils.unregister_class(reg_cls)
            except Exception:
                pass
        try:
            bpy.utils.register_class(cls)
        except Exception:
            pass


def unregister():
    for cls in reversed(classes):
        reg_cls = (cls if cls.is_registered else getattr(bpy.types, cls.__name__, None))
        if reg_cls:
            try:
                bpy.utils.unregister_class(reg_cls)
            except Exception:
                pass
