"""129: geometria do menu persistente e da caixa de sessão da conta (puros)."""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.library_panel import layout_core
from caffmob_draw.ui import menu_contexto_core as core


class MenuPersistenteTest(unittest.TestCase):
    def test_minimizado_e_aumentado_no_mesmo_canto(self):
        limites = (0.0, 1600.0, 0.0, 900.0)
        minimizado = core.retangulo_painel(limites, 1.0, minimizado=True)
        aumentado = core.retangulo_painel(limites, 1.0, minimizado=False)
        self.assertEqual(minimizado[0] + minimizado[2], aumentado[0] + aumentado[2])
        self.assertEqual(minimizado[1] + minimizado[3], aumentado[1] + aumentado[3])
        self.assertLess(minimizado[2], aumentado[2])
        self.assertLess(minimizado[3], aumentado[3])
        self.assertEqual(aumentado[0] + aumentado[2], 1600.0 - core.MARGEM)
        self.assertEqual(aumentado[1] + aumentado[3], 900.0 - core.MARGEM)

    def test_partes_e_abas(self):
        painel = core.retangulo_painel((0.0, 1280.0, 0.0, 800.0), 1.0, minimizado=False)
        partes = core.partes_painel(painel, 1.0, minimizado=False)
        self.assertGreater(partes['corpo'][3], 0)
        self.assertEqual(partes['cabecalho'][1] + partes['cabecalho'][3], painel[1] + painel[3])
        abas = core.retangulos_abas(partes['abas'], ('ESTRUTURA', 'TEXTURA', 'VEIO'), 1.0)
        self.assertEqual([chave for chave, _rect in abas], ['ESTRUTURA', 'TEXTURA', 'VEIO'])
        self.assertTrue(all(core.dentro(rect[0] + 1, rect[1] + 1, partes['abas']) for _c, rect in abas))

    def test_rolagem_limitada(self):
        self.assertEqual(core.limitar_rolagem(-10, 500, 200), 0)
        self.assertEqual(core.limitar_rolagem(999, 500, 200), 300)
        self.assertEqual(core.limitar_rolagem(50, 100, 200), 0)


class CaixaContaTest(unittest.TestCase):
    def _layout(self):
        tabs = [('BLOCKS', 'Blocos'), ('TEXTURES', 'Texturas')]
        return layout_core.max_layout((0.0, 0.0, 1200.0, 760.0), 1.0, lambda texto: len(texto) * 7.0,
                                      tabs, 'Leonardo', footer=False)

    def test_caixa_logado_tem_sair_dentro_e_nao_no_chip(self):
        lay = self._layout()
        caixa = layout_core.account_box_layout(lay, 1.0, signed_in=True)
        self.assertIsNotNone(caixa.logout)
        self.assertIsNone(caixa.login)
        centro_sair = (caixa.logout[0] + caixa.logout[2] / 2, caixa.logout[1] + caixa.logout[3] / 2)
        self.assertEqual(layout_core.hit_account_box(caixa, *centro_sair), 'ACCOUNT_LOGOUT')
        centro_chip = (lay.account[0] + lay.account[2] / 2, lay.account[1] + lay.account[3] / 2)
        self.assertIsNone(layout_core.hit_account_box(caixa, *centro_chip))

    def test_caixa_deslogado_tem_entrar_e_sem_sair(self):
        caixa = layout_core.account_box_layout(self._layout(), 1.0, signed_in=False)
        self.assertIsNotNone(caixa.login)
        self.assertIsNone(caixa.logout)
        centro = (caixa.login[0] + caixa.login[2] / 2, caixa.login[1] + caixa.login[3] / 2)
        self.assertEqual(layout_core.hit_account_box(caixa, *centro), 'ACCOUNT_LOGIN')

    def test_caixa_dentro_da_biblioteca(self):
        lay = self._layout()
        caixa = layout_core.account_box_layout(lay, 1.0, signed_in=True)
        x, y, w, h = caixa.box
        self.assertGreaterEqual(x, lay.rect[0])
        self.assertGreaterEqual(y, lay.rect[1])
        self.assertLessEqual(x + w, lay.rect[0] + lay.rect[2])
        self.assertLessEqual(y + h, lay.rect[1] + lay.rect[3])


if __name__ == '__main__':
    unittest.main()
