"""042 — Relevo das frentes perfiladas (032, decisão 13): geometria + usinagem CNC + BOM.

Teste puro, sem `bpy` (o `bpy` falso só existe para o import tardio de `build` em `cantos._peca`,
como em `test_042_galeria_catalogo.py`): a malha do relevo de cada um dos 9 estilos perfilados
(medida na geometria — profundidade do rebaixo, elevação do painel, pico do arco, réguas do Country),
o sentido das faces de cada sólido (normal para fora), a operação CNC da folha (fresa, profundidade,
percurso), as linhas de BOM do miolo bicolor e das réguas do Country, o canto côncavo (pontos, raio,
carcaça, validação) e as 8 peças avulsas novas. A inserção na cena fica em
`tests/blender_042_galeria_catalogo.py`.
"""

import math
import sys
import types
import unittest

import _bootstrap  # noqa: F401


def _instalar_bpy_falso():
    """`bpy` mínimo persistente neste arquivo (só o import de `exibicao` via `build` precisa dele)."""
    if 'bpy' in sys.modules:
        return
    falso = types.ModuleType('bpy')
    handlers = types.ModuleType('bpy.app.handlers')
    handlers.persistent = lambda funcao: funcao
    translations = types.ModuleType('bpy.app.translations')
    translations.pgettext_iface = lambda msgid, context=None: msgid
    app = types.ModuleType('bpy.app')
    app.handlers = handlers
    app.translations = translations
    app.version = (5, 2, 0)
    falso.app = app
    sys.modules['bpy'] = falso
    sys.modules['bpy.app'] = app
    sys.modules['bpy.app.handlers'] = handlers
    sys.modules['bpy.app.translations'] = translations


_instalar_bpy_falso()

from caffmob_draw.armario_v2 import bom as bom_mod  # noqa: E402
from caffmob_draw.armario_v2 import build as build_mod  # noqa: E402
from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import pecas_avulsas as pecas_mod  # noqa: E402
from caffmob_draw.armario_v2 import relevo as relevo_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import usinagem as usinagem_mod  # noqa: E402


def _spec(**campos):
    """Armário de 950 × 720 × 560 mm com as quatro chapas da caixa presentes."""
    base = dict(largura=950.0, altura=720.0, profundidade=560.0,
                lateral_esq_ativa=True, lateral_dir_ativa=True,
                base_inf_ativa=True, base_sup_ativa=True, fundo_ativo=True, porta_ativa=True)
    base.update(campos)
    return spec_mod.Spec(**base)


def _quadro(spec):
    """Quadro do `build.pecas` para o spec (largura 950, profundidade 560)."""
    return {'x0': -475.0, 'x1': 475.0, 'y_frente': -560.0, 'y_tras': 0.0, 'altura': 720.0,
            'esq': 15.0, 'dir_': 15.0, 'inf': 15.0, 'sup': 15.0, 'esp_porta': 15.0,
            'esp_lateral': 15.0, 'lat_esq': True, 'lat_dir': True, 'base_inf': True,
            'base_sup': True, 'fundo': True, 'porta': True}


# Folha de porta de 800 × 720 × 18 mm na frente (y de -560 a -542).
FOLHA = ((-400.0, -560.0, 0.0), (400.0, -542.0, 720.0))


def _normais_para_fora(vertices, faces):
    """Todo face com a normal apontando para fora do sólido (longe do centroide)."""
    n = len(vertices)
    centroide = [sum(v[k] for v in vertices) / n for k in range(3)]
    for face in faces:
        nx, ny, nz = relevo_mod._normal_newell(vertices, face)
        fx = sum(vertices[i][0] for i in face) / len(face)
        fy = sum(vertices[i][1] for i in face) / len(face)
        fz = sum(vertices[i][2] for i in face) / len(face)
        if nx * (fx - centroide[0]) + ny * (fy - centroide[1]) + nz * (fz - centroide[2]) <= 0.0:
            return False
    return True


class RelevoMalhaTest(unittest.TestCase):
    def test_nove_estilos_tem_malha_e_reta_nao(self):
        for estilo in relevo_mod.PERFILADOS:
            malha = relevo_mod.malha_da_folha(estilo, FOLHA, 18.0)
            self.assertIsNotNone(malha, estilo)
            vertices, faces = malha
            self.assertGreater(len(vertices), 8, estilo)
            self.assertGreater(len(faces), 6, estilo)
        self.assertIsNone(relevo_mod.malha_da_folha('RETA', FOLHA, 18.0))
        self.assertIsNone(relevo_mod.malha_da_folha('LISA', FOLHA, 18.0))

    def test_malha_cabe_na_caixa_da_folha(self):
        # A caixa continua sendo a da folha plana (é ela que o corte e o BOM leem); só o Country
        # passa 8 mm da face visível (as réguas aplicadas) — o resto fica dentro da caixa.
        for estilo in relevo_mod.PERFILADOS:
            vertices, _faces = relevo_mod.malha_da_folha(estilo, FOLHA, 18.0)
            xs = [v[0] for v in vertices]
            ys = [v[1] for v in vertices]
            zs = [v[2] for v in vertices]
            self.assertAlmostEqual(min(xs), -400.0, places=6)
            self.assertAlmostEqual(max(xs), 400.0, places=6)
            self.assertAlmostEqual(max(ys), -542.0, places=6)
            self.assertAlmostEqual(min(zs), 0.0, places=6)
            self.assertAlmostEqual(max(zs), 720.0, places=6)
            if estilo == 'COUNTRY':
                self.assertAlmostEqual(min(ys), -568.0, places=6)
            else:
                self.assertAlmostEqual(min(ys), -560.0, places=6)

    def test_fresada_tem_rebaixo_de_5mm(self):
        vertices, _faces = relevo_mod.malha_da_folha('FRESADA', FOLHA, 18.0)
        planos_y = sorted(set(round(v[1], 1) for v in vertices))
        self.assertEqual(planos_y, [-560.0, -555.0, -542.0])
        # O rebaixo é a abertura interna (quadro 60 mm): na face (y = -560) não há vértice dentro
        # do retângulo interno — só a moldura; o fundo do rebaixo (y = -555) é a frente da base.
        self.assertFalse(any(v[1] == -560.0 and abs(v[0]) < 340.0 and 60.0 < v[2] < 660.0
                             for v in vertices))
        self.assertTrue(any(v[1] == -555.0 for v in vertices))

    def test_fresada_02_tem_dois_degraus(self):
        vertices, _faces = relevo_mod.malha_da_folha('FRESADA_02', FOLHA, 18.0)
        planos_y = sorted(set(round(v[1], 1) for v in vertices))
        self.assertEqual(planos_y, [-560.0, -557.5, -555.0, -542.0])

    def test_almofada_tem_painel_chanfrado_no_plano_da_face(self):
        vertices, _faces = relevo_mod.malha_da_folha('ALMOFADA', FOLHA, 18.0)
        planos_y = sorted(set(round(v[1], 1) for v in vertices))
        self.assertEqual(planos_y, [-560.0, -555.0, -542.0])
        # Painel na face (y = -560) com chanfro de 6 mm: o retângulo da frente é 12 mm menor que o
        # de trás em cada eixo (quadro 70 mm: painel 660 × 580 mm atrás, 648 × 568 mm na frente).
        frente = [v for v in vertices if v[1] == -560.0 and abs(v[0]) < 330.0 and 70.0 < v[2] < 650.0]
        self.assertAlmostEqual(max(v[0] for v in frente) - min(v[0] for v in frente), 648.0)
        self.assertAlmostEqual(max(v[2] for v in frente) - min(v[2] for v in frente), 568.0)

    def test_colonial_02_tem_arco_abatido_e_03_gendarme(self):
        for estilo, pico, meio in (('COLONIAL_02', 625.0, 625.0), ('COLONIAL_03', 610.36, 591.67)):
            vertices, _faces = relevo_mod.malha_da_folha(estilo, FOLHA, 18.0)
            painel = [v for v in vertices if v[1] == -560.0 and abs(v[0]) <= 305.0
                      and 95.0 <= v[2] <= 625.0]
            self.assertAlmostEqual(max(v[2] for v in painel), pico, places=1, msg=estilo)
            no_meio = [v for v in painel if abs(v[0]) < 1.0]
            self.assertAlmostEqual(max(v[2] for v in no_meio), meio, places=1, msg=estilo)

    def test_bicolor_tem_miolo_2mm_atras(self):
        vertices, _faces = relevo_mod.malha_da_folha('BICOLOR', FOLHA, 18.0)
        planos_y = sorted(set(round(v[1], 1) for v in vertices))
        self.assertEqual(planos_y, [-560.0, -558.0, -542.0])
        miolo = [v for v in vertices if v[1] == -558.0]
        self.assertAlmostEqual(max(v[0] for v in miolo) - min(v[0] for v in miolo), 680.0)

    def test_chanfrada_tem_chanfro_de_45_graus(self):
        vertices, faces = relevo_mod.malha_da_folha('CHANFRADA', FOLHA, 18.0)
        # A régua superior tem o canto interno cortado: o vértice (y, z) = (-560, 665) existe e o
        # (-555, 660) também — a aresta entre eles é a 45° (5 mm em Y e 5 mm em Z).
        pontos = {(round(v[1], 1), round(v[2], 1)) for v in vertices}
        self.assertIn((-560.0, 665.0), pontos)
        self.assertIn((-555.0, 660.0), pontos)

    def test_country_tem_reguas_e_diagonal(self):
        vertices, faces = relevo_mod.malha_da_folha('COUNTRY', FOLHA, 18.0, desenho_country='Z')
        self.assertEqual(len(vertices), 32)
        self.assertEqual(len(faces), 24)
        # As réguas ocupam z de 40 a 680 mm (margem de 40 mm nas bordas); a diagonal cruza o meio
        # (vértice na frente com 120 < z < 600, fora das réguas horizontais).
        barras = [v for v in vertices if v[1] == -568.0]
        self.assertAlmostEqual(max(v[2] for v in barras) - min(v[2] for v in barras), 640.0)
        self.assertTrue(any(120.0 < v[2] < 600.0 for v in barras))
        vertices_x, _faces = relevo_mod.malha_da_folha('COUNTRY', FOLHA, 18.0, desenho_country='X')
        self.assertEqual(len(vertices_x), 40)
        vertices_d, _faces = relevo_mod.malha_da_folha('COUNTRY', FOLHA, 18.0, desenho_country='DIAGONAL')
        self.assertEqual(len(vertices_d), 32)

    def test_porta_traseira_espelha_o_relevo(self):
        # Folha traseira da dupla-face: a face visível é a de maior Y e o relevo vai para +Y.
        traseira = ((-400.0, 0.0, 0.0), (400.0, 18.0, 720.0))
        vertices, _faces = relevo_mod.malha_da_folha('FRESADA', traseira, 18.0)
        planos_y = sorted(set(round(v[1], 1) for v in vertices))
        self.assertEqual(planos_y, [0.0, 13.0, 18.0])

    def test_porta_lateral_do_L_nao_tem_relevo(self):
        # Folha fina em X (porta lateral do canto em L): o relevo é só para folha fina em Y.
        lateral = ((100.0, 0.0, 0.0), (118.0, 400.0, 720.0))
        self.assertIsNone(relevo_mod.malha_da_folha('FRESADA', lateral, 18.0))

    def test_sentido_das_faces_de_cada_solido(self):
        caixa = relevo_mod._caixa_solido(0.0, 100.0, -50.0, -32.0, 0.0, 200.0)
        self.assertTrue(_normais_para_fora(*caixa))
        prisma_x = relevo_mod._prisma_plano([(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (5.0, 5.0)], 'X',
                                            0.0, 50.0)
        self.assertTrue(_normais_para_fora(*prisma_x))
        prisma_y = relevo_mod._prisma_plano([(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (5.0, 5.0)], 'Y',
                                            0.0, 50.0)
        self.assertTrue(_normais_para_fora(*prisma_y))
        prisma_z = relevo_mod._prisma_plano([(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (5.0, 5.0)], 'Z',
                                            0.0, 50.0)
        self.assertTrue(_normais_para_fora(*prisma_z))
        tronco = relevo_mod._tronco(((0.0, 0.0), (100.0, 100.0)), ((6.0, 6.0), (94.0, 94.0)),
                                    -555.0, -560.0)
        self.assertTrue(_normais_para_fora(*tronco))
        # Painel em arco (Colonial 02): sólido em estrela em relação ao centroide.
        arco = relevo_mod._arco_painel(-305.0, 305.0, 575.0, 50.0)
        poligono = [(-305.0, 95.0), (305.0, 95.0)] + list(reversed(arco))
        painel_arco = relevo_mod._prisma_plano(poligono, 'Y', -560.0, -555.0)
        self.assertTrue(_normais_para_fora(*painel_arco))
        arco_gendarme = relevo_mod._arco_painel(-305.0, 305.0, 575.0, 50.0, gendarme=True)
        poligono_g = [(-305.0, 95.0), (305.0, 95.0)] + list(reversed(arco_gendarme))
        painel_g = relevo_mod._prisma_plano(poligono_g, 'Y', -560.0, -555.0)
        self.assertTrue(_normais_para_fora(*painel_g))


class RelevoUsinagemBomTest(unittest.TestCase):
    def test_usinagem_da_folha_por_estilo(self):
        fresa = relevo_mod.usinagem_da_folha('FRESADA', FOLHA, 18.0)
        self.assertEqual(fresa['tipo'], 'FRESA_RELEVO')
        self.assertEqual(fresa['fresa_mm'], 12.0)
        self.assertEqual(fresa['profundidade_mm'], 5.0)
        self.assertEqual(fresa['percurso'], 'quadro 680x600 mm')
        fresada_02 = relevo_mod.usinagem_da_folha('FRESADA_02', FOLHA, 18.0)
        self.assertIn('2 passes', fresada_02['percurso'])
        bicolor = relevo_mod.usinagem_da_folha('BICOLOR', FOLHA, 18.0, material_miolo='MADEIRADO')
        self.assertEqual(bicolor['tipo'], 'CORTE_BICOLOR')
        self.assertEqual(bicolor['miolo_mm'], '680x600')
        self.assertEqual(bicolor['material_miolo'], 'MADEIRADO')
        country = relevo_mod.usinagem_da_folha('COUNTRY', FOLHA, 18.0, desenho_country='X')
        self.assertEqual(country['tipo'], 'APLICACAO_RELEVO')
        self.assertEqual(country['desenho'], 'X')
        self.assertEqual(country['barras'], 4)
        self.assertIsNone(relevo_mod.usinagem_da_folha('RETA', FOLHA, 18.0))

    def test_usinagem_aplicar_anexa_a_operacao_na_porta(self):
        spec = _spec(frente_estilo='FRESADA')
        pecas = [{'papel': 'PORTA', 'box': FOLHA, 'espessura': 18.0},
                 {'papel': 'LATERAL', 'box': ((-475.0, -560.0, 0.0), (-460.0, 0.0, 720.0)),
                  'espessura': 15.0}]
        usinagem_mod.aplicar(pecas, spec, ())
        self.assertEqual(len(pecas[0]['usinagens']), 1)
        self.assertEqual(pecas[0]['usinagens'][0]['tipo'], 'FRESA_RELEVO')
        self.assertFalse(any(u['tipo'] == 'FRESA_RELEVO' for u in pecas[1]['usinagens']))

    def test_bom_miolo_bicolor_e_sarrafo_country(self):
        spec = _spec(frente_estilo='BICOLOR', porta_folhas=2)
        linhas = bom_mod.acessorios(spec)
        miolo = [linha for linha in linhas if linha['code'] == 'MIOLO_BICOLOR']
        self.assertEqual(len(miolo), 1)
        # Folha 460 × 690 mm, quadro 60 mm: miolo 340 × 570 mm = 0,194 m² por folha, 2 folhas.
        self.assertAlmostEqual(miolo[0]['quantity'], 0.388)
        self.assertEqual(miolo[0]['unit'], 'm2')
        spec_country = _spec(frente_estilo='COUNTRY', porta_folhas=2)
        linhas_country = bom_mod.acessorios(spec_country)
        sarrafo = [linha for linha in linhas_country if linha['code'] == 'SARRAFO_COUNTRY']
        self.assertEqual(len(sarrafo), 1)
        self.assertAlmostEqual(sarrafo[0]['quantity'], 0.218)
        self.assertEqual(bom_mod.acessorios(_spec(frente_estilo='FRESADA')), [])

    def test_build_pecas_grava_malha_e_usinagem_na_porta(self):
        pecas = build_mod.pecas(_spec(frente_estilo='FRESADA'))
        portas = [p for p in pecas if p['papel'] == 'PORTA']
        self.assertEqual(len(portas), 1)
        self.assertEqual(len(portas[0]['vertices']), 40)
        self.assertEqual(portas[0]['usinagens'][0]['tipo'], 'FRESA_RELEVO')
        self.assertEqual(portas[0]['usinagens'][0]['percurso'], 'quadro 800x568 mm')
        retas = build_mod.pecas(_spec(frente_estilo='RETA'))
        porta_reta = [p for p in retas if p['papel'] == 'PORTA'][0]
        self.assertIsNone(porta_reta.get('vertices'))
        self.assertEqual(porta_reta['usinagens'], [])

    def test_build_pecas_lateral_do_L_sem_relevo_e_frente_com(self):
        # Modelo do mockup: a porta do braço da frente (fina em Y) recebe o relevo; a lateral
        # (fina em X, plano YZ) fica sem relevo, como a diagonal do oblíquo.
        pecas = build_mod.pecas(_spec(corner_kind='L', profundidade=950.0, right_width_mm=950.0,
                                      medida_a_mm=550.0, medida_b_mm=550.0, frente_estilo='FRESADA'))
        portas = {p['nome']: p for p in pecas if p['papel'] == 'PORTA'}
        self.assertIsNone(portas['Porta lateral do canto em L'].get('vertices'))
        self.assertEqual(len(portas['Porta do braço da frente']['vertices']), 40)


class CantoConcavoTest(unittest.TestCase):
    def test_pontos_concavo_tem_arco_tangente(self):
        pontos = cantos_mod.pontos_concavo(900.0, 900.0, 560.0, 250.0, 'ESQ')

        def _tem(x, y):
            return any(abs(px - x) < 1e-6 and abs(py - y) < 1e-6 for px, py in pontos)

        # Pontos de tangência: (x0+d+R, 0) = (360, 0) e (x0+d, R) = (110, 250).
        self.assertTrue(_tem(360.0, 0.0))
        self.assertTrue(_tem(110.0, 250.0))
        # Todos os pontos do arco estão a 250 mm do centro (360, 250).
        arco = [p for p in pontos if 110.0 <= p[0] <= 360.0 and 0.0 <= p[1] <= 250.0]
        self.assertGreater(len(arco), 5)
        for x, y in arco:
            self.assertAlmostEqual(math.hypot(x - 360.0, y - 250.0), 250.0, places=6)

    def test_raio_concavo_limita_ao_espaco_do_canto(self):
        self.assertEqual(cantos_mod.raio_concavo(_spec(largura=900.0, profundidade=560.0,
                                                        right_width_mm=900.0)), 250.0)
        self.assertEqual(cantos_mod.raio_concavo(_spec(largura=600.0, profundidade=350.0,
                                                        right_width_mm=600.0)), 230.0)
        self.assertEqual(cantos_mod.raio_concavo(_spec(largura=600.0, profundidade=350.0,
                                                        right_width_mm=600.0, raio_concavo_mm=600.0)),
                         230.0)

    def test_carcassa_concavo_tem_porta_curva(self):
        spec = _spec(largura=900.0, profundidade=560.0, corner_kind='CONCAVO', right_width_mm=900.0)
        quadro = {'x0': -450.0, 'x1': 450.0, 'y_frente': -560.0, 'y_tras': 0.0, 'altura': 720.0,
                  'esq': 15.0, 'dir_': 15.0, 'inf': 15.0, 'sup': 15.0, 'esp_porta': 15.0,
                  'esp_lateral': 15.0, 'lat_esq': True, 'lat_dir': True, 'base_inf': True,
                  'base_sup': True, 'fundo': True, 'porta': True}
        pecas = cantos_mod.carcassa_concavo(spec, quadro)
        papeis = [p['papel'] for p in pecas]
        self.assertEqual(papeis.count('LATERAL'), 2)
        self.assertEqual(papeis.count('BASE_INF'), 1)
        self.assertEqual(papeis.count('BASE_SUP'), 1)
        self.assertEqual(papeis.count('FUNDO'), 2)
        porta = [p for p in pecas if p['nome'] == 'Porta curva do canto côncavo']
        self.assertEqual(len(porta), 1)
        self.assertEqual(len(porta[0]['vertices']), 36)
        (bx0, by0, bz0), (bx1, by1, bz1) = porta[0]['box']
        self.assertAlmostEqual(bx0, 110.0, places=6)
        self.assertAlmostEqual(by0, 0.0, places=6)
        self.assertAlmostEqual(bz0, 15.0, places=6)
        self.assertAlmostEqual(bx1, 360.0, places=6)
        self.assertAlmostEqual(by1, 250.0, places=6)
        self.assertAlmostEqual(bz1, 705.0, places=6)
        # A base segue o footprint côncavo: tem vértice no arco (a 250 mm do centro).
        base = [p for p in pecas if p['papel'] == 'BASE_INF'][0]
        self.assertTrue(any(abs(math.hypot(v[0] - 360.0, v[1] - 250.0) - 250.0) < 1e-6
                            for v in base['vertices']))

    def test_validacao_concavo(self):
        self.assertEqual(spec_mod.validate(_spec(corner_kind='CONCAVO', right_width_mm=900.0)), [])
        problemas = spec_mod.validate(_spec(corner_kind='CONCAVO', right_width_mm=500.0))
        self.assertTrue(any('Segunda perna' in p for p in problemas))
        problemas = spec_mod.validate(_spec(corner_kind='CONCAVO', right_width_mm=900.0,
                                            raio_concavo_mm=30.0))
        self.assertTrue(any('Raio' in p for p in problemas))
        problemas = spec_mod.validate(_spec(corner_kind='CONCAVO', right_width_mm=900.0,
                                            raio_concavo_mm=700.0))
        self.assertTrue(any('Raio' in p for p in problemas))
        problemas = spec_mod.validate(_spec(largura=400.0, profundidade=350.0, corner_kind='CONCAVO',
                                            right_width_mm=400.0))
        self.assertTrue(any('70 mm' in p for p in problemas))
        problemas = spec_mod.validate(_spec(frente_estilo='BICOLOR', frente_miolo_material='ROSA'))
        self.assertTrue(any('miolo' in p for p in problemas))
        problemas = spec_mod.validate(_spec(frente_estilo='COUNTRY', frente_country_desenho='W'))
        self.assertTrue(any('Country' in p for p in problemas))

    def test_build_pecas_concavo_tem_porta_curva_e_frente_plana(self):
        pecas = build_mod.pecas(_spec(largura=900.0, profundidade=560.0, corner_kind='CONCAVO',
                                      right_width_mm=900.0))
        portas = {p['nome']: p for p in pecas if p['papel'] == 'PORTA'}
        self.assertIn('Porta curva do canto côncavo', portas)
        self.assertEqual(len(portas['Porta curva do canto côncavo']['vertices']), 36)
        self.assertIsNone(portas['Porta 1'].get('vertices'))


class PecasAvulsasNovasTest(unittest.TestCase):
    def test_tampo_concavo_tem_arco_de_600mm(self):
        pecas = pecas_mod.geometria('tampos_concavo')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(pecas[0]['box'], ((-600.0, -600.0, 0.0), (600.0, 300.0, 18.0)))
        # Pico do arco: 600 − √(600² − 300²) = 80,38 mm acima da borda interna.
        picos = [v[1] for v in pecas[0]['vertices'] if 0.0 < v[1] < 100.0]
        self.assertAlmostEqual(max(picos), 80.38, places=1)
        self.assertEqual(pecas[0]['material'], 'CHAPA')

    def test_tampo_concavo_rec_tem_ombros_retos(self):
        pecas = pecas_mod.geometria('tampos_concavo_rec')
        self.assertEqual(len(pecas), 1)
        pontos = {(round(v[0], 1), round(v[1], 1)) for v in pecas[0]['vertices']}
        self.assertIn((600.0, 0.0), pontos)
        self.assertIn((500.0, 0.0), pontos)
        self.assertIn((100.0, 0.0), pontos)
        picos = [v[1] for v in pecas[0]['vertices'] if 0.0 < v[1] < 100.0]
        self.assertAlmostEqual(max(picos), 34.31, places=1)

    def test_componentes_curvo_e_concavo_sao_faixas_em_arco(self):
        curvo = pecas_mod.geometria('componentes_curvo')[0]
        self.assertAlmostEqual(max(v[1] for v in curvo['vertices']), 80.0, places=1)
        self.assertEqual(curvo['box'][1][2], 100.0)
        self.assertEqual(curvo['espessura'], 18.0)
        concavo = pecas_mod.geometria('componentes_concavo')[0]
        self.assertAlmostEqual(min(v[1] for v in concavo['vertices']), -80.0, places=1)
        self.assertEqual(concavo['box'][1][2], 100.0)
        gav_curvo = pecas_mod.geometria('componentes_gav_curvo')[0]
        self.assertEqual(gav_curvo['box'][1][2], 300.0)
        gav_concavo = pecas_mod.geometria('componentes_gav_concavo')[0]
        self.assertEqual(gav_concavo['box'][1][2], 300.0)
        self.assertAlmostEqual(min(v[1] for v in gav_concavo['vertices']), -80.0, places=1)

    def test_componentes_pedra_metal_tem_material(self):
        linear = pecas_mod.geometria('componentes_linear_pedra_metal')[0]
        self.assertEqual(linear['box'], ((-1050.0, -18.0, 0.0), (1050.0, 0.0, 100.0)))
        self.assertEqual(linear['material'], 'PEDRA')
        self.assertEqual(pecas_mod.geometria('componentes_linear_pedra_metal',
                                             material='METAL')[0]['material'], 'METAL')
        lateral = pecas_mod.geometria('componentes_lateral_pedra_metal')[0]
        self.assertEqual(lateral['box'], ((-18.0, -2100.0, 0.0), (0.0, 0.0, 100.0)))
        self.assertEqual(lateral['material'], 'PEDRA')


if __name__ == '__main__':
    unittest.main()
