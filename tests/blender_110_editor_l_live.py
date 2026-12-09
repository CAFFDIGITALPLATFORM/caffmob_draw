"""Editor live de armário em L (110): regeneração ao vivo, clamp, canto, overlay/gizmo e painel.

Fase 2 (2026-12-09). Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_110_editor_l_live.py

Cobre:
- (a) editar largura/profundidade/altura/A/B/cota_inferior pelo painel muda a geometria real e
  as cotas juntas, sem Gerar manual. O timer não gira em `--background`: o tique é chamado
  direto, duas vezes — o primeiro registra a assinatura, o segundo regenera (debounce);
- (c) clamp não-bloqueante de A/B + `caff_l_cabinet` (proxy do spec) + "Novo armário em L";
- (b) B1 (portas sem sobreposição no canto), B2 (lateral de 15 mm respeitando a quina, sem
  fundo cruzando) e B6 (painel cego com a mesma folga da porta);
- (d/e) overlay (dados + liga/desliga com a seleção) e gizmo (poll + setas);
- (f) painel limpo (poll + 2 níveis) e réguas A/B clicáveis (`cota_no_ponto` + diálogo de medida).
"""
import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401
from caffmob_draw.armario_v2 import anim as anim_mod  # noqa: E402
from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import live as live_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import overlay as overlay_mod  # noqa: E402
from caffmob_draw.armario_v2 import panel as panel_mod  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import validar as validar_mod  # noqa: E402
from caffmob_draw.armario_v2 import window as win_mod  # noqa: E402
from caffmob_draw.measure import scene_cotas  # noqa: E402

FALHAS = []
W, P, A, B, H = 900.0, 900.0, 450.0, 300.0, 700.0
# Tolerância das caixas: o `bound_box` é float32 e passa pela `matrix_world` — o erro fica em
# ~1e-5 mm, muito acima de 1e-6. Medidas do spec continuam com 1e-9.
TOL_CAIXA = 0.01


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _caixa_mm(obj):
    """(mínimo, máximo) da malha em milímetros no mundo (precisa de `view_layer.update()` antes)."""
    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    xs = [c.x for c in cantos]
    ys = [c.y for c in cantos]
    zs = [c.z for c in cantos]
    return ((min(xs) * 1000.0, min(ys) * 1000.0, min(zs) * 1000.0),
            (max(xs) * 1000.0, max(ys) * 1000.0, max(zs) * 1000.0))


def _pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def _estruturais(raiz):
    """Peças de chapa do corpo (o rodapé fica fora: ele vive abaixo de z=0 por projeto)."""
    saida = []
    for filho in _pecas(raiz):
        parte = filho.btm_armario_parte
        if parte.papel == 'RODAPE' or (parte.ferragem or 'NENHUMA') != 'NENHUMA':
            continue
        saida.append(filho)
    return saida


def _por_nome(raiz, texto):
    return [item for item in _pecas(raiz) if texto in item.name]


def _por_papel(raiz, papel):
    return [item for item in _pecas(raiz) if item.btm_armario_parte.papel == papel]


def _caixa_geral_mm(raiz):
    """Caixa envolvente das chapas do corpo, em milímetros no mundo."""
    caixas = [_caixa_mm(obj) for obj in _estruturais(raiz)]
    return ((min(c[0][0] for c in caixas), min(c[0][1] for c in caixas), min(c[0][2] for c in caixas)),
            (max(c[1][0] for c in caixas), max(c[1][1] for c in caixas), max(c[1][2] for c in caixas)))


def _gizmo_registrado():
    """GizmoGroup não tem `is_registered` no 5.2: re-registrar levanta ValueError se já estiver.

    Se não estiver, o re-registro funciona e é desfeito na hora (o estado volta ao que era).
    """
    try:
        bpy.utils.register_class(overlay_mod.BTM_GGT_LCabinet)
    except ValueError:
        return True
    bpy.utils.unregister_class(overlay_mod.BTM_GGT_LCabinet)
    return False


def _tique_duplo(raiz, ctx):
    """Dois tiques do debounce (registra a assinatura e regenera); devolve o segundo resultado."""
    live_mod.tique(raiz, ctx)
    return live_mod.tique(raiz, ctx)


def _novo_l(ctx, largura=W, profundidade=P, medida_a=A, medida_b=B, altura=H):
    """L esquerdo gerado na cena com as medidas pedidas (via galeria + Gerar manual)."""
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    armario = ele.btm_armario
    armario.largura = largura
    armario.profundidade = profundidade
    armario.medida_a_mm = medida_a
    armario.medida_b_mm = medida_b
    armario.altura = altura
    gerou, avisos = ops.gerar_armario(ele, ctx)
    ctx.view_layer.update()
    # A partida fria do debounce regeneraria uma vez à toa: marca a assinatura como gerada.
    estado = live_mod._estado(ele)
    if estado is not None:
        estado['gerada'] = live_mod.assinatura_spec(ele)
        estado['anterior'] = estado['gerada']
    return ele, gerou


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # (a) Editar pelo painel muda geometria e cotas juntas, sem Gerar manual. ----------------------
    ele, gerou = _novo_l(ctx)
    check("L 900x900 (A=450, B=300, H=700) gera na cena", gerou, "")
    armario = ele.btm_armario
    grupo = ele.caff_l_cabinet
    check("raiz tem o grupo caff_l_cabinet (proxy do spec)", grupo is not None
          and abs(grupo.largura - 900.0) < 1e-9 and abs(grupo.medida_a - 450.0) < 1e-9, "")
    # Lado do canto: o getter do EnumProperty tem que devolver o identificador INTEIRO do item
    # (RAG bpy.props) — devolver a string levantava TypeError a cada leitura no redraw do painel
    # (2026-12-09, corrigido em props._get_lado_l/_set_lado_l).
    check("lado_canto lê ESQUERDA sem erro (espelha corner_side ESQ)",
          grupo.lado_canto == 'ESQUERDA' and armario.corner_side == 'ESQ', "")
    grupo.lado_canto = 'DIREITA'
    check("lado_canto = DIREITA espelha corner_side = DIR",
          grupo.lado_canto == 'DIREITA' and armario.corner_side == 'DIR', "")
    grupo.lado_canto = 'ESQUERDA'
    check("lado_canto = ESQUERDA volta corner_side = ESQ",
          grupo.lado_canto == 'ESQUERDA' and armario.corner_side == 'ESQ', "")
    (x0, y0, _z0), (x1, y1, _z1) = _caixa_geral_mm(ele)
    check("caixa geral inicial é 900 x 900", abs((x1 - x0) - 900.0) < TOL_CAIXA
          and abs((y1 - y0) - 900.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")

    # Largura 900 → 1200: logo após o setattr a malha ainda é a velha (debounce, nada síncrono);
    # depois dos dois tiques, malha = spec = cotas do preview.
    armario.largura = 1200.0
    ctx.view_layer.update()
    (x0, _y0, _z0), (x1, _y1, _z1) = _caixa_geral_mm(ele)
    check("logo após editar a largura, a malha ainda é a velha (900, debounce)",
          abs((x1 - x0) - 900.0) < TOL_CAIXA, f"caixa X={x1 - x0:.1f}")
    check("dois tiques regeneram a largura (malha 1200, sem Gerar manual)",
          _tique_duplo(ele, ctx) and abs((_caixa_geral_mm(ele)[1][0] - _caixa_geral_mm(ele)[0][0]) - 1200.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")
    spec_preview, _pecas_preview = preview_mod.estado_da_raiz(ele)
    check("spec e cotas do preview acompanham a largura (1200)",
          abs(armario.largura - 1200.0) < 1e-9 and abs(spec_preview.largura - 1200.0) < 1e-9, "")
    check("tique sem mudança não regenera", not live_mod.tique(ele, ctx), "")

    armario.profundidade = 1100.0
    check("dois tiques regeneram a profundidade (malha Y 1100)",
          _tique_duplo(ele, ctx)
          and abs((_caixa_geral_mm(ele)[1][1] - _caixa_geral_mm(ele)[0][1]) - 1100.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")
    armario.altura = 800.0
    # `gerar` apaga e recria as peças: rebuscar a lateral depois do tique (a referência velha morre).
    # A lateral fica ENTRE as bases (fix 2026-12-09): z 15..785 (inf..altura−sup), não 0..800.
    check("dois tiques regeneram a altura (lateral direita 15..785)",
          _tique_duplo(ele, ctx)
          and abs(_caixa_mm(_por_nome(ele, "Lateral direita")[0])[0][2] - 15.0) < TOL_CAIXA
          and abs(_caixa_mm(_por_nome(ele, "Lateral direita")[0])[1][2] - 785.0) < TOL_CAIXA,
          f"caixa={_caixa_mm(_por_nome(ele, 'Lateral direita')[0])}")
    armario.medida_a_mm = 500.0
    check("dois tiques regeneram a Medida A (fundo em y=-500, braço de 500)",
          _tique_duplo(ele, ctx) and abs(_caixa_mm(_por_nome(ele, "Fundo")[0])[0][1] + 500.0) < TOL_CAIXA,
          f"caixa={_caixa_mm(_por_nome(ele, 'Fundo')[0])}")
    armario.medida_b_mm = 350.0
    check("dois tiques regeneram a Medida B (porta lateral em x=-250)",
          _tique_duplo(ele, ctx)
          and abs(_caixa_mm(_por_nome(ele, "Porta lateral do canto em L")[0])[0][0] + 250.0) < TOL_CAIXA,
          f"caixa={_caixa_mm(_por_nome(ele, 'Porta lateral do canto em L')[0])}")
    grupo.cota_inferior = 1100.0
    ctx.view_layer.update()
    lateral_dir = _por_nome(ele, "Lateral direita")[0]
    check("cota inferior 1100 move a raiz (z=1,1) e a lateral vai a 1115..1885",
          abs(ele.location.z * 1000.0 - 1100.0) < TOL_CAIXA
          and abs(_caixa_mm(lateral_dir)[0][2] - 1115.0) < TOL_CAIXA
          and abs(_caixa_mm(lateral_dir)[1][2] - 1885.0) < TOL_CAIXA,
          f"location={tuple(ele.location)} caixa={_caixa_mm(lateral_dir)}")
    check("cota superior lê teto − inferior − altura",
          abs(grupo.cota_superior - (float(scene_cotas.ceiling_height(ctx.scene)) * 1000.0 - 1100.0 - 800.0)) < 1e-3,
          f"superior={grupo.cota_superior}")

    # (c) Clamp não-bloqueante de A/B + proxy do grupo. ----------------------------------------------
    # O clamp usa o vão morto VISÍVEL (150 mm, fix 111): com P=1100, A=1200 cai para 950 (P−150),
    # não para 1049 (P−50−1) — com 51 mm de vão o L virava uma caixa aos olhos.
    armario.medida_a_mm = 1200.0
    check("Medida A 1200 com P=1100 ajusta sozinha para 950 (P−150, vão visível) e avisa",
          abs(armario.medida_a_mm - 950.0) < 1e-9 and "950" in (grupo.aviso or ''),
          f"A={armario.medida_a_mm} aviso={grupo.aviso!r}")
    check("depois do clamp, o módulo regenera (sem travar)",
          _tique_duplo(ele, ctx) and abs(armario.medida_a_mm - 950.0) < 1e-9, "")
    armario.medida_b_mm = 500.0
    check("Medida B 500 com W=1200 não trava",
          abs(armario.medida_b_mm - 500.0) < 1e-9, "")
    armario.largura = 400.0
    check("encolher a largura para 400 ajusta a Medida B para 250 (W−150, vão visível)",
          abs(armario.medida_b_mm - 250.0) < 1e-9 and "250" in (grupo.aviso or ''),
          f"B={armario.medida_b_mm} aviso={grupo.aviso!r}")
    check("depois do clamp por largura, a malha acompanha (X 400)",
          _tique_duplo(ele, ctx)
          and abs((_caixa_geral_mm(ele)[1][0] - _caixa_geral_mm(ele)[0][0]) - 400.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")
    grupo.medida_a = 900.0
    check("pelo grupo, Medida A 900 trava no teto do campo (800)",
          abs(grupo.medida_a - 800.0) < 1e-9 and abs(armario.medida_a_mm - 800.0) < 1e-9,
          f"A={grupo.medida_a}")
    _tique_duplo(ele, ctx)
    grupo.largura = 1000.0
    check("editar pelo grupo regenera ao vivo (malha X 1000)",
          _tique_duplo(ele, ctx)
          and abs((_caixa_geral_mm(ele)[1][0] - _caixa_geral_mm(ele)[0][0]) - 1000.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")
    grupo.lado_canto = 'DIREITA'
    check("trocar o lado pelo grupo espelha o L (corner_side DIR)",
          _tique_duplo(ele, ctx) and str(armario.corner_side).upper() == 'DIR',
          f"lado={armario.corner_side}")
    grupo.mostrar_portas = False
    check("desligar as portas tira as folhas da cena",
          _tique_duplo(ele, ctx) and len(_por_papel(ele, 'PORTA')) == 0,
          f"portas={len(_por_papel(ele, 'PORTA'))}")
    grupo.mostrar_portas = True
    check("ligar as portas traz as duas folhas de volta",
          _tique_duplo(ele, ctx) and len(_por_papel(ele, 'PORTA')) == 2,
          f"portas={len(_por_papel(ele, 'PORTA'))}")
    grupo.abertura_portas = 45.0
    frente = _por_nome(ele, "Porta do braço da frente")[0]
    check("slider 45° deixa a porta a meio curso (progresso 0,5)",
          abs(anim_mod.progresso(frente) - 0.5) < 1e-6, f"progresso={anim_mod.progresso(frente)}")
    grupo.abertura_portas = 0.0

    # "Novo armário em L": aéreo 900×900, braços 350/350, a 1100 mm do piso.
    resultado = bpy.ops.caffmob_draw.l_cabinet_novo()
    novo = ctx.active_object
    check("Novo armário em L cria e gera (900x700x900, A/B 350, z=1,1)",
          resultado == {'FINISHED'} and novo is not None and novo.btm_armario.gerado
          and abs(novo.btm_armario.largura - 900.0) < 1e-9 and abs(novo.btm_armario.altura - 700.0) < 1e-9
          and abs(novo.btm_armario.profundidade - 900.0) < 1e-9
          and abs(novo.btm_armario.medida_a_mm - 350.0) < 1e-9
          and abs(novo.btm_armario.medida_b_mm - 350.0) < 1e-9
          and abs(novo.location.z * 1000.0 - 1100.0) < TOL_CAIXA,
          f"resultado={resultado} novo={novo.name if novo is not None else None}")

    # (b) Geometria do canto: B1, B2 e B6. -------------------------------------------------------------
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    ele, gerou = _novo_l(ctx)
    check("L limpo 900x900 gera para a geometria do canto", gerou, "")
    portas = _por_papel(ele, 'PORTA')
    frente = next(p for p in portas if p.name.startswith("Porta do braço"))
    lateral = next(p for p in portas if p.name.startswith("Porta lateral"))
    dx, dy, dz = validar_mod._intersecao(_caixa_mm(frente), _caixa_mm(lateral))
    check("B1: as duas portas não se sobrepõem no canto (intersecção zero)",
          dx * dy * dz == 0.0, f"intersecção=({dx:.1f}, {dy:.1f}, {dz:.1f})")
    lat_esq = next(p for p in _pecas(ele) if p.name.startswith("Lateral esquerda"))
    check("B2: lateral do canto tem 15 mm, do fundo do braço ao fim da perna (y -450..450), entre as bases (z 15..685)",
          abs((_caixa_mm(lat_esq)[1][0] - _caixa_mm(lat_esq)[0][0]) - 15.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_esq)[0][1] + 450.0) < TOL_CAIXA and abs(_caixa_mm(lat_esq)[1][1] - 450.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_esq)[0][2] - 15.0) < TOL_CAIXA and abs(_caixa_mm(lat_esq)[1][2] - 685.0) < TOL_CAIXA,
          f"caixa={_caixa_mm(lat_esq)}")
    check("B2: não existe mais 'Fundo da segunda perna' cruzando a quina",
          len(_por_nome(ele, "Fundo da segunda perna")) == 0, "")
    fundo = next(p for p in _pecas(ele) if p.name == "Fundo")
    check("B2: o fundo começa depois da lateral (x=-435) e não cruza a quina",
          abs(_caixa_mm(fundo)[0][0] + 435.0) < TOL_CAIXA, f"caixa={_caixa_mm(fundo)}")
    lat_dir = next(p for p in _pecas(ele) if p.name.startswith("Lateral direita"))
    check("sem buraco na lateral direita: 15 mm, entre as bases (z 15..685), y -450..0",
          abs((_caixa_mm(lat_dir)[1][0] - _caixa_mm(lat_dir)[0][0]) - 15.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_dir)[0][1] + 450.0) < TOL_CAIXA and abs(_caixa_mm(lat_dir)[1][1] - 0.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_dir)[0][2] - 15.0) < TOL_CAIXA and abs(_caixa_mm(lat_dir)[1][2] - 685.0) < TOL_CAIXA,
          f"caixa={_caixa_mm(lat_dir)}")
    check("B3 não existe no motor atual: nenhuma porta na face da frente (y=-A)",
          all(_caixa_mm(p)[0][1] >= -TOL_CAIXA for p in portas),
          f"portas={[_caixa_mm(p) for p in portas]}")
    # Espelho DIR.
    ele_dir, gerou_dir = _novo_l(ctx)
    ele_dir.btm_armario.corner_side = 'DIR'
    gerou_dir, _avisos = ops.gerar_armario(ele_dir, ctx)
    ctx.view_layer.update()
    lat_dir_lado = next(p for p in _pecas(ele_dir) if p.name.startswith("Lateral direita"))
    check("B2 no DIR: lateral do canto à direita (x 435..450, y -450..450)",
          gerou_dir and abs(_caixa_mm(lat_dir_lado)[0][0] - 435.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_dir_lado)[1][0] - 450.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_dir_lado)[0][1] + 450.0) < TOL_CAIXA
          and abs(_caixa_mm(lat_dir_lado)[1][1] - 450.0) < TOL_CAIXA,
          f"caixa={_caixa_mm(lat_dir_lado)}")
    portas_dir = _por_papel(ele_dir, 'PORTA')
    dx, dy, dz = validar_mod._intersecao(_caixa_mm(portas_dir[0]), _caixa_mm(portas_dir[1]))
    check("B1 no DIR: portas sem sobreposição no canto", dx * dy * dz == 0.0,
          f"intersecção=({dx:.1f}, {dy:.1f}, {dz:.1f})")
    ponto_y_dir = overlay_mod._ponto_da_face(ele_dir, 'Y')
    check("gizmo no DIR: seta Y fica na aresta superior do fundo da perna direita (x=300, y=450, z=700)",
          abs(ponto_y_dir.x * 1000.0 - 300.0) < TOL_CAIXA
          and abs(ponto_y_dir.y * 1000.0 - 450.0) < TOL_CAIXA
          and abs(ponto_y_dir.z * 1000.0 - 700.0) < TOL_CAIXA, f"ponto={tuple(ponto_y_dir)}")
    # B6 (puro): painel cego do CR com a mesma folga superior das folhas (topo 703, não 705).
    spec_cr = spec_mod.Spec(largura=900.0, altura=720.0, profundidade=600.0, corner_kind='CR',
                            corner_side='ESQ', right_width_mm=350.0, lateral_esq_ativa=True,
                            lateral_dir_ativa=True, base_inf_ativa=True, base_sup_ativa=True,
                            fundo_ativo=True, porta_ativa=True)
    pecas_cr = build.pecas(spec_cr, [])
    cego = next(p for p in pecas_cr if p['nome'] == "Porta cega (fixa)")
    porta1 = next(p for p in pecas_cr if p['nome'] == "Porta 1")
    check("B6: painel cego do CR tem o mesmo topo da porta (703, não 705)",
          abs(cego['box'][1][2] - 703.0) < 1e-9 and abs(porta1['box'][1][2] - 703.0) < 1e-9,
          f"cego={cego['box']} porta1={porta1['box']}")
    # I2 (documentado, não corrigido aqui): o GEO-001 do L 950 é o rodapé abaixo de z=0 — a base
    # vive abaixo do corpo por projeto, não é B1/B2.
    ele950, gerou950, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    violacoes = validar_mod.violacoes_da_raiz(ele950)
    check("I2: o GEO-001 do L 950 é só o rodapé abaixo de z=0 (outra raiz, sem correção aqui)",
          gerou950 and len(violacoes) == 1 and violacoes[0]['codigo'] == 'GEO-001'
          and violacoes[0]['nome'] == 'Rodape', f"violacoes={violacoes}")

    # (d/e) Overlay e gizmo. ---------------------------------------------------------------------------
    ele, gerou = _novo_l(ctx)
    ele.caff_l_cabinet.cota_inferior = 1100.0
    ele.caff_l_cabinet.afastamento_parede = 200.0
    ctx.view_layer.update()
    dados = overlay_mod.dados_overlay(ele)
    check("overlay: anel do L tem 6 pontos em cima e embaixo, no topo (z=1,8 m)",
          dados is not None and len(dados['anel_topo']) == 6 and len(dados['anel_base']) == 6
          and all(abs(p.z - 1.8) < 1e-6 for p in dados['anel_topo']),
          f"aneis={len(dados['anel_topo']) if dados else None}")
    check("overlay: cotas inferior 1100 / superior = teto−1100−700, guia 200 mm",
          abs(dados['cota_inferior_mm'] - 1100.0) < 1e-9
          and abs(dados['cota_superior_mm']
                  - (float(scene_cotas.ceiling_height(ctx.scene)) * 1000.0 - 1100.0 - 700.0)) < 1e-3
          and abs((dados['guia'][1] - dados['guia'][0]).length - 0.2) < 1e-6,
          f"cotas={dados['cota_inferior_mm']}/{dados['cota_superior_mm']}")
    check("overlay: sem L selecionado não há dados", overlay_mod.dados_overlay(None) is None, "")
    ctx.view_layer.objects.active = ele
    ele.select_set(True)
    ctx.view_layer.update()
    overlay_mod._ao_atualizar_depsgraph(None, None)
    check("overlay liga os 2 handlers quando um L é selecionado",
          overlay_mod.handlers_ativos() == 2, f"handles={overlay_mod.handlers_ativos()}")
    bpy.ops.mesh.primitive_cube_add(location=(3.0, 3.0, 0.0))
    cubo = ctx.active_object
    ctx.view_layer.update()
    overlay_mod._ao_atualizar_depsgraph(None, None)
    check("overlay desliga os handlers quando o L deixa de ser o ativo",
          overlay_mod.handlers_ativos() == 0, f"handles={overlay_mod.handlers_ativos()}")
    check("observador do overlay está no depsgraph_update_post",
          overlay_mod._ao_atualizar_depsgraph in bpy.app.handlers.depsgraph_update_post, "")
    ctx.view_layer.objects.active = ele
    ele.select_set(True)
    ctx.view_layer.update()
    check("gizmo do L registrado e com o L ativo no poll",
          _gizmo_registrado() and overlay_mod.BTM_GGT_LCabinet.poll(ctx), "")
    ctx.view_layer.objects.active = cubo
    check("gizmo sem L ativo recusa o poll",
          not overlay_mod.BTM_GGT_LCabinet.poll(ctx), "")
    ctx.view_layer.objects.active = ele
    check("gizmo: medida do eixo X é a largura em metros",
          abs(overlay_mod._medida_do_eixo(ele, 'X') - 0.9) < 1e-9, "")
    # Os pontos são no mundo: a raiz está a 200 mm da parede (y) e a 1100 mm do piso (z).
    ponto_x = overlay_mod._ponto_da_face(ele, 'X')
    check("gizmo: seta X fica na ponta direita do braço (x=450, y=-25, z=1450)",
          abs(ponto_x.x * 1000.0 - 450.0) < TOL_CAIXA and abs(ponto_x.y * 1000.0 + 25.0) < TOL_CAIXA
          and abs(ponto_x.z * 1000.0 - 1450.0) < TOL_CAIXA, f"ponto={tuple(ponto_x)}")
    ponto_y = overlay_mod._ponto_da_face(ele, 'Y')
    check("gizmo: seta Y fica na aresta superior do fundo da perna (x=-300, y=650, z=1800), não no vão morto",
          abs(ponto_y.x * 1000.0 + 300.0) < TOL_CAIXA and abs(ponto_y.y * 1000.0 - 650.0) < TOL_CAIXA
          and abs(ponto_y.z * 1000.0 - 1800.0) < TOL_CAIXA, f"ponto={tuple(ponto_y)}")
    ponto_z = overlay_mod._ponto_da_face(ele, 'Z')
    check("gizmo: seta Z fica no tampo do braço da frente (x=0, y=-25, z=1800)",
          abs(ponto_z.x * 1000.0) < TOL_CAIXA and abs(ponto_z.y * 1000.0 + 25.0) < TOL_CAIXA
          and abs(ponto_z.z * 1000.0 - 1800.0) < TOL_CAIXA, f"ponto={tuple(ponto_z)}")
    overlay_mod._aplicar_medida(ele, 'X', 1.0)
    check("gizmo: aplicar 1,0 m no eixo X escreve largura 1000 no grupo",
          abs(ele.caff_l_cabinet.largura - 1000.0) < 1e-9, "")
    _tique_duplo(ele, ctx)
    check("gizmo: a largura aplicada regenera a malha (X 1000)",
          abs((_caixa_geral_mm(ele)[1][0] - _caixa_geral_mm(ele)[0][0]) - 1000.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")
    matriz_seta = overlay_mod._matriz_seta(Vector((0.0, 0.0, 0.0)), Vector((1.0, 0.0, 0.0)))
    check("gizmo: matriz da seta é ortonormal (x×y=z)",
          abs(matriz_seta.determinant() - 1.0) < 1e-6, f"det={matriz_seta.determinant()}")

    # (f) Painel limpo e réguas A/B clicáveis. ----------------------------------------------------------
    check("painel do L registrado e com o L ativo no poll",
          panel_mod.BTM_PT_LCabinet.is_registered and panel_mod.BTM_PT_LCabinet.poll(ctx), "")
    check("painel do L recusa sem L ativo",
          not panel_mod.BTM_PT_LCabinet.poll(types.SimpleNamespace(active_object=cubo)), "")
    check("Avançado começa recolhido (mostrar_avancado False)",
          ele.caff_l_cabinet.mostrar_avancado is False, "")
    caminho_painel_janela = Path(__file__).resolve().parents[1] / 'caffmob_draw' / 'armario_v2' \
        / 'panel_window.py'
    check("MESH_WIRE não existe mais no painel da janela (I1)",
          'MESH_WIRE' not in caminho_painel_janela.read_text(encoding='utf-8'), "")
    sessao_falsa = types.SimpleNamespace(
        cotas=[{'campo': 'MEDIDA_A', 'rect': (0.0, 0.0, 10.0, 40.0)},
               {'campo': 'MEDIDA_B', 'rect': (0.0, 50.0, 40.0, 60.0)},
               {'campo': 'LARGURA', 'rect': (20.0, 0.0, 30.0, 10.0)}])
    check("cota_no_ponto acha a régua A (MEDIDA_A)",
          win_mod.cota_no_ponto(sessao_falsa, 5.0, 20.0) == 'MEDIDA_A', "")
    check("cota_no_ponto acha a régua B (MEDIDA_B)",
          win_mod.cota_no_ponto(sessao_falsa, 20.0, 55.0) == 'MEDIDA_B', "")
    check("cota_no_ponto acha a régua de largura (controle)",
          win_mod.cota_no_ponto(sessao_falsa, 25.0, 5.0) == 'LARGURA', "")
    check("cota_no_ponto fora das réguas devolve ''",
          win_mod.cota_no_ponto(sessao_falsa, 15.0, 5.0) == '', "")
    # Diálogo de medida com o eixo novo: MEDIDA_A muda a medida e regenera.
    sessao = win_mod.JanelaSessao()
    sessao.armario_root = ele
    win_mod.iniciar_sessao(sessao)
    try:
        resultado = bpy.ops.caffmob.armario_v2_window_medida(eixo='MEDIDA_A', medida=500.0)
        check("diálogo de medida com MEDIDA_A muda a medida e regenera (A=500)",
              resultado == {'FINISHED'} and abs(ele.btm_armario.medida_a_mm - 500.0) < 1e-9,
              f"resultado={resultado} A={ele.btm_armario.medida_a_mm}")
        check("diálogo de medida com MEDIDA_B muda a medida (B=400)",
              bpy.ops.caffmob.armario_v2_window_medida(eixo='MEDIDA_B', medida=400.0) == {'FINISHED'}
              and abs(ele.btm_armario.medida_b_mm - 400.0) < 1e-9,
              f"B={ele.btm_armario.medida_b_mm}")
    finally:
        win_mod.encerrar_sessao()

    print(('FALHAS: ' + ', '.join(FALHAS)) if FALHAS else 'TODOS OS CHECKS PASSARAM', flush=True)
    if FALHAS:
        print("blender_110_editor_l_live: FALHOU", flush=True)
        sys.exit(1)
    print("blender_110_editor_l_live: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_110_editor_l_live: FALHOU", flush=True)
    sys.exit(1)
