"""030, T007: itens e emblema da tela inicial, sem `bpy`."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap  # noqa: E402,F401

from caffmob_draw.onboarding import state, ui  # noqa: E402
from caffmob_draw.premium import policy  # noqa: E402


class TelaInicialTest(unittest.TestCase):
    def test_gratuito_tem_contribuir_bug_e_continuar(self):
        itens = ui.montar_itens(state.montar_estado())
        ids = [item.id for item in itens]
        self.assertEqual(ids[:3], ["contribuir", "bug", "premium"])
        self.assertIn("gratuito", ids)
        self.assertEqual(ids[-1], "continuar")

    def test_premium_mostra_emblema_e_mantem_contribuicao(self):
        itens = ui.montar_itens(state.montar_estado(premium=True, chave="CAFFDRAW-x"))
        ids = [item.id for item in itens]
        self.assertIn("premium", ids)
        self.assertNotIn("gratuito", ids)
        self.assertEqual(ui.emblema(state.montar_estado(premium=True)), "Premium")
        self.assertEqual(ui.resumo(state.montar_estado(premium=True)), "CAFFMob Draw · Premium")
        self.assertTrue(policy.pode_contribuir(state.montar_estado(premium=True)))

    def test_urls_apontam_para_o_mobi(self):
        self.assertTrue(state.url_contribuicao("https://mobi.caff.digital").startswith("https://mobi.caff.digital/draw"))
        self.assertTrue(state.url_bug("https://mobi.caff.digital").startswith("https://mobi.caff.digital/draw"))
