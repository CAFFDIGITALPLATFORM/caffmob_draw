"""Aplicação da AREA no OK (item 1, V1): guarda a região na parede e materializa o contorno na face.

A região fica em `parede['btm_area_region']` (JSON: pontos em mm, deslocamento, área) e aparece no
3D como uma malha plana filha da parede, 1 mm à frente da face interna (sem z-fighting), com o
material "AREA". Reabrir o editor numa parede com região guardada edita a região existente; o OK
atualiza o mesmo contorno em vez de duplicar. A parede em si (Geometry Nodes) não muda: a região
é uma marcação sobre a face, não um recorte — o recorte da parede a partir da região fica para
uma próxima frente (o muro GN só aceita comprimento/espessura/alturas).
"""

import bpy  # type: ignore

PROP_REGIAO = 'btm_area_region'
PROP_OVERLAY = 'btm_area_overlay'
NOME_MATERIAL = "AREA"
DESLOCAMENTO_FACE_M = 0.001


def nome_overlay(parede):
    return "AREA " + parede.name


def guardar_regiao(parede, regiao):
    parede[PROP_REGIAO] = regiao.para_json()


def _material_area():
    mat = bpy.data.materials.get(NOME_MATERIAL)
    if mat is None:
        mat = bpy.data.materials.new(NOME_MATERIAL)
        mat.diffuse_color = (1.0, 0.15, 0.15, 1.0)
        mat.roughness = 1.0
    return mat


def _malha_regiao(regiao):
    """Malha plana com a região (um n-gon; os pontos anti-horários na face dão a normal para a sala)."""
    malha = bpy.data.meshes.new("AREA")
    pontos = [(x / 1000.0, 0.0, y / 1000.0) for x, y in regiao.pontos]
    malha.from_pydata(pontos, [], [tuple(range(len(pontos)))])
    malha.update()
    return malha


def aplicar(context, sessao):
    """Guarda a região na parede e cria/atualiza o contorno na face. Devolve o objeto do contorno."""
    parede = sessao.parede()
    if parede is None:
        raise ValueError("A parede do editor não existe mais na cena.")
    regiao = sessao.regiao
    ok, motivo = regiao.validar()
    if not ok:
        raise ValueError(motivo)
    guardar_regiao(parede, regiao)
    overlay = bpy.data.objects.get(nome_overlay(parede))
    if overlay is None:
        overlay = bpy.data.objects.new(nome_overlay(parede), _malha_regiao(regiao))
        context.scene.collection.objects.link(overlay)
        overlay[PROP_OVERLAY] = parede.name
    else:
        dados = overlay.data
        overlay.data = _malha_regiao(regiao)
        if dados is not None and dados.users == 0:
            bpy.data.meshes.remove(dados)
    overlay.parent = parede
    overlay.matrix_parent_inverse.identity()
    overlay.location = (0.0, -DESLOCAMENTO_FACE_M, 0.0)
    if _material_area().name not in overlay.data.materials:
        overlay.data.materials.append(_material_area())
    return overlay


def remover_overlay(parede):
    """Remove o contorno da parede (quando a região é descartada fora do editor)."""
    overlay = bpy.data.objects.get(nome_overlay(parede))
    if overlay is None:
        return False
    dados = overlay.data
    bpy.data.objects.remove(overlay, do_unlink=True)
    if dados is not None and dados.users == 0:
        bpy.data.meshes.remove(dados)
    if PROP_REGIAO in parede:
        del parede[PROP_REGIAO]
    return True
