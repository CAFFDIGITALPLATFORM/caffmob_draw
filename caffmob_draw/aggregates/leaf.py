"""Folha de porta convertida de uma malha (feature 003, T049, T052; RN-11, RN-11a, D-17 a D-19).

Mesmo padrão das portas de ambiente (`inspection/room_door_leaf.py`): um Empty de pivô ("<folha> - Eixo"), filho do
pai, com a malha como filha dele. Giro: eixo na aresta esquerda/direita (vertical) ou de cima/de baixo (horizontal) da
caixa da folha, na face da frente (−Y do pai, a frente dos módulos); correr: o pivô desliza em ±X do pai.
A pose fechada fica guardada (`btm_leaf_rest`, espaço do pai) e abrir nunca altera a malha.
`open_value` é a fração da abertura (0 a 1): graus = fração × ângulo máximo; metros = fração × curso.

Feature 007:
- a folha pode ser um **grupo de peças** (Empty com `btm_group`): a caixa é a união das peças (T015);
- numa **esquadria** (pai = grupo FRAME), abrir para na esquadria e fechar para no primeiro de três batentes: a pose
  do arquivo, o montante da outra folha (`slide_limits.close_stop`) e o contato com a esquadria (T018, D-10);
- folha de correr na esquadria: sentido padrão para o próprio lado e curso = distância livre (T019, D-08, D-09).
"""

import math

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from . import apply, group, slide_limits, sweep

PIVOT_SUFFIX = " - Eixo"
REST_KEY = 'btm_leaf_rest'
FREE_CONTACT_KEY = 'btm_free_contact'      # peça da esquadria no fim do curso livre (feature 007)
OPEN_KEY = 'btm_open_fraction'
# Sinal do ângulo para abrir "para fora" (para −Y do pai); "para dentro" inverte.
# CENTER (pivotante, 127): o eixo fica no meio da folha e o giro é como o da esquerda.
OUT_SIGN = {'LEFT': -1.0, 'RIGHT': 1.0, 'TOP': -1.0, 'BOTTOM': 1.0, 'CENTER': -1.0}


def _matrix(values):
    return Matrix([list(values[i * 4:(i + 1) * 4]) for i in range(4)])


def rest_matrix(obj):
    return _matrix(obj[REST_KEY]) if REST_KEY in obj else None


def local_corners(obj):
    """Os 8 cantos da caixa da folha no espaço dela: da malha avaliada ou, num grupo, da união das peças."""
    if group.is_group(obj):
        box = group.group_box(obj)
        return group.box_corners(*box) if box is not None else [Vector()] * 8
    depsgraph = bpy.context.evaluated_depsgraph_get()
    return [Vector(c) for c in obj.evaluated_get(depsgraph).bound_box]


def front_frame(parent):
    """Do referencial canônico (frente −Y) para o espaço local do dono."""
    data = getattr(parent, 'btm_authored', None)
    angle = {'NEG_Y': 0, 'POS_X': 90, 'POS_Y': 180, 'NEG_X': -90}.get(
        getattr(data, 'front_axis', 'NEG_Y'), 0)
    return Matrix.Rotation(math.radians(angle), 4, 'Z')


def base_from_pivot(pivot, parent):
    return (front_frame(parent).inverted() @ parent.matrix_world.inverted_safe() @ pivot.matrix_world).translation


def leaf_box(obj):
    """Caixa da folha fechada no espaço do pai."""
    rest = rest_matrix(obj)
    corners = [rest @ c for c in local_corners(obj)]
    return Vector([min(c[i] for c in corners) for i in range(3)]), Vector([max(c[i] for c in corners) for i in range(3)])


# Esquadria (feature 007) -------------------------------------------------------------------------------------
def frame_of(obj):
    """Grupo FRAME pai da folha, ou None."""
    parent = obj.btm_aggregate.parent_ref
    return parent if group.is_group(parent) and parent.btm_group.kind == 'FRAME' else None


def sibling_leaves(obj):
    frame = frame_of(obj)
    if frame is None:
        return []
    return [o for o in bpy.data.objects if o is not obj and getattr(o, 'btm_aggregate', None) is not None
            and o.btm_aggregate.is_aggregate and o.btm_aggregate.kind == 'LEAF' and o.btm_aggregate.parent_ref == frame]


def _span_x(box):
    return (box[0].x, box[1].x)


def frame_span(frame):
    box = group.group_box(frame)
    return _span_x(box) if box is not None else None


def displacement(obj):
    """Deslocamento atual da folha de correr em X do pai (m, com sinal)."""
    agg = obj.btm_aggregate
    if agg.motion != 'SLIDE':
        return 0.0
    return slide_limits.sign(agg.slide_dir) * agg.travel * current_fraction(obj)


def base_point(box, motion, hinge):
    lo, hi = box
    if motion in ('SLIDE', 'DRAWER'):
        return Vector(lo)
    if hinge == 'LEFT':
        return Vector((lo.x, lo.y, lo.z))
    if hinge == 'RIGHT':
        return Vector((hi.x, lo.y, lo.z))
    if hinge == 'TOP':
        return Vector((lo.x, lo.y, hi.z))
    if hinge == 'CENTER':          # pivotante (127): o eixo fica no meio da folha
        return Vector(((lo.x + hi.x) / 2.0, lo.y, lo.z))
    return Vector((lo.x, lo.y, lo.z))         # BOTTOM


def swing_angle(agg, fraction):
    sign = OUT_SIGN[agg.hinge] * (1.0 if agg.swing_sign == 'OUT' else -1.0)
    return sign * math.radians(max(0.0, min(1.0, fraction)) * agg.max_angle)


def pose_matrix(agg, base, fraction):
    """Matriz do pivô no espaço do pai para a abertura `fraction`."""
    if agg.motion == 'SLIDE':
        direction = Vector((1.0 if agg.slide_dir == 'POS_X' else -1.0, 0.0, 0.0))
        return Matrix.Translation(base + direction * agg.travel * max(0.0, min(1.0, fraction)))
    if agg.motion == 'DRAWER':
        # Gaveta (067 RF-101): corre em profundidade, para fora da frente (−Y no referencial canônico).
        return Matrix.Translation(base + Vector((0.0, -1.0, 0.0)) * agg.travel * max(0.0, min(1.0, fraction)))
    if agg.motion == 'FOLD':
        # Dobra (127, sanfonada/camarão): o painel principal gira como a de giro e o pivô desliza
        # no trilho pelo `fold_slide` (camarão: metade da largura; sanfonada: 0). A segunda metade
        # da folha dobra pelo pivô filho, com driver em `make_fold` (dobra = −2 × ângulo).
        f = max(0.0, min(1.0, fraction))
        deslize = (1.0 if agg.slide_dir == 'POS_X' else -1.0) * float(getattr(agg, 'fold_slide', 0.0) or 0.0) * f
        return Matrix.Translation(base + Vector((deslize, 0.0, 0.0))) @ Matrix.Rotation(
            swing_angle(agg, f), 4, 'Z' if agg.hinge in ('LEFT', 'RIGHT', 'CENTER') else 'X')
    if agg.motion == 'POCKET':
        # Escamoteável (127): duas fases num só curso — até a metade a folha gira 90° na dobradiça;
        # depois desliza para dentro do armário (+Y no referencial canônico, o bolso lateral),
        # até o `travel` (a largura da folha). Fechada, volta pelo caminho inverso.
        f = max(0.0, min(1.0, fraction))
        angulo = swing_angle(agg, min(1.0, 2.0 * f))
        recuo = float(agg.travel) * max(0.0, 2.0 * f - 1.0)
        return Matrix.Translation(base + Vector((0.0, recuo, 0.0))) @ Matrix.Rotation(
            angulo, 4, 'Z' if agg.hinge in ('LEFT', 'RIGHT', 'CENTER') else 'X')
    axis = 'Z' if agg.hinge in ('LEFT', 'RIGHT', 'CENTER') else 'X'
    return Matrix.Translation(base) @ Matrix.Rotation(swing_angle(agg, fraction), 4, axis)


def pivot_of(obj):
    pivot = obj.btm_aggregate.pivot
    try:
        return pivot if pivot is not None and pivot.name in bpy.data.objects else None
    except ReferenceError:
        return None


def _base(obj):
    pivot = pivot_of(obj)
    return Vector(pivot['btm_leaf_base']) if pivot is not None and 'btm_leaf_base' in pivot else None


def apply_fraction(obj, fraction):
    """Só a pose (sem testar contato): usada na verificação de interferência e no salvar fechado.

    A fração é travada em [0, 1] (045): a pose já era travada em `swing_angle`/`pose_matrix`, mas a fração gravada
    em `btm_open_fraction` não era — um valor acima de 1 fazia o próximo toque partir de um ângulo maior que o teto.
    """
    pivot = pivot_of(obj)
    if pivot is None:
        return
    fraction = max(0.0, min(1.0, float(fraction)))
    pivot.matrix_basis = front_frame(obj.btm_aggregate.parent_ref) @ pose_matrix(
        obj.btm_aggregate, _base(obj), fraction)
    pivot[OPEN_KEY] = float(fraction)


def current_fraction(obj):
    pivot = pivot_of(obj)
    if pivot is None:
        return 0.0
    return max(0.0, min(1.0, float(pivot.get(OPEN_KEY, 0.0))))


def rebuild_pivot(obj):
    """Cria ou refaz o pivô a partir da pose fechada e das opções de giro/correr."""
    agg = obj.btm_aggregate
    parent = agg.parent_ref
    if agg.kind != 'LEAF' or parent is None or REST_KEY not in obj:
        return None
    base = (Vector(obj['btm_leaf_manual_base']) if 'btm_leaf_manual_base' in obj
            else base_point(leaf_box(obj), agg.motion, agg.hinge))
    pivot = pivot_of(obj)
    if pivot is None:
        pivot = bpy.data.objects.new(obj.name + PIVOT_SUFFIX, None)
        pivot.empty_display_size = 0.1
        for collection in obj.users_collection or parent.users_collection:
            collection.objects.link(pivot)
        agg.pivot = pivot
    pivot.empty_display_type = 'SINGLE_ARROW' if agg.motion in ('SWING', 'FOLD', 'POCKET') else 'PLAIN_AXES'   # segue o movimento (RN-11)
    pivot['btm_leaf_base'] = list(base)
    pivot.parent = parent
    pivot.matrix_parent_inverse = Matrix.Identity(4)
    obj.parent = pivot
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_basis = Matrix.Translation(-base) @ rest_matrix(obj)
    apply_fraction(obj, 0.0)
    if agg.motion == 'SLIDE' and frame_of(obj) is not None:
        measure_free_travel(obj)
    update_open(obj, bpy.context)
    return pivot


def default_slide_dir(obj):
    """Sentido padrão na esquadria: para o próprio lado (RN-07a)."""
    span = frame_span(frame_of(obj))
    return slide_limits.default_direction(_span_x(leaf_box(obj)), span) if span else 'POS_X'


def measure_free_travel(obj):
    """Curso livre até a esquadria no sentido atual; vira o curso e o teto dele (RN-07, D-09)."""
    from . import collision
    span = frame_span(frame_of(obj))
    if span is None or pivot_of(obj) is None:
        return 0.0
    probe = span[1] - span[0]
    apply._write(obj, 'free_travel', 0.0)
    apply._write(obj, 'travel', probe)
    collision.invalidate(obj)
    tester = collision.Tester(obj)
    reached, contact = sweep.sweep(0.0, probe, lambda v: tester.hit(v / probe), sweep.SLIDE_STEP,
                                   sweep.SLIDE_TOLERANCE)
    free = max(0.0, reached)
    obj[FREE_CONTACT_KEY] = contact.name if contact is not None and hasattr(contact, 'name') else ""
    apply._write(obj, 'free_travel', free)
    apply._write(obj, 'travel', max(free, 0.001))
    apply_fraction(obj, 0.0)
    return free


def low_travel(obj):
    """Pouco curso para o sentido escolhido (aviso do painel, D-08)."""
    agg = obj.btm_aggregate
    if agg.motion != 'SLIDE' or frame_of(obj) is None or agg.free_travel <= 0.0:
        return False
    lo, hi = leaf_box(obj)
    return slide_limits.low_travel(agg.free_travel, hi.x - lo.x)


def make_leaf(obj, parent, motion='SWING', hinge='LEFT', swing_sign='OUT', max_angle=90.0, slide_dir='POS_X',
              travel=0.5, fold_slide=0.0):
    """Converte `obj` em folha de porta de `parent` (sem mexer na malha).

    `fold_slide` (127) é o deslize do pivô da folha dobrável (camarão: metade da largura;
    sanfonada: 0); a segunda metade da folha é criada por `make_fold` depois desta chamada.
    """
    agg = obj.btm_aggregate
    if not agg.is_aggregate:
        agg.orig_parent = obj.parent
        agg.orig_matrix = [v for row in obj.matrix_world for v in row]
    rest = front_frame(parent).inverted() @ parent.matrix_world.inverted() @ obj.matrix_world
    obj[REST_KEY] = [v for row in rest for v in row]
    for name, value in (('kind', 'LEAF'), ('motion', motion), ('hinge', hinge), ('swing_sign', swing_sign),
                        ('max_angle', max_angle), ('slide_dir', slide_dir), ('travel', travel), ('open_value', 0.0),
                        ('fold_slide', fold_slide)):
        apply._write(obj, name, value)
    agg.parent_ref = parent
    agg.is_aggregate = True
    agg.contact_name = ""
    agg.contact_kind = 'NONE'
    for other in sibling_leaves(obj):            # sobreposição dos montantes no arquivo, nas duas folhas (D-10)
        if REST_KEY in other:
            overlap = slide_limits.rest_overlap(_span_x(leaf_box(obj)), _span_x(leaf_box(other)))
            apply._write(obj, 'rest_overlap', overlap)
            apply._write(other, 'rest_overlap', overlap)
    return rebuild_pivot(obj)


def _metade_da_malha(malha, plano_co, plano_no, manter_lado_negativo):
    """(malha nova) com só um lado do plano de corte, com a face do corte tampada.

    `manter_lado_negativo`: fica o lado para onde o plano NÃO aponta. A dobra corta a folha
    ao meio no plano vertical do meio da largura; cada metade é um sólido fechado de novo.
    """
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(malha)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=plano_co,
                           plane_no=plano_no, clear_inner=manter_lado_negativo,
                           clear_outer=not manter_lado_negativo)
    _tampar_corte(bm)
    nova = bpy.data.meshes.new(malha.name + ' (dobra)')
    bm.to_mesh(nova)
    bm.free()
    return nova


def _tampar_corte(bm):
    """Fecha com um polígono o ciclo de arestas do corte (a aresta com uma só face).

    Só tampa quando o corte é um ciclo único e fechado (o caso da chapa retangular); sem ciclo,
    a metade fica aberta — o teste 127 confere o sólido fechado.
    """
    bordas = [e for e in bm.edges if len(e.link_faces) == 1]
    if not bordas:
        return
    inicio = bordas[0]
    ciclo = [inicio.verts[0], inicio.verts[1]]
    usadas = {inicio}
    fechado = False
    while True:
        ultimo = ciclo[-1]
        proxima = next((e for e in bordas if e not in usadas and ultimo in e.verts), None)
        if proxima is None:
            break
        usadas.add(proxima)
        outro = proxima.verts[0] if proxima.verts[1] == ultimo else proxima.verts[1]
        if outro == ciclo[0]:
            fechado = True
            break
        ciclo.append(outro)
    if fechado and len(ciclo) >= 3:
        try:
            bm.faces.new(ciclo)
        except ValueError:
            pass


def make_fold(folha, parent):
    """Divide a folha dobrável em duas metades articuladas (127, sanfonada/camarão).

    A folha já é `LEAF` com movimento FOLD e pivô criado (`make_leaf`). A metade da dobradiça
    fica na folha; a metade livre vira o objeto "<folha> (dobra)", filho do pivô da dobra
    ("<folha> - Dobra", na aresta do meio), com driver: a dobra gira −2 × o ângulo do painel
    principal — fechada as duas metades são coplanares; aberta a 90°, a livre dobra 180° sobre
    a principal e fica paralela a ela (a cinemática da bifold: a ponta da segunda metade corre
    no trilho e volta ao plano da abertura). A malha original fica guardada (com usuário falso)
    para `remove_pivot` restaurar ao trocar o tipo de volta. Só vale para dobradiça vertical
    (LEFT/RIGHT); folha em grupo não dobra.
    """
    from . import group
    if group.is_group(folha):
        raise ValueError("A folha em grupo não dobra: use uma folha de chapa única")
    agg = folha.btm_aggregate
    if agg.motion != 'FOLD':
        raise ValueError("A folha precisa do movimento de dobra (FOLD)")
    if agg.hinge not in ('LEFT', 'RIGHT'):
        raise ValueError("A dobra só vale para dobradiça vertical (esquerda ou direita)")
    pivot = pivot_of(folha)
    if pivot is None:
        raise ValueError("A folha dobrável precisa do pivô criado")
    lo, hi = leaf_box(folha)
    largura = hi.x - lo.x
    if largura <= 0.0:
        raise ValueError("A folha dobrável precisa de largura")
    meio_x = (lo.x + hi.x) / 2.0
    # Plano de corte no espaço local da malha: o `rest` leva do local ao canônico do pai.
    resto = rest_matrix(folha)
    if resto is None:
        raise ValueError("A folha dobrável precisa da pose fechada gravada")
    inverso = resto.inverted()
    plano_co = inverso @ Vector((meio_x, 0.0, 0.0))
    plano_no = (inverso.to_3x3() @ Vector((1.0, 0.0, 0.0))).normalized()
    # Metade da dobradiça: LEFT fica com x < meio (lado negativo do plano); RIGHT, o contrário.
    manter_negativo = agg.hinge == 'LEFT'
    original = folha.data.copy()
    original.use_fake_user = True
    folha['btm_folha_malha_original'] = original.name
    folha['btm_folha_largura_total'] = float(largura)
    malha_a = _metade_da_malha(folha.data, plano_co, plano_no, manter_negativo)
    malha_b = _metade_da_malha(folha.data, plano_co, plano_no, not manter_negativo)
    if not malha_a.polygons or not malha_b.polygons:
        bpy.data.meshes.remove(malha_a)
        bpy.data.meshes.remove(malha_b)
        raise ValueError("O corte da dobra não dividiu a folha em duas metades")
    malha_velha = folha.data
    folha.data = malha_a
    if malha_velha is not None and malha_velha.users == 0:
        bpy.data.meshes.remove(malha_velha)
    # Pivô da dobra: na aresta do meio, no espaço local do pivô principal (a origem dele é a base).
    base = _base(folha)
    quadro = front_frame(parent)
    ponto_dobra = quadro.inverted().to_3x3() @ Vector((meio_x - base.x, 0.0, 0.0))
    pivo_dobra = bpy.data.objects.new(folha.name + ' - Dobra', None)
    pivo_dobra.empty_display_type = 'PLAIN_AXES'
    pivo_dobra.empty_display_size = 0.1
    for colecao in folha.users_collection or parent.users_collection:
        colecao.objects.link(pivo_dobra)
    pivo_dobra['btm_dobra_de'] = folha.name
    pivo_dobra.parent = pivot
    pivo_dobra.matrix_parent_inverse = Matrix.Identity(4)
    pivo_dobra.matrix_basis = Matrix.Translation(ponto_dobra)
    painel_b = bpy.data.objects.new(folha.name + ' (dobra)', malha_b)
    for colecao in folha.users_collection:
        colecao.objects.link(painel_b)
    painel_b['btm_painel_dobra'] = folha.name
    painel_b.parent = pivo_dobra
    painel_b.matrix_parent_inverse = Matrix.Identity(4)
    painel_b.matrix_basis = Matrix.Translation(-ponto_dobra) @ folha.matrix_basis
    # Driver da dobra: −2 × o ângulo do painel principal (o `btm_open_fraction` do pivô).
    sinal = OUT_SIGN[agg.hinge] * (1.0 if agg.swing_sign == 'OUT' else -1.0)
    constante = -2.0 * sinal * math.radians(float(agg.max_angle))
    driver = pivo_dobra.driver_add('rotation_euler', 2).driver
    driver.type = 'SCRIPTED'
    driver.expression = '({}) * var'.format(repr(constante))
    variavel = driver.variables.new()
    variavel.name = 'var'
    variavel.type = 'SINGLE_PROP'
    variavel.targets[0].id = pivot
    variavel.targets[0].data_path = '["{}"]'.format(OPEN_KEY)
    bpy.context.view_layer.update()
    return painel_b, pivo_dobra


def _desfazer_dobra(obj):
    """Apaga o painel e o pivô da dobra e devolve a malha original à folha (127)."""
    nome = obj.name
    for outro in list(bpy.data.objects):
        if outro.get('btm_painel_dobra') == nome or outro.get('btm_dobra_de') == nome:
            bpy.data.objects.remove(outro, do_unlink=True)
    backup = obj.get('btm_folha_malha_original')
    if backup and backup in bpy.data.meshes:
        malha_velha = obj.data if obj.type == 'MESH' else None
        obj.data = bpy.data.meshes[backup]
        bpy.data.meshes[backup].use_fake_user = False
        if malha_velha is not None and malha_velha.users == 0:
            bpy.data.meshes.remove(malha_velha)
    for chave in ('btm_folha_malha_original', 'btm_folha_largura_total'):
        if chave in obj:
            del obj[chave]


def remove_pivot(obj):
    """Volta a folha à pose fechada, filha direta do pai, e apaga o pivô.

    Folha dobrável (127): desfaz a dobra — apaga o painel da segunda metade e o pivô da dobra
    e devolve a malha original guardada em `make_fold`.
    """
    if obj.btm_aggregate.motion == 'FOLD':
        _desfazer_dobra(obj)
    pivot = pivot_of(obj)
    parent = obj.btm_aggregate.parent_ref
    rest = rest_matrix(obj)
    if parent is not None and rest is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = front_frame(parent) @ rest
    if pivot is not None:
        bpy.data.objects.remove(pivot, do_unlink=True)
    obj.btm_aggregate.pivot = None
    if REST_KEY in obj:
        del obj[REST_KEY]


def update_open(obj, context):
    """Leva a folha até `open_value`, parando no primeiro contato ao abrir (RN-11a)."""
    agg = obj.btm_aggregate
    if agg.kind != 'LEAF' or pivot_of(obj) is None:
        return
    from . import collision
    target = max(0.0, min(1.0, agg.open_value))
    current = current_fraction(obj)
    if agg.motion in ('SLIDE', 'DRAWER'):
        scale, step, tolerance = agg.travel, sweep.SLIDE_STEP, sweep.SLIDE_TOLERANCE
    else:
        scale, step, tolerance = agg.max_angle, sweep.SWING_STEP, sweep.SWING_TOLERANCE
    if scale <= 0.0:
        return
    tester = collision.Tester(obj)
    closing = target < current
    contato_atual = tester.hit(current) if closing else None

    def acertar(valor):
        """Contato na abertura `valor` (na unidade da varredura), ignorando o obstáculo em que a folha já está
        encostada ao fechar (045): a folha está saindo dele, não entrando — sem isso a varredura de fechar testava
        o primeiro passo, achava contato e concluía que a porta não fechava nada (a folha do GEISE ficava presa a
        ~90°). Só um objeto diferente no caminho para o repouso é que trava."""
        contato = tester.hit(valor / scale)
        if contato_atual is not None and contato is contato_atual:
            return None
        return contato

    if frame_of(obj) is None:
        reached, contact = sweep.sweep(current * scale, target * scale, acertar, step, tolerance)
    else:                                         # esquadria: batentes nos dois sentidos (RN-08, RN-09)
        floor, floor_contact = _close_floor(obj, scale)
        reached, contact = sweep.sweep(current * scale, target * scale, acertar, step,
                                       tolerance, close=True, floor=floor, floor_contact=floor_contact)
    fraction = reached / scale
    apply_fraction(obj, fraction)
    agg.contact_name = contact.name if contact is not None and hasattr(contact, 'name') else ""
    if (not agg.contact_name and not closing and agg.motion == 'SLIDE' and agg.free_travel > 0.0
            and reached >= agg.free_travel - tolerance):
        agg.contact_name = obj.get(FREE_CONTACT_KEY, "")      # o curso acaba encostado na esquadria (RN-08)
    agg.contact_kind = ('CLOSE' if closing else 'OPEN') if agg.contact_name else 'NONE'
    if abs(fraction - agg.open_value) > 1e-6:
        apply._write(obj, 'open_value', fraction)
    if context is not None and context.screen is not None:
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def _close_floor(obj, scale):
    """(abertura mínima ao fechar, na unidade da varredura; folha que a impõe ou None) (D-10)."""
    agg = obj.btm_aggregate
    if agg.motion != 'SLIDE':
        return 0.0, None
    best, who = 0.0, None
    for other in sibling_leaves(obj):
        stop = slide_limits.close_stop(slide_limits.sign(agg.slide_dir), displacement(other))
        if stop > best:
            best, who = stop, other
    return min(best, scale), who

