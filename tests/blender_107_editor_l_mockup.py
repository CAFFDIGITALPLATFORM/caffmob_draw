"""Editor em L pelo mockup (107): geometria, portas, planta, migração e posição.

Cobre a frente do editor de armário em L pelo mockup (2026-12-08), no modelo do mockup
(A e B são os braços, independentes — A = profundidade do braço da frente, B = largura do
braço lateral):

- polígono em L com A≠B (W=900, P=900, A=450, B=300 — núcleo 450×300, vão 600×450);
- bases em prisma hexagonal com esse polígono, laterais com A e B certos, fundos nas duas paredes;
- as duas portas do mockup (uma por braço, dobradiças nas pontas externas, curso 90°, 0–90°);
  a lateral começa depois da porta da frente (B1, Fase 2: sem sobreposição no canto);
- a lateral do lado do canto é inteira, de 15 mm (B2, Fase 2: sem fundo de 6 mm cruzando a quina);
- prateleira em L recuada;
- planta com as 4 cotas (L, P, A, B) — altura da planta é o total P e a PLANTA é automática;
- conversão do spec antigo (pura, por `spec_de_dados` e pelo Gerar com write-back);
- snap magnético ao canto, botão "Encostar no Canto", cotas e campos de posição absoluta.
Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_107_editor_l_mockup.py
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
from caffmob_draw import hb_types  # noqa: E402
from caffmob_draw.armario_v2 import anim as anim_mod  # noqa: E402
from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import direcao as direcao_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import posicao as posicao_mod  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.measure import scene_cotas  # noqa: E402

FALHAS = []

# O L do teste: W=900, P=900, braços A=450 (frente) e B=300 (lateral) — núcleo 450×300, vão 600×450.
W, P, A, B, H = 900.0, 900.0, 450.0, 300.0, 700.0
# Espessura da chapa do Spec padrão (a do teste 100: W=950 dá vão −460..460, t=15).
T = 15.0


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _spec_l():
    return spec_mod.Spec(largura=W, altura=H, profundidade=P, lateral_esq_ativa=True,
                         lateral_dir_ativa=True, base_inf_ativa=True, base_sup_ativa=True,
                         fundo_ativo=True, porta_ativa=True, corner_kind='L', corner_side='ESQ',
                         right_width_mm=P, medida_a_mm=A, medida_b_mm=B)


def _quadro():
    return {'x0': -W / 2.0, 'x1': W / 2.0, 'y_frente': -A, 'y_tras': 0.0, 'altura': H,
            'esq': T, 'dir_': T, 'inf': T, 'sup': T, 'esp_porta': T, 'esp_lateral': T,
            'lat_esq': True, 'lat_dir': True, 'base_inf': True, 'base_sup': True,
            'fundo': True, 'porta': True}


def _caixa(obj):
    """(mínimo, máximo) da malha em metros no referencial do armário (o objeto nasce na origem)."""
    xs = [canto[0] for canto in obj.bound_box]
    ys = [canto[1] for canto in obj.bound_box]
    zs = [canto[2] for canto in obj.bound_box]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _caixa_mm(obj):
    (x0, y0, z0), (x1, y1, z1) = _caixa(obj)
    return ((x0 * 1000.0, y0 * 1000.0, z0 * 1000.0), (x1 * 1000.0, y1 * 1000.0, z1 * 1000.0))


def _pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def _por_papel(raiz, papel):
    return [item for item in _pecas(raiz) if item.btm_armario_parte.papel == papel]


def _por_nome(raiz, texto):
    return [item for item in _pecas(raiz) if texto in item.name]


def _anel_da_base(raiz):
    bases = _por_papel(raiz, 'BASE_INF')
    if not bases:
        return None, 0
    obj = bases[0]
    verts = [obj.matrix_world @ Vector(v.co) for v in obj.data.vertices]
    zmin = min(v.z for v in verts)
    anel = {(round(v.x, 3), round(v.y, 3)) for v in verts if abs(v.z - zmin) < 1e-6}
    return anel, len(verts)


def _anel_esperado(raiz):
    pontos = cantos_mod.pontos_l(W, P, A, B, 'ESQ')
    return {(round((raiz.matrix_world @ Vector((x / 1000.0, y / 1000.0, 0.0))).x, 3),
             round((raiz.matrix_world @ Vector((x / 1000.0, y / 1000.0, 0.0))).y, 3))
            for x, y in pontos}


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # Polígono em L com A≠B (mockup: (0,0) → (W,0) → (W,A) → (B,A) → (B,P) → (0,P)).
    pontos = cantos_mod.pontos_l(W, P, A, B, 'ESQ')
    esperado = {(-450.0, -450.0), (450.0, -450.0), (450.0, 0.0),
                (-150.0, 0.0), (-150.0, 450.0), (-450.0, 450.0)}
    check("polígono em L com A≠B tem 6 pontos (núcleo 450x300, vão 600x450)",
          len(pontos) == 6 and set(pontos) == esperado, f"pontos={sorted(pontos)}")
    check("vão morto é (W-B) x (P-A) = 600 x 450",
          abs((W - B) - 600.0) < 1e-9 and abs((P - A) - 450.0) < 1e-9, "")
    pontos_dir = cantos_mod.pontos_l(W, P, A, B, 'DIR')
    check("L direito espelha o polígono (braço lateral à direita)",
          set(pontos_dir) == {(-450.0, -450.0), (450.0, -450.0), (450.0, 0.0),
                              (150.0, 0.0), (150.0, 450.0), (-450.0, 450.0)},
          f"pontos={sorted(pontos_dir)}")
    check("medida_a/medida_b leem os braços armazenados (450/300)",
          abs(cantos_mod.medida_a(_spec_l()) - 450.0) < 1e-9
          and abs(cantos_mod.medida_b(_spec_l()) - 300.0) < 1e-9, "")

    # Bases, laterais e fundos (puros, `build.pecas` sem divisões).
    pecas_puras = build.pecas(_spec_l(), [])
    base_inf = next(p for p in pecas_puras if p['papel'] == 'BASE_INF')
    vertices_base = base_inf.get('vertices') or []
    anel_base = {(round(v[0], 3), round(v[1], 3)) for v in vertices_base}
    check("base inferior é prisma hexagonal (12 vértices) com o polígono do mockup",
          len(vertices_base) == 12 and anel_base == esperado,
          f"vértices={len(vertices_base)} anel={sorted(anel_base)}")
    laterais = [p for p in pecas_puras if p['papel'] == 'LATERAL']
    lat_dir = next(p for p in laterais if p['box'][0][0] > 0.0)
    lat_esq = next(p for p in laterais if p['nome'] == "Lateral esquerda")
    traseira = next(p for p in laterais if p['nome'] == "Traseira do braço lateral")
    check("lateral direita tem a profundidade do braço A (y -450..0)",
          abs(lat_dir['box'][0][1] + 450.0) < 1e-9 and abs(lat_dir['box'][1][1] - 0.0) < 1e-9
          and abs(lat_dir['box'][1][0] - 450.0) < 1e-9, f"box={lat_dir['box']}")
    # B2 (Fase 2): o lado do canto é uma lateral de 15 mm inteira (y −A..P−A, altura total), e a
    # traseira do braço lateral fecha o fim da perna — sem fundo de 6 mm cruzando a quina.
    check("lateral esquerda do canto é inteira (x -450..-435, y -450..450, altura total)",
          abs(lat_esq['box'][0][0] + 450.0) < 1e-9 and abs(lat_esq['box'][1][0] + 435.0) < 1e-9
          and abs(lat_esq['box'][0][1] + 450.0) < 1e-9 and abs(lat_esq['box'][1][1] - 450.0) < 1e-9
          and abs(lat_esq['box'][0][2] - 0.0) < 1e-9 and abs(lat_esq['box'][1][2] - 700.0) < 1e-9,
          f"box={lat_esq['box']}")
    check("traseira do braço lateral fecha o fim da perna (x -435..-150, y 435..450)",
          abs(traseira['box'][0][0] + 435.0) < 1e-9 and abs(traseira['box'][1][0] + 150.0) < 1e-9
          and abs(traseira['box'][0][1] - 435.0) < 1e-9 and abs(traseira['box'][1][1] - 450.0) < 1e-9,
          f"box={traseira['box']}")
    fundos = [p for p in pecas_puras if p['papel'] == 'FUNDO']
    t_fundo = _spec_l().espessura_fundo
    check("um só fundo, na parede de trás do braço da frente (x -435..435, y -450..-444)",
          len(fundos) == 1
          and abs(fundos[0]['box'][0][0] + 435.0) < 1e-9 and abs(fundos[0]['box'][1][0] - 435.0) < 1e-9
          and abs(fundos[0]['box'][0][1] + 450.0) < 1e-9
          and abs(fundos[0]['box'][1][1] + 450.0 - t_fundo) < 1e-9,
          f"fundos={[f['box'] for f in fundos]} t_fundo={t_fundo}")
    portas_puras = [p for p in pecas_puras if p['papel'] == 'PORTA']
    check("duas portas puras, uma por braço, curso 90° (mockup 0–90°)",
          len(portas_puras) == 2 and all(abs(p['curso'] - 90.0) < 1e-9 for p in portas_puras)
          and {p['nome'] for p in portas_puras} == {"Porta do braço da frente",
                                                    "Porta lateral do canto em L"},
          f"portas={[(p['nome'], p['curso']) for p in portas_puras]}")
    porta_frente = next(p for p in portas_puras if p['nome'] == "Porta do braço da frente")
    porta_lateral = next(p for p in portas_puras if p['nome'] == "Porta lateral do canto em L")
    check("porta do braço da frente: x -150..450, y 0..15 (de B a W, na face z=A)",
          abs(porta_frente['box'][0][0] + 150.0) < 1e-9 and abs(porta_frente['box'][1][0] - 450.0) < 1e-9
          and abs(porta_frente['box'][0][1] - 0.0) < 1e-9 and abs(porta_frente['box'][1][1] - 15.0) < 1e-9,
          f"box={porta_frente['box']}")
    # B1 (Fase 2): a lateral começa depois da espessura da porta da frente (y=15) — o quadrado do
    # canto (15×15 mm) pertence só à porta da frente; a porta fica 15 mm mais curta (y 15..450).
    check("porta lateral: x -150..-135, y 15..450 (do fim da porta da frente ao fundo da perna)",
          abs(porta_lateral['box'][0][0] + 150.0) < 1e-9 and abs(porta_lateral['box'][1][0] + 135.0) < 1e-9
          and abs(porta_lateral['box'][0][1] - 15.0) < 1e-9 and abs(porta_lateral['box'][1][1] - 450.0) < 1e-9,
          f"box={porta_lateral['box']}")

    # Prateleira em L recuada (pura): W−2t x P−2t, braços A−2t x B−2t.
    divisoes = [vaos.Divisao('div-0', vaos.HORIZONTAL, 's0', 350.0, vaos.MOVEL, 15.0)]
    prats_puras = [p for p in build.pecas(_spec_l(), divisoes) if p['papel'] == 'PRATELEIRA']
    check("prateleira pura é prisma em L recuado (x -435..435, y -435..435)",
          len(prats_puras) == 1 and prats_puras[0].get('vertices') is not None
          and abs(prats_puras[0]['box'][0][0] + 435.0) < 1e-9
          and abs(prats_puras[0]['box'][1][0] - 435.0) < 1e-9
          and abs(prats_puras[0]['box'][0][1] + 435.0) < 1e-9
          and abs(prats_puras[0]['box'][1][1] - 435.0) < 1e-9,
          f"prats={[(p['box'], p.get('vertices') is not None) for p in prats_puras]}")

    # Na cena: galeria + props com A≠B + Gerar.
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    armario = ele.btm_armario
    armario.largura = W
    armario.profundidade = P
    armario.medida_a_mm = A
    armario.medida_b_mm = B
    gerou, avisos = ops.gerar_armario(ele, ctx)
    anel, n_verts = _anel_da_base(ele)
    check("base gerada na cena é prisma hexagonal com o L 900x900 (A=450, B=300)",
          gerou and n_verts == 12 and anel is not None and anel == _anel_esperado(ele),
          f"gerou={gerou} vértices={n_verts} anel={sorted(anel) if anel else None}")
    portas = _por_papel(ele, 'PORTA')
    check("duas portas geradas na cena, curso 90°",
          len(portas) == 2 and all(abs(p.btm_armario_parte.curso_mm - 90.0) < 1e-9 for p in portas),
          f"portas={[(p.name, p.btm_armario_parte.curso_mm) for p in portas]}")
    frente = _por_nome(ele, "Porta do braço da frente")
    lateral = _por_nome(ele, "Porta lateral do canto em L")
    check("porta da frente na cena: x -0,150..0,450, y 0..0,015",
          len(frente) == 1 and abs(_caixa(frente[0])[0][0] + 0.150) < 0.002
          and abs(_caixa(frente[0])[1][0] - 0.450) < 0.002,
          f"caixa={_caixa(frente[0]) if frente else None}")
    check("porta lateral na cena: x -0,150..-0,135, y 0,015..0,450",
          len(lateral) == 1 and abs(_caixa(lateral[0])[0][0] + 0.150) < 0.002
          and abs(_caixa(lateral[0])[1][0] + 0.135) < 0.002
          and abs(_caixa(lateral[0])[0][1] - 0.015) < 0.002
          and abs(_caixa(lateral[0])[1][1] - 0.450) < 0.002,
          f"caixa={_caixa(lateral[0]) if lateral else None}")

    # Dobradiças nas pontas externas (mockup): pivô da frente em x=W/2, da lateral em y=P−A.
    pivo_frente, angulo_frente = anim_mod._pivo_e_angulo(frente[0], ele, 90.0)
    check("pivô da porta da frente é a ponta externa (x=0,450, y=0)",
          pivo_frente is not None and abs(pivo_frente.x - 0.450) < 0.002
          and abs(pivo_frente.y - 0.0) < 0.002,
          f"pivô={tuple(pivo_frente) if pivo_frente is not None else None}")
    pivo_lateral, angulo_lateral = anim_mod._pivo_e_angulo(lateral[0], ele, 90.0)
    check("pivô da porta lateral é a ponta externa (x=-0,135, y=0,450)",
          pivo_lateral is not None and abs(pivo_lateral.x + 0.135) < 0.002
          and abs(pivo_lateral.y - 0.450) < 0.002,
          f"pivô={tuple(pivo_lateral) if pivo_lateral is not None else None}")
    check("ângulo total das duas portas é 90° em módulo",
          abs(abs(angulo_frente) - 1.5707963) < 0.002 and abs(abs(angulo_lateral) - 1.5707963) < 0.002,
          f"ângulos={angulo_frente}, {angulo_lateral}")
    # Arco de abertura (90° do mockup): a frente abre para a sala (−Y) e a lateral para o vão (+X).
    arco_frente = direcao_mod.arco_de_abertura(_caixa_mm(frente[0]), 'DIREITA', 'FORA', graus=90.0)
    check("arco da porta da frente abre para a sala (ponta aberta y=-600)",
          arco_frente is not None and abs(arco_frente['dobradica'][0] - 450.0) < 0.01
          and abs(arco_frente['aberta'][1] + 600.0) < 0.01,
          f"arco={arco_frente}")
    arco_lateral = direcao_mod.arco_de_abertura(_caixa_mm(lateral[0]), 'DIREITA', 'FORA', graus=90.0)
    check("arco da porta lateral abre para o vão (ponta aberta x=300)",
          arco_lateral is not None and abs(arco_lateral['dobradica'][1] - 450.0) < 0.01
          and abs(arco_lateral['aberta'][0] - 300.0) < 0.01,
          f"arco={arco_lateral}")
    # Slider 0–90°: 45° é meio curso nas duas portas; 0° fecha.
    armario.abertura_portas_graus = 45.0
    check("slider 45° deixa as duas portas a meio curso (progresso 0,5)",
          abs(anim_mod.progresso(frente[0]) - 0.5) < 1e-6
          and abs(anim_mod.progresso(lateral[0]) - 0.5) < 1e-6,
          f"progressos={anim_mod.progresso(frente[0])}, {anim_mod.progresso(lateral[0])}")
    armario.abertura_portas_graus = 90.0
    check("slider 90° abre as duas portas (progresso 1)",
          abs(anim_mod.progresso(frente[0]) - 1.0) < 1e-6
          and abs(anim_mod.progresso(lateral[0]) - 1.0) < 1e-6, "")
    armario.abertura_portas_graus = 0.0
    check("slider 0° fecha as duas portas (progresso 0)",
          abs(anim_mod.progresso(frente[0])) < 1e-6 and abs(anim_mod.progresso(lateral[0])) < 1e-6, "")
    armario.abertura_portas_graus = 90.0
    gerou, avisos = ops.gerar_armario(ele, ctx)
    portas_novas = _por_papel(ele, 'PORTA')
    frente_nova = _por_nome(ele, "Porta do braço da frente")
    lateral_nova = _por_nome(ele, "Porta lateral do canto em L")
    check("Gerar com o slider em 90° regenera as portas já abertas",
          gerou and len(portas_novas) == 2
          and abs(anim_mod.progresso(frente_nova[0]) - 1.0) < 1e-6
          and abs(anim_mod.progresso(lateral_nova[0]) - 1.0) < 1e-6,
          f"gerou={gerou} progressos={anim_mod.progresso(frente_nova[0])}, "
          f"{anim_mod.progresso(lateral_nova[0])}")

    # Planta com as 4 cotas (L, P, A, B): altura é o total P e a PLANTA é automática.
    check("altura da planta do L é o total P (900)",
          abs(preview_mod.profundidade_da_planta(_spec_l()) - 900.0) < 1e-9, "")
    sessao_falsa = types.SimpleNamespace(vistas_ativas=('FRONTAL',), armario_root=ele)
    check("sessão do L inclui a PLANTA automaticamente",
          'PLANTA' in preview_mod.vistas_da_sessao(sessao_falsa),
          str(preview_mod.vistas_da_sessao(sessao_falsa)))
    check("planta tem as 4 cotas do mockup (L=900, P=900, A=450, B=300)",
          abs(_spec_l().largura - 900.0) < 1e-9 and abs(_spec_l().profundidade - 900.0) < 1e-9
          and abs(cantos_mod.medida_a(_spec_l()) - 450.0) < 1e-9
          and abs(cantos_mod.medida_b(_spec_l()) - 300.0) < 1e-9, "")

    # Migração do spec antigo (pura): (W, D, perna) → (W, P=perna, A=D, B=D), dobradiça externa.
    antigo = {'largura': 950.0, 'profundidade': 550.0, 'right_width_mm': 950.0,
              'medida_a_mm': 0.0, 'medida_b_mm': 0.0, 'corner_kind': 'L', 'corner_side': 'ESQ',
              'porta_dobradica': 'ESQUERDA'}
    migrado = cantos_mod.migrar_l_antigo(antigo)
    check("migração pura: P=950 (a perna), A=B=550 (o braço), dobradiça DIREITA (ponta externa)",
          abs(migrado['profundidade'] - 950.0) < 1e-9 and abs(migrado['right_width_mm'] - 950.0) < 1e-9
          and abs(migrado['medida_a_mm'] - 550.0) < 1e-9 and abs(migrado['medida_b_mm'] - 550.0) < 1e-9
          and migrado['porta_dobradica'] == 'DIREITA',
          f"migrado={migrado}")
    check("migração é idempotente (rodar duas vezes dá o mesmo)",
          cantos_mod.migrar_l_antigo(migrado) == migrado, "")
    antigo_dir = dict(antigo, corner_side='DIR')
    check("migração no DIR mantém a dobradiça ESQUERDA (já é a ponta externa)",
          cantos_mod.migrar_l_antigo(antigo_dir)['porta_dobradica'] == 'ESQUERDA', "")
    novo_sem_medidas = {'largura': 950.0, 'profundidade': 550.0, 'right_width_mm': 0.0,
                        'medida_a_mm': 0.0, 'medida_b_mm': 0.0, 'corner_kind': 'L',
                        'corner_side': 'ESQ', 'porta_dobradica': 'ESQUERDA'}
    iniciado = cantos_mod.migrar_l_antigo(novo_sem_medidas)
    check("L novo sem medidas inicia com A=B=550 e total 950 (braço + 400)",
          abs(iniciado['medida_a_mm'] - 550.0) < 1e-9 and abs(iniciado['medida_b_mm'] - 550.0) < 1e-9
          and abs(iniciado['profundidade'] - 950.0) < 1e-9, f"iniciado={iniciado}")
    check("migração não toca spec reto nem L com medida já preenchida",
          cantos_mod.migrar_l_antigo(dict(antigo, corner_kind='NONE')) == dict(antigo, corner_kind='NONE')
          and cantos_mod.migrar_l_antigo(dict(antigo, medida_a_mm=100.0)) == dict(antigo, medida_a_mm=100.0),
          "")
    spec_migrado = ops.spec_de_dados(antigo)
    check("spec_de_dados converte o spec antigo na leitura (P=950, A=B=550)",
          abs(spec_migrado.profundidade - 950.0) < 1e-9
          and abs(spec_migrado.medida_a_mm - 550.0) < 1e-9
          and abs(spec_migrado.medida_b_mm - 550.0) < 1e-9, f"spec={spec_migrado}")
    # Migração pelo Gerar (write-back): o arquivo antigo abre, gera e grava as medidas novas.
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    ele_velho, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    armario_velho = ele_velho.btm_armario
    armario_velho.profundidade = 550.0
    armario_velho.right_width_mm = 950.0
    armario_velho.medida_a_mm = 0.0
    armario_velho.medida_b_mm = 0.0
    armario_velho.porta_dobradica = 'ESQUERDA'
    gerou, avisos = ops.gerar_armario(ele_velho, ctx)
    anel_velho, _n = _anel_da_base(ele_velho)
    check("Gerar migra o arquivo antigo e grava as medidas novas nas props",
          gerou and abs(armario_velho.profundidade - 950.0) < 1e-9
          and abs(armario_velho.medida_a_mm - 550.0) < 1e-9
          and abs(armario_velho.medida_b_mm - 550.0) < 1e-9
          and armario_velho.porta_dobradica == 'DIREITA',
          f"gerou={gerou} P={armario_velho.profundidade} A={armario_velho.medida_a_mm} "
          f"B={armario_velho.medida_b_mm} dobradiça={armario_velho.porta_dobradica}")
    check("arquivo migrado gera o L novo (footprint 950x950, braços 550/550)",
          anel_velho is not None
          and anel_velho == {(round((ele_velho.matrix_world @ Vector((x / 1000.0, y / 1000.0, 0.0))).x, 3),
                              round((ele_velho.matrix_world @ Vector((x / 1000.0, y / 1000.0, 0.0))).y, 3))
                             for x, y in cantos_mod.pontos_l(950.0, 950.0, 550.0, 550.0, 'ESQ')},
          f"anel={sorted(anel_velho) if anel_velho else None}")

    # Posição: snap, cotas e campos absolutos (puros + props).
    check("snap: 30 mm e -30 mm encostam (0), 100 mm e 60 mm ficam",
          posicao_mod.encaixar_no_canto(30.0) == 0.0 and posicao_mod.encaixar_no_canto(-30.0) == 0.0
          and posicao_mod.encaixar_no_canto(100.0) == 100.0
          and posicao_mod.encaixar_no_canto(60.0) == 60.0, "")
    check("encostar no canto zera os dois eixos horizontais",
          posicao_mod.posicao_encostada() == (0.0, 0.0), "")
    check("cota superior: teto 2600 − inferior 1500 − altura 700 = 400",
          abs(posicao_mod.cota_superior_mm(2600.0, 1500.0, 700.0) - 400.0) < 1e-9, "")
    check("cota inferior da superior 400 com altura 700 é 1500 (nunca abaixo do piso)",
          abs(posicao_mod.cota_inferior_de_superior_mm(2600.0, 400.0, 700.0) - 1500.0) < 1e-9
          and posicao_mod.cota_inferior_de_superior_mm(2600.0, 3000.0, 700.0) == 0.0, "")
    ele_pos = ele_velho
    armario_pos = ele_pos.btm_armario
    ele_pos.location = (0.300, 0.050, 1.500)
    # O teto é o da cena (o padrão é 2600 mm, mas a cena pode dizer outro): as cotas são provadas
    # contra ele, não contra o 2600 fixo — o 2600 já foi provado na função pura acima.
    teto_cena_mm = float(scene_cotas.ceiling_height(ctx.scene)) * 1000.0
    check("pos_x_mm/pos_z_mm/cota_inferior lêem a location (300/50/1500)",
          abs(armario_pos.pos_x_mm - 300.0) < 1e-3 and abs(armario_pos.pos_z_mm - 50.0) < 1e-3
          and abs(armario_pos.cota_inferior_mm - 1500.0) < 1e-3
          and abs(armario_pos.afastamento_mm - 50.0) < 1e-3,
          f"X={armario_pos.pos_x_mm} Z={armario_pos.pos_z_mm} Y={armario_pos.cota_inferior_mm}")
    check("cota superior lê teto − inferior − altura",
          abs(armario_pos.cota_superior_mm - (teto_cena_mm - 1500.0 - 720.0)) < 1e-3,
          f"superior={armario_pos.cota_superior_mm} teto={teto_cena_mm}")
    armario_pos.pos_x_mm = 100.0
    armario_pos.cota_inferior_mm = 1200.0
    check("escrever pos_x_mm e cota_inferior_mm move a raiz (x=0,1, z=1,2)",
          abs(ele_pos.location.x - 0.1) < 1e-6 and abs(ele_pos.location.z - 1.2) < 1e-6,
          f"location={tuple(ele_pos.location)}")
    armario_pos.cota_superior_mm = 500.0
    check("escrever a cota superior move a inferior (teto−500−720)",
          abs(armario_pos.cota_inferior_mm - (teto_cena_mm - 500.0 - 720.0)) < 1e-3
          and abs(ele_pos.location.z - (teto_cena_mm - 500.0 - 720.0) / 1000.0) < 1e-6,
          f"inferior={armario_pos.cota_inferior_mm}")
    # Operador "Encostar no Canto": sem parede recusa; na parede zera X e o afastamento.
    ele_pos.location = (0.300, 0.050, 1.500)
    resultado = bpy.ops.caffmob.encostar_no_canto()
    check("sem parede, Encostar no Canto recusa e não move",
          resultado == {'CANCELLED'} and abs(ele_pos.location.x - 0.300) < 1e-6
          and abs(ele_pos.location.y - 0.050) < 1e-6, str(resultado))
    parede = hb_types.GeoNodeWall()
    parede.create('Parede')
    parede.set_input('Length', 5.0)
    parede.set_input('Thickness', 0.15)
    parede.set_input('Height', 2.5)
    ele_pos.parent = parede.obj
    ele_pos.location = (0.300, 0.050, 1.500)
    ctx.view_layer.objects.active = ele_pos
    resultado = bpy.ops.caffmob.encostar_no_canto()
    check("na parede, Encostar no Canto zera X e o afastamento e mantém a altura",
          resultado == {'FINISHED'} and abs(ele_pos.location.x) < 1e-9
          and abs(ele_pos.location.y) < 1e-9 and abs(ele_pos.location.z - 1.500) < 1e-9,
          f"resultado={resultado} location={tuple(ele_pos.location)}")

    print(('FALHAS: ' + ', '.join(FALHAS)) if FALHAS else 'TODOS OS CHECKS PASSARAM', flush=True)
    if FALHAS:
        print("blender_107_editor_l_mockup: FALHOU", flush=True)
        sys.exit(1)
    print("blender_107_editor_l_mockup: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_107_editor_l_mockup: FALHOU", flush=True)
    sys.exit(1)
