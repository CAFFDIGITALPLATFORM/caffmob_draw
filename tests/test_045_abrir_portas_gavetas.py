"""045 — Abrir Portas e Gavetas sem acumular: o toque alterna fechado/aberto no ângulo certo.

Teste puro, sem `bpy`: o contrato de `inspection/fronts.py` que o bug 7 quebrou — o valor de "aberta" sem ângulo
pedido é o ângulo configurado da frente (o teto da dobradiça), e a conversão graus → fração trava em [0, 1].
Antes, o adaptador do armário v2 passava graus para `anim.definir` como se fossem fração (`1.0 if value >= 0.5`),
então qualquer valor acima de 0,5° já contava como "abrir" e a porta só acumulava abertura a cada toque.
"""

import unittest
from types import SimpleNamespace

import _bootstrap  # noqa: F401

from caffmob_draw.inspection import fronts, pivot_math


def _frente(kind, maximo=None):
    """Frente com o teto `maximo` (graus nas articuladas), sem tocar na cena."""
    class Frente(fronts.Front):
        @property
        def max_value(self):
            return maximo if maximo is not None else super().max_value

        def get(self):
            return self._valor

        def apply(self, value):
            self._valor = value

        def commit(self, value):
            self.apply(value)

        def hinge_frame(self):
            return None, None, None

    frente = Frente(kind, SimpleNamespace(name='Módulo'), SimpleNamespace(name='Peça'), 'TESTE:Peça')
    frente._valor = 0.0
    return frente


class AbrirPortasGavetasTest(unittest.TestCase):
    def test_toque_abre_ate_o_angulo_configurado(self):
        porta = _frente(fronts.DOOR, 110.0)
        self.assertEqual(porta.open_value(), 110.0)
        self.assertEqual(porta.open_value(90.0), 90.0)
        self.assertEqual(porta.open_value(45.0), 45.0)

    def test_toque_nunca_passa_do_teto_da_dobradica(self):
        porta = _frente(fronts.DOOR, 110.0)
        self.assertEqual(porta.open_value(180.0), 110.0)
        self.assertEqual(porta.open_value(200.0), 110.0)

    def test_gaveta_abre_no_curso_total(self):
        gaveta = _frente(fronts.DRAWER)
        self.assertEqual(gaveta.open_value(), 1.0)
        self.assertEqual(gaveta.open_value(90.0), 1.0)

    def test_graus_para_fracao_trava_em_zero_e_um(self):
        porta = _frente(fronts.DOOR, 110.0)
        self.assertEqual(porta.to_fraction(110.0), 1.0)
        self.assertEqual(porta.to_fraction(55.0), 0.5)
        self.assertEqual(porta.to_fraction(0.0), 0.0)
        self.assertEqual(porta.to_fraction(220.0), 1.0)
        self.assertEqual(porta.to_fraction(-10.0), 0.0)

    def test_fracao_da_gaveta_trava_em_zero_e_um(self):
        gaveta = _frente(fronts.DRAWER)
        self.assertEqual(gaveta.to_fraction(0.7), 0.7)
        self.assertEqual(gaveta.to_fraction(1.5), 1.0)
        self.assertEqual(gaveta.to_fraction(-0.2), 0.0)

    def test_meio_grau_nao_conta_como_aberta(self):
        # A regressão do bug: 0,5° virava fração 1,0 ("abrir") no adaptador antigo.
        porta = _frente(fronts.DOOR, 110.0)
        self.assertLess(porta.to_fraction(0.5), 0.01)
        self.assertGreater(porta.to_fraction(55.0), 0.49)

    def test_clamp_da_fracao(self):
        self.assertEqual(pivot_math.clamp_fraction(1.5), 1.0)
        self.assertEqual(pivot_math.clamp_fraction(-0.5), 0.0)
        self.assertEqual(pivot_math.clamp_fraction(0.3), 0.3)

    def test_aberta_quando_o_valor_passa_da_metade(self):
        porta = _frente(fronts.DOOR, 110.0)
        porta._valor = 0.0
        self.assertFalse(porta.is_open())
        porta._valor = 110.0
        self.assertTrue(porta.is_open())
        gaveta = _frente(fronts.DRAWER)
        gaveta._valor = 0.0
        self.assertFalse(gaveta.is_open())
        gaveta._valor = 1.0
        self.assertTrue(gaveta.is_open())


if __name__ == '__main__':
    unittest.main()
