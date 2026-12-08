"""Galeria, categoria "Peças Soltas": os 34 itens em 5 grupos, com frente 2D, e a inserção de cada peça solta —
tampo, perna de mesa, prateleira (simples e com LED) e porta de armário (giro única, giro dupla e deslizante) —
com o movimento devido no toque e a porta entrando no plano de corte (105).

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_105_galeria_pecas_soltas.py
"""

import math
import sys
import time
import traceback
import types
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.armario_v2 import pecas_avulsas as pecas_mod  # noqa: E402
from caffmob_draw.cutting import part_sources  # noqa: E402
from caffmob_draw.library_panel import categories, draw, loose_core, models_core, ops_detail  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def estado():
    return bpy.context.window_manager.btm_library


# Operador de inspeção sem janela: só `_toggle`/`_step`, com o relógio falso (padrão 096) -------------------------
def _operador_inspecao():
    from caffmob_draw.inspection import ops_inspect
    op = types.SimpleNamespace(_tweens={}, _timer=None, _exit_timer=None, _exit_requested=False)
    cls = ops_inspect.BTM_OT_InspectFronts
    for nome in ('_toggle', '_step', '_current'):
        setattr(op, nome, getattr(cls, nome).__get__(op, cls))
    return op, ops_inspect


class Relogio:
    def __init__(self, ops_inspect):
        self.agora = time.perf_counter()
        self._original = time.perf_counter
        ops_inspect.time.perf_counter = lambda: self.agora

    def restaurar(self, ops_inspect):
        ops_inspect.time.perf_counter = self._original


def passo_tempo(op, relogio, segundos):
    from caffmob_draw.armario_v2 import anim
    fim = relogio.agora + segundos
    prox = relogio.agora + 1.0 / 60.0
    while relogio.agora < fim:
        relogio.agora += 0.016
        for nome in list(anim._handles):
            funcao = anim._handles.get(nome)
            if funcao is not None:
                funcao()
        if relogio.agora >= prox:
            prox += 1.0 / 60.0
            op._step(bpy.context)
    bpy.context.view_layer.update()


def tocar(op, relogio, frente, esperar=0.45):
    op._toggle(bpy.context, frente)
    passo_tempo(op, relogio, esperar)


def delta(fechada, obj):
    """(translação em m, giro em graus) do objeto em relação à pose fechada."""
    rel = fechada.inverted() @ obj.matrix_world
    return rel.translation.length, math.degrees(rel.to_quaternion().angle)


def test_categoria_e_grupos():
    nomes = [c.name for c in categories.sidebar_categories()]
    check("categoria Peças Soltas depois de Técnico",
          nomes[:6] == ["Armários", "Portas", "Janelas", "Armários autorais", "Técnico", "Peças Soltas"],
          str(nomes[:7]))
    check("grupos na ordem Tampos/Pernas/Prateleiras/Portas/Componentes",
          loose_core.group_ids() == ['tampos', 'pernas', 'prateleiras', 'portas_armario', 'componentes'],
          str(loose_core.group_ids()))
    state = estado()
    state.category = "Peças Soltas"
    state.search = ""
    entries = draw.block_entries(state)
    check("categoria Peças Soltas lista os 34 itens", len(entries) == 34, str(len(entries)))
    check("todas as entradas são LOOSE", all(e["kind"] == 'LOOSE' for e in entries))
    check("ids BLK:LOOSE:<id>", all(e["id"] == "BLK:LOOSE:" + e["loose_id"] for e in entries))
    contagem = {gid: len([e for e in entries if e["group"] == gid]) for gid in loose_core.group_ids()}
    check("grupos com 17 tampos, 2 pernas, 2 prateleiras, 3 portas e 10 componentes",
          contagem == {'tampos': 17, 'pernas': 2, 'prateleiras': 2, 'portas_armario': 3, 'componentes': 10},
          str(contagem))
    check("nomes por extenso, sem abreviação",
          all(sigla not in e["name"] for e in entries
              for sigla in ("Ct ", "CR ", "Rec ", "Diag ", "Chanf ", " 2P", " 1P", " P ")),
          str([e["name"] for e in entries]))
    state.category = "tampos"
    check("grupo Tampos lista 17", len(draw.block_entries(state)) == 17, str(len(draw.block_entries(state))))
    state.category = "portas_armario"
    check("grupo Portas de armário lista 3", len(draw.block_entries(state)) == 3)
    state.category = "Armários"
    check("Armários continua sem peça solta", all(e["kind"] != 'LOOSE' for e in draw.block_entries(state)))


def test_registro_cruza_pecas_avulsas():
    # Todo tampo/componente/perna/prateleira do registro tem geometria em `pecas_avulsas` (mesmo id) e as medidas
    # do registro são as da caixa da geometria (largura = X, altura = Z, profundidade = Y).
    for (pid, _nome, _grupo, _modelo, _comp, _prof, _esp) in pecas_mod.PECAS:
        item = loose_core.por_id(pid)
        check(f"registro de {pid}", item is not None)
        geo = pecas_mod.geometria(pid)
        check(f"geometria de {pid}", len(geo) > 0)
        if item is not None and len(geo) == 1 and 'box' in geo[0]:
            (x0, y0, z0), (x1, y1, z1) = geo[0]['box']
            esperado = (round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3))
            check(f"medidas do registro de {pid}", item['size_mm'] == esperado,
                  f"{item['size_mm']} != {esperado}")
    check("prateleira com LED usa a tábua da prateleira",
          loose_core.por_id('prateleira_led')['size_mm'] == loose_core.por_id('prateleira')['size_mm']
          and loose_core.por_id('prateleira_led')['led'] is True)


def test_simbolos():
    box = (0.0, 0.0, 100.0, 100.0)
    for item in loose_core.entries():
        shapes = models_core.loose_thumb_shapes(item['loose_id'], item['group'], item['size_mm'], box)
        total = sum(len(shapes[k]) for k in ("rects", "filled", "circles", "dots", "lines"))
        check(f"símbolo 2D de {item['loose_id']}", total > 0, str(shapes))
        dentro = True
        for x, y, w, h in shapes["rects"] + shapes["filled"]:
            dentro = dentro and x >= -1.0 and y >= -1.0 and x + w <= 101.0 and y + h <= 101.0
        for pontos in shapes["lines"]:
            dentro = dentro and all(-1.0 <= px <= 101.0 and -1.0 <= py <= 101.0 for px, py in pontos)
        check(f"símbolo 2D de {item['loose_id']} dentro da caixa", dentro, str(shapes))


def _inserir(loose_id):
    env.clean_scene()
    state = estado()
    state.tab = 'BLOCKS'
    state.category = "Peças Soltas"
    state.search = ""
    return ops_detail.inserir_peca_solta(bpy.context, "BLK:LOOSE:" + loose_id)


def _medidas(obj):
    return tuple(round(v, 4) for v in obj.dimensions)


def test_inserir_cada_peca():
    for item in loose_core.entries():
        if item['group'] == 'portas_armario' or item.get('led'):
            continue
        check(f"insere {item['loose_id']}", _inserir(item['loose_id']))
        objetos = [o for o in bpy.context.scene.objects if o.type == 'MESH']
        check(f"{item['loose_id']} cria malha", len(objetos) >= 1, str(len(objetos)))
        geo = pecas_mod.geometria(item['loose_id'])
        if len(geo) == 1 and 'box' in geo[0]:
            # Peça retangular: as dimensões da malha são as do registro (largura, profundidade, altura).
            largura, altura, profundidade = item['size_mm']
            esperado = (round(largura * 0.001, 4), round(profundidade * 0.001, 4), round(altura * 0.001, 4))
            check(f"{item['loose_id']} com medidas reais", _medidas(objetos[0]) == esperado,
                  f"{_medidas(objetos[0])} != {esperado}")


def test_prateleira_led():
    check("insere prateleira com LED", _inserir('prateleira_led'))
    raiz = bpy.context.active_object
    check("prateleira com LED: raiz selecionada", raiz is not None and raiz.name == "Prateleira com LED",
          "" if raiz is None else raiz.name)
    filhos = list(raiz.children) if raiz is not None else []
    check("prateleira com LED: tábua + perfil + difusor + luz",
          len(filhos) == 4, str([o.name for o in filhos]))
    luzes = [o for o in bpy.context.scene.objects if o.type == 'LIGHT']
    check("prateleira com LED: 1 Area Light", len(luzes) == 1, str(len(luzes)))
    if luzes:
        check("prateleira com LED: luz sem sombra (não pesa o Eevee)", luzes[0].data.use_shadow is False)
        check("prateleira com LED: luz acesa", luzes[0].data.energy > 0.0, str(luzes[0].data.energy))
        check("prateleira com LED: luz 2 mm abaixo do difusor",
              abs((luzes[0].matrix_world.translation.z - raiz.matrix_world.translation.z) + 0.010) < 0.001,
              f"z={luzes[0].matrix_world.translation.z - raiz.matrix_world.translation.z:.4f}")
    colecoes = [c.name for c in bpy.data.collections if c.name.startswith("LED_System_")]
    check("prateleira com LED: coleção LED_System_<id>", len(colecoes) == 1, str(colecoes))
    perfil = next((o for o in bpy.context.scene.objects if o.name.startswith("Perfil LED")), None)
    check("prateleira com LED: perfil marcado IS_LED_SYSTEM",
          perfil is not None and perfil.get('IS_LED_SYSTEM') is True)
    if perfil is not None:
        centro_y = (perfil.bound_box[0][1] + perfil.bound_box[7][1]) / 2.0
        check("prateleira com LED: fita 30 mm da borda frontal", abs(centro_y + 0.27) < 0.01,
              f"centro_y={centro_y:.3f}")
        topo_z = max(v[2] for v in perfil.bound_box)
        check("prateleira com LED: alma encosta na face inferior da tábua", abs(topo_z) < 0.001,
              f"topo_z={topo_z:.4f}")


def _folhas(raiz):
    """Folhas da porta solta, por índice: a folha fica sob o pivô que o `make_leaf` cria (raiz → pivô → folha)."""
    from caffmob_draw.inspection.adapters import aggregate_leaf
    return sorted((o for o in raiz.children_recursive if aggregate_leaf.is_leaf(o)),
                  key=lambda o: o.btm_aggregate.leaf_index)


def _portas_no_corte():
    """Registros de corte das portas soltas: o adaptador ARMARIO_V2 lê o carimbo `btm_armario_parte` e guarda o
    componente 'POR' (o papel PORTA não vai para o registro)."""
    return [r for r in part_sources.armario_v2_records(bpy.context.scene) if r.component == 'POR']


def test_porta_giro_unica():
    op, ops_inspect = _operador_inspecao()
    relogio = Relogio(ops_inspect)
    try:
        check("insere porta de giro única", _inserir('porta_armario_giro_unica'))
        raiz = bpy.context.active_object
        check("giro única: raiz", raiz is not None and raiz.name == "Porta de Giro Única",
              "" if raiz is None else raiz.name)
        folhas = _folhas(raiz)
        check("giro única: 1 folha", len(folhas) == 1, str(len(folhas)))
        folha = folhas[0]
        check("giro única: folha SWING", folha.btm_aggregate.motion == 'SWING',
              folha.btm_aggregate.motion)
        check("giro única: dobradiça à esquerda", folha.btm_aggregate.hinge == 'LEFT',
              folha.btm_aggregate.hinge)
        check("giro única: puxador filho da folha",
              any('Puxador' in c.name for c in folha.children), str([c.name for c in folha.children]))
        check("giro única: carimbo PORTA", folha.btm_armario_parte.papel == 'PORTA',
              folha.btm_armario_parte.papel)
        check("giro única: folha 600×700×18 mm", _medidas(folha) == (0.6, 0.018, 0.7), str(_medidas(folha)))
        from caffmob_draw.inspection import fronts
        frente = fronts.front_for_object(folha, bpy.context.scene)
        check("giro única: frente de inspeção", frente is not None)
        fechada = folha.matrix_world.copy()
        tocar(op, relogio, frente)
        _translacao, giro = delta(fechada, folha)
        check("giro única: abre ~90° no toque", 80.0 <= giro <= 100.0, f"{giro:.1f}°")
        tocar(op, relogio, frente)
        _translacao, giro = delta(fechada, folha)
        check("giro única: fecha no segundo toque", giro <= 2.0, f"{giro:.1f}°")
        portas = _portas_no_corte()
        check("giro única: 1 porta no plano de corte", len(portas) == 1, str(len(portas)))
    finally:
        relogio.restaurar(ops_inspect)


def test_porta_giro_dupla():
    op, ops_inspect = _operador_inspecao()
    relogio = Relogio(ops_inspect)
    try:
        check("insere porta de giro dupla", _inserir('porta_armario_giro_dupla'))
        raiz = bpy.context.active_object
        folhas = _folhas(raiz)
        check("giro dupla: 2 folhas", len(folhas) == 2, str(len(folhas)))
        check("giro dupla: dobradiças esquerda/direita",
              [f.btm_aggregate.hinge for f in folhas] == ['LEFT', 'RIGHT'],
              str([f.btm_aggregate.hinge for f in folhas]))
        check("giro dupla: folhas 597×700×18 mm",
              all(_medidas(f) == (0.597, 0.018, 0.7) for f in folhas),
              str([_medidas(f) for f in folhas]))
        from caffmob_draw.inspection import fronts
        fechadas = [f.matrix_world.copy() for f in folhas]
        for folha in folhas:
            frente = fronts.front_for_object(folha, bpy.context.scene)
            check("giro dupla: frente de inspeção", frente is not None)
            tocar(op, relogio, frente)
        giros = [delta(fechada, folha)[1] for fechada, folha in zip(fechadas, folhas)]
        check("giro dupla: as duas folhas abrem ~90°", all(80.0 <= g <= 100.0 for g in giros),
              str([f"{g:.1f}°" for g in giros]))
        portas = _portas_no_corte()
        check("giro dupla: 2 portas no plano de corte", len(portas) == 2, str(len(portas)))
    finally:
        relogio.restaurar(ops_inspect)


def test_porta_deslizante():
    op, ops_inspect = _operador_inspecao()
    relogio = Relogio(ops_inspect)
    try:
        check("insere porta deslizante", _inserir('porta_armario_deslizante'))
        raiz = bpy.context.active_object
        folhas = _folhas(raiz)
        check("deslizante: 2 folhas", len(folhas) == 2, str(len(folhas)))
        check("deslizante: folhas SLIDE", all(f.btm_aggregate.motion == 'SLIDE' for f in folhas),
              str([f.btm_aggregate.motion for f in folhas]))
        check("deslizante: direções opostas no trilho",
              [f.btm_aggregate.slide_dir for f in folhas] == ['POS_X', 'NEG_X'],
              str([f.btm_aggregate.slide_dir for f in folhas]))
        from caffmob_draw.inspection import fronts
        fechadas = [f.matrix_world.copy() for f in folhas]
        for folha in folhas:
            frente = fronts.front_for_object(folha, bpy.context.scene)
            check("deslizante: frente de inspeção", frente is not None)
            tocar(op, relogio, frente)
        movimentos = [delta(fechada, folha) for fechada, folha in zip(fechadas, folhas)]
        check("deslizante: desliza ~0,529 m no trilho sem girar",
              all(0.50 <= t <= 0.56 and g <= 2.0 for t, g in movimentos),
              str([(f"{t:.3f} m", f"{g:.1f}°") for t, g in movimentos]))
        portas = _portas_no_corte()
        check("deslizante: 2 portas no plano de corte", len(portas) == 2, str(len(portas)))
    finally:
        relogio.restaurar(ops_inspect)


def main():
    try:
        test_categoria_e_grupos()
        test_registro_cruza_pecas_avulsas()
        test_simbolos()
        test_inserir_cada_peca()
        test_prateleira_led()
        test_porta_giro_unica()
        test_porta_giro_dupla()
        test_porta_deslizante()
    except Exception:
        traceback.print_exc()
        FALHAS.append("exceção não tratada")
    print(f"RESULTADO: {len(FALHAS)} falha(s)", flush=True)
    for nome in FALHAS:
        print("FALHA: " + nome, flush=True)
    sys.exit(1 if FALHAS else 0)


main()
