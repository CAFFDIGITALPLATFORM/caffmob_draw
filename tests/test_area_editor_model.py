"""Testes do modelo do Editor de AREA (item 1, V1): `caffmob_draw/walls2d/area_editor/model.py`.

A região do vídeo (parede 4850 x 2600, deslocamento 100): retângulo inicial, dados da aresta
(Corda, Ângulo Absoluto, Ângulo Relativo, Arco/Flecha/Raio, Área), mover vértice/aresta preso na
face, recriar retângulo, JSON de ida e volta.
"""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.walls2d.area_editor import model as m


class RegiaoTest(unittest.TestCase):
    def test_retangulo_inicial_do_video(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        self.assertEqual(regiao.pontos, [(100.0, 100.0), (4750.0, 100.0),
                                         (4750.0, 2500.0), (100.0, 2500.0)])
        self.assertAlmostEqual(regiao.area_m2(), 4.65 * 2.4, places=4)

    def test_dados_da_aresta_do_video(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        dados = regiao.dados_aresta(1)          # aresta direita, vertical, 2400 mm
        self.assertAlmostEqual(dados['corda_mm'], 2400.0)
        self.assertAlmostEqual(dados['angulo_absoluto'], 90.0)
        self.assertAlmostEqual(dados['angulo_relativo'], 90.0)
        self.assertEqual(dados['angulo_arco'], 0.0)
        self.assertEqual(dados['flecha_mm'], 0.0)
        self.assertEqual(dados['raio_mm'], 0.0)
        dados0 = regiao.dados_aresta(0)         # aresta de baixo, horizontal, 4650 mm
        self.assertAlmostEqual(dados0['corda_mm'], 4650.0)
        self.assertAlmostEqual(dados0['angulo_absoluto'], 0.0)
        self.assertAlmostEqual(dados0['angulo_relativo'], 90.0)

    def test_area_do_video(self):
        # O REGIÃO do vídeo termina com 4,14 m² depois dos arrastes; o retângulo inicial tem 11,16 m².
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        self.assertAlmostEqual(regiao.area_m2(), 11.16, places=2)
        regiao.pontos = [(700.0, 1400.0), (3600.0, 1400.0), (3600.0, 2500.0), (700.0, 2500.0)]
        self.assertAlmostEqual(regiao.area_m2(), 2.9 * 1.1, places=4)

    def test_mover_vertice_fica_preso_na_face(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        aplicado = regiao.mover_vertice(0, (-50.0, 3000.0))
        self.assertEqual(aplicado, (0.0, 2600.0))
        self.assertEqual(regiao.pontos[0], (0.0, 2600.0))
        aplicado = regiao.mover_vertice(2, (2400.0, 1300.0))
        self.assertEqual(aplicado, (2400.0, 1300.0))

    def test_mover_aresta_anda_os_dois_vertices(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        regiao.mover_aresta(0, (0.0, 500.0))   # aresta de baixo sobe 500
        self.assertEqual(regiao.pontos[0], (100.0, 600.0))
        self.assertEqual(regiao.pontos[1], (4750.0, 600.0))
        self.assertEqual(regiao.pontos[2], (4750.0, 2500.0))

    def test_base_trapezio_com_topo_inclinado(self):
        base = m.base_pontos(4850.0, 2600.0, 2000.0)
        self.assertEqual(base, [(0.0, 0.0), (4850.0, 0.0), (4850.0, 2000.0), (0.0, 2600.0)])
        self.assertAlmostEqual(m.altura_topo_em(0.0, 4850.0, 2600.0, 2000.0), 2600.0)
        self.assertAlmostEqual(m.altura_topo_em(4850.0, 4850.0, 2600.0, 2000.0), 2000.0)
        self.assertAlmostEqual(m.altura_topo_em(2425.0, 4850.0, 2600.0, 2000.0), 2300.0)
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2000.0)
        self.assertTrue(regiao.dentro_da_base((100.0, 100.0)))
        self.assertFalse(regiao.dentro_da_base((4800.0, 2500.0)))   # acima do topo inclinado
        self.assertEqual(regiao.limitar((4800.0, 2500.0)), (4800.0, m.altura_topo_em(
            4800.0, 4850.0, 2600.0, 2000.0)))

    def test_recriar_retangulo_com_outro_deslocamento(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        regiao.mover_vertice(0, (500.0, 500.0))
        regiao.recriar_retangulo(200.0)
        self.assertEqual(regiao.pontos, [(200.0, 200.0), (4650.0, 200.0),
                                         (4650.0, 2400.0), (200.0, 2400.0)])
        self.assertEqual(regiao.deslocamento_mm, 200.0)

    def test_validar_recusa_regiao_miuda_e_fora_da_face(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        ok, _motivo = regiao.validar()
        self.assertTrue(ok)
        regiao.pontos = [(100.0, 100.0), (110.0, 100.0), (110.0, 110.0), (100.0, 110.0)]
        ok, motivo = regiao.validar()
        self.assertFalse(ok)
        self.assertIn("pequena", motivo)
        regiao.pontos = [(100.0, 100.0), (4750.0, 100.0), (4750.0, 2500.0), (100.0, 3000.0)]
        ok, motivo = regiao.validar()
        self.assertFalse(ok)
        self.assertIn("face", motivo)

    def test_json_ida_e_volta(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        regiao.mover_vertice(1, (4000.0, 300.0))
        texto = regiao.para_json()
        outra = m.Regiao.de_json(texto, 4850.0, 2600.0, 2600.0)
        self.assertIsNotNone(outra)
        self.assertEqual(outra.pontos, regiao.pontos)
        self.assertAlmostEqual(outra.area_m2(), regiao.area_m2(), places=4)
        self.assertIsNone(m.Regiao.de_json("não é json", 4850.0, 2600.0, 2600.0))
        self.assertIsNone(m.Regiao.de_json('{"pontos": [[0, 0], [1, 1]]}', 4850.0, 2600.0, 2600.0))

    def test_bbox_e_o_xy_do_painel_forma_base(self):
        regiao = m.Regiao.inicial(4850.0, 2600.0, 2600.0)
        self.assertEqual(regiao.bbox(), (100.0, 2500.0))


if __name__ == '__main__':
    unittest.main()
