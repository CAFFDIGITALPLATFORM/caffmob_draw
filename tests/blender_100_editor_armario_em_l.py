"""Editor de armário em L (100): geometria em L de verdade, Medida A/B, planta e galeria.

Cobre a frente do editor de armário em L (2026-12-08), no modelo do mockup (A e B são os braços,
independentes — A = profundidade do braço da frente, B = largura do braço lateral):

- as regras Medida A/B (A < P − 50, B < W − 50, A/B ≥ 150) e a validação;
- a geometria em L gerada (bases em prisma com o footprint `pontos_l`, duas portas do mockup —
  uma por braço —, prateleira em L recuada, tudo dentro do envelope W x P x H);
- as props `medida_a_mm`/`medida_b_mm` (armazenadas) e a regeneração ao vivo do preview
  sem Gerar, com o Gerar refletindo a medida nova na cena;
- a seção do L da aba Estrutura da janela do construtor (as 4 seções do mockup, só quando é L);
- a planta do L (altura = total P, polígono do prisma, planta automática) e as cotas A/B;
- os 18 itens em L da galeria inseridos pelo operador de verdade (`caffmob.library_insert_model`),
  sem a caixa retangular grudada do caminho antigo (`btm_preset_extra`).
Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_100_editor_armario_em_l.py
"""
import json
import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401
from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import menu as menu_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.armario_v2 import panel_window  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.armario_v2 import window as window_mod  # noqa: E402
from caffmob_draw.library_panel import ops_replace  # noqa: E402
from caffmob_draw.ui import layout_probe  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def por_papel(raiz, papel):
    return [item for item in pecas(raiz) if item.btm_armario_parte.papel == papel]


def por_nome(raiz, texto):
    return [item for item in pecas(raiz) if texto in item.name]


def caixa(obj):
    """(mínimo, máximo) da malha em metros no referencial do armário (o objeto nasce na origem)."""
    xs = [canto[0] for canto in obj.bound_box]
    ys = [canto[1] for canto in obj.bound_box]
    zs = [canto[2] for canto in obj.bound_box]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def caixa_mundo(obj):
    """(mínimo, máximo) da malha em metros no referencial do mundo.

    A ferragem importada (dobradiça) não tem os vértices assados: a malha fica na origem local e o
    objeto carrega a posição no `location` — o `bound_box` sozinho diria sempre (0, 0, 0).
    """
    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    xs = [canto.x for canto in cantos]
    ys = [canto.y for canto in cantos]
    zs = [canto.z for canto in cantos]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _spec_l(largura=950.0, altura=720.0, profundidade=950.0, right=950.0, lado='ESQ',
            medida_a=550.0, medida_b=550.0):
    """L do mockup: total W x P, braços A (frente) e B (lateral) independentes."""
    return spec_mod.Spec(largura=largura, altura=altura, profundidade=profundidade,
                         lateral_esq_ativa=True, lateral_dir_ativa=True, base_inf_ativa=True,
                         base_sup_ativa=True, fundo_ativo=True, porta_ativa=True,
                         corner_kind='L', corner_side=lado, right_width_mm=right,
                         medida_a_mm=medida_a, medida_b_mm=medida_b)


def anel_da_base(raiz):
    """({(x, y)} do anel inferior da base inferior em metros no mundo, nº de vértices da malha)."""
    bases = por_papel(raiz, 'BASE_INF')
    if not bases:
        return None, 0
    obj = bases[0]
    verts = [obj.matrix_world @ Vector(v.co) for v in obj.data.vertices]
    zmin = min(v.z for v in verts)
    anel = {(round(v.x, 3), round(v.y, 3)) for v in verts if abs(v.z - zmin) < 1e-6}
    return anel, len(verts)


def anel_esperado(raiz, largura, total, medida_a, medida_b, lado='ESQ'):
    """{(x, y)} do footprint `pontos_l` em metros no mundo, a partir da raiz."""
    pontos = cantos_mod.pontos_l(largura, total, medida_a, medida_b, lado)
    return {(round((raiz.matrix_world @ Vector((x / 1000.0, y / 1000.0, 0.0))).x, 3),
             round((raiz.matrix_world @ Vector((x / 1000.0, y / 1000.0, 0.0))).y, 3))
            for x, y in pontos}


def ids_em_l():
    dados = json.loads(Path(__file__).resolve().parent.parent.joinpath(
        'caffmob_draw', 'data', 'library_models.json').read_text(encoding='utf-8'))
    return sorted(p['id'] for p in dados['presets'] if p.get('corner_kind') == 'L')


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # P0 — as regras Medida A/B do mockup: A e B são os braços (independentes), o vão é o resto.
    spec1 = _spec_l(largura=950.0, profundidade=950.0, right=950.0, medida_a=550.0, medida_b=550.0)
    check("Medida A/B do vídeo (950/550): A=550 e B=550, núcleo 550x550, vão 400x400",
          abs(cantos_mod.medida_a(spec1) - 550.0) < 1e-9 and abs(cantos_mod.medida_b(spec1) - 550.0) < 1e-9
          and abs((spec1.largura - cantos_mod.medida_b(spec1)) - 400.0) < 1e-9
          and abs((spec1.profundidade - cantos_mod.medida_a(spec1)) - 400.0) < 1e-9,
          f"A={cantos_mod.medida_a(spec1)} B={cantos_mod.medida_b(spec1)}")
    spec3 = _spec_l(largura=1000.0, profundidade=1000.0, right=1000.0, medida_a=550.0, medida_b=550.0)
    check("terceiro valor do vídeo fecha: 1000/550 dá núcleo 550x550 e vão 450x450",
          abs(cantos_mod.medida_a(spec3) - 550.0) < 1e-9 and abs(cantos_mod.medida_b(spec3) - 550.0) < 1e-9
          and abs((spec3.largura - cantos_mod.medida_b(spec3)) - 450.0) < 1e-9,
          f"A={cantos_mod.medida_a(spec3)} B={cantos_mod.medida_b(spec3)}")
    check("regra autoconsistente: A < P - 50 e B < W - 50 (vão de pelo menos 50 mm)",
          cantos_mod.medida_a(spec1) < spec1.profundidade - 50.0
          and cantos_mod.medida_b(spec1) < spec1.largura - 50.0, "")
    problemas = spec_mod.validate(_spec_l(largura=950.0, profundidade=950.0, medida_a=900.0))
    check("validação: L com Medida A grudada no total (900 num P de 950) recusa com 'Medida A'",
          any('Medida A' in p for p in problemas), '; '.join(problemas))
    check("validação: L 950x550x950 passa limpo",
          spec_mod.validate(_spec_l()) == [], '; '.join(spec_mod.validate(_spec_l())))

    # P1 — geometria em L de verdade pela galeria v2.
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    check("L esquerdo monta gerado no v2",
          ele is not None and gerou and ele.type == 'EMPTY'
          and ele.btm_armario.corner_kind == 'L', f"gerou={gerou}")
    anel, n_verts = anel_da_base(ele)
    check("base inferior é prisma hexagonal (12 vértices, não caixa de 8)",
          n_verts == 12, f"vértices={n_verts}")
    check("footprint da base é o L de `pontos_l` (950x950, braços 550/550)",
          anel is not None and anel == anel_esperado(ele, 950.0, 950.0, 550.0, 550.0, 'ESQ'),
          f"anel={sorted(anel) if anel else None}")
    # Envelope do módulo: W x P x H, mais a porta do braço da frente sobreposta (+15 mm na frente)
    # e o rodapé (-100 mm). A lateral oposta tem só a profundidade do braço A (mockup) — o vão
    # morto é fechado pelas duas portas, não por ela. A ferragem vai por `caixa_mundo` (a malha
    # dela fica na origem local e o objeto carrega a posição).
    dentro = True
    for obj in pecas(ele):
        (ax0, ay0, az0), (ax1, ay1, az1) = caixa_mundo(obj)
        if ax0 < -0.476 or ax1 > 0.476 or ay0 < -0.566 or ay1 > 0.401 or az0 < -0.101 or az1 > 0.721:
            dentro = False
    check("todas as peças dentro do envelope do módulo (950 x 950 x 720 + porta e rodapé)", dentro, "")
    lat_dir = por_nome(ele, "Lateral direita")
    check("lateral oposta tem a profundidade do braço A (y -550..0), não até o fundo da perna",
          len(lat_dir) == 1 and abs(caixa(lat_dir[0])[0][1] + 0.55) < 0.001
          and abs(caixa(lat_dir[0])[1][1] - 0.0) < 0.001,
          f"y={caixa(lat_dir[0])[0][1]:.3f}..{caixa(lat_dir[0])[1][1]:.3f}" if lat_dir else "sem lateral")
    laterais = por_nome(ele, "Porta lateral")
    check("L 1P tem as 2 portas do mockup (braço da frente + porta lateral do canto)",
          len(por_papel(ele, 'PORTA')) == 2 and len(laterais) == 1,
          f"portas={len(por_papel(ele, 'PORTA'))} laterais={len(laterais)}")
    if laterais:
        (lx0, _ly0, _lz0), (lx1, ly1, _lz1) = caixa(laterais[0])
        check("porta lateral do L esquerdo fecha a face interna do canto (x ≈ 0,075, até o fundo)",
              abs((lx0 + lx1) / 2.0 - 0.075) < 0.02 and ly1 > 0.3,
              f"centro_x={(lx0 + lx1) / 2.0:.3f} y1={ly1:.3f}")
    check("sem a caixa retangular do caminho antigo (nenhum `btm_preset_extra`)",
          not [o for o in ele.children_recursive if o.get(ops_replace.PRESET_EXTRA_PROP) is not None], "")
    ele2, gerou2, _avisos = galeria_v2.inserir(ctx, 'canto_l_2p_esq_950')
    check("L 2P esquerdo tem as 2 portas do mockup (uma por braço, não 3)",
          ele2 is not None and gerou2 and len(por_papel(ele2, 'PORTA')) == 2, "")
    ele_dir, gerou_dir, _avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    anel_dir, _n = anel_da_base(ele_dir)
    check("L direito espelha o footprint (perna para trás à direita)",
          ele_dir is not None and gerou_dir
          and anel_dir == anel_esperado(ele_dir, 950.0, 950.0, 550.0, 550.0, 'DIR'),
          f"anel={sorted(anel_dir) if anel_dir else None}")
    laterais_dir = por_nome(ele_dir, "Porta lateral")
    if laterais_dir:
        (dx0, _dy0, _dz0), (dx1, dy1, _dz1) = caixa(laterais_dir[0])
        check("porta lateral do L direito espelha a face interna (x ≈ -0,075, até o fundo)",
              abs((dx0 + dx1) / 2.0 + 0.075) < 0.02 and dy1 > 0.3,
              f"centro_x={(dx0 + dx1) / 2.0:.3f} y1={dy1:.3f}")

    # Prateleira em L recuada do mockup (pura + na cena com Gerar): o prisma com os braços
    # recuados de t (W−2t x P−2t, braços A−2t x B−2t), não o retângulo do vão.
    divisoes = [vaos.Divisao('div-0', vaos.HORIZONTAL, 's0', 360.0, vaos.MOVEL, 15.0)]
    pecas_puras = build.pecas(_spec_l(), divisoes)
    prateleiras = [p for p in pecas_puras if p['papel'] == 'PRATELEIRA']
    check("prateleira pura do L é prisma em L recuado (x -460..460, y -535..385)",
          len(prateleiras) == 1 and prateleiras[0].get('vertices') is not None
          and abs(prateleiras[0]['box'][0][0] + 460.0) < 1e-9
          and abs(prateleiras[0]['box'][1][0] - 460.0) < 1e-9
          and abs(prateleiras[0]['box'][0][1] + 535.0) < 1e-9
          and abs(prateleiras[0]['box'][1][1] - 385.0) < 1e-9,
          f"prateleiras={len(prateleiras)} box={prateleiras[0]['box'] if prateleiras else None}")
    ops.gravar_divisoes(ele.btm_armario, divisoes)
    gerou, avisos = ops.gerar_armario(ele, ctx)
    prats = por_papel(ele, 'PRATELEIRA')
    check("prateleira gerada na cena é o prisma em L (y -0,535..0,385)",
          gerou and len(prats) == 1 and abs(caixa(prats[0])[0][1] + 0.535) < 0.002
          and abs(caixa(prats[0])[1][1] - 0.385) < 0.002,
          f"gerou={gerou} prats={len(prats)}")

    # P2 (vídeo do editor) — a peça inserida ocupa o vão onde está, também no L: a divisória vertical
    # ocupa a altura inteira do vão (não só a primeira faixa) e a prateleira, a largura inteira do vão
    # (não só a primeira coluna), mesmo depois de o vão ser partido por uma divisória.
    ctx.view_layer.objects.active = ele
    resultado = bpy.ops.caffmob.armario_v2_inserir_divisoria()
    check("inserir divisória no L funciona",
          resultado == {'FINISHED'}
          and len([d for d in ops.divisoes_do_armario(ele.btm_armario) if d.eixo == vaos.VERTICAL]) == 1,
          str(resultado))
    gerou, avisos = ops.gerar_armario(ele, ctx)
    div_objs = por_papel(ele, 'DIVISORIA')
    check("divisória vertical do L ocupa a altura inteira do vão (0,015 a 0,705)",
          gerou and len(div_objs) == 1 and abs(caixa(div_objs[0])[0][2] - 0.015) < 0.002
          and abs(caixa(div_objs[0])[1][2] - 0.705) < 0.002,
          f"gerou={gerou} z={caixa(div_objs[0])[0][2]:.3f}..{caixa(div_objs[0])[1][2]:.3f}" if div_objs else "sem divisória")
    resultado = bpy.ops.caffmob.armario_v2_inserir_prateleira()
    gerou, avisos = ops.gerar_armario(ele, ctx)
    prats = por_papel(ele, 'PRATELEIRA')
    check("todas as prateleiras do L ocupam a largura inteira do vão (-0,460 a 0,460)",
          resultado == {'FINISHED'} and gerou and len(prats) == 2
          and all(abs(caixa(p)[0][0] + 0.460) < 0.002 and abs(caixa(p)[1][0] - 0.460) < 0.002
                  for p in prats),
          f"prats={len(prats)} xs={[(round(caixa(p)[0][0], 3), round(caixa(p)[1][0], 3)) for p in prats]}")

    # P2 — Medida A/B no editor: props armazenadas (editar NÃO move o total) e regeneração ao vivo.
    armario = ele.btm_armario
    check("medida_a_mm e medida_b_mm leem os braços da galeria (550/550)",
          abs(armario.medida_a_mm - 550.0) < 1e-9 and abs(armario.medida_b_mm - 550.0) < 1e-9,
          f"A={armario.medida_a_mm} B={armario.medida_b_mm}")
    armario.medida_a_mm = 600.0
    check("editar Medida A NÃO move a largura nem o total (950/950, braço 600)",
          abs(armario.largura - 950.0) < 1e-9 and abs(armario.profundidade - 950.0) < 1e-9
          and abs(armario.medida_a_mm - 600.0) < 1e-9,
          f"largura={armario.largura} P={armario.profundidade}")
    armario.medida_b_mm = 500.0
    check("editar Medida B NÃO move a segunda perna (950, braço 500)",
          abs(armario.right_width_mm - 950.0) < 1e-9 and abs(armario.medida_b_mm - 500.0) < 1e-9,
          f"perna={armario.right_width_mm}")
    _spec, pecas_vivas = preview_mod.estado_da_raiz(ele)
    bases_vivas = [p for p in pecas_vivas if p['papel'] == 'BASE_INF']
    anel_vivo = None
    if bases_vivas and bases_vivas[0].get('vertices'):
        anel_mm = cantos_mod.pontos_l(950.0, 950.0, 600.0, 500.0, 'ESQ')
        inferiores = preview_mod._anel_inferior(bases_vivas[0]['vertices'])
        anel_vivo = {(round(v[0], 3), round(v[1], 3)) for v in inferiores}
        anel_vivo_ok = anel_vivo == {(round(x, 3), round(y, 3)) for x, y in anel_mm}
    else:
        anel_vivo_ok = False
    check("preview ao vivo já mostra o L novo sem Gerar (950x950, braços 600/500)",
          anel_vivo_ok, f"anel={sorted(anel_vivo) if anel_vivo else None}")
    gerou, avisos = ops.gerar_armario(ele, ctx)
    anel_novo, _n = anel_da_base(ele)
    check("Gerar reflete a medida nova na cena (footprint 950x950, braços 600/500)",
          gerou and anel_novo == anel_esperado(ele, 950.0, 950.0, 600.0, 500.0, 'ESQ'),
          f"gerou={gerou} anel={sorted(anel_novo) if anel_novo else None}")

    # P3 — a aba Estrutura da janela desenha as 4 seções do mockup (só quando é L).
    def _props_desenhados():
        probe = layout_probe.Probe()
        falso = types.SimpleNamespace(layout=probe)
        types.MethodType(panel_window.BTM_PT_ArmarioV2WindowEstrutura.draw, falso)(ctx)
        return sorted({r['name'] for r in probe.recorder.records if r.get('kind') == 'prop'})

    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    ele_l, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    props_l = _props_desenhados()
    check("aba Estrutura do L desenha as 4 seções do mockup (cotas, dimensões, portas, posição)",
          gerou and 'medida_a_mm' in props_l and 'medida_b_mm' in props_l
          and 'corner_side' in props_l and 'right_width_mm' not in props_l
          and 'cota_inferior_mm' in props_l and 'cota_superior_mm' in props_l
          and 'afastamento_mm' in props_l and 'pos_x_mm' in props_l and 'pos_z_mm' in props_l
          and 'abertura_portas_graus' in props_l and 'acabamento' in props_l,
          f"props={props_l}")
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    reto, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_1p_600')
    props_reto = _props_desenhados()
    check("aba Estrutura do armário reto NÃO desenha Medida A/B",
          gerou and 'medida_a_mm' not in props_reto and 'medida_b_mm' not in props_reto,
          f"props={props_reto}")

    # P4 — planta do L e vistas da sessão (armários novos: a limpeza da P3 apagou os anteriores).
    check("altura da planta do L é o total P (950), não o braço",
          abs(preview_mod.profundidade_da_planta(_spec_l()) - 950.0) < 1e-9, "")
    reto_spec = spec_mod.Spec(largura=600.0, altura=720.0, profundidade=550.0,
                              lateral_esq_ativa=True, lateral_dir_ativa=True, base_inf_ativa=True,
                              base_sup_ativa=True, fundo_ativo=True, porta_ativa=True)
    check("altura da planta do reto continua o braço (550)",
          abs(preview_mod.profundidade_da_planta(reto_spec) - 550.0) < 1e-9, "")
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    ele_planta, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    reto_planta, gerou_reto, _avisos = galeria_v2.inserir(ctx, 'aereo_1p_600')
    sessao_falsa = types.SimpleNamespace(vistas_ativas=('FRONTAL',), armario_root=ele_planta)
    check("sessão do L inclui a PLANTA automaticamente",
          gerou and 'PLANTA' in preview_mod.vistas_da_sessao(sessao_falsa),
          str(preview_mod.vistas_da_sessao(sessao_falsa)))
    sessao_reta = types.SimpleNamespace(vistas_ativas=('FRONTAL',), armario_root=reto_planta)
    check("sessão do reto não força a PLANTA",
          gerou_reto and 'PLANTA' not in preview_mod.vistas_da_sessao(sessao_reta), "")

    # P5 (vídeo do editor) — todo número de posição/cota diz a referência.
    def _sessao_falsa(edicao):
        return types.SimpleNamespace(edicao=edicao)

    check("sem edição, o inline é vazio",
          menu_mod.texto_inline(_sessao_falsa(None)) == '', '')
    check("MOVER mostra o lado da vizinha mais próxima (esq)",
          menu_mod.texto_inline(_sessao_falsa({'modo': 'MOVER', 'valor': 120.0,
                                               'lado_min': 'esq'})) == 'esq 120 mm',
          menu_mod.texto_inline(_sessao_falsa({'modo': 'MOVER', 'valor': 120.0, 'lado_min': 'esq'})))
    check("MOVER na horizontal mostra baixo/cima",
          menu_mod.texto_inline(_sessao_falsa({'modo': 'MOVER', 'valor': 96.0,
                                               'lado_min': 'cima'})) == 'cima 96 mm',
          menu_mod.texto_inline(_sessao_falsa({'modo': 'MOVER', 'valor': 96.0, 'lado_min': 'cima'})))
    check("REDIMENSIONAR mostra que o número é a espessura",
          menu_mod.texto_inline(_sessao_falsa({'modo': 'REDIMENSIONAR',
                                               'valor': 15.0})) == 'espessura 15 mm',
          menu_mod.texto_inline(_sessao_falsa({'modo': 'REDIMENSIONAR', 'valor': 15.0})))
    check("DUPLICAR mostra que o número é a distância da original",
          menu_mod.texto_inline(_sessao_falsa({'modo': 'DUPLICAR',
                                               'valor': 45.0})) == 'da original 45 mm',
          menu_mod.texto_inline(_sessao_falsa({'modo': 'DUPLICAR', 'valor': 45.0})))
    check("número digitado mantém o rótulo da referência",
          menu_mod.texto_inline(_sessao_falsa({'modo': 'MOVER', 'valor': 0.0, 'campo': '12',
                                               'lado_min': 'dir'})) == 'dir 12 mm',
          menu_mod.texto_inline(_sessao_falsa({'modo': 'MOVER', 'valor': 0.0, 'campo': '12',
                                               'lado_min': 'dir'})))
    # Cadeia real: mover uma divisória do L grava o lado da vizinha mais próxima no inline.
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    ele_mov, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    ctx.view_layer.objects.active = ele_mov
    bpy.ops.caffmob.armario_v2_inserir_divisoria()
    ops.gerar_armario(ele_mov, ctx)
    sessao = window_mod.JanelaSessao()
    sessao.armario_root = ele_mov
    window_mod.iniciar_sessao(sessao)
    sessao.snapshot = ops.snapshot_de(ele_mov)
    div_uid = next(d.uid for d in ops.divisoes_do_armario(ele_mov.btm_armario)
                   if d.eixo == vaos.VERTICAL)
    ok, motivo = window_mod.iniciar_edicao(sessao, 'MOVER', div_uid)
    ok_delta, motivo_delta = window_mod.editar_por_delta(sessao, 50.0)
    texto = menu_mod.texto_inline(sessao)
    check("mover a divisória do L: o inline diz o lado da vizinha (não só o número)",
          ok and ok_delta and texto.split(' ')[0] in ('esq', 'dir') and texto.endswith(' mm'),
          f"texto={texto!r} motivos={motivo}{motivo_delta}")

    # P7 (vídeo do editor) — o menu de contexto reflete o tipo da peça.
    class _LayoutFalso:
        """Layout falso que só registra os operadores do menu (como o do teste 029)."""

        def __init__(self):
            self.operadores = []

        def operator(self, idname, text='', icon=''):
            self.operadores.append(idname)
            return _OperadorFalso()

        def label(self, text=''):
            return None

        def separator(self):
            return None

    class _OperadorFalso:
        """Propriedades do operador falso: o menu atribui `.acao` nos itens de lote."""

    class _MenuFalso:
        def __init__(self, layout):
            self.layout = layout

    def _operadores_do_menu():
        falso = _LayoutFalso()
        ops_window.BTM_MT_ArmarioV2WindowContext.draw(_MenuFalso(falso), ctx)
        return falso.operadores

    window_mod.definir_selecao(sessao, [{'nome': 'Porta lateral do canto em L', 'vista': 'FRONTAL',
                                         'papel': 'PORTA', 'origem_uid': ''}])
    ops_porta = _operadores_do_menu()
    check("menu da porta lateral do L traz só Duplicar/Espelhar/Apagar",
          ops_porta == ['caffmob.armario_v2_window_duplicar', 'caffmob.armario_v2_window_lote',
                        'caffmob.armario_v2_window_lote'],
          str(ops_porta))
    window_mod.definir_selecao(sessao, [{'nome': 'Prateleira', 'vista': 'FRONTAL',
                                         'papel': 'PRATELEIRA',
                                         'origem_uid': next(d.uid for d in ops.divisoes_do_armario(
                                             ele_mov.btm_armario) if d.eixo == vaos.HORIZONTAL)}])
    ops_prat = _operadores_do_menu()
    check("menu da prateleira continua com as 11 opções na ordem",
          ops_prat == ['caffmob.armario_v2_window_girar', 'caffmob.armario_v2_window_duplicar',
                       'caffmob.armario_v2_window_medida', 'caffmob.armario_v2_window_mover',
                       'caffmob.armario_v2_window_rotacionar', 'caffmob.armario_v2_window_redimensionar',
                       'caffmob.armario_v2_window_fixar_largura', 'caffmob.armario_v2_window_lote',
                       'caffmob.armario_v2_window_lote', 'caffmob.armario_v2_inserir_prateleira',
                       'caffmob.armario_v2_inserir_gaveta'],
          str(ops_prat))

    # P6 — os 18 itens em L da galeria, pelo operador de verdade.
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    ids = ids_em_l()
    check("catálogo tem 18 itens em L", len(ids) == 18, f"{len(ids)}: {ids}")
    for modelo_id in ids:
        resultado = bpy.ops.caffmob.library_insert_model(model_id=modelo_id)
        raiz = next((o for o in ctx.scene.objects
                     if o.get('btm_model_id') == modelo_id and o.get('btm_armario_v2_root')), None)
        ok = (resultado == {'FINISHED'} and raiz is not None and raiz.type == 'EMPTY'
              and raiz.btm_armario.corner_kind == 'L'
              and len(por_nome(raiz, "Porta lateral")) == 1
              and not [o for o in raiz.children_recursive
                       if o.get(ops_replace.PRESET_EXTRA_PROP) is not None])
        check(f"galeria entrega L de verdade: {modelo_id}", ok,
              f"resultado={resultado} raiz={raiz.name if raiz else None}")

    print(('FALHAS: ' + ', '.join(FALHAS)) if FALHAS else 'TODOS OS CHECKS PASSARAM', flush=True)
    if FALHAS:
        print("blender_100_editor_armario_em_l: FALHOU", flush=True)
        sys.exit(1)
    print("blender_100_editor_armario_em_l: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_100_editor_armario_em_l: FALHOU", flush=True)
    sys.exit(1)
