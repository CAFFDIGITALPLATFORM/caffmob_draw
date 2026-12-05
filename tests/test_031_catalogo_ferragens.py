"""031 — Catálogo de Ferragens v2: corrediças, dobradiças, furação, BOM e registro de assets.

Teste puro, sem `bpy`: folgas e comprimentos nominais com a RN02 (−15 mm), quantidade de dobradiças com o limiar
da elicitação v2 (RN01, 2100 mm), validação ativa RF03, mapa de
furação (caneco Ø35 12,8 mm, linha 32 mm), códigos de BOM por modelo e o loader de assets com fallback.
"""

import os
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.armario_v2 import assets_ferragens, corredica, dobradica, spec
from caffmob_draw.cutting import drilling, hardware


class CorredicaCatalogoTest(unittest.TestCase):
    def test_aliases_legados_mantidos(self):
        for codigo in ('TELESCOPICA', 'OCULTA', 'SLIM'):
            self.assertIn(codigo, corredica.MODELOS)

    def test_folgas_reais_de_mercado(self):
        self.assertEqual(corredica.folga_lateral('TELESCOPICA_H45'), 25.4)
        self.assertEqual(corredica.folga_lateral('OCULTA_TANDEM'), 12.0)
        self.assertEqual(corredica.folga_lateral('OCULTA_QUADRO'), 10.0)
        self.assertEqual(corredica.folga_lateral('LEGRABOX'), 42.0)
        self.assertEqual(corredica.folga_lateral('ROLDANA'), 25.0)

    def test_cargas_reais_de_mercado(self):
        self.assertEqual(corredica.modelo('TELESCOPICA_H45')['carga_kg'], 40.0)
        self.assertEqual(corredica.modelo('TELESCOPICA_PESADA')['carga_kg'], 90.0)
        self.assertEqual(corredica.modelo('OCULTA_TANDEM')['carga_kg'], 60.0)

    def test_legrabox_sem_laterais_mdf(self):
        self.assertFalse(corredica.modelo('LEGRABOX')['laterais_mdf'])
        self.assertFalse(corredica.modelo('MERIVOBOX')['laterais_mdf'])
        self.assertTrue(corredica.modelo('TELESCOPICA_H45')['laterais_mdf'])

    def test_largura_caixa_desconta_folga(self):
        self.assertEqual(corredica.largura_caixa(1000.0, 'TELESCOPICA_H45'), 974.6)
        self.assertEqual(corredica.largura_caixa(1000.0, 'OCULTA_QUADRO'), 990.0)
        self.assertEqual(corredica.largura_caixa(1000.0, 'LEGRABOX'), 958.0)

    def test_comprimento_nominal_aplica_folga_traseira_15mm(self):
        # RN02: C ≤ P_interna − 15 mm. Com 515 mm cabem 500 mm; com 510 mm só 450 mm.
        self.assertEqual(corredica.comprimento_nominal('TELESCOPICA', 515.0), 500.0)
        self.assertEqual(corredica.comprimento_nominal('TELESCOPICA', 510.0), 450.0)
        self.assertEqual(corredica.comprimento_nominal('TELESCOPICA_H45', 265.0), 250.0)

    def test_validar_bloqueia_corredica_maior_que_interna_menos_15mm(self):
        problemas = corredica.validar_corredica('TELESCOPICA', 480.0, 500.0)
        self.assertEqual(len(problemas), 1)
        self.assertIn("465", problemas[0])
        self.assertEqual(corredica.validar_corredica('TELESCOPICA', 515.0, 500.0), [])
        self.assertEqual(corredica.validar_corredica('TELESCOPICA', 515.0), [])

    def test_validar_exige_sincronizacao_no_toque_acima_de_600mm(self):
        self.assertEqual(len(corredica.validar_corredica('OCULTA_TOQUE', 500.0, 450.0, 700.0)), 1)
        self.assertEqual(corredica.validar_corredica('OCULTA_TOQUE', 500.0, 450.0, 600.0), [])
        self.assertEqual(corredica.validar_corredica('OCULTA_TANDEM', 500.0, 450.0, 700.0), [])

    def test_codigo_bom_por_modelo(self):
        self.assertEqual(corredica.codigo_bom('TELESCOPICA_H45', 450.0), 'CORREDICA_TELESCOPICA_H45_450')
        self.assertEqual(corredica.nome_bom('TELESCOPICA_H45', 450.0), 'Telescópica FGVTN H45 450 mm (par)')
        self.assertEqual(corredica.codigo_bom('DESCONHECIDA', 450.0), 'CORREDICA_TELESCOPICA_450')


class DobradicaCatalogoTest(unittest.TestCase):
    def test_quantidade_limiar_elicitacao_2100mm(self):
        # RN01 (elicitação v2, §6; decisão do Leonardo 2026-12-05): 4 até 2100 mm, 5 acima de 2100 mm.
        self.assertEqual(dobradica.quantidade(900.0), 2)
        self.assertEqual(dobradica.quantidade(1600.0), 3)
        self.assertEqual(dobradica.quantidade(2000.0), 4)
        self.assertEqual(dobradica.quantidade(2001.0), 4)
        self.assertEqual(dobradica.quantidade(2100.0), 4)
        self.assertEqual(dobradica.quantidade(2101.0), 5)

    def test_abertura_zero(self):
        self.assertTrue(dobradica.abertura_zero(155))
        self.assertTrue(dobradica.abertura_zero(165))
        self.assertFalse(dobradica.abertura_zero(110))

    def test_codigo_bom_padrao_mantem_generico(self):
        self.assertEqual(dobradica.codigo_bom(), 'DOBRADICA')
        self.assertEqual(dobradica.codigo_bom('RETA', 110, 'SOFT_CLOSE', 35, 'CLICK'), 'DOBRADICA')

    def test_codigo_bom_por_modelo(self):
        self.assertEqual(dobradica.codigo_bom('RETA', 155), 'DOBRADICA_RETA_155')
        self.assertEqual(dobradica.codigo_bom('CURVA', 110), 'DOBRADICA_CURVA_110')
        self.assertEqual(dobradica.codigo_bom('RETA', 110, 'TIP_ON'), 'DOBRADICA_RETA_110_TIP_ON')
        self.assertEqual(dobradica.codigo_bom('RETA', 110, 'SOFT_CLOSE', 26), 'DOBRADICA_RETA_110_C26')

    def test_validar_exige_155_165_com_gaveta_interna(self):
        problemas = dobradica.validar_dobradica('RETA', 110, tem_gaveta_interna=True)
        self.assertEqual(len(problemas), 1)
        self.assertIn("155", problemas[0])
        self.assertEqual(dobradica.validar_dobradica('RETA', 155, tem_gaveta_interna=True), [])
        self.assertEqual(dobradica.validar_dobradica('RETA', 110, tem_gaveta_interna=False), [])

    def test_validar_supercurva_exige_folga_2mm(self):
        problemas = dobradica.validar_dobradica('SUPERCURVA', 110, folga_perimetral_mm=1.5)
        self.assertEqual(len(problemas), 1)
        self.assertEqual(dobradica.validar_dobradica('SUPERCURVA', 110, folga_perimetral_mm=2.0), [])

    def test_pecas_gravam_configuracao_e_mantem_quantidade(self):
        caixa = ((0.0, -500.0, 0.0), (500.0, -485.0, 900.0))
        itens = dobradica.pecas(caixa, 'ESQUERDA', 1, tipo='CURVA', angulo=155, tecnologia='TIP_ON', caneco=26)
        # Sem malha (CURVA 155): a articulada procedural — 2 dobradiças × 5 partes (placa, copo, braço, elo 2, elo 3).
        self.assertEqual(len(itens), 10)
        self.assertTrue(all(item['dobradica_tipo'] == 'CURVA' for item in itens))
        self.assertTrue(all(item['dobradica_angulo'] == 155 for item in itens))
        self.assertTrue(all(item['caneco_mm'] == 26 for item in itens))
        self.assertEqual([item['ferragem'] for item in itens],
                         [dobradica.DOBRADICA_PLACA, dobradica.DOBRADICA_COPO, dobradica.DOBRADICA_BRACO,
                          dobradica.DOBRADICA_ELO_2, dobradica.DOBRADICA_ELO_3] * 2)
        padrao = dobradica.pecas(caixa, 'ESQUERDA', 1)
        self.assertTrue(all(item['dobradica_tipo'] == 'RETA' and item['dobradica_angulo'] == 110
                            for item in padrao))


class SpecValidacaoTest(unittest.TestCase):
    def test_spec_padrao_valido(self):
        self.assertEqual(spec.validate(spec.Spec()), [])

    def test_spec_bloqueia_corredica_manual_maior_que_interna_menos_15mm(self):
        # Profundidade 510 − frente 15 = 495 mm úteis; RN02 permite no máximo 480 mm.
        problemas = spec.validate(spec.Spec(profundidade=510.0, corredica_comprimento=500.0))
        self.assertTrue(any("480" in problema for problema in problemas))

    def test_spec_supercurva_exige_folga_perimetral(self):
        problemas = spec.validate(spec.Spec(dobradica_tipo='SUPERCURVA', folga_superior=1.0, folga_inferior=1.0))
        self.assertTrue(any("supercurva" in problema for problema in problemas))
        valido = spec.validate(spec.Spec(dobradica_tipo='SUPERCURVA', folga_superior=2.0, folga_inferior=2.0))
        self.assertEqual(valido, [])


class DrillingFerragensTest(unittest.TestCase):
    def test_caneco_35_tem_profundidade_12_8mm(self):
        furo = drilling.furo_caneco(35)
        self.assertEqual((furo['diameter_mm'], furo['depth_mm']), (35, 12.8))

    def test_caneco_26_so_grava_diametro(self):
        furo = drilling.furo_caneco(26)
        self.assertEqual(furo['diameter_mm'], 26)
        self.assertIsNone(furo['depth_mm'])

    def test_furos_linha_32(self):
        self.assertEqual(drilling.furos_linha_32(450.0), [37.0, 69.0, 101.0, 133.0, 165.0, 197.0, 229.0,
                                                          261.0, 293.0, 325.0, 357.0, 389.0, 421.0])
        self.assertEqual(drilling.furos_linha_32(100.0), [37.0, 69.0])


class HardwareBomTest(unittest.TestCase):
    def test_nomes_dos_codigos_por_modelo(self):
        self.assertIn('DOBRADICA_RETA_155', hardware.NAMES)
        self.assertIn('DOBRADICA_SUPERCURVA_110', hardware.NAMES)


class AssetsFerragensTest(unittest.TestCase):
    def test_registro_mapeia_assets_existentes(self):
        registro = assets_ferragens.carregar_registro()
        self.assertEqual(registro.get('versao'), 1)
        caminho = assets_ferragens.arquivo_da_corredica('TELESCOPICA', registro)
        self.assertIsNotNone(caminho)
        self.assertTrue(os.path.exists(caminho))
        self.assertTrue(caminho.endswith('slide-st48-0200-0.obj'))

    def test_modelo_sem_asset_cai_no_fallback(self):
        registro = assets_ferragens.carregar_registro()
        self.assertIsNone(assets_ferragens.arquivo_da_corredica('LEGRABOX', registro))
        self.assertIsNone(assets_ferragens.arquivo_da_corredica('DESCONHECIDA', registro))
        self.assertIsNone(assets_ferragens.arquivo_da_dobradica('RETA', 155, registro))

    def test_dobradica_padrao_tem_asset_e_registro_invalido_nao_falha(self):
        registro = assets_ferragens.carregar_registro()
        caminho = assets_ferragens.arquivo_da_dobradica('RETA', 110, registro)
        self.assertIsNotNone(caminho)
        self.assertTrue(os.path.exists(caminho))
        self.assertEqual(assets_ferragens.carregar_registro(raiz_pacote='/nao/existe'), {})
        self.assertIsNone(assets_ferragens.arquivo_da_corredica('TELESCOPICA', {}))


if __name__ == '__main__':
    unittest.main()
