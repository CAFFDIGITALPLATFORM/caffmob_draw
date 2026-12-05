"""031 — Dobradiça articulada procedural em 5 partes, mecanismo de 4 barras (fase 2).

Teste puro, sem `bpy`: as entradas do catálogo sem malha (RETA_95, RETA_155 e a genérica) geram cada
dobradiça em 5 partes — placa e braço parados na lateral (a terra do 4-barras), copo girando com a folha
(o acoplador) e os dois elos articulando entre os pivôs — com as medidas verificadas do Blum CLIP top
BLUMOTION 110° (caneco Ø34,5, placa 57×22×3,2 mm) e os elos medidos nos STEPs oficiais (20,25/16,62/
12,65/6,65 mm). Os pinos estimados do desenho anterior (2 pinos, erro de ~9 mm a 95°) foram substituídos
pela calibração do 4-barras (`dobradica.calibracao_quatro_barras`): os elos fecham em todo o curso.
"""

import math
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.armario_v2 import dobradica, quatro_barras

CAIXA_PORTA = ((0.0, -500.0, 0.0), (500.0, -485.0, 900.0))
CAIXA_PORTA_TRASEIRA = ((0.0, 0.0, 0.0), (400.0, 15.0, 2100.0))


def _pivos_no_armario(calib, graus):
    """Pivôs do 4-barras no armário para o ângulo dado, mapeando o local pela terra fechada.

    O referencial local (J_A na origem, J_D em (12,65, 0)) é colocado no armário pela terra fechada:
    e1 é J_A→J_D e e2 sai do J_B fechado — o mesmo mapeamento que `anim._matriz` faz na cena.
    """
    ja, jb, jc, jd = (calib[chave] for chave in ('J_A', 'J_B', 'J_C', 'J_D'))
    jb_0 = quatro_barras.pivos_locais(0.0, calib['espelhado'])[1]
    dx, dy = jd[0] - ja[0], jd[1] - ja[1]
    norma = math.hypot(dx, dy)
    e1 = (dx / norma, dy / norma)
    e2 = (((jb[0] - ja[0]) - jb_0[0] * e1[0]) / jb_0[1],
          ((jb[1] - ja[1]) - jb_0[0] * e1[1]) / jb_0[1])
    saida = []
    for local in quatro_barras.pivos_locais(graus, calib['espelhado']):
        saida.append((ja[0] + local[0] * e1[0] + local[1] * e2[0],
                      ja[1] + local[0] * e1[1] + local[1] * e2[1]))
    return saida


class ArticuladaProceduralTest(unittest.TestCase):
    def test_cinco_partes_por_dobradica_com_codigos_e_nomes(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        self.assertEqual(len(itens), 10)
        for numero in (1, 2):
            placa, copo, braco, elo_2, elo_3 = itens[(numero - 1) * 5:(numero - 1) * 5 + 5]
            self.assertEqual(placa['nome'], f"Placa da dobradiça {numero} da porta 1")
            self.assertEqual(copo['nome'], f"Copo da dobradiça {numero} da porta 1")
            self.assertEqual(braco['nome'], f"Braço da dobradiça {numero} da porta 1")
            self.assertEqual(elo_2['nome'], f"Elo 2 da dobradiça {numero} da porta 1")
            self.assertEqual(elo_3['nome'], f"Elo 3 da dobradiça {numero} da porta 1")
            self.assertEqual(placa['ferragem'], dobradica.DOBRADICA_PLACA)
            self.assertEqual(copo['ferragem'], dobradica.DOBRADICA_COPO)
            self.assertEqual(braco['ferragem'], dobradica.DOBRADICA_BRACO)
            self.assertEqual(elo_2['ferragem'], dobradica.DOBRADICA_ELO_2)
            self.assertEqual(elo_3['ferragem'], dobradica.DOBRADICA_ELO_3)

    def test_placa_e_braco_imoveis_copo_e_elos_giram_95(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        placa, copo, braco, elo_2, elo_3 = itens[0], itens[1], itens[2], itens[3], itens[4]
        self.assertFalse(placa['movel'])
        self.assertEqual(placa['curso'], 0.0)
        self.assertFalse(braco['movel'])
        self.assertEqual(braco['curso'], 0.0)
        for parte in (copo, elo_2, elo_3):
            self.assertTrue(parte['movel'])
            self.assertEqual(parte['curso'], 95.0)
            self.assertEqual(parte['eixo'], 'GIRO')

    def test_medidas_verificadas_do_blum(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        placa, copo, braco, elo_2, elo_3 = itens[0], itens[1], itens[2], itens[3], itens[4]
        # Placa 57×22×3,2 mm.
        self.assertAlmostEqual(placa['box'][1][0] - placa['box'][0][0], 3.2, places=2)
        self.assertAlmostEqual(placa['box'][1][1] - placa['box'][0][1], 22.0, places=2)
        self.assertAlmostEqual(placa['box'][1][2] - placa['box'][0][2], 57.0, places=2)
        # Copo Ø34,5 mm × 12,7 mm de profundidade, boca na face da folha voltada para dentro (y1).
        self.assertAlmostEqual(copo['box'][1][0] - copo['box'][0][0], 34.5, places=2)
        self.assertAlmostEqual(copo['box'][1][1] - copo['box'][0][1], 12.7, places=2)
        self.assertAlmostEqual(copo['box'][1][2] - copo['box'][0][2], 34.5, places=2)
        self.assertAlmostEqual(copo['box'][1][1], -485.0, places=2)
        # Braço 9,25×16,76 mm, do fundo do copo ao centro da placa (80,73 − 12,7 + 12,7 = 69,73 mm).
        self.assertAlmostEqual(braco['box'][1][0] - braco['box'][0][0], 9.25, places=2)
        self.assertAlmostEqual(braco['box'][1][1] - braco['box'][0][1], 69.73, places=2)
        self.assertAlmostEqual(braco['box'][1][2] - braco['box'][0][2], 16.76, places=2)
        # Elos: os pivôs do 4-barras são os cantos opostos da caixa, com as alturas medidas (14,55/7,30 mm).
        calib = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'ESQUERDA', 'FORA', False, 100.0)
        for elo, primeiro, segundo, altura in ((elo_2, 'J_A', 'J_B', 14.55),
                                               (elo_3, 'J_D', 'J_C', 7.30)):
            caixa = elo['box']
            self.assertAlmostEqual(caixa[0][0], min(calib[primeiro][0], calib[segundo][0]), places=2)
            self.assertAlmostEqual(caixa[1][0], max(calib[primeiro][0], calib[segundo][0]), places=2)
            self.assertAlmostEqual(caixa[0][1], min(calib[primeiro][1], calib[segundo][1]), places=2)
            self.assertAlmostEqual(caixa[1][1], max(calib[primeiro][1], calib[segundo][1]), places=2)
            self.assertAlmostEqual(caixa[1][2] - caixa[0][2], altura, places=2)

    def test_calibracao_quatro_barras(self):
        calib = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'ESQUERDA', 'FORA', False, 100.0)
        self.assertTrue(calib['espelhado'])
        self.assertAlmostEqual(calib['beta_graus'], 60.0, places=2)
        # Os 4 elos com os comprimentos medidos e o meio do copo na âncora do caneco (22,5, −485).
        pares = ((calib['J_A'], calib['J_B'], 20.25), (calib['J_D'], calib['J_C'], 16.62),
                 (calib['J_A'], calib['J_D'], 12.65), (calib['J_B'], calib['J_C'], 6.65))
        for a, b, nominal in pares:
            self.assertAlmostEqual(math.dist(a[:2], b[:2]), nominal, places=2)
        meio = ((calib['J_B'][0] + calib['J_C'][0]) / 2.0, (calib['J_B'][1] + calib['J_C'][1]) / 2.0)
        self.assertAlmostEqual(meio[0], 22.5, places=2)
        self.assertAlmostEqual(meio[1], -485.0, places=2)
        # Os pivôs fixos caem dentro da caixa do braço e os do copo fora dela (em X).
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        braco = itens[2]['box']
        for pivô in ('J_A', 'J_D'):
            self.assertLessEqual(braco[0][0], calib[pivô][0])
            self.assertGreaterEqual(braco[1][0], calib[pivô][0])
            self.assertLessEqual(braco[0][1], calib[pivô][1])
            self.assertGreaterEqual(braco[1][1], calib[pivô][1])
        for pivô in ('J_B', 'J_C'):
            self.assertGreater(calib[pivô][0], braco[1][0])
        # Para dentro o ramo troca (β = −60°) e os elos e o meio do copo não mudam.
        dentro = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'ESQUERDA', 'DENTRO', False, 100.0)
        self.assertFalse(dentro['espelhado'])
        self.assertAlmostEqual(dentro['beta_graus'], -60.0, places=2)
        pares_dentro = ((dentro['J_A'], dentro['J_B'], 20.25), (dentro['J_D'], dentro['J_C'], 16.62),
                        (dentro['J_A'], dentro['J_D'], 12.65), (dentro['J_B'], dentro['J_C'], 6.65))
        for a, b, nominal in pares_dentro:
            self.assertAlmostEqual(math.dist(a[:2], b[:2]), nominal, places=2)
        meio_dentro = ((dentro['J_B'][0] + dentro['J_C'][0]) / 2.0,
                       (dentro['J_B'][1] + dentro['J_C'][1]) / 2.0)
        self.assertAlmostEqual(meio_dentro[0], 22.5, places=2)
        self.assertAlmostEqual(meio_dentro[1], -485.0, places=2)

    def test_traseira_tem_a_mesma_calibracao_em_uv(self):
        # Frente e traseira espelham em Y no armário, mas no referencial (u, v) da dobradiça a
        # calibração é a mesma: o espelho do sentido compensa o espelho em Y.
        frente = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'ESQUERDA', 'FORA', False, 100.0)
        tras = dobradica.calibracao_quatro_barras(CAIXA_PORTA_TRASEIRA, 'ESQUERDA', 'FORA', True, 100.0)
        self.assertTrue(tras['espelhado'])
        for chave in ('J_A', 'J_B', 'J_C', 'J_D'):
            u_frente = (frente[chave][0] - CAIXA_PORTA[0][0], frente[chave][1] - CAIXA_PORTA[1][1])
            u_tras = (tras[chave][0] - CAIXA_PORTA_TRASEIRA[0][0],
                      CAIXA_PORTA_TRASEIRA[0][1] - tras[chave][1])
            self.assertAlmostEqual(u_tras[0], u_frente[0], places=2)
            self.assertAlmostEqual(u_tras[1], u_frente[1], places=2)

    def test_elos_fecham_em_todo_o_curso(self):
        # Os pivôs mapeados ao armário mantêm os 4 elos em 0/22,5/45/47,5/90/95°: a terra não se move,
        # o acoplador é rígido e os elos 2 e 3 ligam os pivôs — o erro de ~9 mm a 95° do desenho de
        # 2 pinos não existe mais (aqui o resíduo é 0 por construção do resolvedor).
        calib = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'ESQUERDA', 'FORA', False, 100.0)
        for graus in (0.0, 22.5, 45.0, 47.5, 90.0, 95.0):
            ja, jb, jc, jd = _pivos_no_armario(calib, graus)
            self.assertAlmostEqual(ja[0], calib['J_A'][0], places=6)
            self.assertAlmostEqual(ja[1], calib['J_A'][1], places=6)
            self.assertAlmostEqual(jd[0], calib['J_D'][0], places=6)
            self.assertAlmostEqual(jd[1], calib['J_D'][1], places=6)
            self.assertAlmostEqual(math.dist(ja, jb), 20.25, places=6)
            self.assertAlmostEqual(math.dist(jd, jc), 16.62, places=6)
            self.assertAlmostEqual(math.dist(ja, jd), 12.65, places=6)
            self.assertAlmostEqual(math.dist(jb, jc), 6.65, places=6)

    def test_direita_espelha_em_x(self):
        esquerda = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        direita = dobradica.pecas(CAIXA_PORTA, 'DIREITA', 1, tipo='RETA', angulo=155)
        self.assertEqual(len(direita), 10)
        calib_esq = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'ESQUERDA', 'FORA', False, 100.0)
        calib_dir = dobradica.calibracao_quatro_barras(CAIXA_PORTA, 'DIREITA', 'FORA', False, 100.0)
        for chave in ('J_A', 'J_B', 'J_C', 'J_D'):
            self.assertAlmostEqual(calib_dir[chave][0], 500.0 - calib_esq[chave][0], places=2)
            self.assertAlmostEqual(calib_dir[chave][1], calib_esq[chave][1], places=2)
        self.assertAlmostEqual(esquerda[3]['box'][0][0], 500.0 - direita[3]['box'][1][0], places=9)

    def test_folha_estreita_nao_cabe(self):
        estreita = ((0.0, -500.0, 0.0), (39.0, -485.0, 900.0))
        self.assertEqual(dobradica.pecas(estreita, 'ESQUERDA', 1, tipo='RETA', angulo=155), [])

    def test_envelope_cobre_as_cinco_partes(self):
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
