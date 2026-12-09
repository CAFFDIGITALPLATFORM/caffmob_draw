"""Retexturizar uma parte ou um item inteiro (feature 009, T020; RN-12, D-12).

- **Acabamento do plugin:** os materiais das bibliotecas de chapas (frameless, face frame, closets) e os que já estão no
  arquivo. Um material que ainda não está no arquivo é anexado do `.blend` de origem. Peças `GeoNodeCutpart` recebem o
  material nas duas faces (`common.set_cutpart_material`); as outras malhas, em todos os slots.
- **Imagem própria:** material nomeado pelo item do catálogo ("Arauco Anis", RN-09, D-04) e, sem catálogo, por
  "Textura: <arquivo> <tamanho> mm"; Image Texture com escala real (`1 / tamanho em metros`) na fonte que o alvo
  aceita (UV, atributo do cutpart ou caixa). Um material com o mesmo arquivo, tamanho e projeção é reaproveitado, e
  um nome no formato antigo é renomeado quando o nome novo está livre (D-12).

A troca vale para a cópia na cena: salvar de novo na biblioteca é opcional.
"""

import math
import os

import bpy  # type: ignore

from ..customize.adapters import common

PACKAGE = os.path.dirname(os.path.dirname(__file__))
LIBRARIES = ("product_libraries/frameless/frameless_assets/materials/cabinet_material.blend",
             "product_libraries/face_frame/face_frame_assets/materials/cabinet_material.blend",
             "product_libraries/closets/assets/materials/library.blend")
PATH_PROP = 'btm_texture_path'
SIZE_PROP = 'btm_texture_size_mm'
ROTATED_PROP = 'btm_texture_rotated'
TEXTURE_ID_PROP = 'btm_texture_id'
PROJECTION_PROP = 'btm_texture_projection'
NOME_PROP = 'btm_texture_nome'
CONFLICT_PROP = 'btm_texture_nome_conflito'
_names_cache = {}


def library_materials():
    """{nome: caminho do .blend} dos acabamentos do plugin (lido uma vez por sessão)."""
    if not _names_cache:
        for rel in LIBRARIES:
            path = os.path.join(PACKAGE, rel)
            if not os.path.isfile(path):
                continue
            with bpy.data.libraries.load(path, link=False) as (data_from, _data_to):
                for name in data_from.materials:
                    _names_cache.setdefault(name, path)
    return _names_cache


def finish_names():
    """Acabamentos para escolher: os do plugin e os do arquivo (sem os de miniatura e os internos)."""
    names = set(library_materials()) | {m.name for m in bpy.data.materials if not m.name.startswith(".")}
    return sorted(names, key=str.lower)


def _finish(name):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    path = library_materials().get(name)
    if path is None:
        return None
    with bpy.data.libraries.load(path, link=False) as (_data_from, data_to):
        data_to.materials = [name]
    return data_to.materials[0] if data_to.materials else None


def targets(objs):
    return [o for o in objs if o.type == 'MESH']


def apply_finish(objs, name):
    """Aplica o acabamento `name`; devolve quantas malhas mudaram (0 se o material não existe)."""
    mat = _finish(name)
    if mat is None:
        return 0
    return sum(1 for obj in targets(objs) if common.set_cutpart_material(obj, mat))


def _size_of(mat):
    """(largura, altura) em mm gravados no material: float (imagem própria quadrada) ou par (feature 014)."""
    raw = mat.get(SIZE_PROP, 0.0)
    try:
        width, height = float(raw[0]), float(raw[1])
    except (TypeError, IndexError, KeyError):
        width = height = float(raw)
    return width, height


def material_name(path, width_mm, height_mm, rotated=False, nome=""):
    """Nome do material: o item do catálogo quando houver (RN-09, D-04); senão o formato antigo do arquivo."""
    if nome:
        name = nome
    else:
        size = "{:g} mm".format(width_mm) if abs(width_mm - height_mm) < 1e-6 else \
            "{:g} × {:g} mm".format(width_mm, height_mm)
        name = "Textura: {} {}".format(os.path.basename(path), size)
    return name + " ROTATED" if rotated else name      # convenção do veio girado ('<nome> ROTATED', common.rotated)


def _catalogado(texture_id):
    """Nome do catálogo para o item da textura, ou "" (o catálogo local basta: não precisa de conta)."""
    if not texture_id:
        return ""
    try:
        from ..texture_library import catalog
        return catalog.nome_de(texture_id)
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return ""


def migrar_nome(mat, nome=""):
    """Migração do nome antigo no uso (T013, D-12): adota o nome do catálogo se ele estiver livre.

    Só renomeia material no formato antigo ("Textura: <arquivo> <tamanho> mm"); nome escolhido à mão é respeitado.
    Com o nome novo ocupado por outro material, mantém o atual, grava o conflito em `btm_texture_nome_conflito` e
    devolve True. O arquivo, o tamanho e a projeção continuam no material: nada é recriado.
    """
    from ..texture_library import catalog_core
    novo = nome or _catalogado(mat.get(TEXTURE_ID_PROP, ""))
    if not novo:
        return False
    if mat.name == novo:
        mat[NOME_PROP] = novo
        return False
    if not catalog_core.eh_nome_antigo(mat.name):
        return False                      # nome dado pelo usuário: a migração não troca
    ocupados = {m.name for m in bpy.data.materials if m is not mat}
    final, conflito = catalog_core.nome_migrado(mat.name, novo, ocupados)
    mat[NOME_PROP] = novo
    if conflito:
        mat[CONFLICT_PROP] = True
        return True
    mat.name = final
    if CONFLICT_PROP in mat:
        del mat[CONFLICT_PROP]
    return False


def ensure_uv_metros(obj):
    """Garante o layer `UVMap` com UV em metros na malha (16:21 — cada peça nasce com o seu UV).

    Malha sem layer ganha uma, com a mesma regra por face em metros de `build._uv_metros`
    (1 unidade de UV = 1 m): sem ela o material cairia na projeção em caixa e a textura final
    diferia do viewport em Solid. Devolve True se criou o layer.
    """
    if obj is None or obj.type != 'MESH':
        return False
    malha = obj.data
    if malha.uv_layers:
        return False
    from ..armario_v2 import face_uv_core

    camada = malha.uv_layers.new(name=face_uv_core.LAYER_UV)
    minimo = [min(vertice.co[i] for vertice in malha.vertices) for i in range(3)]
    maximo = [max(vertice.co[i] for vertice in malha.vertices) for i in range(3)]
    caixa = (tuple(minimo), tuple(maximo))
    for poligono in malha.polygons:
        normal = poligono.normal
        for indice in poligono.loop_indices:
            co = malha.vertices[malha.loops[indice].vertex_index].co
            camada.data[indice].uv = face_uv_core.uv_metros(caixa, normal, co)
    return True


def projection_for(obj):
    """Projeção que o alvo aceita: atributo do cutpart, layer de UV da malha ou caixa (018, T012, D-03, D-14).

    A malha sem layer ganha o UV em metros na hora (`ensure_uv_metros`), então a caixa só sobra para
    alvo que não é malha (16:21/16:22 — o material de textura nasce em UV + Flat).
    """
    from ..texture_library import uv_core
    cutpart = common.gn_modifier(obj, 'GeoNodeCutpart') is not None if obj is not None else False
    if obj is not None and obj.type == 'MESH' and not cutpart:
        ensure_uv_metros(obj)
    layer = bool(obj is not None and obj.type == 'MESH' and obj.data.uv_layers)
    return uv_core.projecao_do_alvo(cutpart, layer)


def _calibracao_da_imagem(image):
    """Eixo do veio na imagem ('H' ou 'V'): detectado no conteúdo (Seção 2) ou o palpite pelo tamanho."""
    try:
        from ..texture_library import grain_detect
        eixo, _confianca = grain_detect.detectar_imagem_blender(image)
        if eixo in ('H', 'V'):
            return eixo
    except (AttributeError, ImportError, RuntimeError, TypeError, ValueError):
        pass
    from ..texture_library import grain_core
    return grain_core.calibration_from_size(*image.size)


def image_material(path, size_mm, height_mm=None, rotated=False, texture_id="", projection=None):
    """Material de textura com escala real; reaproveita um igual (mesmo arquivo, tamanho e projeção).

    `size_mm` é a largura (e a altura, se `height_mm` faltar); chapa retangular escala cada eixo pelo seu lado
    (feature 014, D-08). `texture_id` marca o material como do catálogo de texturas (D-09).

    067 (onda 3, D-20; RF-063): o veio é girado por objeto pelo serviço de veio (`texture_library/grain`), num
    material só por textura. A variante '<nome> ROTATED' não é mais criada: `rotated` só reaproveita uma que já exista
    no arquivo (arquivos antigos, M-05); sem ela, devolve o material comum.
    """
    from ..texture_library import grain, uv_core
    path = os.path.abspath(path)
    width = float(size_mm)
    height = float(height_mm) if height_mm is not None else width
    nome = _catalogado(texture_id)
    # 16:22 — o material de textura nasce em UV + Flat + Repeat: o BOX projetava nas 6 direções e
    # ignorava o UV da peça, anulando o veio. A caixa só existe para pedido explícito (o revestimento
    # de parede, projetado a partir do controlador, sem layer de UV).
    projection = projection or uv_core.UV
    if projection not in uv_core.PROJECTIONS:
        raise ValueError("Projeção de textura desconhecida: {}".format(projection))
    for wanted in ((True, False) if rotated else (False,)):
        for mat in bpy.data.materials:
            if mat.get(PATH_PROP) == path and bool(mat.get(ROTATED_PROP, False)) == wanted:
                w, h = _size_of(mat)
                if (abs(w - width) < 1e-6 and abs(h - height) < 1e-6
                        and mat.get(PROJECTION_PROP, uv_core.BOX) == projection):
                    if not wanted:
                        grain.ensure_graph(mat)
                    _attach_pbr(mat, texture_id)
                    migrar_nome(mat, nome)                    # projeto antigo adota o nome do catálogo (D-12)
                    return mat
    rotated = False
    image = bpy.data.images.load(path, check_existing=True)
    mat = bpy.data.materials.new(material_name(path, width, height, rotated, nome))
    mat[PATH_PROP] = path
    if nome:
        mat[NOME_PROP] = nome
    mat[SIZE_PROP] = width if abs(width - height) < 1e-6 else [width, height]
    if rotated:
        mat[ROTATED_PROP] = True
    if texture_id:
        mat[TEXTURE_ID_PROP] = texture_id
    mat[PROJECTION_PROP] = projection
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    mapping = tree.nodes.new('ShaderNodeMapping')
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = image
    if projection == uv_core.ATTRIBUTE_UV:
        # Peça de biblioteca: o GeoNodeCutpart grava `uv_map` (FLOAT_VECTOR, CORNER) e não tem layer de UV (T001).
        coords = tree.nodes.new('ShaderNodeAttribute')
        coords.attribute_type = 'GEOMETRY'
        coords.attribute_name = uv_core.ATRIBUTO_UV
        entrada_vetor = coords.outputs['Vector']
        tex.projection = 'FLAT'
        tex.extension = 'REPEAT'
    elif projection == uv_core.UV:
        coords = tree.nodes.new('ShaderNodeUVMap')
        coords.uv_map = uv_core.LAYER_UV
        entrada_vetor = coords.outputs['UV']
        tex.projection = 'FLAT'
        tex.extension = 'REPEAT'
    else:
        # Pedido explícito de caixa (só o revestimento de parede): o alvo não tem layer de UV.
        coords = tree.nodes.new('ShaderNodeTexCoord')
        entrada_vetor = coords.outputs['Object']
        tex.projection = 'BOX'
        tex.projection_blend = 0.2
    sx, sy = 1.0 / max(width / 1000.0, 1e-4), 1.0 / max(height / 1000.0, 1e-4)
    mapping.inputs['Scale'].default_value = (sx, sy, sy)
    if rotated:
        mapping.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(90.0))
    coords.location, mapping.location, tex.location = (-900, 0), (-700, 0), (-450, 0)
    tree.links.new(entrada_vetor, mapping.inputs['Vector'])
    tree.links.new(mapping.outputs['Vector'], tex.inputs['Vector'])
    tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    # Calibração inicial do veio da imagem (RF-061; editável no painel da peça): detectada no conteúdo
    # (Seção 2) — a foto da madeira não segue a proporção do arquivo — ou, sem leitura, o palpite pelo tamanho.
    mat[grain.CALIBRATION] = _calibracao_da_imagem(image)
    grain.ensure_graph(mat)
    _attach_pbr(mat, texture_id)
    return mat


def _attach_pbr(mat, texture_id):
    """073 (T018): normal, rugosidade e metálico da textura do pacote, no mesmo mapeamento da cor."""
    if not texture_id:
        return
    from ..texture_library import catalog, pbr
    entry = catalog.pbr_item(texture_id)
    if entry and pbr.attach(mat, entry):
        from ..texture_library import grain
        grain.ensure_graph(mat)


def apply_image(objs, path, size_mm):
    """Aplica a imagem escolhendo a projeção pelo alvo (018, T012, D-03, D-14)."""
    mudou = 0
    for obj in targets(objs):
        mat = image_material(path, size_mm, projection=projection_for(obj))
        if common.set_cutpart_material(obj, mat):
            mudou += 1
    return mudou
