"""Segunda parte da frente pós-1.51.0 (124): outline segue a geometria, 4º gizmo, janelas
Sol e Céu/MCP, AREA, sem Promob.

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_124_pos151_parte2.py

- Item 8 (V3, L 650 x 650 x 600, A/B 300): com o origin na quina interna e no Cursor 3D, o
  contorno vermelho (`dados_overlay`) continua sobre a geometria — o anel da base e do topo tem
  a mesma caixa que as peças, e as setas do gizmo sentam nas faces.
- Item 9 (V4): o grupo de gizmos tem QUATRO setas (X, X-, Y, Z); a seta X- fica na face
  esquerda e aponta -X; arrastar X+ cresce só o lado direito e arrastar X- só o esquerdo (a
  face oposta fica parada no mundo e a raiz não se move — o offset do origin absorve a metade).
- Item 2 (V2): a janela própria do Sol e Céu existe (painel no Image Editor, aba "Sol e Céu");
  sem janela o operador recusa (CANCELLED) — a abertura ao vivo fica para a verificação no
  Blender do Leonardo.
- Item 3 (V2): a janela do MCP foca a aba com retry (`focar_aba_retry`); sem janela o operador
  recusa (CANCELLED).
- Item 1 (V1): o Editor de AREA abre na parede, a região aplica (JSON na parede + contorno na
  face, sem duplicar no segundo OK) e o modal acerta vértice/aresta no clique.
- Item 7: o rótulo "Creme" da cor da parede não menciona o Promob (a varredura completa das
  strings é o teste puro `test_promob_referencias.py`).
"""

import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw import hb_types  # noqa: E402
from caffmob_draw import mcp_remote  # noqa: E402
from caffmob_draw import sol_ceu  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import live as live_mod  # noqa: E402
from caffmob_draw.armario_v2 import overlay as overlay_mod  # noqa: E402
from caffmob_draw.canvas2d import window as janela_mod  # noqa: E402
from caffmob_draw.canvas2d.view import View2D  # noqa: E402
from caffmob_draw.walls2d.area_editor import apply as area_apply  # noqa: E402
from caffmob_draw.walls2d.area_editor import ops as area_ops  # noqa: E402
from caffmob_draw.walls2d.area_editor import props as area_props  # noqa: E402
from caffmob_draw.walls2d.area_editor.model import Regiao  # noqa: E402

FALHAS = []
W0, P0, A0, B0, H0 = 650.0, 650.0, 300.0, 300.0, 600.0
TOL = 0.5
TOL_CAIXA = 1.0


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _medidas(raiz):
    g = raiz.caff_l_cabinet
    return (float(g.largura), float(g.profundidade), float(g.medida_a), float(g.medida_b),
            float(g.altura))


def _tique_duplo(raiz, ctx):
    live_mod.tique(raiz, ctx)
    return live_mod.tique(raiz, ctx)


def _novo_l_video(ctx):
    """L do V3 (650 x 650 x 600, A/B 300), gerado."""
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    ctx.view_layer.update()
    estado = live_mod._estado(ele)
    if estado is not None:
        estado['gerada'] = live_mod.assinatura_spec(ele)
        estado['anterior'] = estado['gerada']
    grupo = ele.caff_l_cabinet
    grupo.largura = W0
    grupo.profundidade = P0
    grupo.medida_a = A0
    grupo.medida_b = B0
    grupo.altura = H0
    _tique_duplo(ele, ctx)
    ctx.view_layer.update()
    return ele, gerou


def _pecas(raiz):
    return [f for f in raiz.children if getattr(f, 'btm_armario_parte', None) is not None]


def _caixa_mm(obj):
    cantos = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return ((min(c.x for c in cantos) * 1000.0, min(c.y for c in cantos) * 1000.0,
             min(c.z for c in cantos) * 1000.0),
            (max(c.x for c in cantos) * 1000.0, max(c.y for c in cantos) * 1000.0,
             max(c.z for c in cantos) * 1000.0))


def _caixa_geral_mm(raiz):
    caixas = [_caixa_mm(o) for o in _pecas(raiz) if o.btm_armario_parte.papel != 'RODAPE']
    return ((min(c[0][0] for c in caixas), min(c[0][1] for c in caixas), min(c[0][2] for c in caixas)),
            (max(c[1][0] for c in caixas), max(c[1][1] for c in caixas), max(c[1][2] for c in caixas)))


def _caixa_anel(pontos):
    xs = [p.x * 1000.0 for p in pontos]
    ys = [p.y * 1000.0 for p in pontos]
    zs = [p.z * 1000.0 for p in pontos]
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def _falso_gizmo(raiz):
    return types.SimpleNamespace(
        _parado=dict.fromkeys(('X', 'X-', 'Y', 'Z'), overlay_mod.COMPRIMENTO_SETA_M),
        _raiz=lambda _ctx: raiz)


def _arrastar_para(falso, eixo, offset):
    overlay_mod.BTM_GGT_LCabinet._seta_set(falso, eixo, offset)


def _falso_grupo_gizmo():
    """`setup` do grupo só usa `self.gizmos.new` e atributos da seta: um mock basta."""
    criadas = []

    class _Seta:
        def target_set_handler(self, _nome, get=None, set=None):
            pass

    class _Gizmos:
        def new(self, _tipo):
            seta = _Seta()
            criadas.append(seta)
            return seta

    return types.SimpleNamespace(gizmos=_Gizmos()), criadas


def main():
    ctx = bpy.context
    env.clean_scene()

    # (a) Item 8: o outline segue a geometria com o origin deslocado. --------------------------
    ele, gerou = _novo_l_video(ctx)
    check("L do V3 gera (650 x 650 x 600, A/B 300)", gerou
          and all(abs(a - b) < TOL for a, b in zip(_medidas(ele), (W0, P0, A0, B0, H0))),
          f"{_medidas(ele)}")
    ctx.view_layer.objects.active = ele
    ele.select_set(True)
    caixa0 = _caixa_geral_mm(ele)
    dados0 = overlay_mod.dados_overlay(ele)
    check("sem origin deslocado o anel da base é a pegada das peças",
          all(abs(_caixa_anel(dados0['anel_base'])[0][i] - caixa0[0][i]) < TOL_CAIXA
              and abs(_caixa_anel(dados0['anel_base'])[1][i] - caixa0[1][i]) < TOL_CAIXA
              for i in (0, 1)), f"anel={_caixa_anel(dados0['anel_base'])} caixa={caixa0}")
    check("sem origin deslocado o anel do topo está na altura das peças",
          abs(_caixa_anel(dados0['anel_topo'])[0][2] - caixa0[1][2]) < TOL_CAIXA
          and abs(_caixa_anel(dados0['anel_topo'])[1][2] - caixa0[1][2]) < TOL_CAIXA,
          f"anel={_caixa_anel(dados0['anel_topo'])} caixa={caixa0}")

    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='QUINA_INTERNA')
    ctx.view_layer.update()
    check("definir a quina interna termina FINISHED", resultado == {'FINISHED'}, f"{resultado}")
    caixa_quina = _caixa_geral_mm(ele)
    check("a geometria não se move ao definir o origin",
          all(abs(caixa_quina[0][i] - caixa0[0][i]) < TOL_CAIXA
              and abs(caixa_quina[1][i] - caixa0[1][i]) < TOL_CAIXA for i in range(3)),
          f"{caixa_quina} != {caixa0}")
    dados = overlay_mod.dados_overlay(ele)
    check("com o origin na quina o anel da base continua sobre as peças",
          all(abs(_caixa_anel(dados['anel_base'])[0][i] - caixa0[0][i]) < TOL_CAIXA
              and abs(_caixa_anel(dados['anel_base'])[1][i] - caixa0[1][i]) < TOL_CAIXA
              for i in (0, 1)), f"anel={_caixa_anel(dados['anel_base'])} caixa={caixa0}")
    check("com o origin na quina o anel do topo continua na altura das peças",
          abs(_caixa_anel(dados['anel_topo'])[0][2] - caixa0[1][2]) < TOL_CAIXA
          and abs(_caixa_anel(dados['anel_topo'])[1][2] - caixa0[1][2]) < TOL_CAIXA,
          f"anel={_caixa_anel(dados['anel_topo'])} caixa={caixa0}")

    ctx.scene.cursor.location = (1.234, -0.567, 0.891)
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='CURSOR_3D')
    ctx.view_layer.update()
    check("definir o Cursor 3D termina FINISHED", resultado == {'FINISHED'}, f"{resultado}")
    dados = overlay_mod.dados_overlay(ele)
    check("com o origin no Cursor 3D o anel da base continua sobre as peças",
          all(abs(_caixa_anel(dados['anel_base'])[0][i] - caixa0[0][i]) < TOL_CAIXA
              and abs(_caixa_anel(dados['anel_base'])[1][i] - caixa0[1][i]) < TOL_CAIXA
              for i in (0, 1)), f"anel={_caixa_anel(dados['anel_base'])} caixa={caixa0}")
    check("com o origin no Cursor 3D o anel do topo continua na altura das peças",
          abs(_caixa_anel(dados['anel_topo'])[0][2] - caixa0[1][2]) < TOL_CAIXA
          and abs(_caixa_anel(dados['anel_topo'])[1][2] - caixa0[1][2]) < TOL_CAIXA,
          f"anel={_caixa_anel(dados['anel_topo'])} caixa={caixa0}")
    ponto_x = overlay_mod._ponto_da_face(ele, 'X')
    check("com o origin deslocado a seta X continua na face direita",
          abs(ponto_x.x * 1000.0 - caixa0[1][0]) < TOL_CAIXA
          and abs(ponto_x.z * 1000.0 - (caixa0[0][2] + caixa0[1][2]) / 2.0) < TOL_CAIXA,
          f"ponto={tuple(ponto_x)} caixa={caixa0}")

    # (b) Item 9: quatro setas e cada uma mexe só no seu lado. ----------------------------------
    falso_grupo, criadas = _falso_grupo_gizmo()
    overlay_mod.BTM_GGT_LCabinet.setup(falso_grupo, ctx)
    check("o grupo de gizmos tem quatro setas (X, X-, Y, Z)",
          len(criadas) == 4 and set(falso_grupo.setas) == {'X', 'X-', 'Y', 'Z'},
          f"setas={sorted(falso_grupo.setas)}")
    ele2, _gerou2 = _novo_l_video(ctx)
    ctx.view_layer.objects.active = ele2
    ele2.select_set(True)
    caixa_antes = _caixa_geral_mm(ele2)
    ponto_xm = overlay_mod._ponto_da_face(ele2, 'X-')
    check("a seta X- fica na face esquerda (x=mín, y=-A/2, z=H/2)",
          abs(ponto_xm.x * 1000.0 - caixa_antes[0][0]) < TOL_CAIXA
          and abs(ponto_xm.y * 1000.0 - (caixa_antes[0][1] + A0 / 2.0)) < TOL_CAIXA
          and abs(ponto_xm.z * 1000.0 - (caixa_antes[0][2] + caixa_antes[1][2]) / 2.0) < TOL_CAIXA,
          f"ponto={tuple(ponto_xm)} caixa={caixa_antes}")
    check("a seta X- aponta -X",
          (overlay_mod._eixo_mundo(ele2, 'X-') - Vector((-1.0, 0.0, 0.0))).length < 1e-6,
          f"{tuple(overlay_mod._eixo_mundo(ele2, 'X-'))}")
    check("a seta X aponta +X",
          (overlay_mod._eixo_mundo(ele2, 'X') - Vector((1.0, 0.0, 0.0))).length < 1e-6, "")
    loc_antes = Vector(ele2.location)
    falso = _falso_gizmo(ele2)
    _arrastar_para(falso, 'X', overlay_mod.COMPRIMENTO_SETA_M + 0.10)   # +100 mm na direita
    _tique_duplo(ele2, ctx)
    ctx.view_layer.update()
    caixa_dps = _caixa_geral_mm(ele2)
    check("arrastar X+ cresce a largura de 100 mm",
          abs(ele2.caff_l_cabinet.largura - (W0 + 100.0)) < TOL, f"{_medidas(ele2)}")
    check("arrastar X+ não move a face esquerda",
          abs(caixa_dps[0][0] - caixa_antes[0][0]) < TOL_CAIXA,
          f"esquerda {caixa_antes[0][0]:.2f} -> {caixa_dps[0][0]:.2f}")
    check("arrastar X+ move a face direita de 100 mm",
          abs((caixa_dps[1][0] - caixa_antes[1][0]) - 100.0) < TOL_CAIXA,
          f"direita {caixa_antes[1][0]:.2f} -> {caixa_dps[1][0]:.2f}")
    check("arrastar X+ não move a raiz (o origin não deriva)",
          (Vector(ele2.location) - loc_antes).length < 1e-6,
          f"location={tuple(ele2.location)}")
    check("arrastar X+ absorve -50 mm no offset do origin",
          abs(ele2.btm_armario.origem_dx_mm - (-50.0)) < TOL,
          f"origem_dx_mm={ele2.btm_armario.origem_dx_mm}")
    falso = _falso_gizmo(ele2)
    _arrastar_para(falso, 'X-', overlay_mod.COMPRIMENTO_SETA_M + 0.10)  # +100 mm na esquerda
    _tique_duplo(ele2, ctx)
    ctx.view_layer.update()
    caixa_dps2 = _caixa_geral_mm(ele2)
    check("arrastar X- cresce a largura de mais 100 mm",
          abs(ele2.caff_l_cabinet.largura - (W0 + 200.0)) < TOL, f"{_medidas(ele2)}")
    check("arrastar X- não move a face direita",
          abs(caixa_dps2[1][0] - caixa_dps[1][0]) < TOL_CAIXA,
          f"direita {caixa_dps[1][0]:.2f} -> {caixa_dps2[1][0]:.2f}")
    check("arrastar X- move a face esquerda de 100 mm",
          abs((caixa_dps2[0][0] - caixa_dps[0][0]) + 100.0) < TOL_CAIXA,
          f"esquerda {caixa_dps[0][0]:.2f} -> {caixa_dps2[0][0]:.2f}")
    check("arrastar X- não move a raiz",
          (Vector(ele2.location) - loc_antes).length < 1e-6, f"location={tuple(ele2.location)}")
    check("arrastar X- devolve o offset do origin a zero",
          abs(ele2.btm_armario.origem_dx_mm) < TOL,
          f"origem_dx_mm={ele2.btm_armario.origem_dx_mm}")

    # (c) Item 2: janela própria do Sol e Céu. ----------------------------------------------------
    check("painel da janela do Sol e Céu registrado",
          hasattr(bpy.types, 'CAFFMOB_PT_sol_ceu_window'))
    painel = bpy.types.CAFFMOB_PT_sol_ceu_window
    check("painel da janela do Sol e Céu é do Image Editor, aba Sol e Céu",
          painel.bl_space_type == 'IMAGE_EDITOR' and painel.bl_category == sol_ceu.CATEGORIA_JANELA,
          f"{painel.bl_space_type}/{painel.bl_category}")
    check("painel lateral do Sol e Céu continua registrado",
          hasattr(bpy.types, 'CAFFMOB_PT_sol_ceu'))
    resultado = bpy.ops.caffmob.mostrar_painel_sol_ceu()
    check("mostrar Sol e Céu sem janela é CANCELLED (a janela só abre ao vivo)",
          resultado == {'CANCELLED'}, f"{resultado}")

    # (d) Item 3: janela do MCP foca a aba com retry. ---------------------------------------------
    check("painel Controle Remoto registrado", hasattr(bpy.types, 'CAFFMOB_PT_mcp_remote'))
    check("focar_aba_retry existe e agenda o timer",
          janela_mod.focar_aba_retry(0, mcp_remote.CATEGORIA_PAINEL) is True, "")
    check("focus_tab sem área devolve False",
          janela_mod.focus_tab(None, mcp_remote.CATEGORIA_PAINEL) is False, "")
    resultado = bpy.ops.caffmob.mcp_remote_window()
    check("abrir janela do MCP sem viewport é CANCELLED sem erro",
          resultado == {'CANCELLED'}, f"{resultado}")

    # (e) Item 1: Editor de AREA na parede. --------------------------------------------------------
    for nome in ('wall_area_editor', 'wall_area_modal', 'wall_area_ok',
                 'wall_area_cancel', 'wall_area_recriar', 'wall_area_fit'):
        check(f"operador caffmob_draw.{nome} registrado", hasattr(bpy.ops.caffmob_draw, nome), nome)
    for nome in ('BTM_PT_wall_area_deslocamento', 'BTM_PT_wall_area_aresta', 'BTM_PT_wall_area_base',
                 'BTM_PT_wall_area_confirmar'):
        check(f"painel {nome} registrado", hasattr(bpy.types, nome), nome)
    parede = hb_types.GeoNodeWall()
    parede.create("Wall")
    obj_parede = parede.obj
    parede.set_input('Length', 4.85)
    parede.set_input('Thickness', 0.15)
    parede.set_input('Height', 2.6)
    parede.set_input('End Height', 2.6)
    ctx.view_layer.update()
    ctx.view_layer.objects.active = obj_parede
    obj_parede.select_set(True)
    check("a parede de teste é parede (IS_WALL_BP)",
          area_ops._parede_ativa(ctx) is obj_parede, "")
    comprimento, altura, final = area_ops._medidas_parede_mm(obj_parede)
    check("medidas da parede lidas (4850 x 2600 x 2600)",
          abs(comprimento - 4850.0) < TOL and abs(altura - 2600.0) < TOL
          and abs(final - 2600.0) < TOL, f"{comprimento} x {altura} x {final}")
    regiao = Regiao.inicial(comprimento, altura, final)
    sessao = area_props.Sessao(obj_parede.name, regiao)
    area_props.start(sessao)
    try:
        overlay = area_apply.aplicar(ctx, sessao)
        check("o OK cria o contorno na face da parede",
              overlay is not None and overlay.name == "AREA " + obj_parede.name
              and overlay.parent is obj_parede, f"{overlay.name if overlay else None}")
        check("o contorno tem 4 vértices e fica 1 mm à frente da face interna",
              len(overlay.data.vertices) == 4 and abs(overlay.location.y + 0.001) < 1e-9,
              f"vertices={len(overlay.data.vertices)} location={tuple(overlay.location)}")
        check("a região fica guardada na parede (btm_area_region)",
              area_apply.PROP_REGIAO in obj_parede
              and Regiao.de_json(obj_parede[area_apply.PROP_REGIAO],
                                 comprimento, altura, final) is not None, "")
        normal = overlay.data.polygons[0].normal
        check("a normal do contorno aponta para a sala (-Y local)",
              normal.y < -0.99, f"normal={tuple(normal)}")
        regiao.mover_vertice(1, (4000.0, 300.0))
        overlay2 = area_apply.aplicar(ctx, sessao)
        check("o segundo OK atualiza o mesmo contorno (não duplica)",
              overlay2 is overlay
              and len([o for o in ctx.scene.objects if o.name.startswith("AREA ")]) == 1,
              f"{[o.name for o in ctx.scene.objects if o.name.startswith('AREA ')]}")
        check("o contorno atualizado tem o vértice movido",
              any(abs(v.co.x * 1000.0 - 4000.0) < TOL and abs(v.co.z * 1000.0 - 300.0) < TOL
                  for v in overlay.data.vertices), "")
    finally:
        area_props.end()
    # Clique do modal: acerta vértice e aresta (matemática pura, sem janela).
    sessao2 = area_props.Sessao(obj_parede.name, Regiao.inicial(comprimento, altura, final))
    sessao2.view = View2D((0.0, 0.0, 800.0, 600.0))
    sessao2.view.fit(((0.0, 0.0), (comprimento / 1000.0, altura / 1000.0)), margin=0.15)
    area_props.start(sessao2)
    try:
        modal = area_ops.BTM_OT_WallAreaModal
        p0 = sessao2.view.to_screen((0.1, 0.1))
        check("o clique acerta o vértice (100, 100)",
              modal._hit_vertice(None, sessao2, p0) == 0, f"pixel={p0}")
        meio = sessao2.view.to_screen(((0.1 + 4.75) / 2.0, 0.1))
        check("o clique acerta a aresta de baixo",
              modal._hit_aresta(None, sessao2, meio) == 0, f"pixel={meio}")
        check("o clique longe não acerta nada",
              modal._hit_vertice(None, sessao2, (400.0, 300.0)) is None
              and modal._hit_aresta(None, sessao2, (400.0, 300.0)) is None, "")
    finally:
        area_props.end()

    # (f) Item 7: o rótulo da cor da parede não menciona o Promob. ---------------------------------
    itens = ctx.scene.bl_rna.properties['btm_cor_parede'].enum_items
    nomes = [item.name for item in itens]
    check("nenhum item da cor da parede menciona o Promob",
          not any('promob' in nome.lower() for nome in nomes), f"{nomes}")

    # (g) Item B: a régua frontal fecha o vão no topo do gaveteiro. ---------------------------------
    raiz_g, gerou_g, _avisos_g = galeria_v2.inserir(ctx, 'gaveteiro_3g', largura=680.0, altura=600.0,
                                                   profundidade=400.0)
    ctx.view_layer.update()
    estado_g = live_mod._estado(raiz_g)
    if estado_g is not None:
        estado_g['gerada'] = live_mod.assinatura_spec(raiz_g)
        estado_g['anterior'] = estado_g['gerada']
    _tique_duplo(raiz_g, ctx)
    ctx.view_layer.update()
    check("gaveteiro_3g gera (680 x 400 x 600)", gerou_g, f"{_avisos_g}")
    pecas_g = _pecas(raiz_g)
    frentes_g = [o for o in pecas_g if o.btm_armario_parte.papel == 'FRENTE_GAVETA']
    reguas_g = [o for o in pecas_g if o.btm_armario_parte.papel == 'REGUA_FRONTAL']
    check("o gaveteiro tem 3 frentes de gaveta", len(frentes_g) == 3, f"{len(frentes_g)}")
    check("o gaveteiro tem 1 régua frontal", len(reguas_g) == 1, f"{len(reguas_g)}")
    if frentes_g and reguas_g:
        caixa_top = _caixa_geral_mm(raiz_g)[1][2]
        topo_frente = max(_caixa_mm(o)[1][2] for o in frentes_g)
        regua = reguas_g[0]
        cz0, cz1 = _caixa_mm(regua)[0][2], _caixa_mm(regua)[1][2]
        check("a régua começa no topo da primeira frente",
              abs(cz0 - topo_frente) < TOL_CAIXA, f"regua z0={cz0:.1f} topo frente={topo_frente:.1f}")
        check("a régua termina no topo do armário",
              abs(cz1 - caixa_top) < TOL_CAIXA, f"regua z1={cz1:.1f} topo={caixa_top:.1f}")
        check("a régua fecha o vão (altura = topo - topo da frente)",
              abs((cz1 - cz0) - (caixa_top - topo_frente)) < TOL_CAIXA,
              f"regua {(cz1 - cz0):.1f} mm vao {(caixa_top - topo_frente):.1f} mm")
        frente_y = _caixa_mm(frentes_g[0])
        regua_y = _caixa_mm(regua)
        check("a régua fica no mesmo plano das frentes (face da frente alinhada)",
              abs(regua_y[1][1] - frente_y[1][1]) < TOL_CAIXA
              and abs(regua_y[0][1] - frente_y[0][1]) < TOL_CAIXA,
              f"regua y {regua_y[0][1]:.1f}..{regua_y[1][1]:.1f} frente y {frente_y[0][1]:.1f}..{frente_y[1][1]:.1f}")
        check("a régua tem a mesma largura das frentes",
              abs((regua_y[1][0] - regua_y[0][0]) - (frente_y[1][0] - frente_y[0][0])) < TOL_CAIXA,
              f"regua {(regua_y[1][0] - regua_y[0][0]):.1f} frente {(frente_y[1][0] - frente_y[0][0]):.1f}")
        parte_r = regua.btm_armario_parte
        check("a régua entra no corte como travessa (TRA)",
              parte_r.componente == 'TRA', f"componente={parte_r.componente}")
        check("a régua tem veio horizontal (como as frentes de gaveta)",
              parte_r.veio == 'HORIZONTAL', f"veio={parte_r.veio}")
        check("a régua tem fita na frente",
              parte_r.fita_l1 or parte_r.fita_l2 or parte_r.fita_w1 or parte_r.fita_w2, "")
        check("a régua não é móvel (é travessa fixa)",
              parte_r.movel is False, "")

    # (h) Item A: o editor de Sol e Céu expõe o gerenciamento de cores real da cena. --------------
    class _LayoutFalso:
        """Layout que só registra o que o painel desenha (sem janela real)."""

        def __init__(self):
            self.props = []
            self.operadores = []
            self.curvas = []
            self.use_property_split = False
            self.use_property_decorate = True
            self.active = True
            self.alignment = 'EXPAND'

        def box(self):
            return self

        def row(self, align=False):
            return self

        def column(self, align=False):
            return self

        def label(self, text="", icon='NONE'):
            return None

        def separator(self):
            return None

        def prop(self, dados, atributo, text=None):
            # `id(dados)` não serve: cada acesso a `cena.view_settings` devolve um embrulho novo e o
            # id é reciclado — o tipo RNA é estável.
            self.props.append((dados.rna_type.identifier, atributo))
            return None

        def operator(self, bl_idname, text="", icon='NONE'):
            self.operadores.append(bl_idname)
            return types.SimpleNamespace()

        def template_curve_mapping(self, dados, atributo, type='NONE', levels=False, **_kwargs):
            self.curvas.append((dados.rna_type.identifier, atributo, type, levels))
            return None

    cena = ctx.scene
    falso = _LayoutFalso()
    sol_ceu._desenhar_painel(falso, ctx)
    esperado = {
        ("ColorManagedDisplaySettings", "display_device"),
        ("ColorManagedViewSettings", "view_transform"),
        ("ColorManagedViewSettings", "look"),
        ("ColorManagedViewSettings", "exposure"),
        ("ColorManagedViewSettings", "gamma"),
        ("ColorManagedSequencerColorspaceSettings", "name"),
        ("ColorManagedViewSettings", "use_curve_mapping"),
        ("ColorManagedViewSettings", "use_white_balance"),
        ("ColorManagedViewSettings", "white_balance_temperature"),
        ("ColorManagedViewSettings", "white_balance_tint"),
    }
    check("o painel liga o gerenciamento de cores às configurações reais da cena",
          esperado <= set(falso.props), f"faltando={sorted(esperado - set(falso.props))}")
    check("o painel desenha o editor de curvas da cena",
          ("ColorManagedViewSettings", "curve_mapping", 'COLOR', True) in falso.curvas,
          f"{falso.curvas}")
    check("o painel tem o conta-gotas do ponto branco",
          "ui.eyedropper_color" in falso.operadores, f"{falso.operadores}")
    # Mudar no editor = mudar na cena (o painel edita as props da cena direto, sem cópia).
    view = cena.view_settings
    view.exposure = 2.0
    view.gamma = 0.2
    view.view_transform = 'AgX'
    view.look = 'None'
    cena.display_settings.display_device = 'sRGB'
    view.use_curve_mapping = True
    view.use_white_balance = True
    view.white_balance_temperature = 6500.0
    view.white_balance_tint = 10.0
    check("mudar a exposição no editor muda a cena",
          abs(view.exposure - 2.0) < 1e-6 and abs(view.gamma - 0.2) < 1e-6, "")
    check("mudar visualizar/aparência/mostrar no editor muda a cena",
          view.view_transform == 'AgX' and view.look == 'None'
          and cena.display_settings.display_device == 'sRGB', "")
    check("ligar curvas e balanço de branco no editor muda a cena",
          view.use_curve_mapping is True and view.use_white_balance is True
          and abs(view.white_balance_temperature - 6500.0) < 1e-6
          and abs(view.white_balance_tint - 10.0) < 1e-6, "")
    curvas = view.curve_mapping.curves[0].points
    curvas[0].location = (0.1, 0.2)
    view.curve_mapping.update()
    check("a curva editada é a curva real da cena",
          abs(curvas[0].location.x - 0.1) < 1e-6 and abs(curvas[0].location.y - 0.2) < 1e-6,
          f"{tuple(curvas[0].location)}")
    # Os valores do print do Leonardo (2.000 / 0.200) NÃO são fixos: a cena volta ao padrão.
    view.exposure = 0.0
    view.gamma = 1.0
    check("a exposição e a gama voltam ao padrão (nada fixo do print)",
          abs(view.exposure) < 1e-6 and abs(view.gamma - 1.0) < 1e-6, "")

    print(f"124: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(f"124 FALHOU: {FALHAS}")
    print("124 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
