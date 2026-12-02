"""029 (T005; RN-13, RF-10): vistas de corte com a frontal fixa e zoom/pan próprios.

Contrato de `armario_v2/interacao.py`, puro: `vistas_ativas`, `definir_vistas`, `adicionar_vista`, `remover_vista`,
`alternar_vista`, `atalho_de_vista`, `zoom_da_vista`/`definir_zoom`, `pan_da_vista`/`definir_pan`,
`layout_em_grade(quantidade, largura, altura)` e `vista_no_ponto(rects, x, y)`.
"""

import types
import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.armario_v2 import interacao


def _sessao(**campos):
    base = dict(vistas_ativas=('FRONTAL',), zoom_por_vista={}, pan_por_vista={})
    base.update(campos)
    return types.SimpleNamespace(**base)


class VistasTest(unittest.TestCase):
    def test_frontal_entra_sempre(self):
        s = _sessao(vistas_ativas=())
        self.assertEqual(interacao.vistas_ativas(s), ('FRONTAL',))
        interacao.adicionar_vista(s, 'PLANTA')
        self.assertEqual(interacao.vistas_ativas(s), ('FRONTAL', 'PLANTA'))

    def test_frontal_nao_pode_ser_removida(self):
        s = _sessao(vistas_ativas=('FRONTAL', 'DIREITA'))
        self.assertEqual(interacao.remover_vista(s, 'FRONTAL'), ('FRONTAL', 'DIREITA'))
        self.assertEqual(interacao.remover_vista(s, 'DIREITA'), ('FRONTAL',))

    def test_atalho_split_e_frontal(self):
        s = _sessao()
        self.assertEqual(interacao.atalho_de_vista(s, 'SPLIT'), ('FRONTAL', 'DIREITA'))
        self.assertEqual(interacao.atalho_de_vista(s, 'FRONTAL'), ('FRONTAL',))

    def test_quatro_vistas_alternadas(self):
        s = _sessao()
        for vista in ('PLANTA', 'DIREITA', 'ESQUERDA'):
            interacao.alternar_vista(s, vista)
        self.assertEqual(interacao.vistas_ativas(s), ('FRONTAL', 'PLANTA', 'DIREITA', 'ESQUERDA'))
        interacao.alternar_vista(s, 'PLANTA')
        self.assertEqual(interacao.vistas_ativas(s), ('FRONTAL', 'DIREITA', 'ESQUERDA'))

    def test_zoom_e_pan_independentes_por_vista(self):
        s = _sessao()
        interacao.definir_zoom(s, 'FRONTAL', 2.0)
        interacao.definir_zoom(s, 'PLANTA', 0.5)
        interacao.definir_pan(s, 'FRONTAL', (10.0, -4.0))
        self.assertEqual(interacao.zoom_da_vista(s, 'FRONTAL'), 2.0)
        self.assertEqual(interacao.zoom_da_vista(s, 'PLANTA'), 0.5)
        self.assertEqual(interacao.zoom_da_vista(s, 'ESQUERDA'), 1.0)
        self.assertEqual(interacao.pan_da_vista(s, 'FRONTAL'), (10.0, -4.0))
        self.assertEqual(interacao.pan_da_vista(s, 'PLANTA'), (0.0, 0.0))

    def test_zoom_mantem_os_campos_antigos_em_sincronia(self):
        s = _sessao(zoom_frontal=1.0, zoom_lateral=1.0, pan_frontal=(0.0, 0.0), pan_lateral=(0.0, 0.0))
        interacao.definir_zoom(s, 'FRONTAL', 3.0)
        interacao.definir_zoom(s, 'DIREITA', 2.0)
        interacao.definir_pan(s, 'DIREITA', (5.0, 6.0))
        self.assertEqual(s.zoom_frontal, 3.0)
        self.assertEqual(s.zoom_lateral, 2.0)
        self.assertEqual(s.pan_lateral, (5.0, 6.0))


class LayoutTest(unittest.TestCase):
    def _caixas(self, quantidade, largura=800.0, altura=600.0):
        return interacao.layout_em_grade(quantidade, largura, altura)

    def test_uma_vista_ocupa_a_largura_visivel(self):
        (x0, y0, largura, altura), = self._caixas(1)
        self.assertEqual(x0, 18.0)
        self.assertAlmostEqual(x0 + largura, 800.0 - 18.0)
        self.assertGreater(altura, 0.0)

    def test_quatro_vistas_em_grade_sem_sobrepor(self):
        caixas = self._caixas(4)
        self.assertEqual(len(caixas), 4)
        for x0, y0, largura, altura in caixas:
            self.assertGreaterEqual(x0, 0.0)
            self.assertGreaterEqual(y0, 0.0)
            self.assertLessEqual(x0 + largura, 800.0)
            self.assertLessEqual(y0 + altura, 600.0)
        for indice, (ax0, ay0, aw, ah) in enumerate(caixas):
            for bx0, by0, bw, bh in caixas[indice + 1:]:
                sobrepoe = ax0 < bx0 + bw and bx0 < ax0 + aw and ay0 < by0 + bh and by0 < ay0 + ah
                self.assertFalse(sobrepoe, "vistas sobrepostas")

    def test_largura_util_pequena_nao_desenha(self):
        self.assertEqual(interacao.layout_em_grade(4, 20.0, 20.0), [])

    def test_vista_no_ponto(self):
        rects = [('FRONTAL', (0.0, 0.0, 100.0, 100.0)), ('PLANTA', (100.0, 0.0, 200.0, 100.0))]
        self.assertEqual(interacao.vista_no_ponto(rects, 50.0, 50.0), 'FRONTAL')
        self.assertEqual(interacao.vista_no_ponto(rects, 150.0, 50.0), 'PLANTA')
        self.assertIsNone(interacao.vista_no_ponto(rects, 300.0, 50.0))


if __name__ == '__main__':
    unittest.main()
