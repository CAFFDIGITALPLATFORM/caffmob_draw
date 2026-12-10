"""127 (puro): armário curvo e classificação da conversão paramétrica do Promob.

Roda sem Blender, de tests/:  python3 -m unittest test_127_importador_promob_parte2 -v

- `cantos.pontos_curvo` / `raio_curvo` / `pontos_prateleira_curvo`: o footprint é o quarto de disco
  de raio R (bbox R×R, área a menos de 2% de πR²/4, arco sobre o círculo de centro no canto de trás);
  a prateleira cabe dentro do footprint, recuada da porta, da lateral e do fundo.
- `converter_para_v2.classificar`: o nome + a bbox + os filhos decidem o tipo, o canto, as portas,
  as gavetas e as prateleiras — e o que não é armário (nicho, eletro, lixeira solta) é recusado.
- `spec.validar` com CURVO: largura = profundidade = raio passa; largura ≠ profundidade reprova.
"""

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _bootstrap  # noqa: E402,F401

from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.promob import converter_para_v2 as conv  # noqa: E402


def _area(pontos):
    total = 0.0
    for (x1, y1), (x2, y2) in zip(pontos, pontos[1:] + pontos[:1]):
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


class TestCurvoPuro(unittest.TestCase):
    def test_pontos_curvo_e_quarto_de_disco(self):
        for lado in ('ESQ', 'DIR'):
            pontos = cantos_mod.pontos_curvo(600, lado)
            xs = [p[0] for p in pontos]
            ys = [p[1] for p in pontos]
            self.assertAlmostEqual(max(xs) - min(xs), 600.0, places=6)
            self.assertAlmostEqual(max(ys) - min(ys), 600.0, places=6)
            self.assertAlmostEqual(_area(pontos), math.pi * 600.0 ** 2 / 4.0, delta=6000.0)
            cx = min(xs) if lado == 'ESQ' else max(xs)
            for x, y in pontos[1:]:
                # Cada ponto do arco está sobre o círculo de centro no canto de trás (ou é o canto).
                distancia = math.hypot(x - cx, y - 0.0)
                self.assertTrue(distancia < 1.0 or abs(distancia - 600.0) < 1.0,
                                f"{lado} ponto fora do círculo: {(x, y)} d={distancia}")

    def test_raio_curvo(self):
        class Spec:
            largura = 600.0
            profundidade = 800.0
            raio_curvo_mm = 0.0
        self.assertEqual(cantos_mod.raio_curvo(Spec()), 600.0)
        Spec.raio_curvo_mm = 500.0
        self.assertEqual(cantos_mod.raio_curvo(Spec()), 500.0)

    def test_prateleira_curvo_cabe_no_footprint(self):
        class Spec:
            largura = 600.0
            profundidade = 600.0
            espessura_porta = 18.0
            espessura_fundo = 15.0
            corner_side = 'ESQ'
            raio_curvo_mm = 0.0
        quadro = {'x0': -300.0, 'x1': 300.0, 'esq': 18.0, 'dir_': 18.0}
        pontos = cantos_mod.pontos_prateleira_curvo(Spec(), quadro)
        self.assertLess(_area(pontos), _area(cantos_mod.pontos_curvo(600, 'ESQ')))
        for x, y in pontos:
            # Dentro do quarto de disco (centro no canto de trás, raio 600): a prateleira é o arco de
            # raio R−2t centrado a t√2 do canto, então o ponto mais longe fica a (R−2t) + t√2 do canto.
            self.assertLessEqual(math.hypot(x - (-300.0), y - 0.0),
                                 600.0 - 2 * 18.0 + 18.0 * math.sqrt(2.0) + 1.0)


class TestClassificar(unittest.TestCase):
    def test_canto_obliquo_do_eledee(self):
        dados = conv.classificar('Armário Canto Oblíquo 2 Portas', (800, 800, 840), 1500.0,
                                 ['Folha_Direita_Vidro', 'Folha_Esquerda_Vidro',
                                  'Contra Frente de Gaveta 15mm', 'Prateleira Canto Oblíquo'])
        self.assertIsNotNone(dados)
        self.assertEqual(dados['corner_kind'], 'OBLIQUE')
        self.assertEqual(dados['tipo'], 'WALL')
        self.assertEqual(dados['folhas'], 2)
        self.assertEqual(dados['gavetas'], 1)
        self.assertEqual(dados['prateleiras'], 1)
        self.assertEqual((dados['largura'], dados['profundidade'], dados['altura']), (800, 800, 840))

    def test_balcao_com_lixeira(self):
        dados = conv.classificar('Balcão 1 Porta c/ Lixeira', (600, 580, 850), 0.0,
                                 ['Frente Reta', 'Lixeira Dupla'])
        self.assertEqual(dados['tipo'], 'BASE')
        self.assertEqual(dados['folhas'], 1)
        self.assertTrue(dados['acessorio_lixeira'])

    def test_gaveteiro(self):
        dados = conv.classificar('Balcão Gavetas', (600, 580, 850), 0.0,
                                 ['Contra Frente de Gaveta 15mm'] * 3)
        self.assertEqual(dados['gavetas'], 3)
        self.assertEqual(dados['folhas'], 0)

    def test_armario_no_piso_e_pendurado(self):
        self.assertEqual(conv.classificar('Armário 1 Porta', (600, 350, 700), 0.0,
                                          ['Frente Reta'])['tipo'], 'BASE')
        self.assertEqual(conv.classificar('Armário 1 Porta', (600, 350, 700), 1500.0,
                                          ['Frente Reta'])['tipo'], 'WALL')

    def test_basculante_e_diagonal_e_curvo(self):
        dados = conv.classificar('Armário Porta Basculante', (600, 350, 500), 1500.0, ['Frente Reta'])
        self.assertTrue(dados['basculante'])
        dados = conv.classificar('Balcão Diagonal Dir (400x720x600)', (400, 600, 720), 0.0, [])
        self.assertEqual(dados['corner_kind'], 'OBLIQUE')
        dados = conv.classificar('Armário Curvo', (600, 600, 720), 0.0, [])
        self.assertEqual(dados['corner_kind'], 'CURVO')
        self.assertEqual(dados['raio_curvo_mm'], 600.0)

    def test_nao_armarios_recusados(self):
        for nome in ('Micro-ondas Embutir', 'Nicho', 'Coifa Parede Cristal', 'Lixeira Simples',
                     'Forno', 'Cooktop Penta Side Plus B 5GG Tri 90', 'Prateleira'):
            self.assertIsNone(conv.classificar(nome, (600, 600, 600), 0.0, []), nome)


class TestSpecCurvo(unittest.TestCase):
    def _spec(self, largura=600.0, profundidade=600.0, altura=720.0):
        return spec_mod.Spec(largura=largura, profundidade=profundidade, altura=altura,
                             corner_kind='CURVO', raio_curvo_mm=0.0)

    def test_curvo_600_valido(self):
        self.assertEqual(spec_mod.validate(self._spec()), [])

    def test_curvo_com_largura_diferente_da_profundidade_reprova(self):
        problemas = spec_mod.validate(self._spec(largura=600.0, profundidade=500.0))
        self.assertTrue(any('quarto de círculo' in p for p in problemas), problemas)


if __name__ == '__main__':
    unittest.main()
