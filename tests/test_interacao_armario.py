"""Ensaios do núcleo de interação do editor de armário v2 (adendo RF-PY-01 a RF-PY-12).

Python puro, sem Blender: conferem o snap, o zoom, o maior vão livre, as distâncias até as vizinhas e o commit de uma
cota com margem — as contas que o mockup PySide6 fazia e que o editor nativo passou a usar.
"""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.armario_v2 import interacao
from caffmob_draw.armario_v2 import spec as spec_mod
from caffmob_draw.armario_v2 import vaos


def _divisao(uid, posicao, eixo=vaos.VERTICAL, espessura=15.0, vao='s0'):
    return vaos.Divisao(uid=uid, eixo=eixo, vao=vao, posicao=posicao, tipo=vaos.MOVEL, espessura=espessura)


class InteracaoBase(unittest.TestCase):
    def setUp(self):
        self.spec = spec_mod.Spec(largura=1000.0, altura=2400.0, profundidade=510.0,
                                  lateral_esq_ativa=True, lateral_dir_ativa=True,
                                  base_inf_ativa=True, base_sup_ativa=True)
        # Vão interno: 1000 - 15 - 15 = 970 mm de largura.
        self.largura = 970.0


class TestSnapEZoom(InteracaoBase):
    def test_snap_arredonda_para_cinco(self):
        # Feature 029 (RN-03): a grade de edição passou de 10 mm para 5 mm.
        self.assertEqual(interacao.snap(13.7), 15.0)
        self.assertEqual(interacao.snap(16.0), 15.0)
        self.assertEqual(interacao.snap(485.0), 485.0)
        self.assertEqual(interacao.snap(487.0, 0.0), 487.0)

    def test_zoom_tem_piso_e_teto(self):
        self.assertGreater(interacao.zoom_atual(1.0, 1), 1.0)
        self.assertLess(interacao.zoom_atual(1.0, -1), 1.0)
        self.assertEqual(interacao.zoom_atual(1.0, 80), interacao.ZOOM_MAX)
        self.assertEqual(interacao.zoom_atual(1.0, -80), interacao.ZOOM_MIN)

    def test_pan_respeita_limite(self):
        self.assertEqual(interacao.pan_atual(0.0, 25.0), 25.0)
        self.assertEqual(interacao.pan_atual(0.0, 10 * interacao.PAN_MAXIMO), interacao.PAN_MAXIMO)

    def test_aba_por_papel(self):
        self.assertEqual(interacao.aba_do_papel('DIVISORIA'), 'DIVISOES')
        self.assertEqual(interacao.aba_do_papel('PRATELEIRA'), 'DIVISOES')
        self.assertEqual(interacao.aba_do_papel('PORTA'), 'PORTAS')
        self.assertIsNone(interacao.aba_do_papel('INEXISTENTE'))
        self.assertIsNone(interacao.aba_do_papel(None))


class TestVaosLivres(InteracaoBase):
    def test_vao_vazio_usa_a_largura_inteira(self):
        posicao, tamanho = interacao.maior_vao_livre([], self.spec, 's0', vaos.VERTICAL, 15.0)
        self.assertEqual(tamanho, self.largura)
        self.assertEqual(posicao, interacao.snap(self.largura / 2.0 - 7.5))
        self.assertGreaterEqual(posicao, interacao.MARGEM)
        self.assertLessEqual(posicao + 15.0, self.largura - interacao.MARGEM)

    def test_maior_vao_e_o_lado_mais_largo(self):
        divisoes = [_divisao('d1', 300.0)]
        self.assertEqual(interacao.faixas_livres(divisoes, self.spec, 's0', vaos.VERTICAL),
                         [(0.0, 300.0), (315.0, 970.0)])
        posicao, tamanho = interacao.maior_vao_livre(divisoes, self.spec, 's0', vaos.VERTICAL, 15.0)
        self.assertEqual(tamanho, 655.0)
        self.assertGreater(posicao, 315.0)

    def test_vao_estreito_nao_recebe_peca(self):
        # Armário de 200 mm sem laterais: os vãos sobram com 60, 55 e 55 mm, abaixo de 2 x margem + espessura.
        estreito = spec_mod.Spec(largura=200.0)
        divisoes = [_divisao('d1', 60.0), _divisao('d2', 130.0)]
        self.assertIsNone(interacao.maior_vao_livre(divisoes, estreito, 's0', vaos.VERTICAL, 15.0))


class TestDistanciasECota(InteracaoBase):
    def setUp(self):
        super().setUp()
        self.divisoes = [_divisao('d1', 485.0)]

    def test_distancias_da_divisoria(self):
        self.assertEqual(interacao.distancias_adjacentes(self.divisoes, self.spec, 'd1'),
                         {'esq': 485.0, 'dir': 470.0})
        self.assertEqual(interacao.distancias_adjacentes(self.divisoes, self.spec, 'nao_existe'), {})

    def test_cota_move_a_peca(self):
        _novas, movida = interacao.posicao_com_distancia(self.divisoes, self.spec, 'd1', 'dir', 300.0)
        self.assertEqual(movida.posicao, 655.0)   # 970 - 300 - 15 = 655 mm, na grade de 5 mm
        novas, _movida = interacao.posicao_com_distancia(self.divisoes, self.spec, 'd1', 'esq', 200.0)
        self.assertEqual(next(d for d in novas if d.uid == 'd1').posicao, 200.0)

    def test_cota_respeita_a_margem(self):
        _novas, movida = interacao.posicao_com_distancia(self.divisoes, self.spec, 'd1', 'dir', 0.0)
        self.assertEqual(movida.posicao, self.largura - interacao.MARGEM - 15.0)
        novas, outra = interacao.posicao_com_distancia(self.divisoes, self.spec, 'd1', 'esq', 0.0)
        self.assertEqual(outra.posicao, interacao.MARGEM)
        self.assertEqual(next(d for d in novas if d.uid == 'd1').posicao, interacao.MARGEM)

    def test_cota_de_lado_invalido_falha(self):
        with self.assertRaises(ValueError):
            interacao.posicao_com_distancia(self.divisoes, self.spec, 'd1', 'acima', 100.0)
        with self.assertRaises(ValueError):
            interacao.posicao_com_distancia(self.divisoes, self.spec, 'nao_existe', 'esq', 100.0)

    def test_prateleira_usa_baixo_e_cima(self):
        prateleiras = [_divisao('p1', 1000.0, eixo=vaos.HORIZONTAL)]
        distancias = interacao.distancias_adjacentes(prateleiras, self.spec, 'p1')
        self.assertEqual(set(distancias), {'baixo', 'cima'})
        self.assertEqual(distancias['baixo'], 1000.0)
        self.assertEqual(interacao.lado_do_eixo(vaos.HORIZONTAL, primeiro=False), 'cima')

    def test_vizinha_limita_a_cota(self):
        divisoes = [_divisao('d1', 300.0), _divisao('d2', 700.0)]
        _novas, movida = interacao.posicao_com_distancia(divisoes, self.spec, 'd2', 'esq', 500.0)
        self.assertEqual(movida.posicao, 815.0)   # 315 do fim da vizinha + 500 mm, na grade de 5 mm
        _novas, apertada = interacao.posicao_com_distancia(divisoes, self.spec, 'd2', 'esq', 0.0)
        self.assertEqual(apertada.posicao, 315.0 + interacao.MARGEM)


if __name__ == '__main__':
    unittest.main()
