"""032 — Nicho com LED: recuo da prateleira, perfil, energia, validação, canaleta e BOM.

Teste puro, sem `bpy`: a profundidade da prateleira (`P_prat = P_ext − E_fundo − Recuo_tras − Recuo_front`), o
recuo frontal automático (15 mm no geral, 35 mm com LED lateral), o comprimento do perfil por modo, a energia por
metro linear e a emissão pela intensidade, as cores por temperatura, a validação de incompatibilidade (nicho com
portas, LED lateral sem profundidade, temperatura/intensidade fora da faixa), a canaleta 17×8 mm na usinagem e o
perfil em metros no BOM — sem duplicar o `KIT_LED` antigo (`bom.acessorios`, ligado ao `acessorio_led`).
"""

import importlib
import math
import sys
import types
import unittest

import _bootstrap  # noqa: F401


def _importar_com_bpy_falso(nome):
    """Importa com um `bpy` mínimo, como `test_017_corte.py`: só `exibicao` (via `build`) importa `bpy` no topo
    (`bpy.app.handlers.persistent`) e nenhuma função exercitada aqui chama `bpy`."""
    proprio = 'bpy' not in sys.modules
    if proprio:
        falso = types.ModuleType('bpy')
        handlers = types.ModuleType('bpy.app.handlers')
        handlers.persistent = lambda funcao: funcao
        app = types.ModuleType('bpy.app')
        app.handlers = handlers
        app.version = (5, 2, 0)
        falso.app = app
        sys.modules['bpy'] = falso
        sys.modules['bpy.app'] = app
        sys.modules['bpy.app.handlers'] = handlers
    try:
        return importlib.import_module(nome)
    finally:
        if proprio:
            for nome_falso in ('bpy.app.handlers', 'bpy.app', 'bpy'):
                sys.modules.pop(nome_falso, None)


from caffmob_draw.armario_v2 import bom as bom_mod  # noqa: E402
from caffmob_draw.armario_v2 import nicho, spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos as vaos_mod  # noqa: E402

build_mod = _importar_com_bpy_falso('caffmob_draw.armario_v2.build')


def _spec(**extras):
    base = dict(largura=1000.0, altura=2000.0, profundidade=500.0, lateral_esq_ativa=True,
                lateral_dir_ativa=True, base_inf_ativa=True, base_sup_ativa=True, nicho=True)
    base.update(extras)
    return spec_mod.Spec(**base)


def _prateleira(posicao=1000.0, recuo_frente=0.0, recuo_tras=0.0):
    return vaos_mod.Divisao('t1', vaos_mod.HORIZONTAL, 's0', posicao, vaos_mod.MOVEL, 15.0,
                            recuo_tras, recuo_frente)


class NichoMedidasTest(unittest.TestCase):
    def test_profundidade_da_prateleira(self):
        self.assertEqual(nicho.prateleira_profundidade(500.0, 6.0, 0.0, 15.0), 479.0)
        self.assertEqual(nicho.prateleira_profundidade(500.0, 15.0, 15.0, 35.0), 435.0)

    def test_recuo_frontal_minimo(self):
        self.assertEqual(nicho.recuo_frontal_minimo(nicho.PRAT_FRENTE), 15.0)
        self.assertEqual(nicho.recuo_frontal_minimo(nicho.PRAT_FUNDO), 15.0)
        self.assertEqual(nicho.recuo_frontal_minimo(nicho.TOPO_BASE), 15.0)
        self.assertEqual(nicho.recuo_frontal_minimo(nicho.LATERAIS), 35.0)

    def test_build_impoe_recuo_automatico_no_nicho(self):
        # Prateleira sem recuo gravado: no nicho a frente recua 15 mm; com LED lateral, 35 mm.
        for posicao, esperado in (('PRAT_FRENTE', -485.0), ('LATERAIS', -465.0)):
            spec = _spec(led_ativo=True, led_posicao=posicao)
            pecas = build_mod.pecas(spec, [_prateleira()])
            prateleira = next(p for p in pecas if p['papel'] == 'PRATELEIRA')
            self.assertEqual(prateleira['box'][0][1], esperado, posicao)

    def test_build_sem_nicho_mantem_recuo_gravado(self):
        spec = _spec(nicho=False)
        pecas = build_mod.pecas(spec, [_prateleira()])
        prateleira = next(p for p in pecas if p['papel'] == 'PRATELEIRA')
        self.assertEqual(prateleira['box'][0][1], -500.0)


class NichoPerfilEnergiaTest(unittest.TestCase):
    def test_comprimento_do_perfil_por_modo(self):
        spec = _spec(espessura_lateral=18.0)
        # Largura interna 1000 − 2·18 = 964; altura interna 2000 − 2·15 = 1970.
        self.assertEqual(nicho.comprimento_perfil_mm(spec, nicho.PRAT_FRENTE, 2), 1928.0)
        self.assertEqual(nicho.comprimento_perfil_mm(spec, nicho.PRAT_FUNDO, 3), 2892.0)
        self.assertEqual(nicho.comprimento_perfil_mm(spec, nicho.LATERAIS, 2), 3940.0)
        self.assertEqual(nicho.comprimento_perfil_mm(spec, nicho.TOPO_BASE, 2), 1928.0)
        self.assertEqual(nicho.metros_perfil(spec, nicho.PRAT_FRENTE, 2), 1.93)

    def test_tamanho_da_luz(self):
        self.assertAlmostEqual(nicho.tamanho_luz_m(_spec(espessura_lateral=18.0)), 0.954)

    def test_energia_por_metro_linear(self):
        # 20 W/m padrão: 1,93 m a 80% valem 30,88 W; a 0% apaga; a 100% valem 38,6 W.
        self.assertAlmostEqual(nicho.energia_luz_watts(1.93, 80.0), 30.88)
        self.assertEqual(nicho.energia_luz_watts(1.93, 0.0), 0.0)
        self.assertAlmostEqual(nicho.energia_luz_watts(1.93, 100.0), 38.6)
        self.assertAlmostEqual(nicho.energia_luz_watts(1.0, 100.0, 15.0), 15.0)
        self.assertAlmostEqual(nicho.energia_luz_watts(1.0, 100.0, 25.0), 25.0)

    def test_emissao_pela_intensidade(self):
        self.assertEqual(nicho.emissao_forca(100.0), 8.0)
        self.assertEqual(nicho.emissao_forca(50.0), 4.0)
        self.assertEqual(nicho.emissao_forca(0.0), 0.0)

    def test_cor_por_temperatura(self):
        self.assertEqual(nicho.cor_temperatura_rgb(2700), (255 / 255.0, 180 / 255.0, 107 / 255.0))
        self.assertEqual(nicho.cor_temperatura_rgb(3000), (255 / 255.0, 209 / 255.0, 163 / 255.0))
        self.assertEqual(nicho.cor_temperatura_rgb(4000), (255 / 255.0, 244 / 255.0, 232 / 255.0))
        self.assertEqual(nicho.cor_temperatura_rgb(6000), (230 / 255.0, 242 / 255.0, 255 / 255.0))
        self.assertEqual(nicho.cor_temperatura_rgb(9999), nicho.cor_temperatura_rgb(3000))


class NichoValidacaoTest(unittest.TestCase):
    def test_nicho_ok_sem_led(self):
        self.assertEqual(nicho.validar_nicho(_spec()), [])

    def test_nicho_com_porta_bloqueia(self):
        problemas = nicho.validar_nicho(_spec(porta_ativa=True))
        self.assertEqual(len(problemas), 1)
        self.assertIn("portas", problemas[0])

    def test_nicho_com_deslizante_bloqueia(self):
        self.assertTrue(nicho.validar_nicho(_spec(deslizante_ativa=True)))

    def test_temperatura_e_intensidade_fora_da_faixa(self):
        spec = _spec(led_ativo=True, led_temperatura=5000, led_intensidade=120.0)
        problemas = nicho.validar_nicho(spec)
        self.assertEqual(len(problemas), 2)

    def test_led_lateral_sem_profundidade_util_bloqueia(self):
        # Nicho raso (100 mm) com prateleira recuada 60 mm atrás: 100 − 6 − 60 − 35 < 0.
        spec = _spec(led_ativo=True, led_posicao='LATERAIS', profundidade=100.0)
        self.assertTrue(nicho.validar_nicho(spec, [_prateleira(recuo_tras=60.0)]))
        self.assertEqual(nicho.validar_nicho(spec, [_prateleira()]), [])

    def test_validar_do_spec_inclui_o_nicho(self):
        problemas = spec_mod.validate(_spec(porta_ativa=True))
        self.assertTrue(any("portas" in problema for problema in problemas))

    def test_spread_dentro_da_faixa(self):
        self.assertTrue(nicho.LUZ_SPREAD_MIN_GRAUS <= nicho.LUZ_SPREAD_PADRAO_GRAUS <= nicho.LUZ_SPREAD_MAX_GRAUS)
        self.assertAlmostEqual(math.radians(nicho.LUZ_SPREAD_PADRAO_GRAUS), 2.094, places=3)


class NichoUsinagemBomTest(unittest.TestCase):
    def test_canaleta_17x8(self):
        canaleta = nicho.canaleta_usinagem(nicho.PRAT_FRENTE)
        self.assertEqual((canaleta['largura'], canaleta['profundidade']), (17.0, 8.0))
        self.assertEqual(canaleta['tipo'], 'CANALETA_LED')

    def test_usinagem_por_papel_e_modo(self):
        spec = _spec(led_ativo=True, led_posicao='PRAT_FRENTE')
        self.assertEqual(len(nicho.usinagens_da_peca(spec, 'PRATELEIRA')), 1)
        self.assertEqual(nicho.usinagens_da_peca(spec, 'LATERAL'), [])
        spec_lat = _spec(led_ativo=True, led_posicao='LATERAIS')
        self.assertEqual(len(nicho.usinagens_da_peca(spec_lat, 'LATERAL')), 1)
        self.assertEqual(nicho.usinagens_da_peca(spec_lat, 'BASE_SUP'), [])
        spec_topo = _spec(led_ativo=True, led_posicao='TOPO_BASE')
        self.assertEqual(len(nicho.usinagens_da_peca(spec_topo, 'BASE_SUP')), 1)
        self.assertEqual(nicho.usinagens_da_peca(_spec(led_ativo=False), 'PRATELEIRA'), [])

    def test_pecas_trazem_a_canaleta(self):
        spec = _spec(led_ativo=True, led_posicao='PRAT_FRENTE')
        pecas = build_mod.pecas(spec, [_prateleira()])
        prateleira = next(p for p in pecas if p['papel'] == 'PRATELEIRA')
        tipos = [item['tipo'] for item in prateleira.get('usinagens') or []]
        self.assertIn('CANALETA_LED', tipos)

    def test_linhas_bom_perfil_em_metros(self):
        linhas = nicho.linhas_bom(1.93)
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]['code'], 'PERFIL_LED')
        self.assertEqual((linhas[0]['quantity'], linhas[0]['unit']), (1.93, 'm'))
        self.assertEqual(nicho.linhas_bom(0.0), [])

    def test_kit_led_antigo_nao_duplica(self):
        # Só o acessorio_led antigo gera KIT_LED; o LED do nicho gera PERFIL_LED em metros.
        spec = _spec(led_ativo=True, led_posicao='PRAT_FRENTE')
        codigos = [linha['code'] for linha in bom_mod.acessorios(spec, 0, 0.0, 1.93)]
        self.assertEqual(codigos, ['PERFIL_LED'])
        spec_kit = _spec(led_ativo=True, led_posicao='PRAT_FRENTE', acessorio_led=True)
        codigos = [linha['code'] for linha in bom_mod.acessorios(spec_kit, 0, 0.0, 1.93)]
        self.assertEqual(codigos, ['KIT_LED', 'PERFIL_LED'])
        self.assertEqual(bom_mod.acessorios(_spec(), 0, 0.0, 0.0), [])


if __name__ == '__main__':
    unittest.main()
