"""Galeria, categoria "Técnico": os 36 itens de obstáculo como entradas da grade, com símbolo 2D, e a inserção
define o tipo e cria o objeto com IS_OBSTACLE e as medidas do tipo (095).

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_095_galeria_tecnico.py
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw import units  # noqa: E402
from caffmob_draw.library_panel import categories, draw, models_core, ops_detail, technical_core  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def estado():
    return bpy.context.window_manager.btm_library


def test_categoria_e_entradas():
    nomes = [c.name for c in categories.sidebar_categories()]
    check("categoria Técnico depois de Armários autorais",
          nomes[:5] == ["Armários", "Portas", "Janelas", "Armários autorais", "Técnico"], str(nomes[:6]))
    state = estado()
    state.category = "Técnico"
    state.search = ""
    entries = draw.block_entries(state)
    check("categoria Técnico lista os 36 itens", len(entries) == 36, str(len(entries)))
    check("todas as entradas são TECHNICAL", all(e["kind"] == 'TECHNICAL' for e in entries))
    check("ids BLK:TECHNICAL:<TIPO>",
          all(e["id"] == "BLK:TECHNICAL:" + e["obstacle_type"] for e in entries))
    check("tipos são os 36 de hb_props_obstacles",
          [e["obstacle_type"] for e in entries] == technical_core.types())
    nomes_pt = {e["obstacle_type"]: e["name"] for e in entries}
    check("nomes em português",
          nomes_pt['OUTLET_STANDARD'] == "Tomada simples" and nomes_pt['SWITCH_SINGLE'] == "Interruptor simples"
          and nomes_pt['VENT_WALL'] == "Grelha de parede" and nomes_pt['SMOKE_DETECTOR'] == "Detector de fumaça"
          and nomes_pt['COLUMN'] == "Coluna" and nomes_pt['BEAM'] == "Viga", str(nomes_pt))
    check("busca filtra os técnicos",
          len([e for e in entries if "tomada" in e["name"].casefold()]) == 5,
          str([e["name"] for e in entries if "tomada" in e["name"].casefold()]))


def test_simbolos():
    box = (0.0, 0.0, 100.0, 100.0)
    for tipo in technical_core.types():
        shapes = models_core.technical_thumb_shapes(tipo, box)
        total = sum(len(shapes[k]) for k in ("rects", "filled", "circles", "dots", "lines"))
        check(f"símbolo 2D de {tipo}", total > 0, str(shapes))


def test_galeria_sem_mudanca():
    state = estado()
    state.category = "Armários"
    state.search = ""
    entries = draw.block_entries(state)
    check("Armários continua sem item técnico", all(e["kind"] != 'TECHNICAL' for e in entries))
    state.category = "Portas"
    portas = draw.block_entries(state)
    modelos, _avisos = models_core.load_openings(kind='DOOR')
    check("Portas continua com as aberturas do catálogo", len(portas) == len(modelos),
          f"{len(portas)} != {len(modelos)}")


def test_inserir_tecnico():
    env.clean_scene()
    state = estado()
    state.category = "Técnico"
    state.tab = 'BLOCKS'            # abrir a categoria põe a aba Blocos (open_category); o default é TEXTURES
    state.search = ""
    ok = ops_detail.inserir_tecnico(bpy.context, 'BLK:TECHNICAL:OUTLET_STANDARD')
    check("inserir_tecnico aceita a entrada", ok)
    hb = bpy.context.scene.hb_obstacles
    check("tipo definido", hb.obstacle_type == 'OUTLET_STANDARD', hb.obstacle_type)
    check("medidas do tipo ajustadas",
          abs(hb.obstacle_width - units.inch(2.75)) < 1e-6
          and abs(hb.obstacle_height - units.inch(4.5)) < 1e-6
          and abs(hb.obstacle_depth - units.inch(0.25)) < 1e-6
          and abs(hb.obstacle_height_from_floor - units.inch(12)) < 1e-6,
          f"{hb.obstacle_width} {hb.obstacle_height} {hb.obstacle_depth} {hb.obstacle_height_from_floor}")
    objs = [o for o in bpy.context.scene.objects if o.get('IS_OBSTACLE')]
    check("objeto criado com IS_OBSTACLE", len(objs) == 1, str([o.name for o in objs]))
    if objs:
        obj = objs[0]
        check("OBSTACLE_TYPE gravado", obj.get('OBSTACLE_TYPE') == 'OUTLET_STANDARD',
              str(obj.get('OBSTACLE_TYPE')))
        check("medidas do objeto são as do tipo",
              abs(obj.dimensions.x - units.inch(2.75)) < 1e-4
              and abs(obj.dimensions.z - units.inch(4.5)) < 1e-4
              and abs(obj.dimensions.y - units.inch(0.25)) < 1e-4, str(tuple(obj.dimensions)))
    check("inserir_tecnico recusa entrada de armário",
          not ops_detail.inserir_tecnico(bpy.context, 'BLK:MODEL:inexistente'))


def main():
    env.clean_scene()
    try:
        test_categoria_e_entradas()
        test_simbolos()
        test_galeria_sem_mudanca()
        test_inserir_tecnico()
    except Exception:
        traceback.print_exc()
        FALHAS.append("exceção")

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("blender_095: tudo OK", flush=True)


main()
