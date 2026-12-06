"""044 (direção do armário): sentido de abertura da porta de giro, os quatro lados e o arco.

Contrato de `armario_v2/portas.py` (`sentido` em `portas_de_abrir`, `sinal_de_giro`) e de
`armario_v2/direcao.py` (`DIRECOES`, `direcao_da_folha`, `inverter_chave`, `arco_de_abertura`, `sentido_efetivo`,
`tipo_da_porta`, `acao_para_tipo`), mais o `porta_sentido` do spec. Python puro, em milímetros, sem `bpy`.
"""

import importlib
import math
import unittest

import _bootstrap  # noqa: F401


def _modulo(nome):
    """Módulo do núcleo do armário v2, ou `None` enquanto a ação que o cria não rodou."""
    completo = f'caffmob_draw.armario_v2.{nome}'
    try:
        return importlib.import_module(completo)
    except ModuleNotFoundError as erro:
        if erro.name == completo:
            return None
        raise


portas = _modulo('portas')
direcao = _modulo('direcao')
spec_mod = _modulo('spec')
PENDENTE = 'caffmob_draw/armario_v2/direcao.py ainda não existe (044)'


@unittest.skipIf(portas is None or direcao is None or spec_mod is None, PENDENTE)
class DirecaoArmarioTest(unittest.TestCase):
    def test_as_quatro_direcoes_existem(self):
        self.assertEqual([chave for chave, _r, _i, _d, _s in direcao.DIRECOES],
                         ['DENTRO_ESQ', 'DENTRO_DIR', 'FORA_ESQ', 'FORA_DIR'])
        self.assertEqual(direcao.PADRAO, 'FORA_ESQ')

    def test_sentido_padrao_mantem_o_giro_antigo(self):
        folhas = portas.portas_de_abrir(1000.0, 2, dobradica='ALTERNADA', espessura=18.0)
        self.assertEqual([f.sentido for f in folhas], [-1.0, 1.0])
        folha = portas.portas_de_abrir(600.0, 1, dobradica='ESQUERDA')[0]
        self.assertEqual(folha.sentido, -1.0)

    def test_sentido_dentro_inverte_o_sinal_do_giro(self):
        folhas = portas.portas_de_abrir(1000.0, 2, dobradica='ALTERNADA', sentido='DENTRO')
        self.assertEqual([f.sentido for f in folhas], [1.0, -1.0])
        self.assertEqual(portas.portas_de_abrir(600.0, 1, dobradica='ESQUERDA', sentido='DENTRO')[0].sentido, 1.0)
        self.assertEqual(portas.portas_de_abrir(600.0, 1, dobradica='DIREITA', sentido='DENTRO')[0].sentido, -1.0)

    def test_sentido_efetivo_espelha_a_traseira(self):
        # Ilha dupla-face (Leonardo, 2026-12-05): a traseira (Y ≈ 0) espelha o sentido da frente; a frente
        # (Y < 0) mantém. A tolerância cobre o ruído de ponto flutuante da matriz.
        self.assertEqual(direcao.sentido_efetivo(-575.0, 'FORA'), 'FORA')
        self.assertEqual(direcao.sentido_efetivo(-575.0, 'DENTRO'), 'DENTRO')
        self.assertEqual(direcao.sentido_efetivo(0.0, 'FORA'), 'DENTRO')
        self.assertEqual(direcao.sentido_efetivo(0.0, 'DENTRO'), 'FORA')
        self.assertEqual(direcao.sentido_efetivo(-0.4, 'FORA'), 'DENTRO')
        self.assertEqual(direcao.sentido_efetivo(-15.0, 'FORA'), 'FORA')

    def test_sinal_de_giro_e_a_tabela_dos_quatro_lados(self):
        self.assertEqual(portas.sinal_de_giro('ESQUERDA', 'FORA'), -1.0)
        self.assertEqual(portas.sinal_de_giro('DIREITA', 'FORA'), 1.0)
        self.assertEqual(portas.sinal_de_giro('ESQUERDA', 'DENTRO'), 1.0)
        self.assertEqual(portas.sinal_de_giro('DIREITA', 'DENTRO'), -1.0)
        with self.assertRaises(ValueError):
            portas.sinal_de_giro('ALTERNADA')
        with self.assertRaises(ValueError):
            portas.portas_de_abrir(600.0, 1, sentido='LADO')

    def test_direcao_da_folha_e_inverter_troca_o_lado(self):
        for chave, _r, _i, lado, sentido in direcao.DIRECOES:
            self.assertEqual(direcao.direcao_da_folha(lado, sentido), chave)
            self.assertEqual(direcao.lado_e_sentido(chave), (lado, sentido))
        self.assertEqual(direcao.inverter_chave('DENTRO_ESQ'), 'DENTRO_DIR')
        self.assertEqual(direcao.inverter_chave('FORA_DIR'), 'FORA_ESQ')
        self.assertEqual(direcao.inverter_chave('DENTRO_DIR'), 'DENTRO_ESQ')
        self.assertEqual(direcao.inverter_chave('FORA_ESQ'), 'FORA_DIR')
        self.assertIsNone(direcao.direcao_da_folha('ALTERNADA', 'FORA'))
        self.assertIsNone(direcao.direcao_da_folha('ESQUERDA', 'LADO'))

    def test_arco_de_abertura_aponta_para_fora_e_para_dentro(self):
        caixa = ((0.0, -510.0, 0.0), (500.0, -495.0, 2400.0))     # folha de 500 mm, frente em y = -510
        arco_fora = direcao.arco_de_abertura(caixa, 'ESQUERDA', 'FORA')
        self.assertEqual(arco_fora['dobradica'], (0.0, -510.0, 1200.0))
        self.assertEqual(len(arco_fora['pontos']), 25)
        self.assertEqual(arco_fora['pontos'][0], (500.0, -510.0, 1200.0))   # ponta fechada
        for ponto in arco_fora['pontos']:
            self.assertAlmostEqual(math.dist(ponto, arco_fora['dobradica']), 500.0, places=6)
        self.assertLess(arco_fora['aberta'][1], -510.0)      # para fora: y cai (para o ambiente)
        arco_dentro = direcao.arco_de_abertura(caixa, 'ESQUERDA', 'DENTRO')
        self.assertGreater(arco_dentro['aberta'][1], -510.0)  # para dentro: y sobe (para o armário)
        self.assertAlmostEqual(arco_dentro['aberta'][0], arco_fora['aberta'][0], places=6)
        arco_dir = direcao.arco_de_abertura(caixa, 'DIREITA', 'FORA')
        self.assertEqual(arco_dir['dobradica'], (500.0, -510.0, 1200.0))
        self.assertEqual(arco_dir['pontos'][0], (0.0, -510.0, 1200.0))
        self.assertLess(arco_dir['aberta'][1], -510.0)
        self.assertIsNone(direcao.arco_de_abertura(((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)), 'ESQUERDA'))

    def test_tipo_da_porta_e_o_que_cada_tipo_aceita(self):
        self.assertEqual(direcao.tipo_da_porta(spec_mod.Spec(porta_ativa=True)), 'GIRO')
        self.assertEqual(direcao.tipo_da_porta(spec_mod.Spec(deslizante_ativa=True)), 'CORRER')
        self.assertEqual(direcao.tipo_da_porta(spec_mod.Spec()), 'NENHUMA')
        self.assertEqual(direcao.tipo_da_porta(spec_mod.Spec(porta_ativa=True, deslizante_ativa=True)), 'CORRER')
        pode, aviso = direcao.acao_para_tipo('GIRO')
        self.assertTrue(pode)
        self.assertIsNone(aviso)
        pode, aviso = direcao.acao_para_tipo('CORRER')
        self.assertFalse(pode)
        self.assertIn('deslizante', aviso)
        pode, aviso = direcao.acao_para_tipo('NENHUMA')
        self.assertFalse(pode)
        self.assertIn('não tem porta de abrir', aviso)

    def test_spec_guarda_o_sentido_e_valida(self):
        spec = spec_mod.Spec(porta_ativa=True, porta_sentido='DENTRO')
        self.assertEqual(spec.porta_sentido, 'DENTRO')
        self.assertEqual(spec_mod.validate(spec), [])
        problemas = spec_mod.validate(spec_mod.Spec(porta_ativa=True, porta_sentido='LADO'))
        self.assertTrue(any('Sentido de abertura' in problema for problema in problemas), str(problemas))


if __name__ == '__main__':
    unittest.main()
