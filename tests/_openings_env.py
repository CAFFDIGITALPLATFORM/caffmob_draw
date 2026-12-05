"""Caixa de porta ou janela montada como o modal de colocação monta (`doors_windows._PlaceWallObjectBase`), sem a
interação: caixa `GeoNodeCage` com a bandeira, o símbolo 2D (portas) e o texto. Usado pelas fumaças da feature 010."""

import math

import bpy

from caffmob_draw import hb_types
from caffmob_draw.hb_details import GeoNodeText
from caffmob_draw.operators import doors_windows as dw


def boolean_da_porta(parede, porta):
    """O modificador BOOLEAN da parede que corta o vão desta porta/janela, ou None.

    Desde BUG-20261204-CORTE o objeto do boolean é a caixa de malha `Corte_<uid8>`, não a própria abertura:
    casa pela caixa (`btm_opening` com o nome da porta e marcador `IS_WALL_CUTTER`), pelo nome do modificador
    (`Boolean_<uid8>`) ou, para arquivos antigos, pela própria porta. Implementação independente do helper do
    addon (`doors_windows.boolean_da_abertura`): o teste não pode passar por cima de um erro do helper.
    """
    uid8 = ""
    try:
        uid8 = porta.btm_opening_real.uid[:8]
    except Exception:
        pass
    for mod in parede.modifiers:
        if mod.type != 'BOOLEAN':
            continue
        alvo = mod.object
        if alvo is None:
            continue
        if alvo is porta:
            return mod
        if uid8 and (alvo.name == "Corte_" + uid8 or mod.name == "Boolean_" + uid8):
            return mod
        if alvo.get('IS_WALL_CUTTER') and alvo.get('btm_opening') == porta.name:
            return mod
    return None


def _ponto_dentro(px, pz, verts2d):
    """Ponto (x, z) dentro do polígono 2D (ray casting)."""
    dentro = False
    n = len(verts2d)
    for i in range(n):
        x1, z1 = verts2d[i]
        x2, z2 = verts2d[(i + 1) % n]
        if (z1 > pz) != (z2 > pz):
            xinters = (pz - z1) * (x2 - x1) / (z2 - z1) + x1
            if px < xinters:
                dentro = not dentro
    return dentro


def vao_atravessa(parede, porta):
    """True se o vão está aberto de lado a lado na malha avaliada da parede (BUG-20261204-COPLANAR).

    Amostra 9 pontos dentro do vão (do `Dim X`/`Dim Z` da caixa, no referencial da parede) e confere que nenhum
    polígono da malha avaliada cobre um ponto de amostra. Um boolean cuja caixa cortadora é coplanar com uma
    face da parede deixa a face cobrindo o vão (bolso cego) e este teste pega.
    """
    geo = hb_types.GeoNodeCage(porta)
    largura = float(geo.get_input('Dim X'))
    altura = float(geo.get_input('Dim Z'))
    x0, z0 = porta.location.x, porta.location.z
    pontos = [(x0 + largura * fx, z0 + altura * fz) for fx in (0.15, 0.5, 0.85) for fz in (0.2, 0.5, 0.8)]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = parede.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        for px, pz in pontos:
            for p in me.polygons:
                vs = [me.vertices[i].co for i in p.vertices]
                ys = [v.y for v in vs]
                if max(ys) - min(ys) > 0.01:
                    continue            # só as faces da parede (planas em Y); jambas e laterais não cobrem o vão
                if _ponto_dentro(px, pz, [(v.x, v.z) for v in vs]):
                    return False
    finally:
        ev.to_mesh_clear()
    return True


def make_cage(kind='DOOR', leaf_w=0.80, leaf_h=2.10, wall=0.15, inside=True, left=False, location=(0, 0, 0),
              window_w=1.2, window_h=1.0):
    cage = hb_types.GeoNodeCage()
    window = kind == 'WINDOW'
    cage.create("Window" if window else "Door")
    cage.obj['IS_WINDOW_BP' if window else 'IS_ENTRY_DOOR_BP'] = True
    cage.set_input('Dim X', window_w if window else dw._leaf_to_hole(kind, 'X', leaf_w * (2 if kind == 'DOUBLE_DOOR' else 1)))
    cage.set_input('Dim Y', wall)
    cage.set_input('Dim Z', window_h if window else dw._leaf_to_hole(kind, 'Z', leaf_h))
    cage.obj.btm_opening_real.kind = kind
    cage.obj.location = location
    if kind in ('DOOR', 'DOUBLE_DOOR'):
        swing = hb_types.GeoNodeDoorSwing()
        swing.create('Door Swing Annotation')
        swing.obj.parent = cage.obj
        swing.set_input('Dim X', cage.get_input('Dim X'))
        swing.set_input('Dim Y', wall)
        swing.set_input('Swing Inside', inside)
        swing.set_input('Is Left', left)
        swing.set_input('Is Double', kind == 'DOUBLE_DOOR')
    text = GeoNodeText()
    text.create("Window Text" if window else "Door Text", "WINDOW" if window else "DOOR", 0.1)
    text.obj.parent = cage.obj
    text.obj.rotation_euler.x = math.radians(90)
    bpy.context.view_layer.update()
    return cage.obj
