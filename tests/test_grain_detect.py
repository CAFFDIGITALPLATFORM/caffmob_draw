"""Detecção automática da direção do veio numa imagem (Seção 2, 2026-12-09 15:43 -03)."""

import unittest

import numpy as np

import _bootstrap  # noqa: F401
from caffmob_draw.texture_library import grain_detect as gd


def _listras(direcao, tamanho=256, periodo=16):
    """Amostra sintética com listras: 'V' varia ao longo de X, 'H' ao longo de Y."""
    eixo = np.arange(tamanho, dtype=np.float64)
    onda = 128.0 + 100.0 * np.sin(2.0 * np.pi * eixo / periodo)
    if direcao == 'V':
        return np.tile(onda, (tamanho, 1))
    return np.tile(onda[:, None], (1, tamanho))


class GrainDetectTest(unittest.TestCase):
    def test_listras_verticais_sao_v(self):
        direcao, confianca = gd.detectar_direcao(_listras('V'))
        self.assertEqual(direcao, 'V')
        self.assertGreater(confianca, 0.9)

    def test_listras_horizontais_sao_h(self):
        direcao, confianca = gd.detectar_direcao(_listras('H'))
        self.assertEqual(direcao, 'H')
        self.assertGreater(confianca, 0.9)

    def test_liso_e_ruido_nao_tem_direcao(self):
        direcao, _confianca = gd.detectar_direcao(np.full((128, 128), 128.0))
        self.assertIsNone(direcao)
        rng = np.random.default_rng(7)
        direcao, confianca = gd.detectar_direcao(rng.uniform(0, 255, (128, 128)))
        self.assertIsNone(direcao)
        self.assertLess(confianca, 0.5)

    def test_rgb_usa_a_luminancia(self):
        amostra = np.repeat(_listras('V')[:, :, None], 3, axis=2)
        direcao, _confianca = gd.detectar_direcao(amostra)
        self.assertEqual(direcao, 'V')

    def test_normalizar_vertical_vira_horizontal(self):
        # Importar textura vertical normaliza para 0°: a amostra girada lê 'H'.
        amostra, detectado = gd.normalizar_para_horizontal(_listras('V'))
        self.assertEqual(detectado, 'V')
        direcao, _confianca = gd.detectar_direcao(amostra)
        self.assertEqual(direcao, 'H')

    def test_normalizar_horizontal_nao_mexe(self):
        amostra, detectado = gd.normalizar_para_horizontal(_listras('H'))
        self.assertEqual(detectado, 'H')
        self.assertEqual(amostra.shape, (256, 256))

    def test_amostra_pequena_nao_quebra(self):
        direcao, confianca = gd.detectar_direcao(np.zeros((2, 2)))
        self.assertIsNone(direcao)
        self.assertEqual(confianca, 0.0)


if __name__ == '__main__':
    unittest.main()
