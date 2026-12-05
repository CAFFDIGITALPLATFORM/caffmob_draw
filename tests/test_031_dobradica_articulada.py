"""031 — Dobradiça articulada procedural em 3 partes (opção 2, decisão do Leonardo 2026-12-05).

Teste puro, sem `bpy`: as entradas do catálogo sem malha (RETA_95, RETA_155 e a genérica) geram cada
dobradiça em 3 partes — placa parada na lateral, copo girando com a folha e braço entre os dois pinos —
com as medidas verificadas do Blum CLIP top BLUMOTION 110° (caneco Ø34,5, placa 57×22×3,2 mm). Os pinos
são ESTIMADOS a partir da geometria medida (a malha fundida do Blum não permitiu medi-los) e a variação
da distância entre eles ao abrir é calculada aqui analiticamente, a partir do pivô da folha.
"""

import math
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.armario_v2 import dobradica

CAIXA_PORTA = ((0.0, -500.0, 0.0), (500.0, -485.0, 900.0))


def _girar(ponto, pivo, graus):
    """Ponto (x, y) girado de `graus` em torno do pivô (x, y)."""
    rad = math.radians(graus)
    dx, dy = ponto[0] - pivo[0], ponto[1] - pivo[1]
    return (pivo[0] + dx * math.cos(rad) - dy * math.sin(rad),
            pivo[1] + dx * math.sin(rad) + dy * math.cos(rad))


class ArticuladaProceduralTest(unittest.TestCase):
    def test_tres_partes_por_dobradica_com_codigos_e_nomes(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        self.assertEqual(len(itens), 6)
        for numero in (1, 2):
            placa, copo, braco = itens[(numero - 1) * 3:(numero - 1) * 3 + 3]
            self.assertEqual(placa['nome'], f"Placa da dobradiça {numero} da porta 1")
            self.assertEqual(copo['nome'], f"Copo da dobradiça {numero} da porta 1")
            self.assertEqual(braco['nome'], f"Braço da dobradiça {numero} da porta 1")
            self.assertEqual(placa['ferragem'], dobradica.DOBRADICA_PLACA)
            self.assertEqual(copo['ferragem'], dobradica.DOBRADICA_COPO)
            self.assertEqual(braco['ferragem'], dobradica.DOBRADICA_BRACO)

    def test_placa_imovel_copo_e_braco_giram_95(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        placa, copo, braco = itens[0], itens[1], itens[2]
        self.assertFalse(placa['movel'])
        self.assertEqual(placa['curso'], 0.0)
        self.assertTrue(copo['movel'])
        self.assertEqual(copo['curso'], 95.0)
        self.assertTrue(braco['movel'])
        self.assertEqual(braco['curso'], 95.0)
        self.assertEqual(placa['eixo'], 'GIRO')
        self.assertEqual(copo['eixo'], 'GIRO')
        self.assertEqual(braco['eixo'], 'GIRO')

    def test_medidas_verificadas_do_blum(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        placa, copo, braco = itens[0], itens[1], itens[2]
        # Placa 57×22×3,2 mm.
        self.assertAlmostEqual(placa['box'][1][0] - placa['box'][0][0], 3.2, places=2)
        self.assertAlmostEqual(placa['box'][1][1] - placa['box'][0][1], 22.0, places=2)
        self.assertAlmostEqual(placa['box'][1][2] - placa['box'][0][2], 57.0, places=2)
        # Copo Ø34,5 mm × 12,7 mm de profundidade, boca na face da folha voltada para dentro (y1).
        self.assertAlmostEqual(copo['box'][1][0] - copo['box'][0][0], 34.5, places=2)
        self.assertAlmostEqual(copo['box'][1][1] - copo['box'][0][1], 12.7, places=2)
        self.assertAlmostEqual(copo['box'][1][2] - copo['box'][0][2], 34.5, places=2)
        self.assertAlmostEqual(copo['box'][1][1], -485.0, places=2)
        # Braço 9,25×16,76 mm, do fundo do copo ao pino da placa (80,73 − 12,7 + 12,7 = 69,73 mm).
        self.assertAlmostEqual(braco['box'][1][0] - braco['box'][0][0], 9.25, places=2)
        self.assertAlmostEqual(braco['box'][1][1] - braco['box'][0][1], 69.73, places=2)
        self.assertAlmostEqual(braco['box'][1][2] - braco['box'][0][2], 16.76, places=2)

    def test_pinos_estimados(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        braco = itens[2]
        pino_copo, pino_placa = braco['pinos']
        # Pino do copo: 5,25 mm da borda da folha (22,5 − 17,25), na boca do copo, a meia altura.
        self.assertAlmostEqual(pino_copo, (5.25, -485.0, 100.0), places=2)
        # Pino da placa: no centro da placa.
        self.assertAlmostEqual(pino_placa, (1.6, -427.97, 100.0), places=2)
        # Só o braço carrega os pinos.
        self.assertIsNone(itens[0]['pinos'])
        self.assertIsNone(itens[1]['pinos'])

    def test_distancia_entre_pinos_varia_ao_abrir(self):
        # O pivô da folha fica na face da frente dela (x0, y0) e o pino do copo gira num círculo de ~16 mm
        # em torno dele: a distância entre os pinos varia de 57,15 mm fechada a 79,6 mm a 95° no pior
        # sentido (ESQUERDA/FORA, −95°) e 70,2 mm no outro (+95°). O braço rígido (69,73 mm, até o fundo
        # do copo) cobre a distância até ~45° e fica no máximo ~9,9 mm aquém do pino a 95° — o erro
        # documentado da junta do copo (nível 2 do desenho).
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        pino_copo, pino_placa = itens[2]['pinos']
        comprimento_braco = itens[2]['box'][1][1] - itens[2]['box'][0][1]
        pivo = (CAIXA_PORTA[0][0], CAIXA_PORTA[0][1])
        fechada = math.dist(pino_copo[:2], pino_placa[:2])
        self.assertAlmostEqual(fechada, 57.15, places=2)
        for graus, esperado in ((-95.0, 79.62), (95.0, 70.20), (-47.5, 67.04)):
            girado = _girar(pino_copo[:2], pivo, graus)
            self.assertAlmostEqual(math.dist(girado, pino_placa[:2]), esperado, places=2)
        self.assertGreater(comprimento_braco, fechada)
        self.assertLess(math.dist(_girar(pino_copo[:2], pivo, -95.0), pino_placa[:2]) - comprimento_braco,
                        10.0)
        # A meio curso o braço passa do pino, mas a ponta continua dentro do copo (12,7 mm de fundo).
        self.assertLess(comprimento_braco
                        - math.dist(_girar(pino_copo[:2], pivo, -47.5), pino_placa[:2]), 12.7)

    def test_direita_espelha_em_x(self):
        esquerda = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        direita = dobradica.pecas(CAIXA_PORTA, 'DIREITA', 1, tipo='RETA', angulo=155)
        self.assertEqual(len(direita), 6)
        pino_copo_esq = esquerda[2]['pinos'][0]
        pino_copo_dir = direita[2]['pinos'][0]
        self.assertAlmostEqual(pino_copo_dir[0], 500.0 - pino_copo_esq[0], places=2)
        self.assertAlmostEqual(pino_copo_dir[1], pino_copo_esq[1], places=2)

    def test_folha_estreita_nao_cabe(self):
        estreita = ((0.0, -500.0, 0.0), (39.0, -485.0, 900.0))
        self.assertEqual(dobradica.pecas(estreita, 'ESQUERDA', 1, tipo='RETA', angulo=155), [])

    def test_envelope_cobre_as_tres_partes(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        for item in itens:
            envelope = item['conjunto']
            self.assertLessEqual(envelope[0][0], item['box'][0][0])
            self.assertGreaterEqual(envelope[1][0], item['box'][1][0])
            self.assertLessEqual(envelope[0][1], item['box'][0][1])
            self.assertGreaterEqual(envelope[1][1], item['box'][1][1])


class HettichInalteradaTest(unittest.TestCase):
    def test_hettich_continua_um_objeto_rigido_por_dobradica(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=110)
        self.assertEqual(len(itens), 2)
        for numero, item in enumerate(itens, start=1):
            self.assertEqual(item['nome'], f"Dobradiça {numero} da porta 1")
            self.assertEqual(item['ferragem'], dobradica.DOBRADICA)
            self.assertIsNotNone(item['ancora'])
            self.assertIsNone(item.get('pinos'))


if __name__ == '__main__':
    unittest.main()
