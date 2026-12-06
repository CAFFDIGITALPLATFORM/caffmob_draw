"""Transferência de portal para parede plana (teste puro, sem `bpy`).

Convenção do addon (operators/walls.py): End Height 0 == parede plana — a
parede segue a altura. A `transfer_core.destination` lia o 0 como altura
literal do fim da parede e recusava a transferência de qualquer porta alta
("A região é mais alta que a parede") numa parede plana criada pelo addon.
Só uma End Height diferente de zero é inclinação de verdade.
"""

import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.openings import transfer_core

INICIO = (0.0, 0.0, 0.0)
FIM = (4.0, 0.0, 0.0)


class ParedePlanaTest(unittest.TestCase):
    def test_parede_plana_aceita_porta_alta_no_meio(self):
        # Parede de 4 m, altura 2,6 m, End Height 0 (plana); porta de 2,1 m a 2 m do início.
        fit = transfer_core.destination(INICIO, FIM, 2.6, 0.9, 2.1,
                                        reference="START", distance=2000.0, end_height=0.0)
        self.assertTrue(fit.ok, fit.reason)
        self.assertAlmostEqual(fit.x, 2.0)
        self.assertAlmostEqual(fit.height, 2.1)

    def test_parede_plana_aceita_porta_alta_no_fim(self):
        fit = transfer_core.destination(INICIO, FIM, 2.6, 0.9, 2.1,
                                        reference="START", distance=3000.0, end_height=0.0)
        self.assertTrue(fit.ok, fit.reason)

    def test_sem_end_height_tambem_e_plana(self):
        fit = transfer_core.destination(INICIO, FIM, 2.6, 0.9, 2.1,
                                        reference="START", distance=2000.0, end_height=None)
        self.assertTrue(fit.ok, fit.reason)


class ParedeInclinadaTest(unittest.TestCase):
    def test_inclinacao_de_verdade_recusa_porta_alta_no_fim_baixo(self):
        # End Height 1,8 m: no fim da parede o teto é 1,82 m — a porta de 2,1 m não cabe.
        fit = transfer_core.destination(INICIO, FIM, 2.6, 0.9, 2.1,
                                        reference="START", distance=3000.0, end_height=1.8)
        self.assertFalse(fit.ok)
        self.assertEqual(fit.reason, "TOO_TALL")

    def test_inclinacao_de_verdade_aceita_porta_baixa_no_fim_baixo(self):
        fit = transfer_core.destination(INICIO, FIM, 2.6, 0.9, 1.5,
                                        reference="START", distance=3000.0, end_height=1.8)
        self.assertTrue(fit.ok, fit.reason)


if __name__ == "__main__":
    unittest.main()
