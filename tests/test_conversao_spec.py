"""Ensaios puros da matemática do "Converter em armário" (029).

A conversão peça por peça recebe as caixas das peças **em milímetros de mundo** e devolve os campos do `Spec`. A
convenção do addon (spec.py, build.py) é: `largura` no X, `altura` no Z e `profundidade` no Y; a porta fica fora das
medidas externas porque fica à frente do armário e inflaria a profundidade.

Estes ensaios existem porque a conferência na sessão real comparou, por engano, uma raiz antiga e acusou medidas
erradas (609 × 709 × 600 mm para uma caixa de 600 × 500 × 800). O cálculo estava certo; o teste fixa o número e o
caso descentralizado, para a próxima conferência não depender de olhar.
"""

import unittest

import _bootstrap  # noqa: F401  (registra caffmob_draw e os subpacotes vazios)

from caffmob_draw.armario_v2 import converter, spec as spec_mod  # noqa: E402


def caixa_do_armario(base=(0.0, 0.0, 0.0)):
    """As cinco chapas de um armário 600 × 500 × 800 mm, com as espessuras reais, na origem pedida.

    X é a largura, Y a profundidade (de −500 a 0, como no `build`) e Z a altura.
    """
    x, y, z = base
    return {
        'lateral_esq': ((x, y, z), (x + 18.0, y + 500.0, z + 800.0)),
        'lateral_dir': ((x + 582.0, y, z), (x + 600.0, y + 500.0, z + 800.0)),
        'base_inf': ((x + 18.0, y, z), (x + 582.0, y + 500.0, z + 18.0)),
        'base_sup': ((x + 18.0, y, z + 782.0), (x + 582.0, y + 500.0, z + 800.0)),
        'fundo': ((x + 18.0, y, z + 18.0), (x + 582.0, y + 6.0, z + 782.0)),
    }


class MedidasDaConversao(unittest.TestCase):
    def test_caixa_conhecida_vira_largura_altura_profundidade_do_spec(self):
        campos = converter.spec_das_pecas(caixa_do_armario())
        self.assertEqual((campos['largura'], campos['altura'], campos['profundidade']), (600.0, 800.0, 500.0))

    def test_pecas_descentralizadas_mantem_as_medidas(self):
        """O que vale é a extensão da caixa, não onde ela está na cena."""
        for base in ((2000.0, -1500.0, 300.0), (-3400.0, 800.0, 0.0), (0.0, 0.0, 0.0)):
            with self.subTest(base=base):
                campos = converter.spec_das_pecas(caixa_do_armario(base))
                self.assertEqual((campos['largura'], campos['altura'], campos['profundidade']),
                                 (600.0, 800.0, 500.0))

    def test_porta_fica_fora_das_medidas_externas(self):
        caixas = caixa_do_armario()
        caixas['porta'] = ((0.0, 20.0, 0.0), (600.0, 38.0, 800.0))       # 18 mm à frente do armário
        campos = converter.spec_das_pecas(caixas)
        self.assertEqual((campos['largura'], campos['altura'], campos['profundidade']), (600.0, 800.0, 500.0))
        self.assertTrue(campos['porta_ativa'])

    def test_sem_nenhuma_peca_nao_ha_spec(self):
        self.assertIsNone(converter.spec_das_pecas({}))

    def test_flags_de_presenca_seguem_as_pecas_apontadas(self):
        caixas = caixa_do_armario()
        del caixas['fundo']
        campos = converter.spec_das_pecas(caixas)
        self.assertTrue(campos['lateral_esq_ativa'])
        self.assertTrue(campos['base_sup_ativa'])
        self.assertFalse(campos['fundo_ativo'])
        self.assertFalse(campos['porta_ativa'])

    def test_espessura_entra_no_enum_do_contrato(self):
        campos = converter.spec_das_pecas(caixa_do_armario())
        self.assertEqual(campos['espessura_lateral'], 18.0)
        self.assertEqual(campos['espessura_fundo'], 6.0)
        for campo, valor in campos.items():
            if campo in spec_mod.THICKNESS_FIELDS:
                self.assertIn(float(valor), spec_mod.THICKNESSES)

    def test_espessura_fora_da_tabela_encosta_no_valor_mais_proximo(self):
        caixas = caixa_do_armario()
        # 16 mm não existe no contrato: as duas laterais com 16 mm porque o spec tem uma espessura só de lateral e a
        # última peça do papel vence — a divergência entre as duas laterais é decisão do modelo, não deste teste.
        caixas['lateral_esq'] = ((0.0, 0.0, 0.0), (16.0, 500.0, 800.0))
        caixas['lateral_dir'] = ((584.0, 0.0, 0.0), (600.0, 500.0, 800.0))
        self.assertEqual(converter.spec_das_pecas(caixas)['espessura_lateral'], 15.0)
        self.assertEqual(converter.mm_no_enum(16.0), 15.0)
        self.assertEqual(converter.mm_no_enum(24.0), 25.0)
        self.assertEqual(converter.mm_no_enum(7.0), 6.0)

    def test_spec_valida_as_medidas_da_conversao(self):
        campos = converter.spec_das_pecas(caixa_do_armario())
        self.assertEqual(spec_mod.validate(spec_mod.Spec(**campos)), [])


if __name__ == '__main__':
    unittest.main()
