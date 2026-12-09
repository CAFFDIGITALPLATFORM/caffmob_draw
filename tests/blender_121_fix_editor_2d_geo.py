"""Correção dos erros do editor 2D (121): GEO-001 do rodapé, régua da planta, diagonal fantasma,
faixa fora da moldura, sumiço do rodapé, vãos da Gavetas, face de corte, precisão e nomes da Galeria.

Fix 2026-12-09 (auditoria `~/workspace/auditoria-editor-armario-video-2026-12-09.md`, base 87e95073,
vídeo de 148 s do editor 2D, armário `canto_l_dir_950` editado de 907,19 × 720 × 607,561 mm para
600 × 700 × 608 mm, Medida A/B 300/300).
Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_121_fix_editor_2d_geo.py

Cobre:
- (a) P0-1 GEO-001 falso positivo do rodapé: o rodapé mora em z −100..0 por decisão da spec 1.1
  (`base.py`), então a validação não pode reprovar a base por passar do piso — sem afrouxar para as
  demais peças (prateleira/divisória fora do módulo continua reprovada, e o rodapé fora da largura
  ou acima do topo continua reprovado). Sem GEO-001, o OK/Aplicar fica habilitado (`_erros` vazio).
- (b) P0-2 régua da planta: `profundidade_da_planta` usa P no L (607,56 mm), não `max(P, right_width_mm)`
  (950 mm do preset); editar a profundidade pelo diálogo sincroniza `right_width_mm = P` no L novo
  (`live.dimensao_alterada`); no CONCAVO o `max()` continua (a segunda perna é de verdade).
- (c) P1-1 diagonal fantasma: a planta do L triangula por recorte de orelhas — nenhum triângulo cobre
  o vão morto (o leque TRI_FAN do vértice 0 cobria: o teste prova a sensibilidade comparando os dois).
- (d) P1-2 faixa fora da moldura: `_vista` recorta peças à caixa da vista (retângulo e polígono) —
  nada desenhado nem clicável sai da moldura; o rodapé (z −100..0) não aparece na frontal.
- (e) P1-3 sumiço do rodapé: apagar o objeto do rodapé fora do editor NÃO é adotado como remoção
  (a base é mandada por `base_tipo`; só mudar o `base_tipo` a tira) — o Gerar seguinte recria o
  objeto e o preview continua desenhando a peça do spec; uma remoção adotada antes é desfeita
  (cura o estado do vídeo: faixa sumida + GEO-001 persistindo). Controle: apagar a lateral fora
  continua sendo adotado como remoção (o mecanismo segue valendo para as demais peças).
- (f) P1-4 vãos da Gavetas: o vão do módulo vem do spec v2 — 570 × 670 × 602 mm no armário do vídeo
  (largura/altura internas e profundidade útil RN-15: fundo no canal consome só a chapa, 6 mm; o
  relatório sugeria 592, que seria o sobreposto com recuo de 10 mm — ver `spec.profundidade_util`).
- (g) P1-5 Lista de Peças: a face de corte (`build.medidas_de_corte`, os dois eixos que não são a
  espessura) — lateral "300 × 670 × 15 mm", base em L "600 × 607,56 × 15 mm", rodapé "570 × 100 × 15 mm".
- (h) P2-1 precisão: `units.formatar_mm` — no máximo 2 decimais, sem zeros redundantes, vírgula
  decimal (a convenção de `data/units.py`): 607,561 → "607,56", 600 → "600", 457,561 → "457,56".
- (i) P2-2 Galeria Cozinha: a galeria em 2 colunas que truncava os nomes foi excluída pela PR #89
  (tudo migrou para a Biblioteca); na grade da Biblioteca o nome quebra em 2 linhas e só 1 dos 92
  ainda perde texto ("Superior Médio Canto Reto 2 portas esquerdo 1176" perdia o "1176") — ao
  passar o mouse sobre a célula cortada, a dica mostra o nome completo.
"""
import sys
import traceback
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401
from caffmob_draw.armario_v2 import build as build_mod  # noqa: E402
from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import panel_window as panel_window_mod  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import validar  # noqa: E402
from caffmob_draw.armario_v2 import window as win_mod  # noqa: E402
from caffmob_draw.data import units as units_mod  # noqa: E402
from caffmob_draw.drawers import espaco as espaco_mod  # noqa: E402
from caffmob_draw.library_panel import draw as draw_mod  # noqa: E402
from caffmob_draw.library_panel import draw_kit as kit_mod  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _peca_por_papel(raiz, papel):
    spec = ops.spec_do_armario(raiz)
    itens = build_mod.pecas(spec, ops.divisoes_do_armario(raiz.btm_armario),
                            ops.gavetas_do_armario(raiz.btm_armario), ops.internos_do_armario(raiz.btm_armario))
    return next((item for item in itens if item['papel'] == papel), None)


def _objeto_da_peca(raiz, papel):
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and parte.papel == papel:
            return filho
    return None


def _area_triangulo(tri):
    (ax, ay), (bx, by), (cx, cy) = tri
    return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2.0


def _ponto_dentro_triangulo(ponto, tri):
    """Ponto estritamente dentro do triângulo (borda não conta)."""
    (px, py) = ponto
    (ax, ay), (bx, by), (cx, cy) = tri
    d0 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d1 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    d2 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    return (d0 > 0.0 and d1 > 0.0 and d2 > 0.0) or (d0 < 0.0 and d1 < 0.0 and d2 < 0.0)


def _leque_fan(pontos):
    """Triângulos do TRI_FAN antigo (a partir do vértice 0): o que desenhava a diagonal fantasma."""
    return [(pontos[0], pontos[i], pontos[i + 1]) for i in range(1, len(pontos) - 1)]


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # Armário do vídeo: canto em L direito 950, editado para 600 × 700 × 607,56, A/B 300/300.
    raiz, gerou, avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    check("insert do canto em L direito 950", gerou and raiz is not None, f"avisos={avisos}")
    ctx.view_layer.objects.active = raiz
    gerou, avisos = ops.gerar_armario(raiz, ctx)
    check("Gerar do armário inserido", gerou, f"avisos={avisos}")

    sessao = win_mod.JanelaSessao()
    sessao.armario_root = raiz
    win_mod.iniciar_sessao(sessao)
    sessao.snapshot = ops.snapshot_de(raiz)
    try:
        for eixo, medida in (('LARGURA', 600.0), ('ALTURA', 700.0), ('PROFUNDIDADE', 607.56),
                             ('MEDIDA_A', 300.0), ('MEDIDA_B', 300.0)):
            resultado = bpy.ops.caffmob.armario_v2_window_medida(eixo=eixo, medida=medida)
            check(f"diálogo de medida {eixo}={medida} regenera", resultado == {'FINISHED'},
                  f"resultado={resultado}")
        armario = raiz.btm_armario
        # Propriedades do Blender são float32: tolerância 1e-4, não 1e-9.
        check("medidas finais do vídeo (600 × 700 × 607,56, A/B 300/300)",
              abs(armario.largura - 600.0) < 1e-4 and abs(armario.altura - 700.0) < 1e-4
              and abs(armario.profundidade - 607.56) < 1e-4 and abs(armario.medida_a_mm - 300.0) < 1e-4
              and abs(armario.medida_b_mm - 300.0) < 1e-4,
              f"W={armario.largura} H={armario.altura} P={armario.profundidade} "
              f"A={armario.medida_a_mm} B={armario.medida_b_mm}")

        # (a) P0-1 — rodapé isento do GEO-001; demais peças seguem reprovadas.
        violacoes = validar.violacoes_da_raiz(raiz)
        rodape = _peca_por_papel(raiz, 'RODAPE')
        check("P0-1 rodapé existe no spec (z −100..0)", rodape is not None
              and abs(rodape['box'][0][2] + 100.0) < 1e-9 and abs(rodape['box'][1][2]) < 1e-9,
              f"rodape={None if rodape is None else rodape['box']}")
        check("P0-1 nenhum GEO-001 no armário com rodapé",
              not [v for v in violacoes if v['codigo'] == 'GEO-001'], f"violacoes={violacoes}")
        check("P0-1 OK/Aplicar habilitados (sem erros)", panel_window_mod._erros(raiz) == [],
              f"erros={panel_window_mod._erros(raiz)}")
        fora = {'papel': 'PRATELEIRA', 'nome': 'Prateleira', 'box': ((-100.0, 0.0, -50.0), (100.0, 100.0, 0.0)),
                'ferragem': ''}
        check("P0-1 controle: prateleira abaixo do piso continua GEO-001",
              any(v['codigo'] == 'GEO-001' for v in validar.violacoes([fora], 600.0, 700.0)))
        rodape_fora = dict(fora, papel='RODAPE', nome='Rodapé')
        check("P0-1 controle: rodapé abaixo do piso NÃO é GEO-001",
              not [v for v in validar.violacoes([rodape_fora], 600.0, 700.0) if v['codigo'] == 'GEO-001'])
        rodape_lado = dict(fora, papel='RODAPE', nome='Rodapé',
                           box=((0.0, 0.0, -100.0), (400.0, 15.0, 0.0)))
        check("P0-1 controle: rodapé fora da largura continua GEO-001",
              any(v['codigo'] == 'GEO-001' for v in validar.violacoes([rodape_lado], 600.0, 700.0)))
        rodape_topo = dict(fora, papel='RODAPE', nome='Rodapé',
                           box=((-100.0, 0.0, 0.0), (100.0, 15.0, 800.0)))
        check("P0-1 controle: rodapé acima do topo continua GEO-001",
              any(v['codigo'] == 'GEO-001' for v in validar.violacoes([rodape_topo], 600.0, 700.0)))

        # (b) P0-2 — planta com a profundidade real; right_width_mm sincronizado no L novo.
        spec = ops.spec_do_armario(raiz)
        check("P0-2 planta do L usa P (607,56), não o preset (950)",
              abs(preview_mod.profundidade_da_planta(spec) - 607.56) < 1e-4,
              f"planta={preview_mod.profundidade_da_planta(spec)}")
        check("P0-2 right_width_mm sincronizado com P no L",
              abs(armario.right_width_mm - 607.56) < 1e-4, f"right_width_mm={armario.right_width_mm}")
        concavo = types.SimpleNamespace(profundidade=600.0, right_width_mm=800.0, corner_kind='CONCAVO')
        check("P0-2 controle: CONCAVO mantém max(P, segunda perna)",
              abs(preview_mod.profundidade_da_planta(concavo) - 800.0) < 1e-9,
              f"planta={preview_mod.profundidade_da_planta(concavo)}")
        reto = types.SimpleNamespace(profundidade=600.0, right_width_mm=0.0, corner_kind='NONE')
        check("P0-2 controle: retangular usa P",
              abs(preview_mod.profundidade_da_planta(reto) - 600.0) < 1e-9)

        # (c) P1-1 — triangulação do L por recorte de orelhas, sem triângulo no vão morto.
        anel = [(float(x), float(y)) for x, y in cantos_mod.pontos_l(600.0, 607.56, 300.0, 300.0, 'DIR')]
        check("P1-1 anel do L tem 6 vértices", len(anel) == 6, f"anel={anel}")
        # Vão morto do DIR: x −300..0, y 0..307,56. A diagonal do leque cruza a parte de baixo dele
        # (o centro não é coberto, mas a grade sim) — por isso a sensibilidade é por grade, não por ponto.
        grade_vao_morto = [(gx, gy) for gx in range(-290, 0, 10) for gy in range(10, 300, 10)]
        fan_cobre = sum(1 for p in grade_vao_morto
                        if any(_ponto_dentro_triangulo(p, tri) for tri in _leque_fan(anel)))
        check("P1-1 sensibilidade: o leque TRI_FAN antigo cobria o vão morto",
              fan_cobre > 0, f"pontos cobertos={fan_cobre}")
        triangulos = preview_mod._triangular(anel)
        area_anel = abs(preview_mod._area_com_sinal(anel))
        area_tris = sum(_area_triangulo(tri) for tri in triangulos)
        check("P1-1 orelhas cobrem o L inteiro (área igual)", len(triangulos) == 4
              and abs(area_tris - area_anel) < 1e-6, f"tris={len(triangulos)} area={area_tris}/{area_anel}")
        orelhas_cobrem = sum(1 for p in grade_vao_morto
                             if any(_ponto_dentro_triangulo(p, tri) for tri in triangulos))
        check("P1-1 nenhum triângulo cobre o vão morto", orelhas_cobrem == 0,
              f"pontos cobertos={orelhas_cobrem}")
        retangulo = [(0.0, 0.0), (600.0, 0.0), (600.0, 700.0), (0.0, 700.0)]
        tris_ret = preview_mod._triangular(retangulo)
        check("P1-1 controle: retângulo triangula em 2 (área igual)",
              len(tris_ret) == 2 and abs(sum(_area_triangulo(t) for t in tris_ret) - 600.0 * 700.0) < 1e-6)

        # (d) P1-2 — recorte à moldura (puro + _vista com desenho falso).
        caixa = (0.0, 0.0, 600.0, 700.0)
        check("P1-2 recorte: dentro fica igual",
              preview_mod._recortar_retangulo(10.0, 10.0, 100.0, 100.0, caixa) == (10.0, 10.0, 100.0, 100.0))
        check("P1-2 recorte: parcial é cortado na borda",
              preview_mod._recortar_retangulo(-50.0, 650.0, 100.0, 800.0, caixa) == (0.0, 650.0, 100.0, 700.0))
        check("P1-2 recorte: fora some (None)",
              preview_mod._recortar_retangulo(10.0, -100.0, 100.0, 0.0, caixa) is None)
        poligono = preview_mod._recortar_poligono([(580.0, 680.0), (620.0, 680.0), (620.0, 720.0),
                                                    (580.0, 720.0)], caixa)
        check("P1-2 recorte: polígono cruzando a borda fica dentro da moldura",
              len(poligono) >= 3 and all(0.0 <= p[0] <= 600.0 and 0.0 <= p[1] <= 700.0 for p in poligono),
              f"poligono={poligono}")
        check("P1-2 recorte: polígono fora some (vazio)",
              preview_mod._recortar_poligono([(-50.0, -50.0), (-10.0, -50.0), (-10.0, -10.0)], caixa) == [])
        registrados = []

        def _retangulo_falso(shader, x0, y0, x1, y1, cor):
            registrados.append(('rect', (x0, y0, x1, y1)))

        def _poligono_falso(shader, pontos, cor):
            registrados.append(('poli', list(pontos)))

        def _nada(*args, **kwargs):
            pass

        originais = {nome: getattr(preview_mod, nome) for nome in
                     ('_retangulo', '_poligono', '_contorno_poligono', '_contorno', '_grade', '_rotulo')}
        for nome, falso in (('_retangulo', _retangulo_falso), ('_poligono', _poligono_falso),
                            ('_contorno_poligono', _nada), ('_contorno', _nada), ('_grade', _nada),
                            ('_rotulo', _nada)):
            setattr(preview_mod, nome, falso)
        try:
            pecas = build_mod.pecas(spec, ops.divisoes_do_armario(armario),
                                    ops.gavetas_do_armario(armario), ops.internos_do_armario(armario))
            hits = preview_mod._vista(None, pecas, caixa, 'x', 300.0, 1.0, 'FRONTAL',
                                      eixo_vertical='z')
        finally:
            for nome, original in originais.items():
                setattr(preview_mod, nome, original)
        fora_da_moldura = [r for _tipo, r in registrados if isinstance(r, tuple) and len(r) == 4
                           and (r[0] < 0.0 or r[1] < 0.0 or r[2] > 600.0 or r[3] > 700.0)]
        check("P1-2 _vista frontal: nada desenhado fora da moldura",
              not fora_da_moldura, f"fora={fora_da_moldura[:3]}")
        hits_rodape = [h for h in hits if h['papel'] == 'RODAPE']
        check("P1-2 _vista frontal: rodapé (z −100..0) não entra no clique",
              not hits_rodape, f"hits_rodape={hits_rodape}")
        hits_fora = [h for h in hits if h['rect'][1] < 0.0 or h['rect'][3] > 700.0]
        check("P1-2 _vista frontal: nenhum hit fora da moldura", not hits_fora, f"hits={hits_fora[:2]}")

        # (e) P1-3 — apagar o rodapé fora não é adotado como remoção (a base é mandada pelo base_tipo).
        win_mod.sincronizar(sessao, forcar=True)
        obj_rodape = _objeto_da_peca(raiz, 'RODAPE')
        check("P1-3 rodapé gerado na cena", obj_rodape is not None)
        bpy.data.objects.remove(obj_rodape, do_unlink=True)
        ctx.view_layer.update()
        _mudou, info = win_mod.sincronizar(sessao, forcar=True)
        ajustes_rodape = [a for a in armario.ajustes if a.papel == 'RODAPE' and a.removida]
        check("P1-3 apagar o rodapé fora NÃO é adotado como remoção",
              info.get('remocoes_adotadas', 0) == 0 and not ajustes_rodape, f"info={info}")
        check("P1-3 preview continua desenhando o rodapé do spec (não é fantasma)",
              not preview_mod._e_fantasma(raiz, rodape, sessao.identidades_abertura))
        gerou, avisos = ops.gerar_armario(raiz, ctx)
        check("P1-3 Gerar recria o rodapé apagado fora", gerou and _objeto_da_peca(raiz, 'RODAPE') is not None,
              f"avisos={avisos}")
        # Cura: uma remoção adotada antes (o estado do vídeo) é desfeita na sincronização.
        win_mod.sincronizar(sessao, forcar=True)
        obj_rodape = _objeto_da_peca(raiz, 'RODAPE')
        pecas = build_mod.pecas(spec, ops.divisoes_do_armario(armario),
                                ops.gavetas_do_armario(armario), ops.internos_do_armario(armario))
        indice_rodape = next(i for i, p in enumerate(pecas) if p['papel'] == 'RODAPE')
        check("P1-3 cura: adoção direta cria o ajuste removida (estado do vídeo)",
              win_mod._adotar_remocao(raiz, rodape, indice_rodape))
        ajuste = next(a for a in armario.ajustes if a.papel == 'RODAPE' and a.removida)
        bpy.data.objects.remove(obj_rodape, do_unlink=True)
        ctx.view_layer.update()
        _mudou, info = win_mod.sincronizar(sessao, forcar=True)
        check("P1-3 cura: remoção adotada da base é desfeita",
              info.get('remocoes_restauradas', 0) == 1 and not ajuste.removida, f"info={info}")
        gerou, _avisos = ops.gerar_armario(raiz, ctx)
        check("P1-3 cura: Gerar recria o rodapé após desfazer", gerou
              and _objeto_da_peca(raiz, 'RODAPE') is not None)
        # Controle: apagar a lateral fora continua sendo adotado como remoção.
        win_mod.sincronizar(sessao, forcar=True)
        obj_lateral = _objeto_da_peca(raiz, 'LATERAL')
        check("P1-3 controle: lateral gerada na cena", obj_lateral is not None)
        nome_lateral = obj_lateral.name if obj_lateral is not None else ''
        bpy.data.objects.remove(obj_lateral, do_unlink=True)
        ctx.view_layer.update()
        _mudou, info = win_mod.sincronizar(sessao, forcar=True)
        check("P1-3 controle: apagar a lateral fora É adotado como remoção",
              info.get('remocoes_adotadas', 0) == 1, f"info={info}")
        gerou, _avisos = ops.gerar_armario(raiz, ctx)
        # Há duas laterais: a outra fica — a apagada é que não volta.
        check("P1-3 controle: Gerar NÃO recria a lateral removida", gerou
              and bpy.data.objects.get(nome_lateral) is None,
              f"nome_lateral={nome_lateral!r}")

        # (f) P1-4 — vão da Gavetas vem do spec v2 (570 × 670 × 602).
        # P é float32 (607,5599…): a profundidade útil é P − 6 = 601,56 e o alvo arredonda a 1 casa.
        check("P1-4 profundidade útil do spec (fundo no canal: P − 6)",
              abs(spec_mod.profundidade_util(spec) - 601.56) < 0.01,
              f"util={spec_mod.profundidade_util(spec)}")
        vaos = espaco_mod.vaos_do_modulo(ctx, raiz)
        modulo = next((v for v in vaos if v['caminho'] == 'module'), None)
        check("P1-4 vão do módulo é 570 × 670 × 602 mm",
              modulo is not None and abs(modulo['largura'] - 570.0) < 0.1
              and abs(modulo['altura'] - 670.0) < 0.1 and abs(modulo['profundidade'] - 601.56) < 0.1,
              f"modulo={None if modulo is None else (modulo['largura'], modulo['altura'], modulo['profundidade'])}")

        # (g) P1-5 — Lista de Peças mostra a face de corte (com a profundidade).
        lateral = _peca_por_papel(raiz, 'LATERAL')
        base_inf = _peca_por_papel(raiz, 'BASE_INF')

        def _face_igual(item, esperado):
            if item is None:
                return False
            face = build_mod.medidas_de_corte(item)
            return len(face) == 2 and all(abs(a - b) < 1e-4 for a, b in zip(face, esperado))

        check("P1-5 face de corte da lateral é 300 × 670", _face_igual(lateral, (300.0, 670.0)),
              f"lateral={None if lateral is None else build_mod.medidas_de_corte(lateral)}")
        check("P1-5 face de corte da base em L é 600 × 607,56", _face_igual(base_inf, (600.0, 607.56)),
              f"base={None if base_inf is None else build_mod.medidas_de_corte(base_inf)}")
        check("P1-5 face de corte do rodapé é 570 × 100", _face_igual(rodape, (570.0, 100.0)),
              f"rodape={None if rodape is None else build_mod.medidas_de_corte(rodape)}")
        textos = [panel_window_mod._texto_peca(item) for item in
                  build_mod.pecas(spec, ops.divisoes_do_armario(armario),
                                  ops.gavetas_do_armario(armario), ops.internos_do_armario(armario))[:24]]
        check("P1-5 painel lista a face da lateral (300 × 670 × 15 mm)",
              any('300 × 670 × 15 mm' in t for t in textos), f"textos={textos[:6]}")
        check("P1-5 painel lista a face da base em L (600 × 607,56 × 15 mm)",
              any('600 × 607,56 × 15 mm' in t for t in textos), f"textos={textos[:6]}")
        check("P1-5 painel não mostra mais o formato antigo (15 × 670 × 15)",
              not any('15 × 670 × 15' in t for t in textos), f"textos={textos[:6]}")

        # (h) P2-1 — formatação única: no máximo 2 decimais, vírgula decimal.
        check("P2-1 formatar_mm(607,561) = '607,56'",
              units_mod.formatar_mm(607.561) == '607,56', f"={units_mod.formatar_mm(607.561)!r}")
        check("P2-1 formatar_mm(600) = '600'",
              units_mod.formatar_mm(600.0) == '600', f"={units_mod.formatar_mm(600.0)!r}")
        check("P2-1 formatar_mm(457,561) = '457,56'",
              units_mod.formatar_mm(457.561) == '457,56', f"={units_mod.formatar_mm(457.561)!r}")

        # (i) P2-2 — Biblioteca: a dica mostra o nome completo da célula cortada.
        comprido = 'Superior Médio Canto Reto 2 portas esquerdo 1176'
        curto = 'Balcão 2 portas - 800'
        check("P2-2 só 1 dos 92 nomes perde texto na grade (o comprido)",
              draw_mod._nome_cortado(comprido, 1.0) and not draw_mod._nome_cortado(curto, 1.0))
        linhas = kit_mod.quebrar(comprido, 11.0, 220.0 - 16.0)
        check("P2-2 quebrar devolve o nome completo sem reticências",
              ' '.join(linhas) == comprido and not any('…' in linha for linha in linhas),
              f"linhas={linhas}")
        textos_dica = []

        def _texto_falso(value, x, y, size, color, font=0, max_w=None):
            textos_dica.append(str(value))

        originais_kit = {nome: getattr(kit_mod, nome) for nome in ('rect', 'outline', 'shadow', 'text')}
        for nome, falso in (('rect', lambda *a, **k: None), ('outline', lambda *a, **k: None),
                            ('shadow', lambda *a, **k: None), ('text', _texto_falso)):
            setattr(kit_mod, nome, falso)
        try:
            draw_mod._draw_tooltip_nome(comprido, (100.0, 100.0, 140.0, 188.0), (800.0, 600.0), 1.0)
        finally:
            for nome, original in originais_kit.items():
                setattr(kit_mod, nome, original)
        check("P2-2 a dica traz o nome completo (com o tamanho 1176)",
              ' '.join(textos_dica) == comprido, f"textos={textos_dica}")
    finally:
        win_mod.encerrar_sessao()

    print(('FALHAS: ' + ', '.join(FALHAS)) if FALHAS else 'TODOS OS CHECKS PASSARAM', flush=True)
    if FALHAS:
        print("blender_121_fix_editor_2d_geo: FALHOU", flush=True)
        sys.exit(1)
    print("blender_121_fix_editor_2d_geo: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_121_fix_editor_2d_geo: FALHOU", flush=True)
    sys.exit(1)
