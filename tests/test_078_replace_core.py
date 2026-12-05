"""Testes puros de `replace_core.py` para "Substituir pelo selecionado" (feature 078, T011; D-11, D-13, RF-10 a RF-12)."""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.library_panel import models_core as mc
from caffmob_draw.library_panel import replace_core as rc


class ReplaceCore078Test(unittest.TestCase):
    def test_compatibilidade_estrita_de_familia(self):
        door_target = rc.SelectionTarget(family='DOOR', width_mm=820, height_mm=2100, sill_mm=0, wall_thickness_mm=150)
        win_target = rc.SelectionTarget(family='WINDOW', width_mm=1500, height_mm=1100, sill_mm=950, wall_thickness_mm=150)
        mod_target = rc.SelectionTarget(family='MODULE', width_mm=750, height_mm=720, depth_mm=550, line='COZ')

        door_model = mc.find_any("porta_correr_2f")
        win_model = mc.find_any("janela_maximar_2m")
        mod_model = mc.find_any("gaveteiro_4g")

        self.assertTrue(rc.can_replace(door_target, door_model))
        self.assertFalse(rc.can_replace(door_target, win_model))
        self.assertFalse(rc.can_replace(door_target, mod_model))

        self.assertTrue(rc.can_replace(win_target, win_model))
        self.assertFalse(rc.can_replace(win_target, door_model))
        self.assertFalse(rc.can_replace(win_target, mod_model))

        self.assertTrue(rc.can_replace(mod_target, mod_model))
        self.assertFalse(rc.can_replace(mod_target, door_model))
        self.assertFalse(rc.can_replace(mod_target, win_model))

    def test_recusas_selecao_vazia_multipla_ou_fora_de_limites(self):
        door_model = mc.find_any("porta_giro_lisa")
        ok, msg = rc.validate_replacement([], door_model)
        self.assertFalse(ok)
        self.assertIn("Selecione", msg)

        t1 = rc.SelectionTarget(family='DOOR', width_mm=800, height_mm=2100)
        ok, msg = rc.validate_replacement([t1, t1], door_model)
        self.assertFalse(ok)
        self.assertIn("apenas um", msg)

        wall_target = rc.SelectionTarget(family='WALL', width_mm=3000, height_mm=2700)
        ok, msg = rc.validate_replacement([wall_target], door_model)
        self.assertFalse(ok)
        self.assertIn("não é uma porta", msg)

        tiny_door = rc.SelectionTarget(family='DOOR', width_mm=100, height_mm=2100)
        ok, msg = rc.validate_replacement([tiny_door], door_model)
        self.assertFalse(ok)
        self.assertIn("limites", msg)

    def test_substituicao_abertura_preserva_medidas_e_aplica_material(self):
        target = rc.SelectionTarget(family='DOOR', width_mm=920, height_mm=2150, sill_mm=0, wall_thickness_mm=180)
        cand = mc.find_any("porta_correr_4f")
        plan = rc.plan_replacement(target, cand, active_material="aluminio")
        self.assertEqual(plan.family, 'DOOR')
        self.assertEqual(plan.opening_model, "porta_correr_4f")
        self.assertEqual(plan.opening_material, "aluminio")
        self.assertEqual(plan.width_mm, 920.0)
        self.assertEqual(plan.height_mm, 2150.0)
        self.assertEqual(plan.wall_thickness_mm, 180.0)

    def test_regra_do_braco_principal_em_armarios_de_canto(self):
        # Reto -> Canto em L: width e depth vão para o braço principal; o segundo braço usa a largura do
        # móvel selecionado na cena (920/850 mm), nunca a largura padrão (Leonardo, 2026-12-04).
        straight = rc.SelectionTarget(
            family='MODULE', width_mm=850, height_mm=720, depth_mm=580,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        canto_l = mc.find_any("canto_l_balcao")
        plan_l = rc.plan_replacement(straight, canto_l)
        self.assertEqual(plan_l.corner_kind, 'L')
        self.assertEqual(plan_l.width_mm, 850.0)
        self.assertEqual(plan_l.depth_mm, 580.0)
        self.assertEqual(plan_l.right_width_mm, 850.0)

        # Reto -> Canto reto (CR): o segundo braço é o vão cego do próprio modelo (350 mm no catálogo).
        reto_920 = rc.SelectionTarget(
            family='MODULE', width_mm=920, height_mm=720, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        canto_cr = mc.find_any("canto_cr_esq_950")
        plan_cr = rc.plan_replacement(reto_920, canto_cr)
        self.assertEqual(plan_cr.corner_kind, 'CR')
        self.assertEqual(plan_cr.width_mm, 920.0)
        self.assertEqual(plan_cr.right_width_mm, 350.0)

        # Canto em L -> Canto Oblíquo: preserva tanto o braço principal quanto o segundo braço
        corner_target = rc.SelectionTarget(
            family='MODULE', width_mm=950, height_mm=720, depth_mm=580,
            right_width_mm=1050, corner_kind='L', line='COZ'
        )
        canto_ob = mc.find_any("canto_obliquo_balcao")
        plan_ob = rc.plan_replacement(corner_target, canto_ob)
        self.assertEqual(plan_ob.corner_kind, 'OBLIQUE')
        self.assertEqual(plan_ob.width_mm, 950.0)
        self.assertEqual(plan_ob.right_width_mm, 1050.0)

        # Canto em L -> Canto reto: o segundo braço do L não vira vão cego; usa o vão cego do modelo.
        plan_l_cr = rc.plan_replacement(corner_target, canto_cr)
        self.assertEqual(plan_l_cr.corner_kind, 'CR')
        self.assertEqual(plan_l_cr.width_mm, 950.0)
        self.assertEqual(plan_l_cr.right_width_mm, 350.0)

        # Canto -> Gaveteiro reto: preserva width, height e depth do braço principal e zera right_width_mm
        gav = mc.find_any("gaveteiro_3g")
        plan_straight = rc.plan_replacement(corner_target, gav)
        self.assertEqual(plan_straight.corner_kind, 'NONE')
        self.assertEqual(plan_straight.drawers, 3)
        self.assertEqual(plan_straight.width_mm, 950.0)
        self.assertEqual(plan_straight.depth_mm, 580.0)
        self.assertEqual(plan_straight.right_width_mm, 0.0)

    def test_ajuste_automatico_da_segunda_perna_no_canto_l(self):
        # Decisão 10 (Leonardo, 2026-12-05): reto estreito -> canto L ajusta sozinho, em vez de recusar
        # (a perna precisa passar da profundidade, senão o Gerar recusa). A original fica registrada no plano.
        canto_l = mc.find_any("canto_l_balcao")  # modelo 900 mm, segunda perna 900 mm
        estreito = rc.SelectionTarget(
            family='MODULE', width_mm=400, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan = rc.plan_replacement(estreito, canto_l)
        self.assertEqual(plan.corner_kind, 'L')
        self.assertEqual(plan.width_mm, 400.0)
        self.assertEqual(plan.depth_mm, 560.0)
        self.assertEqual(plan.right_width_mm, 900.0)  # segunda perna do modelo, que cabe
        self.assertEqual(plan.segunda_perna_original_mm, 400.0)

        # No limite (largura == profundidade) também ajusta: a regra é estrita (perna > profundidade).
        limite = rc.SelectionTarget(
            family='MODULE', width_mm=560, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan_limite = rc.plan_replacement(limite, canto_l)
        self.assertEqual(plan_limite.right_width_mm, 900.0)
        self.assertEqual(plan_limite.segunda_perna_original_mm, 560.0)

        # Nem a perna do modelo cabe (profundidade 1000 > 900): profundidade + largura da cena (1400 mm).
        fundo = rc.SelectionTarget(
            family='MODULE', width_mm=400, height_mm=870, depth_mm=1000,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan_fundo = rc.plan_replacement(fundo, canto_l)
        self.assertEqual(plan_fundo.right_width_mm, 1400.0)
        self.assertEqual(plan_fundo.segunda_perna_original_mm, 400.0)

        # O caso que já cabia continua igual, sem ajuste registrado.
        cabe = rc.SelectionTarget(
            family='MODULE', width_mm=920, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan_cabe = rc.plan_replacement(cabe, canto_l)
        self.assertEqual(plan_cabe.right_width_mm, 920.0)
        self.assertEqual(plan_cabe.segunda_perna_original_mm, 0.0)

        # Canto L -> canto L preservado e válido: nada muda.
        valido = rc.SelectionTarget(
            family='MODULE', width_mm=950, height_mm=720, depth_mm=580,
            right_width_mm=1050, corner_kind='L', line='COZ'
        )
        plan_valido = rc.plan_replacement(valido, canto_l)
        self.assertEqual(plan_valido.right_width_mm, 1050.0)
        self.assertEqual(plan_valido.segunda_perna_original_mm, 0.0)

        # Canto L -> canto L com a perna preservada inválida (400 <= 560): ajusta para a do modelo.
        quebrado = rc.SelectionTarget(
            family='MODULE', width_mm=950, height_mm=720, depth_mm=560,
            right_width_mm=400, corner_kind='L', line='COZ'
        )
        plan_quebrado = rc.plan_replacement(quebrado, canto_l)
        self.assertEqual(plan_quebrado.right_width_mm, 900.0)
        self.assertEqual(plan_quebrado.segunda_perna_original_mm, 400.0)

    def test_ajuste_automatico_do_vao_cego_no_canto_reto(self):
        # Vizinho da decisão 10: reto estreito -> canto reto ajusta sozinho, em vez de recusar
        # (o vão cego do modelo, 350 mm, precisa ser menor que a largura). A zona aberta fica com
        # 300 mm — a largura do armário de 1 porta mais estreito do catálogo (`aereo_1p_300`) — e a
        # original fica registrada no plano. O ajuste só dispara quando o spec recusaria (cego >= largura):
        # com 400 mm o vão cego de 350 mm já cabe e fica como está.
        canto_cr = mc.find_any("canto_cr_esq_950")  # vão cego do modelo: 350 mm
        estreito = rc.SelectionTarget(
            family='MODULE', width_mm=340, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan = rc.plan_replacement(estreito, canto_cr)
        self.assertEqual(plan.corner_kind, 'CR')
        self.assertEqual(plan.width_mm, 340.0)
        self.assertEqual(plan.right_width_mm, 40.0)  # zona aberta: 340 - 40 = 300 mm
        self.assertEqual(plan.segunda_perna_original_mm, 350.0)

        # No limite (largura == vão cego do modelo) também ajusta: a regra é estrita (cego < largura).
        limite = rc.SelectionTarget(
            family='MODULE', width_mm=350, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan_limite = rc.plan_replacement(limite, canto_cr)
        self.assertEqual(plan_limite.right_width_mm, 50.0)
        self.assertEqual(plan_limite.segunda_perna_original_mm, 350.0)

        # Sem ajuste possível (largura <= 300 mm): o plano mantém o vão cego do modelo e a recusa
        # fica no Gerar, como hoje — não há zona aberta de 300 mm sem alargar o armário.
        impossivel = rc.SelectionTarget(
            family='MODULE', width_mm=300, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan_impossivel = rc.plan_replacement(impossivel, canto_cr)
        self.assertEqual(plan_impossivel.right_width_mm, 350.0)
        self.assertEqual(plan_impossivel.segunda_perna_original_mm, 0.0)

        # O caso que já cabia continua igual, sem ajuste registrado (400 mm: 350 < 400).
        cabe = rc.SelectionTarget(
            family='MODULE', width_mm=400, height_mm=870, depth_mm=560,
            right_width_mm=0, corner_kind='NONE', line='COZ'
        )
        plan_cabe = rc.plan_replacement(cabe, canto_cr)
        self.assertEqual(plan_cabe.right_width_mm, 350.0)
        self.assertEqual(plan_cabe.segunda_perna_original_mm, 0.0)

        # Canto reto -> canto reto preservado e válido: nada muda.
        valido = rc.SelectionTarget(
            family='MODULE', width_mm=920, height_mm=720, depth_mm=560,
            right_width_mm=200, corner_kind='CR', line='COZ'
        )
        plan_valido = rc.plan_replacement(valido, canto_cr)
        self.assertEqual(plan_valido.right_width_mm, 200.0)
        self.assertEqual(plan_valido.segunda_perna_original_mm, 0.0)


if __name__ == "__main__":
    unittest.main()
