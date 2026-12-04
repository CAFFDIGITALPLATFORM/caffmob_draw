"""031 — Malhas Hettich do usuário ligadas ao catálogo (dobradiça + Quadro V6).

Teste puro, sem `bpy`: tabela `usuario` do registro, resolução de caminho (pasta do usuário → pacote →
fallback), mapeamento Hettich por (tipo, ângulo), âncora do caneco, caixa Hettich posicionada pela âncora
(em vez da bbox) e `pecas_quadro` (um item por lado, com âncora local medida na divisão).

Os testes de arquivo dividido leem as malhas convertidas em `~/workspace/ferragens-downloads/convertidos/`
(CC BY-ND 4.0, fora do repo por licença): quando a pasta não existe na máquina, eles são pulados — os testes
do repo não podem depender das malhas do usuário.
"""

import os
import tempfile
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.armario_v2 import assets_ferragens, corredica, dobradica

CONVERTIDOS = os.path.expanduser('~/workspace/ferragens-downloads/convertidos')

CAIXA_PORTA = ((0.0, -500.0, 0.0), (500.0, -485.0, 900.0))
CAIXA_GAVETA = ((10.0, -480.0, 100.0), (490.0, -30.0, 220.0))


def _obj_triangulos_e_bbox(caminho):
    """(triângulos, (dx, dy, dz)) de um OBJ triangulado, lido em Python puro."""
    triangulos = 0
    minimo = [float('inf')] * 3
    maximo = [float('-inf')] * 3
    with open(caminho, encoding='utf-8') as arquivo:
        for linha in arquivo:
            if linha.startswith('v '):
                partes = linha.split()
                for eixo in range(3):
                    valor = float(partes[eixo + 1])
                    minimo[eixo] = min(minimo[eixo], valor)
                    maximo[eixo] = max(maximo[eixo], valor)
            elif linha.startswith('f '):
                if len(linha.split()) != 4:
                    raise AssertionError(f"face não triangular em {caminho}: {linha.strip()}")
                triangulos += 1
    tamanho = tuple(round(maximo[eixo] - minimo[eixo], 2) for eixo in range(3))
    return triangulos, tamanho, (tuple(minimo), tuple(maximo))


class RegistroUsuarioTest(unittest.TestCase):
    def test_registro_tem_tabela_usuario(self):
        registro = assets_ferragens.carregar_registro()
        usuario = registro.get('usuario') or {}
        self.assertEqual(set(usuario.get('dobradicas') or {}), {'RETA_110', 'CURVA_110', 'RETA_165'})
        self.assertEqual(set(usuario.get('corredicas') or {}), {'OCULTA_QUADRO_250', 'OCULTA_QUADRO_450'})
        for entrada in usuario['dobradicas'].values():
            self.assertEqual(set(entrada), {'arquivo', 'artigo', 'bbox_mm', 'origem', 'triangulos'})
            self.assertEqual(entrada['origem'], 'caneco')
        for lados in usuario['corredicas'].values():
            self.assertEqual(set(lados), {'ESQUERDA', 'DIREITA'})
            for entrada in lados.values():
                self.assertEqual(entrada['origem'], 'ancora')

    def test_entradas_antigas_intactas(self):
        registro = assets_ferragens.carregar_registro()
        self.assertEqual(registro['corredicas']['TELESCOPICA'], 'assets/slides/slide-st48-0200-0.obj')
        self.assertEqual(registro['dobradicas']['RETA_110'], 'assets/hinges/dobradica.obj')
        self.assertIsNone(registro['corredicas']['OCULTA_QUADRO'])
        self.assertIsNone(registro['dobradicas']['RETA_155'])


class ResolucaoCaminhoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = self.tmp.name
        self.registro = assets_ferragens.carregar_registro()

    def tearDown(self):
        self.tmp.cleanup()

    def _tocar(self, nome):
        caminho = os.path.join(self.pasta, nome)
        with open(caminho, 'w', encoding='utf-8') as arquivo:
            arquivo.write('# obj vazio de teste\n')
        return caminho

    def test_dobradica_usuario_vence_repo(self):
        esperado = self._tocar('sensys_8645i_reta_110.obj')
        self.assertEqual(
            assets_ferragens.arquivo_da_dobradica('RETA', 110, self.registro, pasta_usuario=self.pasta),
            esperado)
        self.assertEqual(
            assets_ferragens.origem_da_dobradica('RETA', 110, self.registro, pasta_usuario=self.pasta),
            ('usuario', 'Hettich Sensys 8645i 9071205'))

    def test_dobradica_sem_arquivo_volta_ao_repo(self):
        caminho = assets_ferragens.arquivo_da_dobradica('RETA', 110, self.registro, pasta_usuario=self.pasta)
        self.assertIsNotNone(caminho)
        self.assertTrue(caminho.endswith('dobradica.obj'))
        self.assertEqual(
            assets_ferragens.origem_da_dobradica('RETA', 110, self.registro, pasta_usuario=self.pasta),
            ('repo', None))

    def test_dobradica_sem_pasta_usuario_nao_usa_usuario(self):
        self._tocar('sensys_8645i_reta_110.obj')
        caminho = assets_ferragens.arquivo_da_dobradica('RETA', 110, self.registro)
        self.assertTrue(caminho.endswith('dobradica.obj'))

    def test_dobradica_sem_asset_em_lugar_nenhum_cai_no_fallback(self):
        self.assertIsNone(
            assets_ferragens.arquivo_da_dobradica('RETA', 155, self.registro, pasta_usuario=self.pasta))
        self.assertEqual(
            assets_ferragens.origem_da_dobradica('RETA', 155, self.registro, pasta_usuario=self.pasta),
            ('fallback', None))
        self.assertIsNone(assets_ferragens.arquivo_da_dobradica('DESCONHECIDA', 110, self.registro))
        self.assertEqual(
            assets_ferragens.origem_da_dobradica('DESCONHECIDA', 110, self.registro), ('fallback', None))

    def test_quadro_resolve_por_lado(self):
        esquerda = self._tocar('quadro_v6_oculta_450_esquerda.obj')
        direita = self._tocar('quadro_v6_oculta_450_direita.obj')
        self.assertEqual(
            assets_ferragens.arquivo_da_corredica_quadro(450, 'ESQUERDA', self.registro,
                                                         pasta_usuario=self.pasta), esquerda)
        self.assertEqual(
            assets_ferragens.arquivo_da_corredica_quadro(450, 'DIREITA', self.registro,
                                                         pasta_usuario=self.pasta), direita)
        self.assertEqual(
            assets_ferragens.origem_da_corredica_quadro(450, 'ESQUERDA', self.registro,
                                                        pasta_usuario=self.pasta),
            ('usuario', 'Hettich Quadro V6 72175 (450 mm)'))

    def test_quadro_sem_um_lado_cai_no_fallback(self):
        self._tocar('quadro_v6_oculta_450_esquerda.obj')
        self.assertIsNone(
            assets_ferragens.arquivo_da_corredica_quadro(450, 'DIREITA', self.registro,
                                                         pasta_usuario=self.pasta))
        self.assertEqual(
            assets_ferragens.origem_da_corredica_quadro(450, 'DIREITA', self.registro,
                                                        pasta_usuario=self.pasta), ('fallback', None))

    def test_quadro_nominal_sem_malha_cai_no_fallback(self):
        self.assertIsNone(
            assets_ferragens.arquivo_da_corredica_quadro(300, 'ESQUERDA', self.registro,
                                                         pasta_usuario=self.pasta))
        self.assertEqual(
            assets_ferragens.origem_da_corredica_quadro(300, 'ESQUERDA', self.registro,
                                                        pasta_usuario=self.pasta), ('fallback', None))

    def test_registro_invalido_nao_falha(self):
        self.assertIsNone(assets_ferragens.arquivo_da_dobradica('RETA', 110, {}, pasta_usuario=self.pasta))
        self.assertEqual(assets_ferragens.origem_da_dobradica('RETA', 110, {}), ('fallback', None))
        self.assertIsNone(
            assets_ferragens.arquivo_da_corredica_quadro(450, 'ESQUERDA', {}, pasta_usuario=self.pasta))


class DobradicaHettichTest(unittest.TestCase):
    def test_hettich_mapeia_tipo_e_angulo(self):
        self.assertEqual(dobradica.hettich('RETA', 110)['arquivo'], 'sensys_8645i_reta_110.obj')
        self.assertIn('9071206', dobradica.hettich('CURVA', 110)['artigo'])
        self.assertIn('9099540', dobradica.hettich('RETA', 165)['artigo'])
        self.assertIsNone(dobradica.hettich('RETA', 155))
        self.assertIsNone(dobradica.hettich('SUPERCURVA', 110))
        # Tipo desconhecido cai no padrão RETA (regra do módulo), então tem a malha da reta.
        self.assertEqual(dobradica.hettich('DESCONHECIDA', 110), dobradica.hettich('RETA', 110))

    def test_ancora_caneco_22_5mm_da_borda_no_verso(self):
        self.assertEqual(dobradica.ancora_caneco(CAIXA_PORTA, 'ESQUERDA', 400.0), (22.5, -485.0, 400.0))
        self.assertEqual(dobradica.ancora_caneco(CAIXA_PORTA, 'DIREITA', 400.0), (477.5, -485.0, 400.0))

    def test_caixa_hettich_posicionada_pela_ancora_e_espelhada(self):
        modelo = dobradica.hettich('RETA', 110)
        esquerda = dobradica._caixa_hettich((22.5, -485.0, 400.0), 'ESQUERDA', modelo)
        # ESQUERDA espelha em X: (âncora − máx, âncora − mín) = (1,25, 39,99).
        for obtido, esperado in zip(esquerda[0] + esquerda[1],
                                    (1.25, -497.8, 366.43, 39.99, -414.03, 433.58)):
            self.assertAlmostEqual(obtido, esperado, places=2)
        direita = dobradica._caixa_hettich((477.5, -485.0, 400.0), 'DIREITA', modelo)
        # DIREITA não espelha: (âncora + mín, âncora + máx) = (460,01, 498,75).
        for obtido, esperado in zip(direita[0] + direita[1],
                                    (460.01, -497.8, 366.43, 498.75, -414.03, 433.58)):
            self.assertAlmostEqual(obtido, esperado, places=2)

    def test_pecas_hettich_gravam_ancora_e_caixa(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=110)
        self.assertEqual(len(itens), 2)
        for item in itens:
            self.assertIsNotNone(item['ancora'])
            self.assertEqual(item['ancora'][0], 22.5)
            self.assertEqual(item['ancora'][1], -485.0)
            # A caixa é a bbox Hettich pela âncora: 38,74 mm de largura, não os 27,2 mm do anexo.
            self.assertAlmostEqual(item['box'][1][0] - item['box'][0][0], 38.74, places=2)

    def test_pecas_antigas_mantem_caixa_e_sem_ancora(self):
        itens = dobradica.pecas(CAIXA_PORTA, 'ESQUERDA', 1, tipo='RETA', angulo=155)
        self.assertEqual(len(itens), 2)
        for item in itens:
            self.assertIsNone(item['ancora'])
            self.assertAlmostEqual(item['box'][1][0] - item['box'][0][0], 27.2, places=2)
            self.assertAlmostEqual(item['box'][1][1] - item['box'][0][1], 87.8, places=2)


class QuadroTest(unittest.TestCase):
    def test_quadro_250_no_catalogo(self):
        self.assertIn(250.0, corredica.modelo('OCULTA_QUADRO')['comprimentos'])
        self.assertEqual(corredica.comprimento_nominal('OCULTA_QUADRO', 265.0), 250.0)
        self.assertEqual(corredica.comprimento_nominal('OCULTA_QUADRO', 465.0), 450.0)

    def test_pecas_quadro_um_item_por_lado(self):
        itens = corredica.pecas_quadro(CAIXA_GAVETA, 450.0, indice=1)
        self.assertEqual(len(itens), 2)
        esquerda, direita = itens
        for item, lado in ((esquerda, 'ESQUERDA'), (direita, 'DIREITA')):
            self.assertEqual(item['ferragem'], corredica.CORREDICA_QUADRO)
            self.assertEqual(item['lado'], lado)
            self.assertEqual(item['comprimento_nominal'], 450.0)
            self.assertFalse(item['movel'])
            (x0, y0, z0), (x1, y1, z1) = item['box']
            self.assertAlmostEqual(x1 - x0, 35.5)
            self.assertAlmostEqual(y1 - y0, 450.0)
            self.assertAlmostEqual(z1, 100.0 + 12.0)  # topo encosta no fundo da gaveta
            self.assertAlmostEqual(z1 - z0, 44.5)
        self.assertEqual(esquerda['ancora'], (10.0, -480.0, 112.0))
        self.assertEqual(direita['ancora'], (490.0, -480.0, 112.0))
        self.assertEqual(esquerda['ancora_local'], (-120.5, 0.0, 22.25))
        self.assertEqual(direita['ancora_local'], (120.5, 0.0, 22.25))

    def test_pecas_quadro_250_tem_comprimento_250(self):
        itens = corredica.pecas_quadro(CAIXA_GAVETA, 250.0, indice=1)
        self.assertEqual(len(itens), 2)
        for item in itens:
            self.assertAlmostEqual(item['box'][1][1] - item['box'][0][1], 250.0)

    def test_pecas_quadro_caixa_invalida_vazia(self):
        self.assertEqual(corredica.pecas_quadro(((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)), 450.0), [])


class ArquivosDivididosTest(unittest.TestCase):
    def setUp(self):
        if not os.path.isdir(CONVERTIDOS):
            self.skipTest(f"sem malhas convertidas em {CONVERTIDOS}")

    def test_arquivos_divididos_conferem_com_registro(self):
        registro = assets_ferragens.carregar_registro()
        for nominal in (250, 450):
            lados = registro['usuario']['corredicas'][f'OCULTA_QUADRO_{nominal}']
            for lado, entrada in lados.items():
                caminho = os.path.join(CONVERTIDOS, entrada['arquivo'])
                self.assertTrue(os.path.exists(caminho), caminho)
                triangulos, tamanho, (minimo, maximo) = _obj_triangulos_e_bbox(caminho)
                self.assertEqual(triangulos, entrada['triangulos'], caminho)
                self.assertEqual(list(tamanho), entrada['bbox_mm'], caminho)
                if lado == 'ESQUERDA':
                    self.assertLess(maximo[0], 0.0)
                else:
                    self.assertGreater(minimo[0], 0.0)
                self.assertAlmostEqual(minimo[1], 0.0, places=1)
                self.assertAlmostEqual(minimo[2], -22.25, places=1)
                self.assertAlmostEqual(maximo[2], 22.25, places=1)

    def test_malhas_dobradica_convertidas_conferem_com_registro(self):
        registro = assets_ferragens.carregar_registro()
        for chave, entrada in registro['usuario']['dobradicas'].items():
            caminho = os.path.join(CONVERTIDOS, entrada['arquivo'])
            self.assertTrue(os.path.exists(caminho), caminho)
            triangulos, tamanho, _bbox = _obj_triangulos_e_bbox(caminho)
            self.assertEqual(triangulos, entrada['triangulos'], caminho)
            self.assertEqual(list(tamanho), entrada['bbox_mm'], caminho)


if __name__ == '__main__':
    unittest.main()
