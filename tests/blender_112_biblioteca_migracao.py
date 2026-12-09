"""Biblioteca CAFFMob: cobertura da migração galeria/painel Inserir (fix 2026-12-09, teste 112).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_112_biblioteca_migracao.py

- Armários: os 92 modelos do library_models.json, cada um em exatamente uma subcategoria
  (partição disjunta e completa); nenhum some, nenhum aparece em duas subcategorias.
- Peças Soltas: os 27 itens do catálogo de peças avulsas (17 tampos + 10 componentes) + os
  extras (Portas, Prateleiras e frentes).
- Objetos: os itens da biblioteca de objetos, com "Porta lisa 80" em DOORS e busca por nome.
- Ações da base da coluna: Módulo Rápido, Importar modelo, Acrescentar à biblioteca (esta só
  com "Objetos" aberta).
- Exclusões: sem seção "Inserir" na sidebar, sem BTM_PT_EnvironmentBuilder, sem
  BTM_PT_ArmarioV2WindowGaleria, sem catalogo_galeria importável.
- Módulo salvo aparece em "Armários".
- Arraste: reposicionar move a raiz para o ponto do mouse (com o snap de parede do insert).
- Contorno vermelho: todos os L (1P e 2P, DIR/ESQ) inserem com peças de bbox não degenerada.
"""

import json
import os
import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import draw, layout_core, subcategorias  # noqa: E402
from caffmob_draw.library_panel import loose_core, objetos_core  # noqa: E402
from caffmob_draw.ui import sidebar, sidebar_vocab  # noqa: E402
from caffmob_draw.ui import panels as ui_panels  # noqa: E402
from caffmob_draw.armario_v2 import panel_window  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def _bbox_valida(obj):
    try:
        dims = obj.dimensions
    except (AttributeError, ReferenceError):
        return False
    return all(d > 0.001 for d in dims)


def script():
    env.clean_scene()
    ctx = bpy.context
    state = ctx.window_manager.btm_library
    state.search = ""
    state.tab = 'BLOCKS'

    dados = json.loads((ROOT / "caffmob_draw" / "data" / "library_models.json").read_text(encoding="utf-8"))
    # Os 92 armários são os 5 modelos-base + os 87 presets do JSON.
    modelos_json = [m for m in dados["models"] + dados["presets"] if not m.get("invisivel")]
    ids_json = {m["id"] for m in modelos_json}

    # --- Armários: os 92, partição disjunta e completa nas 6 subcategorias ---
    state.category = "Armários"
    entradas = [e for e in draw.block_entries(state) if e.get("kind") in ('MODEL', 'PRESET')]
    ids_armarios = {e["model"] for e in entradas}
    check("Biblioteca lista os 92 armários do JSON", ids_armarios == ids_json,
          f"{len(ids_armarios)} vs {len(ids_json)}; faltam {sorted(ids_json - ids_armarios)[:5]}; "
          f"sobram {sorted(ids_armarios - ids_json)[:5]}")
    visto = {}
    for aba_id, _rotulo, _ids in subcategorias.ABAS_ARMAIROS:
        state.category = aba_id
        sub = [e["model"] for e in draw.block_entries(state) if e.get("kind") in ('MODEL', 'PRESET')]
        ok_sub = (len(sub) == len(set(sub))
                  and all(subcategorias.subcategoria_de(m, _tipo_de(m)) == aba_id for m in sub))
        check(f"subcategoria {aba_id} lista só os modelos dela", ok_sub, f"{len(sub)} modelo(s)")
        for m in sub:
            visto.setdefault(m, []).append(aba_id)
    duplicados = {m: abas for m, abas in visto.items() if len(abas) > 1}
    check("nenhum modelo aparece em duas subcategorias", not duplicados, str(duplicados)[:200])
    check("a união das subcategorias cobre os 92", set(visto) == ids_json,
          f"faltam {sorted(ids_json - set(visto))[:5]}")

    # --- Peças Soltas: os 30 do catálogo de peças avulsas + 4 extras ---
    from caffmob_draw.armario_v2 import pecas_avulsas

    state.category = "Peças Soltas"
    pecas = [e for e in draw.block_entries(state) if e.get("kind") == 'LOOSE']
    ids_pecas = {e["id"].split(":")[-1] for e in pecas}
    ids_catalogo = {p[0] for p in pecas_avulsas.PECAS}
    check("Peças Soltas contém os 30 itens do catálogo (17 tampos + 10 componentes + 2 pernas + 1 prateleira)",
          ids_catalogo <= ids_pecas, f"faltam {sorted(ids_catalogo - ids_pecas)[:5]}")
    check("Peças Soltas lista 34 itens (30 + 3 portas de armário + prateleira LED)", len(pecas) == 34,
          f"{len(pecas)}; extras {sorted(ids_pecas - ids_catalogo)}")

    # --- Objetos: categorias, "Porta lisa 80" e busca ---
    state.category = "Objetos"
    objs = [e for e in draw.block_entries(state) if e.get("kind") == 'OBJECT']
    check("Objetos lista os 6 itens embutidos da biblioteca de objetos", len(objs) == 6, f"{len(objs)}")
    state.category = "DOORS"
    portas = [e for e in draw.block_entries(state) if e.get("kind") == 'OBJECT']
    check('"Porta lisa 80" está em Objetos/Portas',
          any("Porta lisa 80" in e["name"] for e in portas), str([e["name"] for e in portas][:5]))
    state.search = "porta lisa"
    busca = [e for e in draw.block_entries(state) if e.get("kind") == 'OBJECT']
    check("a busca da Biblioteca acha a porta lisa", len(busca) >= 1, f"{len(busca)}")
    state.search = ""

    # --- Ações da base da coluna ---
    sidebar_falso = (0.0, 0.0, 220.0, 600.0)
    _r, _m, acoes = layout_core.blocks_controls(sidebar_falso, 1.0)
    chaves = [c for c, _rect in acoes]
    check("a base da coluna tem Módulo Rápido e Importar",
          chaves == [layout_core.MODULO_RAPIDO, layout_core.IMPORTAR], str(chaves))
    # O ponto onde ficaria "Acrescentar à biblioteca" (3º botão, só em Objetos): fora de Objetos
    # não há botão ali.
    _r, _m, acoes_com_adicionar = layout_core.blocks_controls(sidebar_falso, 1.0, mostrar_adicionar=True)
    ponto_adicionar = (acoes_com_adicionar[2][1][0] + 5, acoes_com_adicionar[2][1][1] + 5)
    check("Acrescentar à biblioteca não aparece fora de Objetos",
          layout_core.hit_blocks_controls(sidebar_falso, *ponto_adicionar, 1.0) is None)
    _r, _m, acoes_obj = layout_core.blocks_controls(sidebar_falso, 1.0, mostrar_adicionar=True)
    check("Acrescentar à biblioteca aparece com Objetos aberta",
          layout_core.ADICIONAR_BIBLIOTECA in [c for c, _rect in acoes_obj], "")
    hit = layout_core.hit_blocks_controls(sidebar_falso, acoes_obj[0][1][0] + 5, acoes_obj[0][1][1] + 5,
                                          1.0, mostrar_adicionar=True)
    check("o clique no botão Módulo Rápido acerta o botão", hit == layout_core.MODULO_RAPIDO, str(hit))

    # --- Exclusões: Inserir, galeria e UIs mortas ---
    check('a seção "Inserir" saiu da sidebar', 'insert' not in sidebar_vocab.SECTIONS
          and 'insert' not in sidebar._sections(), "")
    check("o painel BTM_PT_EnvironmentBuilder saiu de ui.panels",
          not hasattr(ui_panels, 'BTM_PT_EnvironmentBuilder'), "")
    check("o painel BTM_PT_ArmarioV2WindowGaleria saiu da janela do construtor",
          not hasattr(panel_window, 'BTM_PT_ArmarioV2WindowGaleria'), "")
    try:
        import caffmob_draw.armario_v2.catalogo_galeria  # noqa: F401
        check("o catálogo duplicado da galeria saiu", False, "ainda importável")
    except ModuleNotFoundError:
        check("o catálogo duplicado da galeria saiu", True)
    check("a Biblioteca não tem mais a seção 'insert' no estado", 'insert' not in sidebar_vocab.SECTIONS, "")

    # --- Módulo salvo aparece em "Armários" ---
    from caffmob_draw.customize import library_io
    env.clean_scene()
    raiz, gerou, _avisos = galeria_v2.inserir(ctx, "canto_l_dir_950")
    check("módulo de teste inserido para salvar", gerou and raiz is not None, "")
    raiz.select_set(True)
    ctx.view_layer.objects.active = raiz
    pasta = os.path.join(library_io.modules_root(), "Armários")
    os.makedirs(pasta, exist_ok=True)
    caminho_modulo = os.path.join(pasta, "teste-112.blend")
    bpy.ops.wm.save_as_mainfile(filepath=caminho_modulo, copy=True)
    try:
        draw._blocks.clear()
        state.category = "Armários"
        modulos = [e for e in draw.block_entries(state) if e.get("kind") == 'MODULE']
        check("o módulo salvo aparece em Armários",
              any(e["blend"] == caminho_modulo for e in modulos), str([e["blend"] for e in modulos][:3]))
    finally:
        if os.path.exists(caminho_modulo):
            os.remove(caminho_modulo)
        draw._blocks.clear()

    # --- Arraste: reposicionar move a raiz para o ponto do mouse ---
    env.clean_scene()
    raiz, gerou, _avisos = galeria_v2.inserir(ctx, "canto_l_dir_950")
    antes = raiz.location.copy()
    ok = galeria_v2.reposicionar(ctx, raiz, Vector((2.0, 1.5, 0.0)))
    check("reposicionar move a raiz para o ponto do mouse", ok and raiz.location != antes,
          f"{tuple(antes)} -> {tuple(raiz.location)}")
    check("reposicionar mantém o piso (z não muda no arraste)",
          abs(raiz.location.z - antes.z) < 1e-6, f"z={raiz.location.z:.4f}")

    # --- Contorno vermelho: todos os L inserem com peças de bbox não degenerada ---
    env.clean_scene()
    presets_l = [m["id"] for m in modelos_json if m.get("corner_kind") == 'L']
    check("o JSON tem os 18 presets em L", len(presets_l) == 18, f"{len(presets_l)}")
    sem_pecas = []
    for pid in presets_l:
        env.clean_scene()
        raiz, gerou, _avisos = galeria_v2.inserir(ctx, pid)
        pecas = [o for o in raiz.children_recursive if o.type == 'MESH'] if raiz is not None else []
        if not gerou or not pecas or not any(_bbox_valida(p) for p in pecas):
            sem_pecas.append(pid)
    check("todos os L inserem com peças de bbox não degenerada", not sem_pecas, str(sem_pecas))
    for pid in ("canto_l_2p_esq_950", "canto_l_2p_dir_950"):
        env.clean_scene()
        raiz, gerou, _avisos = galeria_v2.inserir(ctx, pid)
        pecas = [o for o in raiz.children_recursive if o.type == 'MESH'] if raiz is not None else []
        check(f"o caso do print ({pid}) insere com peças", gerou and any(_bbox_valida(p) for p in pecas),
              f"gerou={gerou}, peças={len(pecas)}")


def _tipo_de(modelo_id):
    for m in _MODELOS:
        if m["id"] == modelo_id:
            return m.get("cabinet_type", "BASE")
    return "BASE"


_MODELOS = (json.loads((ROOT / "caffmob_draw" / "data" / "library_models.json").read_text(encoding="utf-8"))["models"]
            + json.loads((ROOT / "caffmob_draw" / "data" / "library_models.json").read_text(encoding="utf-8"))["presets"])

if __name__ == "__main__":
    try:
        script()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(("FALHAS: " + ", ".join(FAILURES)) if FAILURES else "TESTE 112 OK")
    raise SystemExit(1 if FAILURES else 0)
