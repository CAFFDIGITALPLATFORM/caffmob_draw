"""031 — Cinemática do 4-barras da dobradiça CLIP top BLUMOTION 110° (fase 1).

Teste puro, sem `bpy`: o resolvedor em `quatro_barras` usa só os comprimentos dos elos medidos
nos STEPs oficiais da Blum (71B3550) — nunca as coordenadas dos pivôs do STEP, que estão numa
pose plana/canônica, não na instalada fechada. Verifica fechamento do mecanismo, ramo de
montagem estável e ida e volta ao fechado. Nada de animação Blender aqui (fase 2).
"""

import math
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.armario_v2 import quatro_barras


def _cruzado(solucao):
    """Produto vetorial (J_D−J_A)×(J_B−J_A): positivo = J_B à esquerda da terra (ramo de montagem)."""
    j_a, j_b, j_d = solucao['J_A'], solucao['J_B'], solucao['J_D']
    return (j_d[0] - j_a[0]) * (j_b[1] - j_a[1]) - (j_d[1] - j_a[1]) * (j_b[0] - j_a[0])


class QuatroBarrasTest(unittest.TestCase):
    def test_constantes_sao_as_medidas_nos_steps_oficiais(self):
        self.assertEqual(quatro_barras.ELO_2_MM, 20.25)
        self.assertEqual(quatro_barras.ELO_3_MM, 16.62)
        self.assertEqual(quatro_barras.TERRA_MM, 12.65)
        self.assertEqual(quatro_barras.ACOPLADOR_MM, 6.65)

    def test_fecha_em_0_45_95_com_residuo_zero(self):
        for graus in (0.0, 45.0, 95.0):
            solucao = quatro_barras.resolver(graus)
            self.assertLess(quatro_barras.residuo_maximo(solucao), 1e-9)
            pares = ((solucao['J_A'], solucao['J_B'], quatro_barras.ELO_2_MM),
                     (solucao['J_D'], solucao['J_C'], quatro_barras.ELO_3_MM),
                     (solucao['J_A'], solucao['J_D'], quatro_barras.TERRA_MM),
                     (solucao['J_B'], solucao['J_C'], quatro_barras.ACOPLADOR_MM))
            for a, b, nominal in pares:
                self.assertAlmostEqual(math.dist(a, b), nominal, places=9)

    def test_fecha_em_todo_o_curso(self):
        for decimo in range(0, 951):
            solucao = quatro_barras.resolver(decimo / 10.0)
            self.assertLess(quatro_barras.residuo_maximo(solucao), 1e-9)

    def test_modo_de_montagem_estavel(self):
        # Mesmo ramo em todo o curso (cruzado sempre positivo, com folga) e J_B sem saltos.
        anterior, maior_passo = None, 0.0
        for graus in range(96):
            solucao = quatro_barras.resolver(float(graus))
            self.assertGreater(_cruzado(solucao), 100.0)
            if anterior is not None:
                maior_passo = max(maior_passo, math.dist(solucao['J_B'], anterior))
            anterior = solucao['J_B']
        self.assertLess(maior_passo, 1.0)

    def test_ida_e_volta_ao_fechado(self):
        fechada = quatro_barras.resolver(0.0)
        for graus in (30.0, 60.0, 95.0, 60.0, 30.0, 0.0):
            quatro_barras.resolver(graus)
        volta = quatro_barras.resolver(0.0)
        for pivô in ('J_A', 'J_B', 'J_C', 'J_D'):
            self.assertAlmostEqual(volta[pivô][0], fechada[pivô][0], places=9)
            self.assertAlmostEqual(volta[pivô][1], fechada[pivô][1], places=9)

    def test_acoplador_gira_com_a_folha(self):
        # O copo é rígido com a folha: o ângulo do acoplador acompanha 1:1 o da folha.
        for graus in (0.0, 45.0, 95.0):
            solucao = quatro_barras.resolver(graus)
            self.assertAlmostEqual(solucao['angulo_acoplador_graus'],
                                   quatro_barras.PHI_FECHADO_GRAUS + graus, places=9)

    def test_terra_fixa(self):
        # Braço+placa não se movem com a folha: J_A e J_D são os mesmos em qualquer ângulo.
        terra = quatro_barras.pivos_terra()
        for graus in (0.0, 45.0, 95.0):
            solucao = quatro_barras.resolver(graus)
            self.assertEqual(solucao['J_A'], terra[0])
            self.assertEqual(solucao['J_D'], terra[1])

    def test_fora_do_curso_recusa(self):
        for graus in (-1.0, -0.1, 95.1, 110.0):
            with self.assertRaises(ValueError):
                quatro_barras.resolver(graus)

    def test_pivos_locais_sem_espelho_e_o_resolvedor(self):
        for graus in (0.0, 45.0, 95.0):
            solucao = quatro_barras.resolver(graus)
            self.assertEqual(quatro_barras.pivos_locais(graus, espelhado=False),
                             (solucao['J_A'], solucao['J_B'], solucao['J_C'], solucao['J_D']))

    def test_pivos_locais_espelhado_preserva_os_elos(self):
        # O espelho (y → −y) é o ramo da dobradiça que abre para fora: os comprimentos não mudam e
        # o acoplador gira no sentido contrário (o ângulo J_B→J_C espelha em relação ao fechado).
        for graus in (0.0, 45.0, 95.0):
            ja, jb, jc, jd = quatro_barras.pivos_locais(graus, espelhado=True)
            self.assertAlmostEqual(math.dist(ja, jb), quatro_barras.ELO_2_MM, places=9)
            self.assertAlmostEqual(math.dist(jd, jc), quatro_barras.ELO_3_MM, places=9)
            self.assertAlmostEqual(math.dist(ja, jd), quatro_barras.TERRA_MM, places=9)
            self.assertAlmostEqual(math.dist(jb, jc), quatro_barras.ACOPLADOR_MM, places=9)
            self.assertEqual(ja, (0.0, 0.0))
            self.assertEqual(jd, (quatro_barras.TERRA_MM, 0.0))
            normal = quatro_barras.resolver(graus)
            self.assertAlmostEqual(jb[0], normal['J_B'][0], places=9)
            self.assertAlmostEqual(jb[1], -normal['J_B'][1], places=9)
            self.assertAlmostEqual(jc[0], normal['J_C'][0], places=9)
            self.assertAlmostEqual(jc[1], -normal['J_C'][1], places=9)


if __name__ == '__main__':
    unittest.main()
