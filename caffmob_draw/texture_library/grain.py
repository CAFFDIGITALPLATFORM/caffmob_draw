"""Serviço de veio (feature 067, T065; D-20, D-30; RF-060 a RF-065).

- `ensure_graph(mat)`: no material de imagem, a coordenada (Object na projeção BOX, UV na UV) passa por um Vector
  Rotate em Euler XYZ cujo giro vem do nó Attribute (tipo Object) `btm_grain_rot`, e só depois pela escala métrica do
  Mapping (o giro acontece em metros, antes da conversão anisotrópica da imagem). Todas as imagens do material (cor,
  rugosidade, normal, relevo) leem o mesmo Mapping. Idempotente.
- `sync(obj)`: grava em `obj["btm_grain_rot"]` o giro que leva o veio da imagem ao veio pedido, na face semântica
  da peça (`grain_core.rotation`), e liga o grafo nos materiais de imagem dela. O veio pedido é o enum mais o
  `grain_angle` da peça (T020, D-05), venha de `btm_part` (bibliotecas) ou de `btm_armario_parte` (armário v2).
  Peça sem material guarda só a intenção; o giro entra quando o material chega (`finish.apply_to` chama `sync`).
  Material antigo `<nome> ROTATED` (M-05) volta ao de origem na primeira edição de veio.
- `calibrate(mat, axis)`: o eixo do veio na imagem fonte (H ou V), gravado no material (RF-061).
"""

import math

import bpy  # type: ignore

from . import grain_core as gc

ATTR = 'btm_grain_rot'
CALIBRATION = 'btm_image_grain_axis'
ROTATE_NODE = 'btm_grain_rotate'
ATTR_NODE = 'btm_grain_attribute'
ROTATED_SUFFIX = " ROTATED"
_suspended = [False]


class suspended:
    """Bloco em que mudar `btm_part.grain` não chama `sync` (migração M-05)."""
    def __enter__(self):
        self.previous = _suspended[0]
        _suspended[0] = True

    def __exit__(self, *_exc):
        _suspended[0] = self.previous


def on_grain_changed(part, _context=None):
    """`update` do enum e do ângulo do veio: o veio visual acompanha o de corte (RF-064, T020)."""
    if _suspended[0]:
        return
    try:
        sync(part.id_data)
    except (AttributeError, ReferenceError, RuntimeError) as exc:
        print(f"CAFFMob Draw: veio não sincronizado: {exc}")


def _nodes(mat):
    tree = mat.node_tree if mat is not None and mat.use_nodes else None
    return tree


def is_image_material(mat):
    tree = _nodes(mat)
    return tree is not None and any(n.type == 'TEX_IMAGE' for n in tree.nodes) and \
        any(n.type == 'MAPPING' for n in tree.nodes)


def projection(mat):
    """BOX ou UV: UV vale para o layer `UVMap` e para o atributo `uv_map` do cutpart (018, T012)."""
    tree = _nodes(mat)
    if tree is None:
        return gc.BOX
    for link in tree.links:
        origem = link.from_node
        if origem.type == 'TEX_COORD' and link.from_socket.name == 'UV':
            return gc.UV
        if origem.type == 'UVMAP':
            return gc.UV
        if origem.type == 'ATTRIBUTE' and getattr(origem, 'attribute_name', '') == 'uv_map':
            return gc.UV
    return gc.BOX


def image_axis(mat):
    value = mat.get(CALIBRATION, 'H') if mat is not None else 'H'
    return value if value in ('H', 'V') else 'H'


def calibrate(mat, axis):
    if mat is not None and axis in ('H', 'V'):
        mat[CALIBRATION] = axis


def ensure_graph(mat):
    """Liga o giro por objeto no material de imagem; devolve True se o grafo está pronto."""
    tree = _nodes(mat)
    if tree is None or not is_image_material(mat):
        return False
    mapping = next(n for n in tree.nodes if n.type == 'MAPPING')
    rotate = tree.nodes.get(ROTATE_NODE)
    if rotate is None:
        source = next((link for link in tree.links if link.to_node == mapping
                       and link.to_socket.name == 'Vector'), None)
        if source is None:
            return False
        rotate = tree.nodes.new('ShaderNodeVectorRotate')
        rotate.name = rotate.label = ROTATE_NODE
        rotate.rotation_type = 'EULER_XYZ'
        attribute = tree.nodes.new('ShaderNodeAttribute')
        attribute.name = attribute.label = ATTR_NODE
        attribute.attribute_type = 'OBJECT'
        attribute.attribute_name = ATTR
        rotate.location = (mapping.location.x - 200, mapping.location.y)
        attribute.location = (mapping.location.x - 420, mapping.location.y - 220)
        from_socket = source.from_socket
        tree.links.remove(source)
        tree.links.new(from_socket, rotate.inputs['Vector'])
        tree.links.new(attribute.outputs['Vector'], rotate.inputs['Rotation'])
        tree.links.new(rotate.outputs['Vector'], mapping.inputs['Vector'])
    for node in tree.nodes:
        if node.type == 'TEX_IMAGE' and not any(link.from_node == mapping for link in node.inputs['Vector'].links):
            tree.links.new(mapping.outputs['Vector'], node.inputs['Vector'])
    return True


def _eixos_uv_dominante(obj):
    """(eixo 3D de U, eixo 3D de V) na maior face da malha, ou None sem layer de UV legível.

    O mapa UV da peça é que diz para onde U e V apontam: nas chapas do armário v2, U corre no maior
    comprimento do plano (`face_uv_core`), então U pode ser Z numa porta em pé — supor (X, Y) erra o
    giro e o veio nasce horizontal (sonda 2026-12-09, item 6).
    """
    if obj is None or obj.type != 'MESH':
        return None
    malha = obj.data
    if not malha.uv_layers or not malha.polygons:
        return None
    uv = malha.uv_layers.active.data
    maior = max(malha.polygons, key=lambda p: p.area)
    if len(maior.loop_indices) < 3:
        return None
    pontos = []
    for indice in maior.loop_indices:
        loop = malha.loops[indice]
        pontos.append((tuple(malha.vertices[loop.vertex_index].co), tuple(uv[indice].uv)))

    def _eixo(indice_uv):
        # Arestas do polígono (loops consecutivos), não pares quaisquer: o maior ΔUV entre dois
        # cantos opostos é a diagonal, cuja direção 3D mistura os dois eixos e devolvia (2, 2)
        # numa porta (sonda 2026-12-09, item 6). A aresta com o maior ΔUV é o lado do plano.
        melhor_delta, melhor_co = 0.0, None
        total = len(pontos)
        for a in range(total):
            b = (a + 1) % total
            delta_uv = abs(pontos[b][1][indice_uv] - pontos[a][1][indice_uv])
            if delta_uv > melhor_delta:
                melhor_delta = delta_uv
                melhor_co = tuple(pontos[b][0][i] - pontos[a][0][i] for i in range(3))
        if melhor_co is None or melhor_delta <= 1e-9:
            return None
        norma = math.sqrt(sum(c * c for c in melhor_co))
        if norma <= 1e-9:
            return None
        direcao = tuple(c / norma for c in melhor_co)
        return max(range(3), key=lambda i: abs(direcao[i]))

    eixo_u, eixo_v = _eixo(0), _eixo(1)
    if eixo_u is None or eixo_v is None:
        return None
    return (eixo_u, eixo_v)


def _measure(obj):
    """(eixo da espessura, {eixo: rótulo}) da peça no referencial do dono (o mesmo da janela de propriedades)."""
    from ..target import part_geometry
    from ..customize import finish
    if obj is None or obj.type != 'MESH':
        return None, {}
    corners = [tuple(c) for c in obj.bound_box]
    low = tuple(min(c[i] for c in corners) for i in range(3))
    high = tuple(max(c[i] for c in corners) for i in range(3))
    owner = finish.owner_of(obj)
    reference = owner.matrix_world.to_3x3().normalized() if owner is not None and owner is not obj else None
    try:
        measures = part_geometry.measure(low, high, obj.matrix_world, reference)
    except part_geometry.PartGeometryError:
        return None, {}
    return measures.thickness.axis, {f.axis: f.field for f in measures.face}


def _restore_legacy(obj):
    """M-05: a variante `<nome> ROTATED` volta ao material de origem (que ganha o grafo do giro)."""
    if obj.type != 'MESH':
        return
    materials = obj.data.materials
    for index, mat in enumerate(materials):
        if mat is not None and mat.name.endswith(ROTATED_SUFFIX):
            base = bpy.data.materials.get(mat.name[:-len(ROTATED_SUFFIX)])
            if base is not None and is_image_material(base):
                materials[index] = base


def image_materials(obj):
    if obj.type != 'MESH':
        return []
    from ..customize.adapters import common
    out = [m for m in obj.data.materials if m is not None and is_image_material(m)]
    mod = common.gn_modifier(obj, 'GeoNodeCutpart')
    if mod is not None:
        from .. import compat
        for socket in ('Top Surface', 'Bottom Surface'):
            mat = compat.get_gn_input(mod, socket)
            if mat is not None and is_image_material(mat) and mat not in out:
                out.append(mat)
    return out


def piece_group(obj):
    """Grupo que guarda o veio da peça: `btm_armario_parte` (armário v2) ou `btm_part` (bibliotecas), D-11.

    O `btm_part` existe em todo `Object` (o PointerProperty é do tipo, não da peça), então a chapa do v2 se reconhece
    pelo papel gravado antes de cair nele. O painel da peça lê o ângulo pelo mesmo lugar (T024).
    """
    grupo = getattr(obj, 'btm_armario_parte', None)
    if grupo is not None and str(grupo.papel or ''):
        return grupo
    return getattr(obj, 'btm_part', None)


def _intencao(obj):
    """(enum do veio, ângulo em graus) da peça, na fonte de `piece_group`."""
    grupo = piece_group(obj)
    if grupo is None:
        return 'NONE', 0.0
    veio = getattr(grupo, 'veio', None) or getattr(grupo, 'grain', 'NONE')
    return str(veio or 'NONE'), float(getattr(grupo, 'grain_angle', 0.0) or 0.0)


def sync(obj):
    """Grava o giro do veio da peça e liga o grafo nos materiais de imagem dela; devolve o giro gravado."""
    if obj is None:
        return gc.ZERO
    grain, angle = _intencao(obj)
    if gc.normalize(grain) is not None:
        _restore_legacy(obj)
    materials = image_materials(obj)
    mat = materials[0] if materials else None
    thickness, fields = _measure(obj)
    eixos_uv = _eixos_uv_dominante(obj) if mat is not None and projection(mat) == gc.UV else None
    value = gc.rotation(grain, thickness, fields, image_axis(mat), projection(mat), angle,
                        uv_axes=eixos_uv) if mat is not None else gc.ZERO
    for material in materials:
        ensure_graph(material)
    if ATTR not in obj or tuple(obj[ATTR]) != tuple(value):
        obj[ATTR] = list(value)
        obj.update_tag()                    # propriedade customizada não avisa o depsgraph sozinha
    return value
