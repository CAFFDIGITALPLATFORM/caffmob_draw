"""031 — Dobradiça articulada procedural em 5 partes, mecanismo de 4 barras (fase 2).

    blender --background --factory-startup --python tests/blender_031_dobradica_articulada.py

1. caminho procedural (RETA 155°): cada dobradiça nasce em 5 objetos (placa, copo, braço, elo 2, elo 3),
   com nomes estáveis e sem ".001"; regerar mantém 5 por dobradiça;
2. fechada (0°): placa 3,2×22×57 na lateral, copo Ø34,5 centrado no furo Ø35 (âncora a 22,5 mm da
   borda da folha), braço do fundo do copo ao centro da placa, elos com os pivôs do 4-barras como cantos
   opostos — os pivôs da cena conferem com a calibração pura (`dobradica.calibracao_quatro_barras`);
3. meio curso (progresso 0,5 = 47,5°) e aberta (95°) via `anim.aplicar`: placa e braço ficam com a matriz
   idêntica à fechada, o copo leva J_B e J_C aos pivôs do resolvedor (< 1 mm), cada elo mantém o pivô
   fixo e conecta o pivô do copo (< 1 mm — o erro de ~9 mm a 95° do desenho de 2 pinos virou ~0) e os
   elos continuam rígidos (20,25 e 16,62 mm); fechar volta tudo à pose fechada;
4. ilha dupla-face: a traseira nasce espelhada em Y (copo com a boca em y0, nomes "da porta traseira 1")
   e articula igual, com placa e braço parados;
5. caminho Hettich (RETA 110°): continua 1 objeto rígido por dobradiça e gira com a folha, sem regressão;
6. BOM: 1 item por dobradiça, não 5 (`DOBRADICA_RETA_155`).
"""

import math
import os
import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def montar_armario(largura=1000.0, altura=2400.0, profundidade=510.0, folhas=1, dobradica='ESQUERDA',
                   sentido='FORA', dupla_face=False, **extras):
    """Armário v2 gerado a partir das props, como o construtor faz; devolve a raiz."""
    from caffmob_draw.armario_v2 import build, ops
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = largura, altura, profundidade
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = True
    armario.porta_folhas = folhas
    armario.porta_dobradica = dobradica
    armario.porta_sentido = sentido
    armario.dupla_face = dupla_face
    armario.fundo_ativo = not dupla_face
    for chave, valor in extras.items():
        setattr(armario, chave, valor)
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    env.settle()
    assert gerou, f"o armário não gerou: {avisos}"
    return raiz


def caixa_mm(obj, raiz):
    """(mínimo, máximo) da malha no referencial do armário, em mm, na pose atual."""
    inversa = raiz.matrix_world.inverted()
    pontos = [inversa @ obj.matrix_world @ vertice.co for vertice in obj.data.vertices]
    return ((min(p.x for p in pontos) * 1000.0, min(p.y for p in pontos) * 1000.0,
             min(p.z for p in pontos) * 1000.0),
            (max(p.x for p in pontos) * 1000.0, max(p.y for p in pontos) * 1000.0,
             max(p.z for p in pontos) * 1000.0))


def caixa_folha_mm(folha, raiz):
    """(mínimo, máximo) da folha no referencial do armário, em mm, na pose atual."""
    inversa = raiz.matrix_world.inverted()
    pontos = [inversa @ folha.matrix_world @ Vector(c) for c in folha.bound_box]
    return ((min(p.x for p in pontos) * 1000.0, min(p.y for p in pontos) * 1000.0,
             min(p.z for p in pontos) * 1000.0),
            (max(p.x for p in pontos) * 1000.0, max(p.y for p in pontos) * 1000.0,
             max(p.z for p in pontos) * 1000.0))


def tamanho(caixa):
    return tuple(round(caixa[1][i] - caixa[0][i], 2) for i in range(3))


def suave(progresso):
    """Suavização nas pontas que `anim._matriz` aplica ao progresso (0 fechado, 1 aberto)."""
    p = min(max(progresso, 0.0), 1.0)
    return p * p * (3.0 - 2.0 * p)


def girar_xy(ponto, pivo, angulo):
    """Ponto (x, y) em mm girado de `angulo` (rad) em torno do pivô (x, y) em mm."""
    dx, dy = ponto[0] - pivo[0], ponto[1] - pivo[1]
    cosseno, seno = math.cos(angulo), math.sin(angulo)
    return (pivo[0] + dx * cosseno - dy * seno, pivo[1] + dx * seno + dy * cosseno)


def ponto_na_cena(obj, ponto_fechado_mm, raiz):
    """Ponto fixo do objeto (mm, referencial do armário) na pose atual, levado pela matriz dele.

    O ponto fechado é um ponto fixo da malha (um pivô do 4-barras): na pose fechada a malha está
    alinhada aos eixos e o ponto em mm vale como coordenada local — a matriz do objeto o leva à pose
    atual, como o pino do copo do desenho anterior.
    """
    inversa = raiz.matrix_world.inverted()
    return tuple(round(v * 1000.0, 2)
                 for v in (inversa @ obj.matrix_world
                           @ Vector(tuple(v * 0.001 for v in ponto_fechado_mm))))


def pivos_abertos(calib, graus):
    """(J_A, J_B, J_C, J_D) no armário (mm, só x e y) para a folha aberta de `graus`, pelo resolvedor puro.

    O referencial local (J_A na origem, J_D em (12,65, 0)) é colocado no armário pela terra fechada:
    e1 é J_A→J_D e e2 sai do J_B fechado — o mesmo mapeamento que `anim._matriz` faz na cena.
    """
    from caffmob_draw.armario_v2 import quatro_barras
    ja, jb, jc, jd = (calib[chave] for chave in ('J_A', 'J_B', 'J_C', 'J_D'))
    jb_0 = quatro_barras.pivos_locais(0.0, calib['espelhado'])[1]
    dx, dy = jd[0] - ja[0], jd[1] - ja[1]
    norma = math.hypot(dx, dy)
    e1 = (dx / norma, dy / norma)
    e2 = (((jb[0] - ja[0]) - jb_0[0] * e1[0]) / jb_0[1],
          ((jb[1] - ja[1]) - jb_0[0] * e1[1]) / jb_0[1])
    saida = []
    for local in quatro_barras.pivos_locais(graus, calib['espelhado']):
        saida.append((ja[0] + local[0] * e1[0] + local[1] * e2[0],
                      ja[1] + local[0] * e1[1] + local[1] * e2[1]))
    return saida


def partes_por_dobradica(folha):
    """{número da dobradiça: {código da ferragem: objeto}} das peças da folha."""
    from caffmob_draw.armario_v2 import anim
    grupos = {}
    for objeto in anim._dobradicas_da_porta(folha):
        numero = int(objeto.name.split(' da dobradiça ')[1].split(' ')[0])
        grupos.setdefault(numero, {})[objeto.btm_armario_parte.ferragem] = objeto
    return {numero: pecas for numero, pecas in sorted(grupos.items())}


def conferir_articulacao(raiz, folha, rotulo):
    """A articulada da folha: fechada, meio curso e aberta, com os pivôs do oráculo puro."""
    from caffmob_draw.armario_v2 import anim, dobradica
    grupos = partes_por_dobradica(folha)
    check(f"{rotulo}: 5 objetos por dobradiça (placa, copo, braço, elo 2, elo 3)",
          all(len(grupo) == 5 for grupo in grupos.values()),
          f"{len(grupos)} dobradiças, {[len(g) for g in grupos.values()]}")
    nomes = [objeto.name for grupo in grupos.values() for objeto in grupo.values()]
    check(f"{rotulo}: nomes estáveis, sem '.001'", len(set(nomes)) == len(nomes), str(nomes[:3]))

    # Oráculo puro: os pivôs do 4-barras, da folha gerada.
    caixa_folha = caixa_folha_mm(folha, raiz)
    lado = 'ESQUERDA' if raiz.btm_armario.porta_dobradica in ('ESQUERDA', 'ALTERNADA') else 'DIREITA'
    sentido = str(getattr(raiz.btm_armario, 'porta_sentido', 'FORA') or 'FORA')
    traseira = 'traseira' in folha.name.lower()
    altura_folha = caixa_folha[1][2] - caixa_folha[0][2]
    centro_z = caixa_folha[0][2] + dobradica.alturas(altura_folha)[0]
    calib = dobradica.calibracao_quatro_barras(caixa_folha, lado, sentido, traseira, centro_z)
    ja, jb, jc, jd = (calib[chave] for chave in ('J_A', 'J_B', 'J_C', 'J_D'))

    # Fechada: as medidas e os pivôs conferem com o oráculo puro.
    grupo1 = grupos[1]
    placa = grupo1[dobradica.DOBRADICA_PLACA]
    copo = grupo1[dobradica.DOBRADICA_COPO]
    braco = grupo1[dobradica.DOBRADICA_BRACO]
    elo_2 = grupo1[dobradica.DOBRADICA_ELO_2]
    elo_3 = grupo1[dobradica.DOBRADICA_ELO_3]
    check(f"{rotulo}: placa 3,2×22×57 mm", tamanho(caixa_mm(placa, raiz)) == (3.2, 22.0, 57.0),
          str(tamanho(caixa_mm(placa, raiz))))
    check(f"{rotulo}: copo 34,5×12,7×34,5 mm", tamanho(caixa_mm(copo, raiz)) == (34.5, 12.7, 34.5),
          str(tamanho(caixa_mm(copo, raiz))))
    check(f"{rotulo}: braço 9,25×69,73×16,76 mm", tamanho(caixa_mm(braco, raiz)) == (9.25, 69.73, 16.76),
          str(tamanho(caixa_mm(braco, raiz))))
    caixa_elo2 = caixa_mm(elo_2, raiz)
    check(f"{rotulo}: elo 2 tem J_A e J_B como cantos opostos (14,55 mm de altura)",
          abs(caixa_elo2[0][0] - min(ja[0], jb[0])) < 0.5
          and abs(caixa_elo2[1][0] - max(ja[0], jb[0])) < 0.5
          and abs(caixa_elo2[0][1] - min(ja[1], jb[1])) < 0.5
          and abs(caixa_elo2[1][1] - max(ja[1], jb[1])) < 0.5
          and abs((caixa_elo2[1][2] - caixa_elo2[0][2]) - 14.55) < 0.5,
          str(tamanho(caixa_elo2)))
    caixa_elo3 = caixa_mm(elo_3, raiz)
    check(f"{rotulo}: elo 3 tem J_D e J_C como cantos opostos (7,30 mm de altura)",
          abs(caixa_elo3[0][0] - min(jd[0], jc[0])) < 0.5
          and abs(caixa_elo3[1][0] - max(jd[0], jc[0])) < 0.5
          and abs(caixa_elo3[0][1] - min(jd[1], jc[1])) < 0.5
          and abs(caixa_elo3[1][1] - max(jd[1], jc[1])) < 0.5
          and abs((caixa_elo3[1][2] - caixa_elo3[0][2]) - 7.30) < 0.5,
          str(tamanho(caixa_elo3)))
    caixa_copo = caixa_mm(copo, raiz)
    centro_x_copo = (caixa_copo[0][0] + caixa_copo[1][0]) / 2.0
    borda_folha = caixa_folha[0][0]
    check(f"{rotulo}: copo centrado no furo Ø35 (22,5 mm da borda da folha)",
          abs((centro_x_copo - borda_folha) - 22.5) < 0.5,
          f"centro a {centro_x_copo - borda_folha:.2f} mm da borda")

    # A folha e o copo seguem o acoplador do 4-barras, não o giro de pivô fixo.
    especificacao = anim._deslocamento_de(folha, raiz)
    assert especificacao is not None and especificacao[0] == 'quatro_barras', str(especificacao)
    assert especificacao[7] == 'acoplador', str(especificacao)
    espelhado, angulo_total = especificacao[5], especificacao[6]
    check(f"{rotulo}: o ramo do 4-barras é o da calibração", espelhado == calib['espelhado'],
          f"espelhado={espelhado}, calibração={calib['espelhado']}")
    inversa = raiz.matrix_world.inverted()
    for nome_pivo, pivo_mundo, pivo_calib in (('J_A', especificacao[1], ja), ('J_B', especificacao[2], jb),
                                             ('J_C', especificacao[3], jc), ('J_D', especificacao[4], jd)):
        pivo_mm = tuple(round(v * 1000.0, 2) for v in (inversa @ pivo_mundo))
        check(f"{rotulo}: {nome_pivo} da spec confere com o oráculo (< 0,5 mm)",
              math.dist(pivo_mm, pivo_calib) < 0.5, f"cena {pivo_mm}, oráculo {pivo_calib}")
    matrizes_fechadas = {nome: objeto.matrix_world.copy()
                         for nome, objeto in (("placa", placa), ("copo", copo), ("braço", braco),
                                              ("elo 2", elo_2), ("elo 3", elo_3))}
    matriz_folha_fechada = folha.matrix_world.copy()

    for progresso, graus in ((0.5, 47.5), (1.0, 95.0)):
        assert anim.aplicar(folha, progresso), "aplicar não animou a folha"
        env.settle()
        angulo = angulo_total * suave(progresso)
        ja_ab, jb_ab, jc_ab, jd_ab = pivos_abertos(calib, graus)
        # A folha gira o ângulo total (a rotação da matriz relativa é o ângulo do acoplador).
        rel = folha.matrix_world @ matriz_folha_fechada.inverted()
        check(f"{rotulo}: a {graus}° a folha gira {graus}° (rotação da matriz)",
              abs(rel.to_quaternion().angle - abs(angulo)) < 1e-6,
              f"ângulo {math.degrees(rel.to_quaternion().angle):.2f}°")
        # Placa e braço são a terra: não se movem.
        for nome, objeto in (("placa", placa), ("braço", braco)):
            diferenca = max(abs(a - b)
                            for linha_a, linha_b in zip(objeto.matrix_world, matrizes_fechadas[nome])
                            for a, b in zip(linha_a, linha_b))
            check(f"{rotulo}: a {graus}° {nome} fica parado (matriz idêntica à fechada)",
                  diferenca < 1e-9, f"diferença {diferenca:.2e}")
        # O copo leva os pivôs J_B e J_C aos do resolvedor.
        for nome_pivo, pivo_fechado, pivo_aberto in (('J_B', jb, jb_ab), ('J_C', jc, jc_ab)):
            pivo_cena = ponto_na_cena(copo, pivo_fechado, raiz)
            erro = math.dist(pivo_cena, pivo_aberto + (centro_z,))
            check(f"{rotulo}: a {graus}° o copo leva {nome_pivo} ao pivô do oráculo (< 1 mm)",
                  erro < 1.0, f"erro {erro:.2f} mm")
        # Cada elo mantém o pivô fixo e conecta o pivô do copo, sem mudar de comprimento.
        for nome_elo, elo, pivo_fixo, pivo_fixo_ab, pivo_movel, pivo_movel_ab in (
                ('elo 2', elo_2, ja, ja_ab, jb, jb_ab), ('elo 3', elo_3, jd, jd_ab, jc, jc_ab)):
            fixo_cena = ponto_na_cena(elo, pivo_fixo, raiz)
            movel_cena = ponto_na_cena(elo, pivo_movel, raiz)
            erro_fixo = math.dist(fixo_cena, pivo_fixo_ab + (centro_z,))
            erro_movel = math.dist(movel_cena, pivo_movel_ab + (centro_z,))
            check(f"{rotulo}: a {graus}° o {nome_elo} mantém o pivô fixo (< 1 mm)",
                  erro_fixo < 1.0, f"erro {erro_fixo:.2f} mm")
            check(f"{rotulo}: a {graus}° o {nome_elo} conecta o pivô do copo (< 1 mm, era ~9 mm)",
                  erro_movel < 1.0, f"erro {erro_movel:.2f} mm")
            comprimento = math.dist(fixo_cena, movel_cena)
            esperado = math.dist(pivo_fixo, pivo_movel)
            check(f"{rotulo}: a {graus}° o {nome_elo} continua rígido ({esperado:.2f} mm)",
                  abs(comprimento - esperado) < 1.0, f"{comprimento:.2f} mm")

    # Fechar volta tudo à pose fechada.
    assert anim.aplicar(folha, 0.0), "aplicar não fechou a folha"
    env.settle()
    for nome, objeto, fechada in (("folha", folha, matriz_folha_fechada),
                                  ("placa", placa, matrizes_fechadas["placa"]),
                                  ("copo", copo, matrizes_fechadas["copo"]),
                                  ("braço", braco, matrizes_fechadas["braço"]),
                                  ("elo 2", elo_2, matrizes_fechadas["elo 2"]),
                                  ("elo 3", elo_3, matrizes_fechadas["elo 3"])):
        diferenca = max(abs(a - b) for linha_a, linha_b in zip(objeto.matrix_world, fechada)
                        for a, b in zip(linha_a, linha_b))
        check(f"{rotulo}: ao fechar, {nome} volta à matriz fechada", diferenca < 1e-6,
              f"diferença {diferenca:.2e}")


def script():
    from caffmob_draw.armario_v2 import anim, direcao, ops
    from caffmob_draw.cutting import hardware

    ctx = bpy.context
    env.clean_scene()

    # 1. Caminho procedural (RETA 155°): 5 objetos por dobradiça, nomes estáveis, regerar mantém.
    raiz = montar_armario(dobradica_tipo='RETA', dobradica_angulo='155')
    folha = direcao.folhas(raiz)[0]
    dobradicas = anim._dobradicas_da_porta(folha)
    check("procedural: 5 dobradiças × 5 partes = 25 objetos", len(dobradicas) == 25,
          f"{len(dobradicas)} objetos")
    gerou, avisos = ops.gerar_armario(raiz, ctx)
    env.settle()
    check("procedural: regerar gera", gerou, str(avisos))
    folha = direcao.folhas(raiz)[0]
    dobradicas = anim._dobradicas_da_porta(folha)
    check("procedural: regerar mantém 25 objetos", len(dobradicas) == 25, f"{len(dobradicas)} objetos")
    nomes = [objeto.name for objeto in dobradicas]
    check("procedural: regerar não cria '.001'", len(set(nomes)) == len(nomes), str(nomes))

    # 6. BOM: 1 item por dobradiça, não 5.
    itens_bom = hardware._armario_v2_hinges(ctx.scene)
    check("BOM: 1 item por dobradiça (5, não 25)", len(itens_bom) == 5, f"{len(itens_bom)} itens")
    check("BOM: o código é DOBRADICA_RETA_155", all(codigo == 'DOBRADICA_RETA_155'
                                                    for codigo, _uid in itens_bom),
          str({codigo for codigo, _uid in itens_bom}))

    # 2-3. Articulação da folha da frente: fechada, meio curso e aberta.
    conferir_articulacao(raiz, folha, "frente")

    # 4. Ilha dupla-face: a traseira nasce espelhada e articula igual.
    raiz2 = montar_armario(largura=800.0, altura=2100.0, profundidade=560.0, folhas=1,
                           dobradica='ESQUERDA', sentido='FORA', dupla_face=True,
                           dobradica_tipo='RETA', dobradica_angulo='155')
    folhas2 = direcao.folhas(raiz2)
    check("dupla-face: 1 folha na frente e 1 atrás", len(folhas2) == 2, f"{len(folhas2)} folhas")
    frente2, tras2 = folhas2 if folhas2[0].name.startswith('Porta ') else folhas2[::-1]
    if 'traseira' in frente2.name.lower():
        frente2, tras2 = tras2, frente2
    dobradicas_tras = anim._dobradicas_da_porta(tras2)
    check("dupla-face: a traseira tem 4 dobradiças × 5 partes = 20 objetos", len(dobradicas_tras) == 20,
          f"{len(dobradicas_tras)} objetos")
    check("dupla-face: as peças da traseira levam 'da porta traseira 1'",
          all('da porta traseira 1' in objeto.name for objeto in dobradicas_tras),
          str(sorted({objeto.name for objeto in dobradicas_tras})[:3]))
    caixa_copo_tras = caixa_mm([o for o in dobradicas_tras if o.name.startswith('Copo ')][0], raiz2)
    check("dupla-face: o copo da traseira tem a boca em y0 (espelhado em Y)",
          abs(caixa_copo_tras[0][1] - 0.0) < 0.5 and abs(caixa_copo_tras[1][1] - 12.7) < 0.5,
          f"Y {[round(v, 2) for v in caixa_copo_tras[0]]}..{[round(v, 2) for v in caixa_copo_tras[1]]}")
    conferir_articulacao(raiz2, tras2, "traseira")

    # 5. Caminho Hettich (RETA 110°): 1 objeto rígido por dobradiça, gira com a folha.
    raiz3 = montar_armario()
    folha3 = direcao.folhas(raiz3)[0]
    dobradicas3 = anim._dobradicas_da_porta(folha3)
    check("hettich: 5 dobradiças × 1 objeto = 5 objetos", len(dobradicas3) == 5,
          f"{len(dobradicas3)} objetos")
    check("hettich: todas com ferragem DOBRADICA",
          all(getattr(o, 'btm_armario_parte', None).ferragem == 'DOBRADICA' for o in dobradicas3),
          str({getattr(o, 'btm_armario_parte', None).ferragem for o in dobradicas3}))
    especificacao3 = anim._deslocamento_de(folha3, raiz3)
    assert especificacao3 is not None and especificacao3[0] == 'girar', str(especificacao3)
    pivo3, angulo3 = especificacao3[1], especificacao3[2]
    inversa3 = raiz3.matrix_world.inverted()
    dobradica3 = dobradicas3[0]
    centro_fechado = tuple(round(v * 1000.0, 2)
                           for v in (inversa3 @ dobradica3.matrix_world
                                     @ (sum((Vector(c) for c in dobradica3.bound_box), Vector()) / 8.0)))
    assert anim.aplicar(folha3, 1.0), "aplicar não animou a folha Hettich"
    env.settle()
    centro_aberto = tuple(round(v * 1000.0, 2)
                          for v in (inversa3 @ dobradica3.matrix_world
                                    @ (sum((Vector(c) for c in dobradica3.bound_box), Vector()) / 8.0)))
    pivo3_mm = tuple(round(v * 1000.0, 2) for v in (inversa3 @ pivo3))
    centro_esperado = girar_xy(centro_fechado[:2], pivo3_mm[:2], angulo3) + (centro_fechado[2],)
    erro_hettich = math.dist(centro_aberto, centro_esperado)
    check("hettich: a dobradiça gira rígida com a folha a 95° (< 1 mm)",
          erro_hettich < 1.0, f"erro {erro_hettich:.2f} mm")


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_031_dobradica_articulada: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}",
      flush=True)
os._exit(1 if FAILURES else 0)
