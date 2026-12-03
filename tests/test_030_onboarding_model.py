"""030, T006: modelo da tela inicial e do plano gratuito, sem `bpy`."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap  # noqa: E402,F401

from caffmob_draw.onboarding import model, state  # noqa: E402


class ModeloInicialTest(unittest.TestCase):
    def test_plano_gratuito_tem_nome_e_descricao(self):
        plano = state.plano_gratuito()
        self.assertEqual(plano["nome"], "Gratuito")
        self.assertIn("presente", plano["descricao"])
        self.assertEqual(plano["valor"], 0)

    def test_valores_de_referencia(self):
        self.assertEqual(state.VALOR_PADRAO, 87)
        self.assertEqual(state.VALORES, (0, 47, 87, 320))
        self.assertEqual(state.rotulo_valor(87), "R$ 87,00")
        self.assertEqual(state.rotulo_valor(0), "Gratuito")

    def test_estado_normaliza_base(self):
        estado = state.montar_estado(premium=True, chave="CAFFDRAW-x", base_url="https://mobi.caff.digital/")
        self.assertTrue(estado.premium)
        self.assertEqual(estado.base_url, "https://mobi.caff.digital")

    def test_serializacao_de_contribuicao_e_estado(self):
        contribuicao = model.contribuicao_de_dict({"valor": 87, "email": "user@example.com", "plano": "Premium"})
        self.assertEqual(contribuicao.nome_do_plano(), "Premium")
        self.assertEqual(model.contribuicao_de_dict(model.contribuicao_para_dict(contribuicao)), contribuicao)
        gratuito = model.contribuicao_de_dict({"valor": 0, "status": "free"})
        self.assertEqual(gratuito.nome_do_plano(), "Gratuito")
        estado = state.montar_estado(premium=True, chave="CAFFDRAW-x")
        self.assertEqual(model.estado_de_dict(model.estado_para_dict(estado)), estado)

    def test_serializacao_recusa_valor_fora_da_faixa(self):
        with self.assertRaises(ValueError):
            model.contribuicao_de_dict({"valor": 1})
