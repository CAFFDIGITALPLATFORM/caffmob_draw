"""Parser de unidade do afastamento e matemática do grudar na parede (teste puro, sem `bpy`)."""

import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.move_over import aereo


class ParseDistanciaTest(unittest.TestCase):
    def test_sem_unidade_vale_mm(self):
        self.assertAlmostEqual(aereo.parse_distancia("50"), 0.05)

    def test_mm_explicito(self):
        self.assertAlmostEqual(aereo.parse_distancia("50 mm"), 0.05)
        self.assertAlmostEqual(aereo.parse_distancia("50mm"), 0.05)

    def test_cm(self):
        self.assertAlmostEqual(aereo.parse_distancia("5 cm"), 0.05)

    def test_m_com_virgula_e_com_ponto(self):
        self.assertAlmostEqual(aereo.parse_distancia("0,05 m"), 0.05)
        self.assertAlmostEqual(aereo.parse_distancia("0.05 m"), 0.05)

    def test_dm(self):
        self.assertAlmostEqual(aereo.parse_distancia("0,5 dm"), 0.05)

    def test_zero_grudado(self):
        self.assertAlmostEqual(aereo.parse_distancia("0"), 0.0)

    def test_invalidos(self):
        for texto in ("", "abc", "50 polegadas", "-5 mm", "5 5 mm", "50 mm 20", None):
            self.assertIsNone(aereo.parse_distancia(texto), texto)


class GrudarNaParedeTest(unittest.TestCase):
    def test_centro_sob_o_mouse(self):
        colocacao, cotas = aereo.grudar_na_parede((2.0, 0.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                  0.6, 0.8, 1.4, 0.0, [], 2.5)
        self.assertAlmostEqual(colocacao.x0, 1.7)
        self.assertAlmostEqual(colocacao.back_y, 0.0)
        self.assertAlmostEqual(cotas.anterior, 1.7)
        self.assertAlmostEqual(cotas.posterior, 5.0 - 2.3)
        self.assertAlmostEqual(cotas.inferior, 1.4)
        self.assertAlmostEqual(cotas.superior, 2.5 - 2.2)

    def test_longe_da_parede_nao_gruda(self):
        self.assertIsNone(aereo.grudar_na_parede((2.0, 1.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                 0.6, 0.8, 1.4, 0.0, [], 2.5))

    def test_trava_no_obstaculo(self):
        # Porta em [2.0, 2.8]; arrastar do x0 0.7 para o centro 3.0 para na porta (x0 1.4).
        colocacao, _cotas = aereo.grudar_na_parede((3.0, 0.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                   0.6, 0.8, 1.4, 0.0, [(2.0, 2.8, 0.0, 2.1)],
                                                   2.5, x0_atual=0.7)
        self.assertAlmostEqual(colocacao.x0, 1.4)

    def test_teleporte_sobre_obstaculo_desliza_para_o_lado_livre(self):
        # Chegada no meio da porta, sem posição atual: desliza para a esquerda dela.
        colocacao, _cotas = aereo.grudar_na_parede((2.3, 0.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                   0.6, 0.8, 1.4, 0.0, [(2.0, 2.8, 0.0, 2.1)],
                                                   2.5)
        self.assertAlmostEqual(colocacao.x0, 1.4)

    def test_obstaculo_fora_da_faixa_de_altura_nao_trava(self):
        # Janela baixa [2.0, 2.8] x [0.0, 0.9]; o aéreo a 1,4 m passa por cima.
        colocacao, _cotas = aereo.grudar_na_parede((3.0, 0.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                   0.6, 0.8, 1.4, 0.0, [(2.0, 2.8, 0.0, 0.9)],
                                                   2.5, x0_atual=0.7)
        self.assertAlmostEqual(colocacao.x0, 2.7)

    def test_prende_no_fim_da_parede(self):
        colocacao, _cotas = aereo.grudar_na_parede((4.9, 0.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                   0.6, 0.8, 1.4, 0.0, [], 2.5, x0_atual=0.7)
        self.assertAlmostEqual(colocacao.x0, 4.4)

    def test_afastamento_vira_back_y(self):
        colocacao, _cotas = aereo.grudar_na_parede((2.0, 0.0), (0.0, 0.0), (1.0, 0.0), 5.0,
                                                   0.6, 0.8, 1.4, 0.05, [], 2.5)
        self.assertAlmostEqual(colocacao.back_y, -0.05)


if __name__ == "__main__":
    unittest.main()
