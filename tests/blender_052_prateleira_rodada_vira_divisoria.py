"""Prateleira rotacionada fora do editor vira divisória com o comprimento ajustado (bug 052).

    blender --background --factory-startup --python tests/blender_052_prateleira_rodada_vira_divisoria.py

Sequência do Leonardo: pegar uma PRATELEIRA, ROTACIONAR fora do editor (virando divisória), entrar no
EDIT MODE e AJUSTAR AS EXTREMIDADES dela (mudar o comprimento/pontas); ao abrir o editor, ela NÃO
APARECE MAIS — nem como prateleira, nem como divisória.

Causa-raiz (sonda 052c): a peça rodada some do mapa de chapas legíveis (`_posicao_legivel`), então o sync
a vê sem principal; `_objeto_da_peca_existe` exigia o nome do spec (\"Prateleira\"), mas a segunda
prateleira se chama \"Prateleira.001\" na cena — a peça parecia apagada e a sincronização adotava a
remoção dela (a divisão saía do spec). Além disso, mesmo quando a peça sobrevivía (a primeira
prateleira, de nome certo), o giro era ignorado e o Gerar seguinte desfazia o trabalho fora do editor.

A correção adota o giro como troca de eixo (o Girar/Rotacionar do editor, decisão 12): a tábua rodada
90° vira divisória com a posição lida da tábua; a existência passa a casar por uid/origem, sem exigir
o nome do spec. O comprimento da divisória é o do modelo (como no Rotacionar do editor): com outra
prateleira no vão, ela vai até a próxima prateleira; sem outra, atravessa o vão inteiro — o comprimento
ajustado nas extremidades.

1. sessão viva: rodar a 'Prateleira.001' 90° em Y sobre o centro + esticar as pontas até o vão
   (z 15..785) → o sync NÃO adota remoção e a divisão vira VERTICAL na posição da tábua;
1b. uma prateleira só: o mesmo giro → a divisória atravessa o vão inteiro (o comprimento ajustado);
2. abrir o editor depois (a sequência exata do Leonardo, sessão nova): o mesmo, com a 'Prateleira';
3. inclinação pequena (0,26 rad, 046): não gira nem some — a remoção não é adotada;
4. a peça apagada de verdade fora do editor continua sendo adotada como remoção (046).

O ensaio FALHA no código antigo (prove com `git stash`): no fluxo 1 a divisão some do spec
(`remocoes_adotadas` 1); nos fluxos 1b e 2 a peça fica HORIZONTAL.
"""

import math
import os
import sys
import traceback
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.armario_v2 import window  # noqa: E402
from caffmob_draw.selection import component_props  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def registrar_propriedades():
    if not hasattr(bpy.types.Object, "btm_armario"):
        props_mod.register()
    if not hasattr(bpy.types.Scene, "btm_component_select"):
        component_props.register()


def montar_armario(divisoes):
    """Armário 600 x 800 x 150 com as divisórias pedidas, gerado."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.btm_component_select = True
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 600.0
    armario.altura = 800.0
    armario.profundidade = 150.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0
    ops.gravar_divisoes(armario, list(divisoes))
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    assert gerou, f"o armário não gerou: {avisos}"
    return raiz


def abrir_sessao(raiz):
    """Sessão nova no armário, sincronizada (a abertura do editor)."""
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    mudou, info = window.sincronizar(sessao, forcar=True)
    return sessao, mudou, info


def centro_mundo(obj):
    cantos = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return Vector(((min(c.x for c in cantos) + max(c.x for c in cantos)) / 2.0,
                   (min(c.y for c in cantos) + max(c.y for c in cantos)) / 2.0,
                   (min(c.z for c in cantos) + max(c.z for c in cantos)) / 2.0))


def rodar_sobre_centro(obj):
    """Roda 90° em Y sobre o centro da tábua (o R da viewport, pivô mediano): vira divisória."""
    centro = centro_mundo(obj)
    obj.rotation_euler = (0.0, math.radians(90.0), 0.0)
    obj.location = centro - Vector((centro.z, centro.y, -centro.x))
    bpy.context.view_layer.update()


def ajustar_pontas(obj, z_min_mm=15.0, z_max_mm=785.0):
    """Edit Mode: ajustar as extremidades da tábua rodada — as pontas vão para z_min/z_max (mm)."""
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    import bmesh
    malha = bmesh.from_edit_mesh(obj.data)
    mundos = [(v, (obj.matrix_world @ v.co).z) for v in malha.verts]
    z_min = min(z for _v, z in mundos)
    z_max = max(z for _v, z in mundos)
    for vertice, z_mundo in mundos:
        alvo = None
        if abs(z_mundo - z_min) < 1e-6:
            alvo = z_min_mm / 1000.0
        elif abs(z_mundo - z_max) < 1e-6:
            alvo = z_max_mm / 1000.0
        if alvo is None:
            continue
        mundo = obj.matrix_world @ vertice.co
        mundo.z = alvo
        vertice.co = obj.matrix_world.inverted() @ mundo
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()


def caixa_mundo(obj):
    cantos = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return (round(min(c.x for c in cantos) * 1000.0, 1), round(min(c.y for c in cantos) * 1000.0, 1),
            round(min(c.z for c in cantos) * 1000.0, 1), round(max(c.x for c in cantos) * 1000.0, 1),
            round(max(c.y for c in cantos) * 1000.0, 1), round(max(c.z for c in cantos) * 1000.0, 1))


def caixa_peca(peca):
    return tuple(round(v, 1) for c in peca['box'] for v in c)


def divisoes(raiz):
    return [(d.uid, d.eixo, d.posicao) for d in ops.divisoes_do_armario(raiz.btm_armario)]


def peca_por_origem(raiz, origem):
    _spec, pecas = preview_mod.estado_da_raiz(raiz)
    return [p for p in pecas if p.get('origem_uid') == origem]


def objeto_por_origem(raiz, origem):
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and getattr(parte, 'origem', '') == origem:
            return filho
    return None


def main():
    divisoes_base = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                     vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]

    # 1. Sessão viva: rodar a 'Prateleira.001' (a segunda) + ajustar as pontas até o vão.
    env.clean_scene()
    raiz = montar_armario(divisoes_base)
    sessao, _mudou, _info = abrir_sessao(raiz)
    sessao.snapshot = ops.snapshot_de(raiz)
    prat2 = next(f for f in raiz.children if f.name == 'Prateleira.001')
    rodar_sobre_centro(prat2)
    ajustar_pontas(prat2)
    check("1: a tábua rodada e ajustada mede 15 mm x 150 mm x 770 mm",
          caixa_mundo(prat2) == (-7.5, -150.0, 15.0, 7.5, 0.0, 785.0), str(caixa_mundo(prat2)))
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("1: o sync adota a posição (o giro) e nenhuma remoção",
          mudou and info.get('posicoes_adotadas') == 1 and not info.get('remocoes_adotadas'), str(info))
    check("1: a divisão vira VERTICAL na posição da tábua (280 mm, grade de 5 mm)",
          divisoes(raiz) == [('prat-1', 'HORIZONTAL', 250.0), ('prat-2', 'VERTICAL', 280.0)],
          str(divisoes(raiz)))
    pecas = peca_por_origem(raiz, 'prat-2')
    check("1: o preview mostra a divisória até a próxima prateleira (como o Rotacionar)",
          len(pecas) == 1 and pecas[0]['papel'] == 'DIVISORIA'
          and caixa_peca(pecas[0]) == (-5.0, -150.0, 15.0, 10.0, 0.0, 265.0),
          str(None if not pecas else caixa_peca(pecas[0])))
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("1: o Gerar mantém a divisória (não desfaz o giro)", gerou
          and objeto_por_origem(raiz, 'prat-2') is not None
          and caixa_mundo(objeto_por_origem(raiz, 'prat-2')) == (-5.0, -150.0, 15.0, 10.0, 0.0, 265.0),
          str(None if objeto_por_origem(raiz, 'prat-2') is None
              else caixa_mundo(objeto_por_origem(raiz, 'prat-2'))))

    # 1b. Uma prateleira só: a divisória atravessa o vão inteiro (o comprimento ajustado).
    env.clean_scene()
    raiz = montar_armario([vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0)])
    sessao, _mudou, _info = abrir_sessao(raiz)
    prat1 = next(f for f in raiz.children if f.name == 'Prateleira')
    rodar_sobre_centro(prat1)
    ajustar_pontas(prat1)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("1b: o sync adota o giro e nenhuma remoção",
          mudou and info.get('posicoes_adotadas') == 1 and not info.get('remocoes_adotadas'), str(info))
    check("1b: a divisão vira VERTICAL na posição da tábua",
          divisoes(raiz) == [('prat-1', 'VERTICAL', 280.0)], str(divisoes(raiz)))
    pecas = peca_por_origem(raiz, 'prat-1')
    check("1b: a divisória tem o comprimento ajustado (z 15..785, o vão inteiro)",
          len(pecas) == 1 and pecas[0]['papel'] == 'DIVISORIA'
          and caixa_peca(pecas[0]) == (-5.0, -150.0, 15.0, 10.0, 0.0, 785.0),
          str(None if not pecas else caixa_peca(pecas[0])))

    # 2. A sequência exata do Leonardo: rodar + ajustar fora do editor, depois abrir o editor.
    env.clean_scene()
    raiz = montar_armario(divisoes_base)
    window.encerrar_sessao()
    prat1 = next(f for f in raiz.children if f.name == 'Prateleira')
    rodar_sobre_centro(prat1)
    ajustar_pontas(prat1)
    sessao, _mudou, info = abrir_sessao(raiz)
    check("2: ao abrir o editor, o sync adota o giro e nenhuma remoção",
          info.get('posicoes_adotadas') == 1 and not info.get('remocoes_adotadas'), str(info))
    check("2: a peça aparece como divisória",
          divisoes(raiz) == [('prat-1', 'VERTICAL', 280.0), ('prat-2', 'HORIZONTAL', 500.0)],
          str(divisoes(raiz)))
    pecas = peca_por_origem(raiz, 'prat-1')
    check("2: o preview mostra a divisória até a próxima prateleira",
          len(pecas) == 1 and pecas[0]['papel'] == 'DIVISORIA'
          and caixa_peca(pecas[0]) == (-5.0, -150.0, 15.0, 10.0, 0.0, 515.0),
          str(None if not pecas else caixa_peca(pecas[0])))

    # 3. Inclinação pequena não gira nem some (046).
    env.clean_scene()
    raiz = montar_armario(divisoes_base)
    sessao, _mudou, _info = abrir_sessao(raiz)
    sessao.snapshot = ops.snapshot_de(raiz)
    prat2 = next(f for f in raiz.children if f.name == 'Prateleira.001')
    prat2.rotation_euler = (0.0, 0.0, 0.26)
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("3: a peça inclinada não vira divisória nem é adotada como remoção",
          not info.get('posicoes_adotadas') and not info.get('remocoes_adotadas')
          and divisoes(raiz) == [('prat-1', 'HORIZONTAL', 250.0), ('prat-2', 'HORIZONTAL', 500.0)],
          str(info))

    # 4. A peça apagada de verdade fora do editor continua sendo adotada como remoção (046).
    prat2 = next(f for f in raiz.children if f.name == 'Prateleira.001')
    bpy.data.objects.remove(prat2, do_unlink=True)
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("4: a remoção da peça apagada fora continua sendo adotada",
          mudou and info.get('remocoes_adotadas') == 1
          and [d[0] for d in divisoes(raiz)] == ['prat-1'], str(info))


try:
    main()
except Exception:
    traceback.print_exc()
    FALHAS.append("exceção no roteiro")

print(f"blender_052_prateleira_rodada_vira_divisoria: {'OK' if not FALHAS else 'FALHAS: ' + ', '.join(FALHAS)}",
      flush=True)
os._exit(1 if FALHAS else 0)
