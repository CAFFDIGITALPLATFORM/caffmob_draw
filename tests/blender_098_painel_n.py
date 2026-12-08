"""Reorganização do painel N (098): Chapas e Peças em categoria própria, Gavetas no construtor, Aberturas = corte.

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_098_painel_n.py

- Chapas e Peças sai da seção Construir e ganha a aba própria "Chapas e Peças" da janela do addon, com a Chapa
  e as Geometrias (Placa/Caixa), sem mudar os ids dos grupos;
- Gavetas sai do Construir e vive na aba Gavetas do construtor de armário, com o construtor de gavetas
  (modelo/corrediça/quantidade, vãos com Inserir, gaveteiro novo, salvar modelo) — sem o seletor com o mouse,
  que só roda na vista 3D, e sem mudar os blocos e a gaveta avulsa do construtor;
- Aberturas vira "Aberturas (corte na parede)": cada botão abre o vão na parede ao confirmar, e "Abertura
  (só vão)" abre só o furo, sem esquadria nenhuma.
"""

import os
import sys
import traceback
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import _openings_env as oe  # noqa: E402

from caffmob_draw import hb_types  # noqa: E402
from caffmob_draw.armario_v2 import build, ops, panel_window  # noqa: E402
from caffmob_draw.operators import doors_windows as dw  # noqa: E402
from caffmob_draw.ui import layout_probe, sidebar, sidebar_build, sidebar_sheets  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class _ContextoFalso:
    """Contexto mínimo para o `confirm_placement` sem janela (padrão 049)."""

    def __init__(self, cena):
        self.scene = cena
        self.view_layer = bpy.context.view_layer
        self.window = types.SimpleNamespace(cursor_set=lambda *a: None)
        self.window_manager = types.SimpleNamespace(modal_handler_add=lambda *a: None)
        self.area = types.SimpleNamespace(header_text_set=lambda *a: None)
        self.region = None
        self.region_data = None

    @property
    def active_object(self):
        return bpy.context.view_layer.objects.active

    def evaluated_depsgraph_get(self):
        return bpy.context.evaluated_depsgraph_get()


def _desenhar_painel(cls, probe):
    falso = types.SimpleNamespace(layout=probe)
    types.MethodType(cls.draw, falso)(bpy.context)


def _secoes(probe):
    return sorted({r['section'] for r in probe.recorder.records})


def main():
    env.clean_scene()
    cena = bpy.context.scene

    # -- 1. Chapas e Peças em categoria própria ---------------------------------------------------------------
    check("aba Chapas e Peças registrada", sidebar_sheets.BTM_PT_Sheets.is_registered)
    check("categoria é Chapas e Peças", sidebar_sheets.BTM_PT_Sheets.bl_category == "Chapas e Peças")
    check("categoria diferente da do menu CAFFMob Draw",
          sidebar_sheets.BTM_PT_Sheets.bl_category != sidebar.BTM_PT_Sidebar.bl_category)
    probe = layout_probe.Probe()
    _desenhar_painel(sidebar_sheets.BTM_PT_Sheets, probe)
    ops_sheets = {(r['name'], r['args'].get('kind')) for r in probe.recorder.operators()}
    check("aba tem o botão Chapa", ('caffmob.geometry_sheet', None) in ops_sheets, str(ops_sheets))
    check("aba tem Placa", ('caffmob.geometry_create', 'PLACA') in ops_sheets)
    check("aba tem Caixa", ('caffmob.geometry_create', 'CAIXA') in ops_sheets)

    # -- 2. Construir sem os três grupos que mudaram de lugar -------------------------------------------------
    probe = layout_probe.Probe()
    sidebar_build.draw(probe, bpy.context)
    secoes = _secoes(probe)
    check("Construir sem Chapas e peças", not any('Chapas e peças' in s for s in secoes), str(secoes))
    check("Construir sem Gavetas", not any('Gavetas' in s for s in secoes), str(secoes))
    check("Construir sem Obstáculos", not any('Obstáculos' in s for s in secoes), str(secoes))
    check("Construir sem Inserir Obstáculo",
          not any(r['name'] == 'caffmob_obstacles.place_obstacle' for r in probe.recorder.operators()))
    aberturas = [r for r in probe.recorder.operators() if 'Aberturas (corte na parede)' in r['section']]
    nomes = {r['name'] for r in aberturas}
    check("Aberturas virou corte na parede com Abertura (só vão)",
          'caffmob_doors_windows.place_hole' in nomes
          and any(r.get('text') == 'Abertura (só vão)' for r in aberturas), str(nomes))
    for botao in ('caffmob_doors_windows.place_door', 'caffmob_doors_windows.place_double_door',
                  'caffmob_doors_windows.place_open_door', 'caffmob_doors_windows.place_window'):
        check(f"Aberturas mantém {botao}", botao in nomes)
    for grupo in ('Paredes', 'Piso e teto', 'Escadas', 'Móveis', 'Iluminação'):
        check(f"Construir mantém {grupo}", any(grupo in s for s in secoes), str(secoes))

    # -- 3. Gavetas na aba Gavetas do construtor --------------------------------------------------------------
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 600.0
    armario.altura = 800.0
    armario.profundidade = 350.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check("armário gerado para a aba Gavetas", gerou, '; '.join(avisos))
    bpy.context.view_layer.objects.active = raiz
    probe = layout_probe.Probe()
    _desenhar_painel(panel_window.BTM_PT_ArmarioV2WindowGavetas, probe)
    tab_ops = {(r['name'], r.get('text')) for r in probe.recorder.operators()}
    check("construtor mantém Criar bloco de gavetas",
          ('caffmob.armario_v2_window_pedido', 'Criar bloco de gavetas') in tab_ops, str(tab_ops))
    check("construtor mantém Adicionar gaveta",
          ('caffmob.armario_v2_window_pedido', 'Adicionar gaveta') in tab_ops)
    check("aba Gavetas tem o construtor (vãos com Inserir)",
          ('caffmob.gaveta_inserir', 'Inserir') in tab_ops)
    check("aba Gavetas tem Criar gaveteiro",
          any(r['name'] == 'caffmob.gaveteiro_criar' for r in probe.recorder.operators()))
    check("aba Gavetas tem Salvar modelo",
          any(r['name'] == 'caffmob.gaveta_salvar_modelo' for r in probe.recorder.operators()))
    check("aba Gavetas sem o seletor com o mouse (só roda na vista 3D)",
          not any(r['name'] == 'caffmob.gaveta_espaco' for r in probe.recorder.operators()))
    props_builder = {r['name'] for r in probe.recorder.records
                     if r['kind'] == 'prop' and r.get('owner') == 'BTM_PG_DrawerBuilder'}
    check("aba Gavetas tem os campos do construtor (modelo, quantidade, medidas)",
          {'modelo', 'quantidade', 'largura', 'altura', 'profundidade'} <= props_builder, str(props_builder))

    # -- 4. Aberturas (só vão): o confirmar abre o furo e não monta esquadria --------------------------------
    check("place_hole é só o vão e usa o fluxo de corte",
          getattr(dw.home_builder_doors_windows_OT_place_hole, 'ONLY_HOLE', False) is True
          and issubclass(dw.home_builder_doors_windows_OT_place_hole, dw._PlaceWallObjectBase))
    parede = hb_types.GeoNodeWall()
    parede.create('Parede')
    parede.set_input('Length', 5.0)
    parede.set_input('Thickness', 0.15)
    parede.set_input('Height', 2.5)
    gaiola = oe.make_cage('DOOR', leaf_w=0.80, leaf_h=2.10, wall=0.15)
    gaiola.parent = parede.obj
    gaiola.location = (1.0, 0.0, 0.0)
    env.settle()
    falso = types.SimpleNamespace()
    falso.report = lambda *a: None
    for nome in ('confirm_placement', 'cut_wall'):
        setattr(falso, nome, types.MethodType(getattr(dw._PlaceWallObjectBase, nome), falso))
    falso._parar_overlay = lambda: None
    falso.delete_placement_dimensions = lambda: None
    falso.placed_obj = types.SimpleNamespace(obj=gaiola)
    falso.selected_wall = parede.obj
    falso.placement_objects = [gaiola]
    falso.ONLY_HOLE = True
    resultado = falso.confirm_placement(_ContextoFalso(cena))
    check("confirmar a abertura termina", resultado == {'FINISHED'}, str(resultado))
    check("o vão foi aberto na parede", oe.boolean_da_porta(parede.obj, gaiola) is not None)
    check("o vão atravessa a parede", oe.vao_atravessa(parede.obj, gaiola))
    check("a abertura é só o vão", gaiola.get('btm_so_vao') is True)
    malhas = [o.name for o in gaiola.children_recursive if o.type == 'MESH']
    check("nenhuma esquadria montada (só a anotação de giro)", malhas == ['Door Swing Annotation'], str(malhas))


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")
print(f"blender_098_painel_n: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
