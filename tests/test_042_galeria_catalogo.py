"""042 — Catálogo integral da galeria (Pacote E): dados, spec, cantos, peças avulsas e BOM.

Teste puro, sem `bpy` (o `bpy` falso só existe para o import tardio de `build` em `cantos._peca`,
como em `test_032_nicho_led.py`): o catálogo com 92 armários sem avisos, a altura por modelo, os novos
`door_swing` (SLIDE/BIFOLD) e `corner_kind` (CR), a validação do spec de canto, as folhas bifold, a
orientação do puxador, a espessura parametrizada do rodapé, os itens de BOM (pistão, bifold, borda de
alumínio), a geometria de canto (prisma em L, oblíquo, faixa da frente, testa) e as peças avulsas.
O `preset()`/`montar()` e a inserção no Blender ficam em `tests/blender_042_galeria_catalogo.py`.
"""

import sys
import types
import unittest

import _bootstrap  # noqa: F401


def _instalar_bpy_falso():
    """`bpy` mínimo persistente neste arquivo (só o import de `exibicao` via `build` precisa dele)."""
    if 'bpy' in sys.modules:
        return
    falso = types.ModuleType('bpy')
    handlers = types.ModuleType('bpy.app.handlers')
    handlers.persistent = lambda funcao: funcao
    translations = types.ModuleType('bpy.app.translations')
    translations.pgettext_iface = lambda msgid, context=None: msgid
    app = types.ModuleType('bpy.app')
    app.handlers = handlers
    app.translations = translations
    app.version = (5, 2, 0)
    falso.app = app
    sys.modules['bpy'] = falso
    sys.modules['bpy.app'] = app
    sys.modules['bpy.app.handlers'] = handlers
    sys.modules['bpy.app.translations'] = translations


_instalar_bpy_falso()

from caffmob_draw.armario_v2 import base as base_mod  # noqa: E402
from caffmob_draw.armario_v2 import bom as bom_mod  # noqa: E402
from caffmob_draw.armario_v2 import build as build_mod  # noqa: E402
from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import catalogo_galeria  # noqa: E402
from caffmob_draw.armario_v2 import dobradica as dobradica_mod  # noqa: E402
from caffmob_draw.armario_v2 import gavetas as gavetas_mod  # noqa: E402
from caffmob_draw.armario_v2 import misto as misto_mod  # noqa: E402
from caffmob_draw.armario_v2 import pecas_avulsas as pecas_mod  # noqa: E402
from caffmob_draw.armario_v2 import portas as portas_mod  # noqa: E402
from caffmob_draw.armario_v2 import puxadores as puxadores_mod  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos as vaos_mod  # noqa: E402
from caffmob_draw.library_panel import models_core as mc  # noqa: E402


def _spec(**campos):
    """Armário de 950 × 720 × 560 mm com as quatro chapas da caixa presentes."""
    base = dict(largura=950.0, altura=720.0, profundidade=560.0,
                lateral_esq_ativa=True, lateral_dir_ativa=True,
                base_inf_ativa=True, base_sup_ativa=True, fundo_ativo=True, porta_ativa=True)
    base.update(campos)
    return spec_mod.Spec(**base)


def _quadro(spec):
    """Quadro do `build.pecas` para o spec (largura 950, profundidade 560)."""
    return {'x0': -475.0, 'x1': 475.0, 'y_frente': -560.0, 'y_tras': 0.0, 'altura': 720.0,
            'esq': 15.0, 'dir_': 15.0, 'inf': 15.0, 'sup': 15.0, 'esp_porta': 15.0,
            'esp_lateral': 15.0, 'lat_esq': True, 'lat_dir': True, 'base_inf': True,
            'base_sup': True, 'fundo': True, 'porta': True}


class CatalogoTest(unittest.TestCase):
    def test_catalogo_tem_92_armarios_sem_avisos(self):
        cabs, _openings, warnings = mc.parse_all(mc.CATALOG.read_text(encoding='utf-8'))
        self.assertEqual(warnings, [])
        self.assertEqual(len(cabs), 92)
        por_id = {m.id: m for m in cabs}
        for nicho in ('nicho_600', 'nicho_led_600', 'nicho_led_800'):
            self.assertIn(nicho, por_id)
            self.assertEqual(por_id[nicho].door_swing, 'NONE')
            self.assertEqual(por_id[nicho].cabinet_type, 'BASE')

    def test_altura_por_modelo_nos_sup(self):
        cabs, _avisos = mc.load_all_cabinets()
        por_id = {m.id: m for m in cabs}
        self.assertEqual(por_id['sup_baixo_l_esq_800'].height_mm, 400)
        self.assertEqual(por_id['sup_medio_l_esq_800'].height_mm, 700)
        self.assertEqual(por_id['sup_alto_l_esq_800'].height_mm, 1050)
        self.assertEqual(por_id['balcao_2p'].height_mm, 0)

    def test_novos_swing_e_canto_parseados(self):
        cabs, _avisos = mc.load_all_cabinets()
        por_id = {m.id: m for m in cabs}
        self.assertEqual(por_id['aereo_correr_2p_1200'].door_swing, 'SLIDE')
        self.assertEqual(por_id['aereo_bifold_2p_800'].door_swing, 'BIFOLD')
        self.assertEqual(por_id['canto_cr_esq_950'].corner_kind, 'CR')
        self.assertEqual(por_id['canto_cr_dir_950'].corner_side, 'DIR')
        self.assertEqual(por_id['canto_obliquo_1p_ajust_900'].testa_mm, 30)
        self.assertEqual(por_id['canto_l_esq_950'].right_width_mm, 950)

    def test_gaveteiros_ct_com_layout_do_catalogo(self):
        cabs, _avisos = mc.load_all_cabinets()
        por_id = {m.id: m for m in cabs}
        self.assertEqual(por_id['gaveteiro_ct_4g_950'].drawers, 4)
        self.assertEqual(por_id['gaveteiro_ct_2gav_950'].drawers, 2)
        self.assertEqual(por_id['ilha_vazado_led'].door_swing, 'NONE')

    def test_obliquo_1p_400_nos_tres_sup(self):
        """Oblíquo 1P, largura padrão 400 mm (Leonardo, 2026-12-04)."""
        cabs, _avisos = mc.load_all_cabinets()
        por_id = {m.id: m for m in cabs}
        for modelo_id, altura in (('sup_baixo_obliquo_1p_400', 400),
                                  ('sup_medio_obliquo_1p_400', 700),
                                  ('sup_alto_obliquo_1p_400', 1050)):
            self.assertEqual(por_id[modelo_id].width_mm, 400)
            self.assertEqual(por_id[modelo_id].height_mm, altura)
            self.assertEqual(por_id[modelo_id].corner_kind, 'OBLIQUE')
            self.assertEqual(por_id[modelo_id].door_swing, 'LEFT')

    def test_rotulos_sem_abreviacoes(self):
        """Rótulos por extenso (Leonardo, 2026-12-04): sem CR/Ct/Sup/1P/2P; os IDs não mudam."""
        import json
        import re
        dados = json.loads(mc.CATALOG.read_text(encoding='utf-8'))
        abreviacao = re.compile(r'\b(CR|Ct|Sup|Esq|Dir|[123]P)\b')
        for item in list(dados.get('models') or []) + list(dados.get('presets') or []):
            self.assertNotRegex(str(item.get('label', '')), abreviacao, item.get('id'))
        cabs, _avisos = mc.load_all_cabinets()
        por_id = {m.id: m for m in cabs}
        self.assertEqual(por_id['gaveteiro_ct_4g_950'].label, 'Gaveteiro de Canto 4 gavetas 950')
        self.assertEqual(por_id['sup_baixo_cr_esq_800'].label,
                         'Superior Baixo Canto Reto esquerdo 800')
        self.assertEqual(por_id['sup_baixo_l_2p_esq_800'].label,
                         'Superior Baixo em L 2 portas esquerdo 800')

    def test_misto_lado_a_lado_no_json_e_basculante_empilhado(self):
        """Mistos lado a lado (Leonardo, 2026-12-04); o basculante segue empilhado."""
        import json
        dados = json.loads(mc.CATALOG.read_text(encoding='utf-8'))
        por_id = {item['id']: item for item in dados.get('presets') or []}
        for modelo_id in ('aereo_misto_1p_4g_400', 'aereo_misto_2p_4g_600',
                          'aereo_misto_1p_2gav_300', 'aereo_misto_2p_2gav_600',
                          'aereo_misto_1p_1g_2gav_300', 'aereo_misto_2p_1g_2gav_600'):
            self.assertTrue(por_id[modelo_id].get('misto_lado_a_lado'))
            self.assertEqual(por_id[modelo_id].get('misto_fracao'), 0.55)
            self.assertNotIn('porta_abaixo', por_id[modelo_id])
        basculante = por_id['aereo_basculante_3gav_1b_800']
        self.assertTrue(basculante.get('porta_abaixo'))
        self.assertEqual(basculante.get('bloco_fracao'), 0.55)
        self.assertNotIn('misto_lado_a_lado', basculante)


class MistoLadoTest(unittest.TestCase):
    """Lado do misto lado a lado (Leonardo, 2026-12-04): as duas opções existem e o usuário escolhe."""

    def test_spec_traz_gavetas_a_direita_como_padrao_e_valida_o_lado(self):
        self.assertEqual(spec_mod.Spec().misto_lado, 'DIREITA')
        self.assertEqual(spec_mod.validate(_spec(misto_lado_a_lado=True, misto_lado='ESQUERDA')), [])
        self.assertEqual(spec_mod.validate(_spec(misto_lado_a_lado=True, misto_lado='DIREITA')), [])
        problemas = spec_mod.validate(_spec(misto_lado_a_lado=True, misto_lado='MEIO'))
        self.assertTrue(any('Lado do misto' in problema for problema in problemas))

    def test_posicao_do_montante_nos_dois_lados(self):
        self.assertAlmostEqual(misto_mod.posicao_montante(920.0, 0.55, 'DIREITA'), 414.0)
        self.assertAlmostEqual(misto_mod.posicao_montante(920.0, 0.55, 'ESQUERDA'), 506.0)
        self.assertAlmostEqual(misto_mod.posicao_montante(920.0, 0.55, 'LADO'), 414.0)
        self.assertAlmostEqual(misto_mod.posicao_montante(920.0, 0.0, 'DIREITA'), 460.0)

    def _estrutura(self, lado='DIREITA'):
        """Montante + prateleira na coluna das portas + 2 gavetas, largura interna 920 mm."""
        if lado == 'DIREITA':
            posicao, vao_gavetas, vao_portas = 414.0, 's0.b', 's0'
        else:
            posicao, vao_gavetas, vao_portas = 506.0, 's0', 's0.b'
        divisoes = [vaos_mod.Divisao('m1', vaos_mod.VERTICAL, vaos_mod.RAIZ, posicao,
                                     vaos_mod.FIXA, 15.0),
                    vaos_mod.Divisao('p1', vaos_mod.HORIZONTAL, vao_portas, 300.0,
                                     vaos_mod.MOVEL, 15.0)]
        gavetas = [gavetas_mod.Gaveta('g0', vao_gavetas, 0, 200.0, 's_cf_reta'),
                   gavetas_mod.Gaveta('g1', vao_gavetas, 1, 200.0, 's_cf_reta')]
        return divisoes, gavetas, []

    def test_espelhar_troca_as_colunas_e_espelha_o_montante(self):
        divisoes, gavetas, internos = self._estrutura('DIREITA')
        espelhado = misto_mod.espelhar_misto(divisoes, gavetas, internos, 920.0, 'ESQUERDA')
        self.assertIsNotNone(espelhado)
        novas_divisoes, novas_gavetas, _novos_internos = espelhado
        montante = next(d for d in novas_divisoes if d.eixo == vaos_mod.VERTICAL)
        self.assertEqual(montante.posicao, 491.0)      # 920 − 414 − 15: as colunas trocam de lugar
        self.assertEqual(montante.vao, vaos_mod.RAIZ)
        self.assertEqual([g.vao for g in novas_gavetas], ['s0', 's0'])
        prateleira = next(d for d in novas_divisoes if d.eixo == vaos_mod.HORIZONTAL)
        self.assertEqual(prateleira.vao, 's0.b')       # a prateleira segue a coluna das portas
        # E o espelho inverso volta à estrutura original.
        de_volta = misto_mod.espelhar_misto(novas_divisoes, novas_gavetas, [], 920.0, 'DIREITA')
        self.assertEqual(de_volta[0], divisoes)
        self.assertEqual(de_volta[1], gavetas)

    def test_espelhar_recusa_sem_mudar_nada_fora_do_catalogo(self):
        divisoes, gavetas, internos = self._estrutura('DIREITA')
        self.assertIsNone(misto_mod.espelhar_misto(divisoes, gavetas, internos, 920.0, 'DIREITA'))
        self.assertIsNone(misto_mod.espelhar_misto(divisoes, [], internos, 920.0, 'ESQUERDA'))
        misturadas = [gavetas[0], gavetas_mod.Gaveta('g2', 's0', 2, 200.0, 's_cf_reta')]
        self.assertIsNone(misto_mod.espelhar_misto(divisoes, misturadas, internos, 920.0, 'ESQUERDA'))
        duas = divisoes + [vaos_mod.Divisao('m2', vaos_mod.VERTICAL, vaos_mod.RAIZ, 700.0,
                                           vaos_mod.FIXA, 15.0)]
        self.assertIsNone(misto_mod.espelhar_misto(duas, gavetas, internos, 920.0, 'ESQUERDA'))

    def test_pecas_do_misto_nos_dois_lados(self):
        """As portas ficam na coluna das portas e as gavetas na delas, nos dois lados."""
        for lado, vao_gavetas in (('DIREITA', 's0.b'), ('ESQUERDA', 's0')):
            spec = _spec(misto_lado_a_lado=True, misto_lado=lado, porta_folhas=1)
            posicao = misto_mod.posicao_montante(920.0, 0.55, lado)
            divisoes = [vaos_mod.Divisao('m1', vaos_mod.VERTICAL, vaos_mod.RAIZ, posicao,
                                         vaos_mod.FIXA, 15.0)]
            gavetas = [gavetas_mod.Gaveta('g0', vao_gavetas, 0, 200.0, 's_cf_reta'),
                       gavetas_mod.Gaveta('g1', vao_gavetas, 1, 200.0, 's_cf_reta')]
            itens = build_mod.pecas(spec, divisoes, gavetas)
            portas = [i for i in itens if i['papel'] == 'PORTA']
            frentes = [i for i in itens if i['papel'] == 'FRENTE_GAVETA']
            divisorias = [i for i in itens if i['papel'] == 'DIVISORIA']
            self.assertEqual(len(portas), 1, lado)
            self.assertEqual(len(frentes), 2, lado)
            self.assertEqual(len(divisorias), 1, lado)
            x_porta = (portas[0]['box'][0][0], portas[0]['box'][1][0])
            x_frente = (min(f['box'][0][0] for f in frentes), max(f['box'][1][0] for f in frentes))
            if lado == 'DIREITA':
                self.assertLess(x_porta[1], x_frente[0], lado)
            else:
                self.assertLess(x_frente[1], x_porta[0], lado)

    def test_miniatura_correr_bifold_e_cr(self):
        caixa = (0.0, 0.0, 140.0, 140.0)
        correr = mc.thumb_shapes('WALL', 1200, 700, 1500, 'SLIDE', 1, caixa)
        self.assertEqual(len(correr['doors']), 2)
        self.assertLess(correr['doors'][1][0], correr['doors'][0][0] + correr['doors'][0][2])
        bifold = mc.thumb_shapes('WALL', 800, 700, 1500, 'BIFOLD', 1, caixa)
        self.assertGreaterEqual(len(bifold['doors']), 3)
        cr = mc.thumb_shapes('BASE', 950, 720, 0, 'LEFT', 0, caixa, corner_kind='CR',
                             right_width_mm=350)
        self.assertEqual(len(cr['doors']), 2)
        self.assertLess(cr['doors'][0][2], cr['doors'][1][2])


class MistoDobradicaTest(unittest.TestCase):
    """Dobradiça da porta do misto (Leonardo, 2026-12-04): o projetista escolhe o lado da dobradiça."""

    def test_spec_traz_padrao_como_padrao_e_valida_a_opcao(self):
        self.assertEqual(spec_mod.Spec().misto_dobradica, 'PADRAO')
        for opcao in ('PADRAO', 'EXTERNA', 'DIVISORIA'):
            self.assertEqual(
                spec_mod.validate(_spec(misto_lado_a_lado=True, misto_dobradica=opcao)), [])
        problemas = spec_mod.validate(_spec(misto_lado_a_lado=True, misto_dobradica='MEIO'))
        self.assertTrue(any('Dobradiça do misto' in problema for problema in problemas))

    def test_dobradica_efetiva_resolve_o_lado_relativo_a_coluna(self):
        # PADRÃO segue a dobradiça do armário, nos dois lados do misto (nada muda sem tocar na opção).
        for lado in ('DIREITA', 'ESQUERDA'):
            for dobradica in ('ESQUERDA', 'DIREITA', 'ALTERNADA'):
                self.assertEqual(misto_mod.dobradica_efetiva(lado, 'PADRAO', dobradica), dobradica)
        # EXTERNA: borda externa — coluna das portas à esquerda (gavetas à direita) ou à direita.
        self.assertEqual(misto_mod.dobradica_efetiva('DIREITA', 'EXTERNA', 'ESQUERDA'), 'ESQUERDA')
        self.assertEqual(misto_mod.dobradica_efetiva('ESQUERDA', 'EXTERNA', 'ESQUERDA'), 'DIREITA')
        # DIVISORIA: borda junto à divisória fixa.
        self.assertEqual(misto_mod.dobradica_efetiva('DIREITA', 'DIVISORIA', 'ESQUERDA'), 'DIREITA')
        self.assertEqual(misto_mod.dobradica_efetiva('ESQUERDA', 'DIVISORIA', 'ESQUERDA'), 'ESQUERDA')
        # Valor desconhecido volta ao padrão.
        self.assertEqual(misto_mod.dobradica_efetiva('DIREITA', 'LADO', 'DIREITA'), 'DIREITA')
        self.assertEqual(misto_mod.normalizar_dobradica('externa'), 'EXTERNA')
        self.assertEqual(misto_mod.normalizar_dobradica(''), 'PADRAO')

    def _dobradicas_e_porta(self, lado, opcao, folhas=1, porta_dobradica='ESQUERDA'):
        """(portas, [dobradiças]) do misto gerado em `build.pecas`."""
        spec = _spec(misto_lado_a_lado=True, misto_lado=lado, porta_folhas=folhas,
                     porta_dobradica=porta_dobradica, misto_dobradica=opcao)
        posicao = misto_mod.posicao_montante(920.0, 0.55, lado)
        vao_gavetas = 's0.b' if lado == 'DIREITA' else 's0'
        divisoes = [vaos_mod.Divisao('m1', vaos_mod.VERTICAL, vaos_mod.RAIZ, posicao,
                                     vaos_mod.FIXA, 15.0)]
        gavetas = [gavetas_mod.Gaveta('g0', vao_gavetas, 0, 200.0, 's_cf_reta'),
                   gavetas_mod.Gaveta('g1', vao_gavetas, 1, 200.0, 's_cf_reta')]
        itens = build_mod.pecas(spec, divisoes, gavetas)
        portas = [i for i in itens if i['papel'] == 'PORTA']
        dobradicas = [i for i in itens if i.get('ferragem') == dobradica_mod.DOBRADICA]
        return portas, dobradicas

    def test_pecas_da_dobradica_seguem_a_opcao_nos_dois_lados(self):
        """A ferragem nasce na borda escolhida da coluna das portas, nos dois lados do misto."""
        casos = (
            # (lado do misto, opção, lado esperado da dobradiça)
            ('DIREITA', 'PADRAO', 'ESQUERDA'),      # padrão: como hoje, borda externa
            ('DIREITA', 'EXTERNA', 'ESQUERDA'),     # borda externa, coluna à esquerda
            ('DIREITA', 'DIVISORIA', 'DIREITA'),    # borda junto à divisória, coluna à esquerda
            ('ESQUERDA', 'PADRAO', 'ESQUERDA'),     # padrão: como hoje, junto à divisória
            ('ESQUERDA', 'EXTERNA', 'DIREITA'),     # borda externa, coluna à direita
            ('ESQUERDA', 'DIVISORIA', 'ESQUERDA'),  # borda junto à divisória, coluna à direita
        )
        for lado, opcao, esperado in casos:
            with self.subTest(lado=lado, opcao=opcao):
                portas, dobradicas = self._dobradicas_e_porta(lado, opcao)
                self.assertEqual(len(portas), 1, (lado, opcao))
                self.assertTrue(dobradicas, (lado, opcao))
                self.assertTrue(all(d['lado'] == esperado for d in dobradicas), (lado, opcao))
                px0, px1 = portas[0]['box'][0][0], portas[0]['box'][1][0]
                for dobradica in dobradicas:
                    dx0, dx1 = dobradica['box'][0][0], dobradica['box'][1][0]
                    if esperado == 'ESQUERDA':
                        self.assertLess(abs(dx0 - px0), 50.0, (lado, opcao))
                    else:
                        self.assertLess(abs(dx1 - px1), 50.0, (lado, opcao))

    def test_misto_2p_tem_as_duas_folhas_no_mesmo_lado_escolhido(self):
        portas, dobradicas = self._dobradicas_e_porta('ESQUERDA', 'EXTERNA', folhas=2)
        self.assertEqual(len(portas), 2)
        self.assertTrue(dobradicas)
        self.assertTrue(all(d['lado'] == 'DIREITA' for d in dobradicas))


class IndiceNoveAbasTest(unittest.TestCase):
    def test_indice_fecha_113_itens_113_implementados(self):
        self.assertEqual(catalogo_galeria.total_itens(), 113)
        self.assertEqual(catalogo_galeria.total_implementados(), 113)
        resumo = dict((aba, (feitos, total)) for aba, _rot, feitos, total in
                      catalogo_galeria.resumo_por_aba())
        self.assertEqual(resumo['inferiores'], (15, 15))
        self.assertEqual(resumo['altos'], (14, 14))
        self.assertEqual(resumo['ilhas'], (7, 7))
        self.assertEqual(resumo['sup_baixos'], (11, 11))
        self.assertEqual(resumo['sup_medios'], (11, 11))
        self.assertEqual(resumo['sup_altos'], (11, 11))
        self.assertEqual(resumo['tampos'], (17, 17))
        self.assertEqual(resumo['componentes'], (10, 10))
        self.assertEqual(resumo['frentes'], (17, 17))
        self.assertEqual(len(catalogo_galeria.pendentes()), 0)


class SpecCantoTest(unittest.TestCase):
    def test_cr_l_obliquo_validos(self):
        self.assertEqual(spec_mod.validate(_spec(corner_kind='CR', right_width_mm=350.0)), [])
        self.assertEqual(spec_mod.validate(_spec(corner_kind='L', right_width_mm=950.0)), [])
        self.assertEqual(spec_mod.validate(_spec(corner_kind='OBLIQUE', right_width_mm=900.0,
                                                testa_ajuste_mm=30.0)), [])

    def test_cr_sem_vao_cego_e_l_curto_recusam(self):
        problemas = spec_mod.validate(_spec(corner_kind='CR', right_width_mm=0.0))
        self.assertTrue(any('cego' in p for p in problemas))
        # Modelo do mockup: sem segunda perna (total P em zero) o L recusa com 'Segunda perna'.
        problemas = spec_mod.validate(_spec(corner_kind='L', right_width_mm=0.0))
        self.assertTrue(any('Segunda perna' in p for p in problemas))

    def test_testa_fora_da_faixa_recusa(self):
        problemas = spec_mod.validate(_spec(corner_kind='OBLIQUE', right_width_mm=900.0,
                                            testa_ajuste_mm=10.0))
        self.assertTrue(any('Testa' in p for p in problemas))

    def test_frentes_especiais_exigem_porta_e_sem_fundo(self):
        self.assertTrue(spec_mod.validate(_spec(basculante=True, porta_ativa=False)))
        self.assertTrue(spec_mod.validate(_spec(dupla_face=True, fundo_ativo=True)))
        self.assertTrue(spec_mod.validate(_spec(nicho=True, nicho_vazado=True, fundo_ativo=True)))
        self.assertEqual(spec_mod.validate(_spec(dupla_face=True, fundo_ativo=False)), [])
        self.assertEqual(spec_mod.validate(_spec(nicho=True, nicho_vazado=True, fundo_ativo=False,
                                                 porta_ativa=False, led_ativo=True)), [])

    def test_rodape_18_e_20_ok_30_recusa_e_orientacao(self):
        # Decisão 11: o rodapé é chapa como as demais — vale qualquer espessura de 6 a 25 mm, inclusive decimal.
        self.assertEqual(spec_mod.validate(_spec(rodape_espessura=18.0)), [])
        self.assertEqual(spec_mod.validate(_spec(rodape_espessura=20.0)), [])
        self.assertTrue(spec_mod.validate(_spec(rodape_espessura=30.0)))
        self.assertTrue(spec_mod.validate(_spec(puxador_orientacao='DIAGONAL')))


class PortasBifoldTest(unittest.TestCase):
    def test_bifold_2p_dois_pares_iguais_dobraveis(self):
        folhas = portas_mod.folhas_bifold(800.0, 2)
        self.assertEqual(len(folhas), 2)
        self.assertEqual([f.largura for f in folhas], [400.0, 400.0])
        self.assertTrue(all(f.dobravel for f in folhas))
        self.assertEqual([f.graus for f in folhas], [180.0, 180.0])

    def test_bifold_3p_e_fora_da_faixa(self):
        self.assertEqual(len(portas_mod.folhas_bifold(900.0, 3)), 3)
        with self.assertRaises(ValueError):
            portas_mod.folhas_bifold(800.0, 1)


class PuxadorOrientacaoTest(unittest.TestCase):
    def test_gola_vertical_vai_para_o_bom_com_rotulo(self):
        spec = _spec(puxador='GOLA', puxador_orientacao='VERTICAL')
        self.assertEqual(puxadores_mod.orientacao(spec), 'VERTICAL')
        itens = puxadores_mod.itens(spec, [800.0])
        self.assertEqual(itens[0]['code'], 'PERFIL_GOLA')
        self.assertIn('vertical', itens[0]['name'])
        self.assertEqual(puxadores_mod.orientacao(_spec(puxador='GOLA')), 'HORIZONTAL')

    def test_rodape_usa_a_espessura_parametrizada(self):
        spec = _spec(base_tipo='RODAPE', rodape_espessura=18.0)
        pecas = base_mod.pecas(spec, -475.0, 475.0, -560.0, 0.0, 720.0, -460.0, 15.0)
        self.assertEqual(len(pecas), 1)
        self.assertEqual(pecas[0]['espessura'], 18.0)
        self.assertEqual(pecas[0]['box'][1][1] - pecas[0]['box'][0][1], 18.0)


class BomFrentesTest(unittest.TestCase):
    def test_pistao_bifold_e_borda_no_bom(self):
        spec = _spec(porta_folhas=2, pistao=True, bifold=True, borda_aluminio=True)
        linhas = bom_mod.acessorios(spec)
        por_codigo = {linha['code']: linha for linha in linhas}
        self.assertEqual(por_codigo['PISTAO_BASCULANTE']['quantity'], 2)
        self.assertIn('Aventos HK/HL', por_codigo['PISTAO_BASCULANTE']['name'])
        self.assertEqual(por_codigo['DOBRADICA_BIFOLD']['quantity'], 1)
        # Perímetro: 2 folhas de (920/2 + 690) mm × 2 = 4,60 m.
        self.assertAlmostEqual(por_codigo['BORDA_ALUMINIO']['quantity'], 4.6)

    def test_borda_aluminio_nos_4_lados_com_filete_no_nome(self):
        spec = _spec(porta_folhas=2, borda_aluminio=True)
        linhas = bom_mod.acessorios(spec)
        por_codigo = {linha['code']: linha for linha in linhas}
        self.assertIn('4 lados', por_codigo['BORDA_ALUMINIO']['name'])
        self.assertIn('filete 4 mm', por_codigo['BORDA_ALUMINIO']['name'])
        self.assertIn('meia-esquadria 45', por_codigo['BORDA_ALUMINIO']['name'])
        spec8 = _spec(porta_folhas=2, borda_aluminio=True, borda_aluminio_filete_mm=8.0)
        linhas8 = bom_mod.acessorios(spec8)
        por_codigo8 = {linha['code']: linha for linha in linhas8}
        self.assertIn('filete 8 mm', por_codigo8['BORDA_ALUMINIO']['name'])


class FrentesTest(unittest.TestCase):
    def test_reta_e_lisa_sao_diferentes_com_parametros_distintos(self):
        from caffmob_draw.armario_v2 import frentes as frentes_mod
        reta = frentes_mod.estilo_por_id('RETA')
        lisa = frentes_mod.estilo_por_id('LISA')
        self.assertIsNotNone(reta)
        self.assertIsNotNone(lisa)
        self.assertNotEqual(reta[2], lisa[2])
        self.assertEqual(frentes_mod.PARAMETROS['RETA']['fita_borda_min_mm'], 0.45)
        self.assertEqual(frentes_mod.PARAMETROS['RETA']['fita_borda_max_mm'], 2.0)
        self.assertEqual(frentes_mod.PARAMETROS['LISA']['acabamento'], 'laca fosca/brilho')
        self.assertFalse(frentes_mod.geometria_pendente('RETA'))
        self.assertFalse(frentes_mod.geometria_pendente('LISA'))

    def test_bicolor_tem_dois_materiais_e_quadro_45_80(self):
        from caffmob_draw.armario_v2 import frentes as frentes_mod
        self.assertEqual(frentes_mod.PARAMETROS['BICOLOR']['materiais'], 2)
        self.assertEqual(frentes_mod.PARAMETROS['BICOLOR']['quadro_min_mm'], 45.0)
        self.assertEqual(frentes_mod.PARAMETROS['BICOLOR']['quadro_max_mm'], 80.0)
        self.assertEqual(frentes_mod.PARAMETROS['BICOLOR']['quadro_mm'], 60.0)
        self.assertFalse(frentes_mod.geometria_pendente('BICOLOR'))

    def test_perfilados_tem_geometria_e_registro_no_spec(self):
        from caffmob_draw.armario_v2 import frentes as frentes_mod
        for estilo in ('ALMOFADA', 'FRESADA', 'FRESADA_02', 'COLONIAL', 'COLONIAL_02', 'COLONIAL_03',
                       'BICOLOR', 'CHANFRADA', 'COUNTRY'):
            self.assertFalse(frentes_mod.geometria_pendente(estilo), estilo)
            self.assertEqual(frentes_mod.estilo_por_id(estilo)[3], 'perfil', estilo)
            self.assertEqual(spec_mod.validate(_spec(frente_estilo=estilo)), [])
        self.assertEqual(len(frentes_mod.VALIDOS), 17)

    def test_gola_vertical_2l_dobra_o_perfil_no_bom(self):
        spec = _spec(puxador='GOLA', puxador_orientacao='VERTICAL_2L')
        self.assertEqual(puxadores_mod.orientacao(spec), 'VERTICAL_2L')
        itens = puxadores_mod.itens(spec, [800.0])
        self.assertEqual(itens[0]['code'], 'PERFIL_GOLA')
        self.assertIn('vertical nos 2 lados', itens[0]['name'])
        self.assertEqual(itens[0]['quantity'], 1.6)  # 2 × 0,80 m (um perfil por lateral)
        self.assertEqual(spec_mod.validate(spec), [])

    def test_estilo_invalido_e_filete_fora_da_faixa_recusam(self):
        self.assertTrue(spec_mod.validate(_spec(frente_estilo='INVENTADO')))
        self.assertTrue(spec_mod.validate(_spec(borda_aluminio=True, borda_aluminio_filete_mm=1.0)))
        self.assertTrue(spec_mod.validate(_spec(borda_aluminio=True, borda_aluminio_filete_mm=9.0)))
        self.assertEqual(spec_mod.validate(_spec(borda_aluminio=True, borda_aluminio_filete_mm=8.0)),
                         [])


class CantosTest(unittest.TestCase):
    def test_prisma_quadrado_tem_8_vertices_e_6_faces(self):
        vertices, faces = cantos_mod.prisma([(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)],
                                            0.0, 15.0)
        self.assertEqual(len(vertices), 8)
        self.assertEqual(len(faces), 6)

    def test_footprint_l_tem_seis_pontos_e_estende_para_tras(self):
        # Modelo do mockup: W=950, P=950, braços A=B=560 — núcleo 560×560, vão 390×390; o L
        # estende-se para trás P−A = 390 mm além do braço da frente.
        pontos = cantos_mod.pontos_l(950.0, 950.0, 560.0, 560.0, 'ESQ')
        self.assertEqual(len(pontos), 6)
        self.assertAlmostEqual(max(y for _x, y in pontos), 390.0)
        self.assertAlmostEqual(min(y for _x, y in pontos), -560.0)

    def test_footprint_obliquo_tem_cinco_pontos_e_chanfro_300(self):
        pontos = cantos_mod.pontos_obliquo(900.0, 560.0, 300.0, 'ESQ')
        self.assertEqual(len(pontos), 5)
        self.assertIn((-450.0 + 300.0, -560.0), pontos)
        self.assertIn((-450.0, -560.0 + 300.0), pontos)

    def test_pontos_arco_vai_de_0_a_90_graus_e_volta(self):
        pontos = cantos_mod.pontos_arco(0.0, 0.0, 100.0, 0.0, 90.0, 4)
        self.assertEqual(len(pontos), 5)
        self.assertAlmostEqual(pontos[0][0], 100.0)
        self.assertAlmostEqual(pontos[0][1], 0.0)
        self.assertAlmostEqual(pontos[-1][0], 0.0)
        self.assertAlmostEqual(pontos[-1][1], 100.0)
        self.assertAlmostEqual(pontos[2][0], 70.71, places=2)
        volta = cantos_mod.pontos_arco(0.0, 0.0, 100.0, 90.0, 0.0, 4)
        self.assertAlmostEqual(volta[0][1], 100.0)
        self.assertAlmostEqual(volta[-1][0], 100.0)
        spec = _spec(corner_kind='CR', corner_side='ESQ', right_width_mm=350.0)
        inicio, fim, painel = cantos_mod.faixa_frente(spec, _quadro(spec))
        self.assertAlmostEqual(inicio, -110.0)
        self.assertAlmostEqual(fim, 460.0)
        self.assertEqual(painel[0][0], -460.0)
        self.assertEqual(painel[1][0], -110.0)

    def test_faixa_obliquo_tira_o_chanfro(self):
        spec = _spec(corner_kind='OBLIQUE', corner_side='ESQ', right_width_mm=900.0)
        inicio, fim, painel = cantos_mod.faixa_frente(spec, _quadro(spec))
        self.assertAlmostEqual(inicio, -175.0)
        self.assertAlmostEqual(fim, 460.0)
        self.assertIsNone(painel)

    def test_carcassa_l_tem_perna_lateral_e_bases_em_prisma(self):
        spec = _spec(corner_kind='L', corner_side='ESQ', profundidade=950.0, right_width_mm=950.0,
                     medida_a_mm=560.0, medida_b_mm=560.0)
        pecas = cantos_mod.carcassa_l(spec, _quadro(spec))
        papeis = [p['papel'] for p in pecas]
        # Correção B2 (Fase 2, 2026-12-09): a lateral do lado do canto é inteira, de 15 mm, e a
        # tampa do fundo do braço virou "Traseira do braço lateral" — 3 LATERAL; o "Fundo da
        # segunda perna" (6 mm cruzando a quina) saiu — 1 FUNDO.
        self.assertEqual(papeis.count('LATERAL'), 3)
        self.assertEqual(papeis.count('FUNDO'), 1)
        self.assertEqual(papeis.count('PORTA'), 2)
        base_inf = next(p for p in pecas if p['papel'] == 'BASE_INF')
        self.assertIsNotNone(base_inf['vertices'])
        self.assertAlmostEqual(base_inf['box'][1][1], 390.0)
        lateral = next(p for p in pecas if p['nome'] == "Porta lateral do canto em L")
        # Correção B1: a porta lateral começa depois da espessura da porta da frente (y=15 mm),
        # sem sobreposição no canto.
        self.assertAlmostEqual(lateral['box'][0][1], 15.0)
        self.assertAlmostEqual(lateral['box'][1][1], 390.0)
        frente = next(p for p in pecas if p['nome'] == "Porta do braço da frente")
        self.assertAlmostEqual(frente['box'][0][0], -475.0 + 560.0)
        self.assertAlmostEqual(frente['box'][1][0], 475.0)

    def test_carcassa_obliquo_encurta_a_lateral_e_tem_porta_diagonal(self):
        spec = _spec(corner_kind='OBLIQUE', corner_side='ESQ', right_width_mm=900.0)
        pecas = cantos_mod.carcassa_obliquo(spec, _quadro(spec))
        papeis = [p['papel'] for p in pecas]
        self.assertEqual(papeis.count('PORTA'), 1)
        self.assertEqual(papeis.count('FUNDO'), 1)
        lateral_esq = next(p for p in pecas
                           if p['papel'] == 'LATERAL' and p['box'][0][0] < 0.0)
        self.assertAlmostEqual(lateral_esq['box'][0][1], -260.0)
        diagonal = next(p for p in pecas if p['papel'] == 'PORTA')
        self.assertIsNotNone(diagonal['vertices'])
        self.assertEqual(diagonal['nome'], "Porta diagonal do canto oblíquo")

    def test_testa_de_ajuste_fora_da_caixa_no_lado_do_canto(self):
        spec = _spec(corner_kind='OBLIQUE', corner_side='ESQ', right_width_mm=900.0,
                     testa_ajuste_mm=30.0)
        pecas = cantos_mod.testa_ajuste(spec, _quadro(spec))
        self.assertEqual(len(pecas), 1)
        self.assertEqual(pecas[0]['papel'], 'ENG_LAT')
        self.assertAlmostEqual(pecas[0]['box'][0][0], -505.0)
        self.assertAlmostEqual(pecas[0]['box'][1][0], -475.0)
        self.assertEqual(cantos_mod.testa_ajuste(_spec(), _quadro(_spec())), [])


class PecasAvulsasTest(unittest.TestCase):
    def test_tampo_linear_1200x600x18(self):
        pecas = pecas_mod.geometria('tampo_linear')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(pecas[0]['box'], ((-600.0, -600.0, 0.0), (600.0, 0.0, 18.0)))

    def test_tampo_l_sao_duas_caixas_sem_sobrepor(self):
        pecas = pecas_mod.geometria('tampo_l')
        self.assertEqual(len(pecas), 2)
        self.assertEqual(pecas[1]['box'][1][1], 300.0)

    def test_tampo_obliquo_e_prisma_pentagonal(self):
        pecas = pecas_mod.geometria('tampo_obliquo')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(len(pecas[0]['vertices']), 10)

    def test_componente_18x100x2100_nos_dois_sentidos(self):
        linear = pecas_mod.geometria('componente_linear')
        self.assertEqual(linear[0]['box'], ((-1050.0, -18.0, 0.0), (1050.0, 0.0, 100.0)))
        lateral = pecas_mod.geometria('componente_lateral')
        self.assertEqual(lateral[0]['box'], ((-18.0, -2100.0, 0.0), (0.0, 0.0, 100.0)))

    def test_peca_desconhecida_devolve_vazio(self):
        self.assertEqual(pecas_mod.geometria('nao_existe'), [])
        self.assertEqual(len(pecas_mod.PECAS), 30)   # 27 + perna de mesa quadrada/redonda e prateleira (105)

    def test_tampo_linear_coluna_tem_recorte_em_degrau_no_canto(self):
        pecas = pecas_mod.geometria('tampos_linear_coluna')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(len(pecas[0]['vertices']), 12)
        self.assertEqual(pecas[0]['box'], ((-600.0, -600.0, 0.0), (600.0, 0.0, 18.0)))
        self.assertIn((-450.0, 0.0, 0.0), pecas[0]['vertices'])
        self.assertIn((-450.0, -150.0, 0.0), pecas[0]['vertices'])
        dir_pecas = pecas_mod.geometria('tampos_linear_coluna', lado='DIR')
        self.assertIn((450.0, 0.0, 0.0), dir_pecas[0]['vertices'])

    def test_tampo_linear_coluna_central_tem_recorte_em_u(self):
        pecas = pecas_mod.geometria('tampos_linear_coluna_central')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(len(pecas[0]['vertices']), 16)
        self.assertIn((-75.0, -150.0, 0.0), pecas[0]['vertices'])
        self.assertIn((75.0, -150.0, 0.0), pecas[0]['vertices'])

    def test_tampo_l_rec_e_um_prisma_com_chanfro_no_vertice_interno(self):
        pecas = pecas_mod.geometria('tampos_l_rec')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(len(pecas[0]['vertices']), 14)
        self.assertEqual(pecas[0]['box'], ((-600.0, -600.0, 0.0), (600.0, 300.0, 18.0)))
        self.assertIn((100.0, 0.0, 0.0), pecas[0]['vertices'])
        self.assertIn((0.0, 100.0, 0.0), pecas[0]['vertices'])

    def test_tampo_obliquo_rec_tem_recortes_nas_duas_extremidades(self):
        pecas = pecas_mod.geometria('tampos_obliquo_rec')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(len(pecas[0]['vertices']), 20)
        self.assertEqual(pecas[0]['box'], ((-600.0, -600.0, 0.0), (600.0, 0.0, 18.0)))
        self.assertIn((550.0, -550.0, 0.0), pecas[0]['vertices'])
        self.assertIn((-250.0, -550.0, 0.0), pecas[0]['vertices'])

    def test_tampo_linear_duplo_sao_duas_chapas_preparo_e_refeicao(self):
        pecas = pecas_mod.geometria('tampos_linear_duplo')
        self.assertEqual(len(pecas), 2)
        self.assertEqual(pecas[0]['box'], ((-600.0, -900.0, 0.0), (600.0, -300.0, 18.0)))
        self.assertEqual(pecas[1]['box'], ((-600.0, -300.0, 0.0), (600.0, 0.0, 18.0)))

    def test_tampo_diag_2_tem_diagonal_em_dois_segmentos(self):
        dir_pecas = pecas_mod.geometria('tampos_diag_dir_2')
        self.assertEqual(len(dir_pecas), 1)
        self.assertEqual(len(dir_pecas[0]['vertices']), 10)
        self.assertIn((270.0, -390.0, 0.0), dir_pecas[0]['vertices'])
        esq_pecas = pecas_mod.geometria('tampos_diag_esq_2')
        self.assertIn((-270.0, -390.0, 0.0), esq_pecas[0]['vertices'])

    def test_tampo_curvo_cant_esq_tem_quina_arredondada_raio_150(self):
        pecas = pecas_mod.geometria('tampos_curvo_cant_esq')
        self.assertEqual(len(pecas), 1)
        self.assertEqual(len(pecas[0]['vertices']), 26)
        self.assertEqual(pecas[0]['box'], ((-600.0, -600.0, 0.0), (600.0, 0.0, 18.0)))
        self.assertIn((-600.0, -450.0, 0.0), pecas[0]['vertices'])
        self.assertIn((-450.0, -600.0, 0.0), pecas[0]['vertices'])

    def test_canto_curvo_e_cant_curva_sao_pecas_diferentes(self):
        curvo = pecas_mod.geometria('componentes_canto_curvo')
        curva = pecas_mod.geometria('componentes_cant_curva')
        self.assertEqual(len(curvo), 1)
        self.assertEqual(len(curva), 1)
        self.assertEqual(curvo[0]['box'], ((0.0, 0.0, 0.0), (600.0, 600.0, 100.0)))
        self.assertEqual(curva[0]['box'], ((0.0, 0.0, 0.0), (150.0, 150.0, 100.0)))
        self.assertNotEqual(curvo[0]['box'], curva[0]['box'])
        self.assertIn((600.0, 0.0, 0.0), curvo[0]['vertices'])
        self.assertIn((0.0, 600.0, 0.0), curvo[0]['vertices'])
        self.assertIn((150.0, 0.0, 0.0), curva[0]['vertices'])


if __name__ == '__main__':
    unittest.main()
