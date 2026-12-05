"""029 (T004; RN-03, RN-05, RN-07, RN-08, RN-09, RN-10): núcleo de edição das peças do armário.

Contrato de `armario_v2/vaos.py`, em milímetros e sem `bpy`:

- `mover(divisoes, spec, uid, delta)` — grade de 5 mm e parada no limite/vizinha;
- `redimensionar(divisoes, spec, uid, delta=0.0, valor=None)` — lado oposto ancorado;
- `trocar_eixo(divisoes, spec, uid)` — rotacionar 90° trocando o papel;
- `girar(divisoes, uid, spec)` — girar 90° trocando o papel, no mesmo vão;
- `fixar_largura(divisoes, spec, uid)` — fecha a folga;
- `duplicar(divisoes, uid, spec, distancia)` — cópia com folga livre.

Decisão 12 (2026-12-05): o giro PRESERVA a posição e a espessura — a peça nova fica centrada na linha do
centro da antiga, com a mesma espessura. A volta devolve o papel, a espessura e a linha do centro, não a
posição exata ao longo do eixo (a prateleira ocupa a largura inteira e não guarda onde a divisória estava).
"""

import unittest

import _bootstrap  # noqa: F401
import _fixtures_029 as fx
from caffmob_draw.armario_v2 import build, vaos


class MoverTest(unittest.TestCase):
    def test_deslocamento_cai_na_grade_de_5_mm(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0)]
        novas, movida, motivo = vaos.mover(divisoes, s, 'a', 12.0)
        self.assertEqual(motivo, '')
        self.assertEqual(movida.posicao, 310.0)
        self.assertEqual(novas[0].posicao, 310.0)
        fx.assert_na_grade(self, movida.posicao)

    def test_para_no_limite_do_vao(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 900.0)]
        _novas, movida, motivo = vaos.mover(divisoes, s, 'a', 200.0)
        self.assertEqual(motivo, '')
        self.assertEqual(movida.posicao, 970.0 - 15.0)

    def test_para_antes_da_peca_vizinha(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0), fx.divisoria('b', 600.0)]
        _novas, movida, _motivo = vaos.mover(divisoes, s, 'a', 1000.0)
        self.assertEqual(movida.posicao, 600.0 - 15.0)

    def test_peça_desconhecida_recusa(self):
        _novas, movida, motivo = vaos.mover([], fx.spec_armario(), 'nao-existe', 10.0)
        self.assertIsNone(movida)
        self.assertIn('não encontrada', motivo.lower())


class RedimensionarTest(unittest.TestCase):
    def test_cresce_com_o_lado_oposto_ancorado(self):
        s, divisoes = fx.armario_de_tres_niveis()
        alvo = divisoes[0]
        novas, nova, motivo = vaos.redimensionar(divisoes, s, alvo.uid, 13.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, alvo.posicao)          # ancorado
        self.assertEqual(nova.espessura, 30.0)                # 15 + 13, na grade
        self.assertEqual(novas[0].espessura, 30.0)

    def test_valor_absoluto_confirmado(self):
        s, divisoes = fx.armario_de_tres_niveis()
        _novas, nova, motivo = vaos.redimensionar(divisoes, s, 'nivel-1', valor=42.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.espessura, 40.0)

    def test_limitado_pelo_vao(self):
        s, divisoes = fx.armario_de_tres_niveis()
        _novas, nova, motivo = vaos.redimensionar(divisoes, s, 'nivel-1', valor=900.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.espessura, 1300.0 - 650.0)      # até a prateleira de cima

    def test_abaixo_da_espessura_minima_recusa(self):
        s, divisoes = fx.armario_de_tres_niveis()
        novas, nova, motivo = vaos.redimensionar(divisoes, s, 'nivel-1', valor=2.0)
        self.assertIsNone(nova)
        self.assertEqual(novas, divisoes)
        self.assertIn('mínima', motivo)


class TrocarEixoTest(unittest.TestCase):
    def test_prateleira_vira_divisoria_no_vao_do_centro(self):
        s, divisoes = fx.armario_de_tres_niveis()
        novas, girada, motivo = vaos.trocar_eixo(divisoes, s, 'nivel-1')
        self.assertEqual(motivo, '')
        self.assertEqual(girada.uid, 'nivel-1')               # é a mesma peça
        self.assertEqual(girada.eixo, vaos.VERTICAL)
        self.assertEqual(girada.vao, 's0')
        # Decisão 12: a espessura é a da peça (15,0), não a do papel de destino.
        self.assertEqual(girada.espessura, 15.0)
        fx.assert_na_grade(self, girada.posicao)
        self.assertAlmostEqual(girada.posicao + girada.espessura / 2.0, 970.0 / 2.0, delta=5.0)
        self.assertEqual(len(novas), 2)

    def test_divisoria_vira_prateleira(self):
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        divisoes = [fx.divisoria('a', 400.0)]
        _novas, girada, motivo = vaos.trocar_eixo(divisoes, s, 'a')
        self.assertEqual(motivo, '')
        self.assertEqual(girada.eixo, vaos.HORIZONTAL)
        # Decisão 12: a espessura é a da peça (15,0), não a do papel de destino.
        self.assertEqual(girada.espessura, 15.0)

    def test_espessura_decimal_preservada(self):
        """Decisão 12: a divisória de 15,5 mm vira prateleira de 15,5 mm (antes zerava para 15,0)."""
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        divisoes = [fx.divisoria('a', 300.0, espessura=15.5)]
        _novas, girada, motivo = vaos.trocar_eixo(divisoes, s, 'a')
        self.assertEqual(motivo, '')
        self.assertEqual(girada.eixo, vaos.HORIZONTAL)
        self.assertEqual(girada.espessura, 15.5)
        self.assertAlmostEqual(girada.posicao + girada.espessura / 2.0, 1970.0 / 2.0, delta=5.0)

    def test_ida_e_volta_mantem_a_espessura_decimal(self):
        """Decisão 12: rotacionar duas vezes devolve o papel e a espessura de 15,5 mm."""
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        divisoes = [fx.divisoria('a', 300.0, espessura=15.5)]
        novas, girada, motivo = vaos.trocar_eixo(divisoes, s, 'a')
        self.assertEqual(motivo, '')
        self.assertEqual(girada.espessura, 15.5)
        _novas, volta, motivo = vaos.trocar_eixo(novas, s, 'a')
        self.assertEqual(motivo, '')
        self.assertEqual(volta.eixo, vaos.VERTICAL)
        self.assertEqual(volta.espessura, 15.5)
        self.assertAlmostEqual(volta.posicao + volta.espessura / 2.0, 970.0 / 2.0, delta=5.0)

    def test_recusa_quando_o_vao_tem_subdivisoes_dependentes(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 400.0), fx.prateleira('p', 300.0, vao='s0.b')]
        novas, girada, motivo = vaos.trocar_eixo(divisoes, s, 'a')
        self.assertIsNone(girada)
        self.assertEqual(novas, divisoes)
        self.assertIn('subdivisões', motivo)

    def test_peça_desconhecida_recusa(self):
        _novas, girada, motivo = vaos.trocar_eixo([], fx.spec_armario(), 'sumiu')
        self.assertIsNone(girada)
        self.assertIn('não encontrada', motivo.lower())


class GirarTest(unittest.TestCase):
    """Decisão 12: o Girar (menu preto e janela) gira em torno do centro, com a mesma espessura."""

    def test_divisoria_vira_prateleira_no_meio_da_altura(self):
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        divisoes = [fx.divisoria('a', 300.0)]
        novas, nova, motivo = vaos.girar(divisoes, 'a', s)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.uid, 'a')                       # é a mesma peça
        self.assertEqual(nova.eixo, vaos.HORIZONTAL)
        self.assertEqual(nova.vao, 's0')                      # fica no mesmo vão
        self.assertEqual(nova.espessura, 15.0)
        self.assertEqual(nova.posicao, 980.0)                  # 1970/2 - 15/2, na grade
        self.assertAlmostEqual(nova.posicao + nova.espessura / 2.0, 1970.0 / 2.0, delta=5.0)
        self.assertEqual(len(novas), 1)

    def test_prateleira_vira_divisoria_no_meio_da_largura(self):
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        divisoes = [fx.prateleira('p', 650.0)]
        _novas, nova, motivo = vaos.girar(divisoes, 'p', s)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.eixo, vaos.VERTICAL)
        self.assertEqual(nova.espessura, 15.0)
        self.assertEqual(nova.posicao, 480.0)                  # 970/2 - 15/2, na grade
        self.assertAlmostEqual(nova.posicao + nova.espessura / 2.0, 970.0 / 2.0, delta=5.0)

    def test_espessura_decimal_preservada(self):
        """Decisão 12: a peça de 15,5 mm gira sem perder o decimal, nos dois sentidos."""
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        _novas, nova, motivo = vaos.girar([fx.divisoria('a', 300.0, espessura=15.5)], 'a', s)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.eixo, vaos.HORIZONTAL)
        self.assertEqual(nova.espessura, 15.5)
        self.assertAlmostEqual(nova.posicao + nova.espessura / 2.0, 1970.0 / 2.0, delta=5.0)
        _novas, nova, motivo = vaos.girar([fx.prateleira('p', 650.0, espessura=15.5)], 'p', s)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.eixo, vaos.VERTICAL)
        self.assertEqual(nova.espessura, 15.5)
        self.assertAlmostEqual(nova.posicao + nova.espessura / 2.0, 970.0 / 2.0, delta=5.0)

    def test_girar_duas_vezes_devolve_papel_espessura_e_linha_do_centro(self):
        """A volta não devolve a posição exata ao longo do eixo (a prateleira não guarda onde a divisória
        estava), mas devolve o papel, a espessura e a linha do centro — a peça termina centrada."""
        s = fx.spec_armario(largura=1000.0, altura=2000.0)
        divisoes = [fx.divisoria('a', 300.0, espessura=15.5)]
        novas, nova, motivo = vaos.girar(divisoes, 'a', s)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.eixo, vaos.HORIZONTAL)
        self.assertEqual(nova.espessura, 15.5)
        _novas, volta, motivo = vaos.girar(novas, 'a', s)
        self.assertEqual(motivo, '')
        self.assertEqual(volta.eixo, vaos.VERTICAL)
        self.assertEqual(volta.espessura, 15.5)
        self.assertAlmostEqual(volta.posicao + volta.espessura / 2.0, 970.0 / 2.0, delta=5.0)

    def test_peça_desconhecida_recusa(self):
        _novas, nova, motivo = vaos.girar([], 'sumiu', fx.spec_armario())
        self.assertIsNone(nova)
        self.assertIn('não encontrada', motivo.lower())


class FixarLarguraTest(unittest.TestCase):
    def test_prateleira_estica_ate_a_vizinha(self):
        s, divisoes = fx.armario_de_tres_niveis()
        _novas, nova, motivo = vaos.fixar_largura(divisoes, s, 'nivel-1')
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 650.0)
        self.assertEqual(nova.espessura, 1300.0 - 650.0)
        fx.assert_na_grade(self, nova.espessura)

    def test_divisoria_desloca_sem_mudar_a_espessura(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0), fx.divisoria('b', 600.0)]
        _novas, nova, motivo = vaos.fixar_largura(divisoes, s, 'a')
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 600.0 - 15.0)
        self.assertEqual(nova.espessura, 15.0)

    def test_divisoria_encostada_recusa(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 0.0), fx.divisoria('b', 600.0)]
        novas, nova, motivo = vaos.fixar_largura(divisoes, s, 'a')
        self.assertIsNone(nova)
        self.assertEqual(novas, divisoes)
        self.assertIn('encostada', motivo)

    def test_divisoria_na_parede_nao_engole_a_coluna_vizinha(self):
        """Achado da sessão gráfica: divisória em 0 renomeava a coluna vizinha e a prateleira sumia do armário."""
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 0.0), fx.prateleira('nivel', 650.0, vao='s0.b')]
        nomes = [peca['nome'] for peca in build.pecas(s, divisoes, [], [])]
        self.assertIn('Prateleira', nomes)

    def test_prateleira_ja_no_limite_recusa(self):
        s, divisoes = fx.armario_de_tres_niveis()
        # a prateleira de cima vai até o limite interno: 1970 - 1300 = 670
        acima, _peca, _motivo = vaos.redimensionar(divisoes, s, 'nivel-2', valor=670.0)
        _novas, nova, motivo = vaos.fixar_largura(acima, s, 'nivel-2')
        self.assertIsNone(nova)
        self.assertIn('encostada', motivo)


class DuplicarComDistanciaTest(unittest.TestCase):
    def test_nasce_com_a_distancia_pedida(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0)]
        novas, nova, motivo = vaos.duplicar(divisoes, 'a', s, distancia=250.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 300.0 + 15.0 + 250.0)
        self.assertEqual(len(novas), 2)
        fx.assert_na_grade(self, nova.posicao)

    def test_distancia_zero_encosta_na_original(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0)]
        _novas, nova, motivo = vaos.duplicar(divisoes, 'a', s, distancia=0.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 315.0)

    def test_distancia_cai_na_grade_de_5_mm(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0)]
        _novas, nova, motivo = vaos.duplicar(divisoes, 'a', s, distancia=12.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 325.0)

    def test_sem_folga_recusa(self):
        s = fx.spec_armario(largura=180.0)                   # vão interno de 150 mm
        divisoes = [fx.divisoria('a', 75.0)]
        novas, nova, motivo = vaos.duplicar(divisoes, 'a', s, distancia=0.0)
        self.assertIsNone(nova)
        self.assertEqual(novas, divisoes)
        self.assertIn('80', motivo)

    def test_sem_distancia_mantem_o_contrato_da_017(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 900.0)]
        _novas, nova, motivo = vaos.duplicar(divisoes, 'a', s)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 450.0)

    def test_segunda_copia_vai_para_a_esquerda_quando_a_direita_esta_ocupada(self):
        # Bug 043/005: a cópia nascia sempre à direita e, com a direita ocupada pela cópia anterior, o `_encaixar`
        # a prendia exatamente sobre a vizinha (GEO-002, peça travada). Com a esquerda livre, ela nasce à esquerda.
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0)]
        novas, primeira, motivo = vaos.duplicar(divisoes, 'a', s, distancia=0.0)
        self.assertEqual(motivo, '')
        self.assertEqual(primeira.posicao, 315.0)
        novas, segunda, motivo = vaos.duplicar(novas, 'a', s, distancia=0.0)
        self.assertEqual(motivo, '')
        self.assertEqual(segunda.posicao, 285.0)
        self.assertEqual(sorted(d.posicao for d in novas), [285.0, 300.0, 315.0])
        self.assertEqual(len({d.uid for d in novas}), 3)

    def test_terceira_copia_recusa_em_vez_de_sobrepor(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 300.0)]
        novas, _primeira, _motivo = vaos.duplicar(divisoes, 'a', s, distancia=0.0)
        novas, _segunda, _motivo = vaos.duplicar(novas, 'a', s, distancia=0.0)
        antes = list(novas)
        depois, terceira, motivo = vaos.duplicar(novas, 'a', s, distancia=0.0)
        self.assertIsNone(terceira)
        self.assertEqual(depois, antes)
        self.assertIn('80', motivo)

    def test_distancia_a_esquerda_respeita_a_folga_pedida(self):
        s = fx.spec_armario()
        divisoes = [fx.divisoria('a', 900.0)]
        _novas, nova, motivo = vaos.duplicar(divisoes, 'a', s, distancia=50.0)
        self.assertEqual(motivo, '')
        self.assertEqual(nova.posicao, 900.0 - 50.0 - 15.0)


if __name__ == '__main__':
    unittest.main()
