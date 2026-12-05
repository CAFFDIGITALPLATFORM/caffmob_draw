"""Cinemática do 4-barras da dobradiça CLIP top BLUMOTION 110° (031, fase 1).

Python puro, em milímetros e graus. Resolve o mecanismo da dobradiça por ângulo da folha, sem
`bpy`: o braço+placa é a terra (fixa na carcaça, com os pivôs J_A e J_D), o copo é o acoplador
(rígido com a folha, com os pivôs J_B e J_C) e os dois elos ligam J_A–J_B e J_D–J_C.

Só os comprimentos dos elos entram aqui: são independentes de pose. As coordenadas dos pivôs do
STEP NÃO são usadas — o STEP oficial da Blum está numa pose plana/canônica, não na instalada
fechada (ver `MEDICOES.md` em `ferragens-downloads/blum-oficiais/`). Os valores abaixo são os
medidos nos STEPs oficiais (71B3550), conferidos por BRep e por seção de malha.

Referencial local (fase 1): J_A na origem e J_D em (TERRA_MM, 0); o ângulo do acoplador é a
direção J_B→J_C a partir do eixo +x. A calibração desse referencial no armário (onde o copo fica
na folha e a placa na lateral) é trabalho da fase 2, quando o resolvedor for ligado ao `anim.py`
— aqui só a cinemática interna precisa fechar.
"""

import math

# Elos medidos nos STEPs oficiais da Blum (71B3550), em mm.
ELO_2_MM = 20.25      # J_A–J_B: elo entre o braço (terra) e o copo (acoplador)
ELO_3_MM = 16.62      # J_D–J_C: elo entre o braço (terra) e o copo (acoplador)
TERRA_MM = 12.65      # J_A–J_D: braço+placa, fixo na carcaça
ACOPLADOR_MM = 6.65   # J_B–J_C: copo, rígido com a folha

CURSO_MAX_GRAUS = 95.0

# Ângulo do acoplador (direção J_B→J_C, a partir do eixo local +x) na pose fechada: convenção
# local da fase 1 — 90° deixa a pose fechada fora da simetria dos dois ramos, então o ramo de
# montagem fica determinado pela geometria, não só por convenção de sinal.
PHI_FECHADO_GRAUS = 90.0

# Ramo de montagem: J_B fica à esquerda da reta orientada J_A→J_D (produto vetorial positivo).
# É uma convenção local; a fase 2 fixa o sinal no referencial do armário.
RAMO_ESQUERDO = +1


def pivos_terra():
    """(J_A, J_D) no referencial local: a terra (braço+placa) não se move com a folha."""
    return (0.0, 0.0), (TERRA_MM, 0.0)


def _distancia(ponto, outro):
    return math.hypot(ponto[0] - outro[0], ponto[1] - outro[1])


def _intersecoes_circulos(centro0, raio0, centro1, raio1):
    """As interseções de dois círculos (0, 1 ou 2 pontos), em milímetros."""
    dx, dy = centro1[0] - centro0[0], centro1[1] - centro0[1]
    distancia = math.hypot(dx, dy)
    if distancia > raio0 + raio1 or distancia < abs(raio0 - raio1) or distancia == 0.0:
        return []
    a = (raio0 * raio0 - raio1 * raio1 + distancia * distancia) / (2.0 * distancia)
    h2 = raio0 * raio0 - a * a
    if h2 < 0.0:
        if h2 < -1e-9:
            return []
        h2 = 0.0
    h = math.sqrt(h2)
    base = (centro0[0] + a * dx / distancia, centro0[1] + a * dy / distancia)
    if h == 0.0:
        return [base]
    perp = (-dy / distancia, dx / distancia)
    return [(base[0] + h * perp[0], base[1] + h * perp[1]),
            (base[0] - h * perp[0], base[1] - h * perp[1])]


def resolver(angulo_graus):
    """Pose do 4-barras para a folha aberta de `angulo_graus` (0 = fechada, 95 = aberta).

    O acoplador gira com a folha (o ângulo dele é `PHI_FECHADO_GRAUS + angulo_graus`) e J_B sai
    da interseção círculo–círculo: a 20,25 mm de J_A (elo 2) e com J_C a 16,62 mm de J_D (elo 3).
    O ramo escolhido é o de montagem (`RAMO_ESQUERDO`). `ValueError` fora do curso 0–95° ou
    quando os círculos não se cruzam (o mecanismo não monta nesse ângulo).
    """
    angulo = float(angulo_graus)
    if not 0.0 <= angulo <= CURSO_MAX_GRAUS:
        raise ValueError(f"Ângulo {angulo:g}° fora do curso 0–{CURSO_MAX_GRAUS:g}° do 4-barras")
    phi = math.radians(PHI_FECHADO_GRAUS + angulo)
    ux, uy = math.cos(phi), math.sin(phi)
    j_a, j_d = pivos_terra()
    # J_C = J_B + acoplador: estar a 16,62 mm de J_D é o mesmo que J_B estar a 16,62 mm de
    # (J_D − acoplador) — daí a interseção círculo–círculo para J_B.
    centro = (j_d[0] - ACOPLADOR_MM * ux, j_d[1] - ACOPLADOR_MM * uy)
    candidatos = _intersecoes_circulos(j_a, ELO_2_MM, centro, ELO_3_MM)
    if not candidatos:
        raise ValueError(f"4-barras não monta a {angulo:g}°: círculos sem interseção")
    j_b = None
    for candidato in candidatos:
        cruzado = (j_d[0] - j_a[0]) * (candidato[1] - j_a[1]) - (j_d[1] - j_a[1]) * (candidato[0] - j_a[0])
        if RAMO_ESQUERDO * cruzado > 0.0:
            j_b = candidato
            break
    if j_b is None:
        raise ValueError(f"4-barras a {angulo:g}°: ramo de montagem indefinido (círculos tangentes)")
    j_c = (j_b[0] + ACOPLADOR_MM * ux, j_b[1] + ACOPLADOR_MM * uy)
    solucao = {'angulo_graus': angulo, 'J_A': j_a, 'J_B': j_b, 'J_C': j_c, 'J_D': j_d,
               'angulo_acoplador_graus': PHI_FECHADO_GRAUS + angulo,
               'angulo_elo_2_graus': math.degrees(math.atan2(j_b[1] - j_a[1], j_b[0] - j_a[0])),
               'angulo_elo_3_graus': math.degrees(math.atan2(j_c[1] - j_d[1], j_c[0] - j_d[0]))}
    solucao['residuo_mm'] = residuo_maximo(solucao)
    return solucao


def pivos_locais(angulo_graus, espelhado=False):
    """(J_A, J_B, J_C, J_D) no referencial local para o ângulo dado (fase 2).

    `espelhado` reflete a solução normal no eixo local x (y → −y): é o ramo da dobradiça que abre
    para fora (sinal (u, v) = −1), onde o acoplador gira em sentido horário no referencial local. A
    reflexão preserva os comprimentos dos elos (J_D está no eixo x) e o ramo de montagem troca de lado.
    """
    solucao = resolver(angulo_graus)
    j_a, j_b, j_c, j_d = solucao['J_A'], solucao['J_B'], solucao['J_C'], solucao['J_D']
    if espelhado:
        j_b = (j_b[0], -j_b[1])
        j_c = (j_c[0], -j_c[1])
    return j_a, j_b, j_c, j_d


def residuo_maximo(solucao):
    """Maior desvio (mm) dos 4 elos em relação aos comprimentos medidos; ~0 = mecanismo fechado."""
    pares = ((solucao['J_A'], solucao['J_B'], ELO_2_MM),
             (solucao['J_D'], solucao['J_C'], ELO_3_MM),
             (solucao['J_A'], solucao['J_D'], TERRA_MM),
             (solucao['J_B'], solucao['J_C'], ACOPLADOR_MM))
    return max(abs(_distancia(a, b) - nominal) for a, b, nominal in pares)
