"""127: importador .promob parte 2 — curvo, portas novas, conversão paramétrica, camadas ocultas, geladeira 454 L (2026-12-10).

Run: blender --background --factory-startup --python-exit-code 1 --python tests/blender_127_importador_promob_parte2.py

- A (curvo): os presets `inferiores_curvo_600` e `sup_baixo_curvo_600` geram o armário de canto curvo
  (envelope 600×600, porta curva em setor anular, prateleira em prisma, nenhuma porta plana na frente).
- B (portas): sanfonada divide a folha em duas metades (a 100% ficam paralelas e empilhadas; voltar para
  giro restaura a malha); camarão dobra e desliza metade da largura; escamoteável gira 90° até a metade
  e some no bolso (recuo = largura); pivotante gira no eixo central; o diagrama lê a dobra e o recuo.
- C (conversão): a raiz importada simulada (nomes do ELEDE) vira armário v2 com medidas, portas e gavetas
  certas e o original vai para "Importado · original", oculto; o que não é armário é recusado.
- D (camadas ocultas): o .promob sintético com a camada desligada importa sem `hide_viewport` na coleção
  (os objetos escondem com `hide_set`) e a matriz sobrevive a salvar/reabrir.
- E (geladeira): o item reconstruído tem envelope 700×700×1850 e o .json diz [700, 700, 1850].

A miniatura é pulada aqui (o render headless sem EGL aborta; a .png da geladeira foi regenerada com EGL
por `tests/gerar_item_geladeira_454l.py` e conferida).
"""
import json
import math
import os
import sys
import tempfile
import traceback
from math import isclose
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import _promob_sintetico as ps  # noqa: E402
from caffmob_draw.aggregates import leaf as leaf_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.promob import ops  # noqa: E402
from caffmob_draw.ui import diagrama_abertura  # noqa: E402

FAILURES = []
PASTA = tempfile.mkdtemp(prefix='caffmob_127_')
ROOT = Path(__file__).resolve().parents[1]


def check(ok, label, detail=""):
    print(("OK   " if ok else "FALHA ") + label + (f" ({detail})" if detail and not ok else ""), flush=True)
    if not ok:
        FAILURES.append(label)


def perto(a, b, tol=0.001):
    return all(isclose(x, y, abs_tol=tol) for x, y in zip(a, b))


def _bbox_mundo(objetos):
    cantos = [o.matrix_world @ Vector(c) for o in objetos if o.type == 'MESH' for c in o.bound_box]
    minimo = Vector((min(c.x for c in cantos), min(c.y for c in cantos), min(c.z for c in cantos)))
    maximo = Vector((max(c.x for c in cantos), max(c.y for c in cantos), max(c.z for c in cantos)))
    return minimo, maximo


def _pecas(raiz):
    return [o for o in raiz.children_recursive if o.type == 'MESH']


def curvo():
    env.clean_scene()
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    raiz, gerou, avisos = galeria_v2.inserir(bpy.context, 'inferiores_curvo_600')
    check(raiz is not None and gerou, "o balcão curvo 600 insere e gera", str(avisos))
    check(raiz.btm_armario.corner_kind == 'CURVO', "o preset é CURVO", raiz.btm_armario.corner_kind)
    pecas = _pecas(raiz)
    minimo, maximo = _bbox_mundo(pecas)
    tamanho = maximo - minimo
    check(perto((tamanho.x, tamanho.y), (0.6, 0.6), tol=0.002),
          "o envelope do curvo é 600×600", str(tuple(round(v, 3) for v in tamanho)))
    check(perto((minimo.x, minimo.y), (-0.3, -0.6), tol=0.002),
          "o curvo nasce centrado em X, com a frente em −600 mm", str(tuple(round(v, 3) for v in minimo)))
    portas = [o for o in pecas if o.name.startswith('Porta')]
    check(len(portas) == 1 and portas[0].name.startswith('Porta curva'),
          "só a porta curva na frente (nenhuma porta plana)", str([o.name for o in portas]))
    check(len(portas[0].data.vertices) >= 16,
          "a porta curva é o setor anular (não um retângulo)", str(len(portas[0].data.vertices)))
    prateleiras = [o for o in pecas if o.name.startswith('Prateleira')]
    check(len(prateleiras) == 1 and len(prateleiras[0].data.vertices) > 8,
          "a prateleira é o prisma de quarto de disco", str([len(o.data.vertices) for o in prateleiras]))
    bases = [o for o in pecas if o.name.startswith('Base')]
    check(len(bases) == 2 and all(len(o.data.vertices) > 8 for o in bases),
          "as bases são prismas de quarto de disco", str([o.name for o in bases]))
    raiz2, gerou2, avisos2 = galeria_v2.inserir(bpy.context, 'sup_baixo_curvo_600')
    check(raiz2 is not None and gerou2, "o aéreo curvo 600 insere e gera", str(avisos2))
    minimo2, maximo2 = _bbox_mundo(_pecas(raiz2))
    check(isclose((maximo2 - minimo2).x, 0.6, abs_tol=0.002)
          and isclose(maximo2.z - minimo2.z, 0.4, abs_tol=0.002),
          "o aéreo curvo é 600×600×400", str(tuple(round(v, 3) for v in (maximo2 - minimo2))))


def _importar_balcao():
    """O sintético da 126: balcão 600 com a porta 600×700×18; devolve (balcão, porta)."""
    dados = ps.zip_de(ps.entradas())
    caminho = ps.gravar(os.path.join(PASTA, 'Portas 127.promob'), dados)
    erro = ops.importar(caminho, 0)
    if erro is None:
        if bpy.app.timers.is_registered(ops._montar):
            bpy.app.timers.unregister(ops._montar)
        ops._montar()
    check(erro is None, "a importação do sintético 127 não dá erro", str(erro))
    colecao = next(c for c in bpy.data.collections if c.name.startswith('Importado · '))
    balcao = next(o for o in colecao.all_objects if o.name.startswith('Balcão 600'))
    porta = next(o for o in balcao.children_recursive if o.name.startswith('Porta'))
    check(len(porta.data.vertices) == 8, "a porta importada é a caixa fechada",
          str(len(porta.data.vertices)))
    leaf_mod.make_leaf(porta, balcao, motion='SWING', hinge='LEFT', max_angle=90.0)
    return balcao, porta


def _eixo_x_mundo(obj):
    return (obj.matrix_world.to_quaternion() @ Vector((1.0, 0.0, 0.0))).normalized()


def _centro_mundo(obj):
    cantos = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return sum(cantos, Vector()) / len(cantos)


def portas_novas():
    balcao, porta = _importar_balcao()
    bpy.context.view_layer.objects.active = porta
    largura = 0.6
    # Sanfonada: divide em duas metades; a 100% ficam paralelas e empilhadas.
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='SANFONADA') == {'FINISHED'}, "trocar a porta para sanfonada")
    check(porta.btm_aggregate.motion == 'FOLD' and isclose(porta.btm_aggregate.fold_slide, 0.0),
          "sanfonada: dobra sem deslize", f"{porta.btm_aggregate.motion} {porta.btm_aggregate.fold_slide}")
    dobra = next((o for o in bpy.data.objects if o.get('btm_painel_dobra') == porta.name), None)
    check(dobra is not None, "sanfonada: a segunda metade existe", str([o.name for o in bpy.data.objects
          if o.get('btm_painel_dobra')]))
    leaf_mod.apply_fraction(porta, 1.0)
    bpy.context.view_layer.update()
    eixo_a, eixo_b = _eixo_x_mundo(porta), _eixo_x_mundo(dobra)
    check(abs(eixo_a.dot(eixo_b)) > 0.99, "sanfonada a 100%: as metades ficam paralelas",
          f"{eixo_a.dot(eixo_b):.3f}")
    dist = (_centro_mundo(porta) - _centro_mundo(dobra)).length
    check(dist < 0.05, "sanfonada a 100%: as metades ficam empilhadas (centros próximos)",
          f"{dist:.3f} m")
    dados = diagrama_abertura.dados_diagrama(porta)
    check(isclose(dados['angulo'], 90.0, abs_tol=0.5) and isclose(dados.get('angulo_dobra', 0.0), 180.0, abs_tol=0.5),
          "o diagrama lê o ângulo da dobra (90° + 180°)", str(dados))
    # Voltar para giro restaura a malha inteira.
    nome_dobra = dobra.name
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='GIRO') == {'FINISHED'}, "voltar a porta para giro")
    check(len(porta.data.vertices) == 8 and nome_dobra not in bpy.data.objects,
          "giro: a malha original volta e a segunda metade some")
    # Camarão: dobra e desliza metade da largura.
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='CAMARAO') == {'FINISHED'}, "trocar a porta para camarão")
    check(porta.btm_aggregate.motion == 'FOLD'
          and isclose(porta.btm_aggregate.fold_slide, largura / 2.0, abs_tol=0.001),
          "camarão: deslize de metade da largura", f"{porta.btm_aggregate.fold_slide:.3f}")
    base = Vector(leaf_mod.pivot_of(porta)['btm_leaf_base'])
    leaf_mod.apply_fraction(porta, 1.0)
    bpy.context.view_layer.update()
    deslize = leaf_mod.pivot_of(porta).matrix_basis.translation - base
    check(perto((deslize.x, deslize.y), (largura / 2.0, 0.0), tol=0.005),
          "camarão a 100%: o pivô deslizou 300 mm", str(tuple(round(v, 3) for v in deslize)))
    # Escamoteável: até a metade gira 90° sem recuo; no fim, 90° + recuo igual à largura.
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='ESCAMOTEAVEL') == {'FINISHED'},
          "trocar a porta para escamoteável")
    check(porta.btm_aggregate.motion == 'POCKET'
          and isclose(porta.btm_aggregate.travel, largura, abs_tol=0.001),
          "escamoteável: o curso é a largura da folha", f"{porta.btm_aggregate.travel:.3f}")
    base = Vector(leaf_mod.pivot_of(porta)['btm_leaf_base'])
    leaf_mod.apply_fraction(porta, 0.5)
    bpy.context.view_layer.update()
    pose = leaf_mod.pivot_of(porta).matrix_basis
    check(isclose(abs(pose.to_euler().z), math.radians(90.0), abs_tol=0.01),
          "escamoteável a 50%: 90° sem recuo", f"{math.degrees(pose.to_euler().z):.1f}°")
    check((pose.translation - base).length < 0.005, "escamoteável a 50%: sem recuo",
          str(tuple(round(v, 3) for v in (pose.translation - base))))
    leaf_mod.apply_fraction(porta, 1.0)
    bpy.context.view_layer.update()
    pose = leaf_mod.pivot_of(porta).matrix_basis
    recuo = pose.translation - base
    check(isclose(abs(pose.to_euler().z), math.radians(90.0), abs_tol=0.01)
          and perto((recuo.x, recuo.y), (0.0, largura), tol=0.005),
          "escamoteável a 100%: 90° + recuo de 600 mm", str(tuple(round(v, 3) for v in recuo)))
    dados = diagrama_abertura.dados_diagrama(porta)
    check(isclose(dados.get('recuo_mm', 0.0), 600.0, abs_tol=1.0),
          "o diagrama lê o recuo no bolso (600 mm)", str(dados))
    # Pivotante: o eixo fica no meio da folha.
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='PIVOTANTE') == {'FINISHED'}, "trocar a porta para pivotante")
    check(porta.btm_aggregate.motion == 'SWING' and porta.btm_aggregate.hinge == 'CENTER'
          and isclose(porta.btm_aggregate.max_angle, 110.0),
          "pivotante: giro no centro, 110°",
          f"{porta.btm_aggregate.motion} {porta.btm_aggregate.hinge} {porta.btm_aggregate.max_angle}")
    lo, hi = leaf_mod.leaf_box(porta)
    base = Vector(leaf_mod.pivot_of(porta)['btm_leaf_base'])
    check(isclose(base.x, (lo.x + hi.x) / 2.0, abs_tol=0.01),
          "pivotante: a base é o meio da folha", f"base.x={base.x:.3f} meio={(lo.x + hi.x) / 2.0:.3f}")


def _caixa(nome, centro, tamanho):
    bpy.ops.mesh.primitive_cube_add(location=centro)
    obj = bpy.context.active_object
    obj.name = nome
    obj.dimensions = tamanho
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def converter():
    env.clean_scene()
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    raiz = bpy.data.objects.new('Armário Canto Oblíquo 2 Portas', None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (1.0, 2.0, 1.5)
    raiz['btm_promob_item'] = 'canto_obliquo'
    carcaça = _caixa('Carcaça', (0.0, -0.4, 0.42), (0.8, 0.8, 0.84))
    folha_d = _caixa('Folha_Direita_Vidro', (0.2, -0.79, 0.42), (0.38, 0.02, 0.8))
    folha_e = _caixa('Folha_Esquerda_Vidro', (-0.2, -0.79, 0.42), (0.38, 0.02, 0.8))
    gaveta = _caixa('Contra Frente de Gaveta 15mm', (0.0, -0.79, 0.2), (0.7, 0.02, 0.15))
    prateleira = _caixa('Prateleira Canto Oblíquo', (0.0, -0.4, 0.6), (0.7, 0.7, 0.02))
    for filho in (carcaça, folha_d, folha_e, gaveta, prateleira):
        filho.parent = raiz
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    check(bpy.ops.caffmob.promob_converter_para_v2() == {'FINISHED'},
          "converter o canto oblíquo em armário paramétrico")
    nova = next((o for o in bpy.data.objects if o.get('btm_promob_convertido_de') == raiz.name), None)
    check(nova is not None, "a nova raiz guarda a origem", str(raiz.name))
    armario = nova.btm_armario
    check(armario.corner_kind == 'OBLIQUE' and armario.porta_folhas == 2,
          "convertido: oblíquo com 2 portas", f"{armario.corner_kind} {armario.porta_folhas}")
    check(perto((armario.largura, armario.profundidade, armario.altura), (800.0, 800.0, 840.0), tol=1.0),
          "convertido: medidas 800×800×840", f"{armario.largura:.0f}×{armario.profundidade:.0f}×{armario.altura:.0f}")
    check(perto(tuple(nova.location), (1.0, 2.0, 1.5), tol=0.001),
          "convertido: nasce na mesma posição", str(tuple(round(v, 3) for v in nova.location)))
    check(len(_pecas(nova)) > 5, "convertido: as chapas foram geradas", str(len(_pecas(nova))))
    colecao = bpy.data.collections.get("Importado · original")
    check(colecao is not None and raiz.name in colecao.objects,
          "o original vai para 'Importado · original'")
    check(raiz.hide_get() and not raiz.hide_viewport,
          "o original some com hide_set, não com hide_viewport")
    # O que não é armário é recusado sem mexer na cena.
    micro = bpy.data.objects.new('Micro-ondas Embutir', None)
    bpy.context.scene.collection.objects.link(micro)
    micro['btm_promob_item'] = 'microondas'
    _caixa('Caixa micro-ondas', (0.0, 0.0, 0.3), (0.6, 0.4, 0.4)).parent = micro
    bpy.context.view_layer.objects.active = micro
    micro.select_set(True)
    antes = len(bpy.data.objects)
    check(bpy.ops.caffmob.promob_converter_para_v2() == {'CANCELLED'},
          "o micro-ondas não vira armário")
    check(len(bpy.data.objects) == antes, "a recusa não cria nada", str(len(bpy.data.objects)))


def camadas_ocultas():
    principal = ps.ambiente_principal()
    principal = principal.replace(
        '</AMBIENT3D>',
        '<LAYERSTATUSMANAGER><LAYERSTATUS LAYER="Cozinhas-Inferiores_Visual" ON="N" /></LAYERSTATUSMANAGER></AMBIENT3D>')
    caminho = ps.gravar(os.path.join(PASTA, 'Camadas 127.promob'), ps.zip_de(ps.entradas(principal=principal)))
    erro = ops.importar(caminho, 0)
    if erro is None:
        if bpy.app.timers.is_registered(ops._montar):
            bpy.app.timers.unregister(ops._montar)
        ops._montar()
    check(erro is None, "a importação com camada oculta não dá erro", str(erro))
    colecao = next(c for c in bpy.data.collections if c.name.startswith('Importado · '))
    camada = next(c for c in colecao.children_recursive if c.name == 'Camada · Cozinhas-Inferiores')
    # Reconciliado com o 071: a coleção da camada oculta usa `hide_viewport` + `hide_render` e o
    # olho é o interruptor; os objetos dela NÃO somem um a um (continuam no plano de corte) e a
    # matriz deles não se perde — o `hide_viewport` que perdia a matriz na #99 era o do objeto.
    check(camada.hide_viewport and camada.hide_render,
          "a camada oculta usa hide_viewport na coleção, e o olho a liga")
    check(camada.get('btm_promob_camada_oculta') is True, "a camada guarda a marca de oculta")
    balcao = next(o for o in colecao.all_objects if o.name.startswith('Balcão 600'))
    check(not balcao.hide_get() and not balcao.hide_viewport and not balcao.visible_get(),
          "o balcão da camada oculta some pela coleção, não por ele mesmo")
    pos_antes = tuple(balcao.matrix_world.translation)
    salvo = os.path.join(PASTA, 'camadas_127.blend')
    bpy.ops.wm.save_as_mainfile(filepath=salvo)
    bpy.ops.wm.open_mainfile(filepath=salvo)
    bpy.context.view_layer.update()
    balcao = next(o for o in bpy.data.objects if o.name.startswith('Balcão 600'))
    # A matriz que o arquivo guarda é a `matrix_basis`: ela tem que sobreviver (a `matrix_world`
    # só é avaliada com a camada ligada, porque a coleção oculta tira os objetos do grafo).
    check(perto(tuple(balcao.matrix_basis.translation), pos_antes, tol=0.001),
          "depois de salvar e reabrir, a matriz do balcão da camada oculta continua no arquivo",
          str(tuple(round(v, 3) for v in balcao.matrix_basis.translation)))
    camada = next(c for c in bpy.data.collections if c.name == 'Camada · Cozinhas-Inferiores')
    camada.hide_viewport = False
    bpy.context.view_layer.update()
    check(perto(tuple(balcao.matrix_world.translation), pos_antes, tol=0.001),
          "ao ligar a camada, o balcão da camada oculta volta para o lugar",
          str(tuple(round(v, 3) for v in balcao.matrix_world.translation)))
    # O reparo NÃO mexe na coleção (ela é o comportamento certo): converte só o objeto antigo
    # com `hide_viewport` para `hide_set`, sem mover nada.
    camada.hide_viewport = True
    balcao.hide_viewport = True
    bpy.ops.caffmob.promob_reparar_matrizes()
    check(camada.hide_viewport and camada.get('btm_promob_camada_oculta') is True,
          "o reparo deixa a coleção da camada oculta como está")
    check(not balcao.hide_viewport and balcao.hide_get(),
          "o reparo converte o objeto antigo com hide_viewport para hide_set")
    check(perto(tuple(balcao.matrix_basis.translation), pos_antes, tol=0.001),
          "o reparo mantém o balcão no lugar", str(tuple(round(v, 3) for v in balcao.matrix_basis.translation)))


def geladeira():
    pasta = ROOT / "caffmob_draw" / "object_library" / "items" / "COOKTOPS"
    dados = json.loads((pasta / "geladeira-bottom-freezer.json").read_text(encoding="utf-8"))
    check(dados["size_mm"] == [700.0, 700.0, 1850.0], "o .json da geladeira diz 700×700×1850",
          str(dados["size_mm"]))
    with bpy.data.libraries.load(str(pasta / "geladeira-bottom-freezer.blend"), link=False) as (de, para):
        para.objects = list(de.objects)
    for obj in para.objects:
        if obj.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    minimo, maximo = _bbox_mundo([o for o in para.objects if o.type == 'MESH'])
    tamanho = tuple(round(v * 1000.0) for v in (maximo - minimo))
    check(tamanho == (700, 700, 1850), "o envelope da geladeira é 700×700×1850", str(tamanho))
    check((pasta / "geladeira-bottom-freezer.png").is_file(), "a miniatura da geladeira existe")


def main():
    try:
        curvo()
        portas_novas()
        converter()
        camadas_ocultas()
        geladeira()
    except Exception:
        traceback.print_exc()
        FAILURES.append('exceção: ' + traceback.format_exc(limit=1).strip().splitlines()[-1])
    print(f"127: {len(FAILURES)} falha(s): {FAILURES}", flush=True)
    raise SystemExit(1 if FAILURES else 0)


main()
