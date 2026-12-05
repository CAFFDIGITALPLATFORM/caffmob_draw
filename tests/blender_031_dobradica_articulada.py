"""031 — Dobradiça articulada procedural em 3 partes (opção 2, decisão do Leonardo 2026-12-05).

    blender --background --factory-startup --python tests/blender_031_dobradica_articulada.py

1. caminho procedural (RETA 155°): cada dobradiça nasce em 3 objetos (placa, copo, braço), com nomes
   estáveis e sem ".001"; regerar mantém 3 por dobradiça;
2. fechada (0°): placa 3,2×22×57 na lateral, copo Ø34,5 centrado no furo Ø35 (âncora a 22,5 mm da
   borda da folha), braço do fundo do copo ao pino da placa; os pinos que a animação deriva das malhas
   conferem com os pinos estimados do `dobradica.pecas()`;
3. meio curso (progresso 0,5 = 47,5°) e aberta (95°) via `anim.aplicar`: a placa fica com a matriz
   idêntica à fechada, o copo gira com a folha (o pino do copo acompanha o pivô dela), o braço gira em
   torno do pino da placa (a ponta da placa não se move, < 1 mm) e a ponta do copo fica a
   |69,73 − distância entre pinos| do pino — ~3,5 mm a 47,5° (dentro do copo) e ~9 mm a 95° (o erro
   documentado da junta, < 10 mm); fechar volta tudo à pose fechada;
4. ilha dupla-face: a traseira nasce espelhada em Y (copo com a boca em y0, nomes "da porta traseira 1")
   e articula igual, com a placa parada;
5. caminho Hettich (RETA 110°): continua 1 objeto rígido por dobradiça e gira com a folha, sem regressão;
6. BOM: 1 item por dobradiça, não 3 (`DOBRADICA_RETA_155`).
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


def pino_copo_na_cena(copo, pino_fechado_mm, raiz):
    """Pino do copo (mm, referencial do armário) na pose atual: o pino fechado levado pela matriz do copo.

    Não dá para derivar o pino da bbox da malha depois de girar: a bbox do copo girado é maior que o copo e
    o canto de x mínimo dela não é o pino — o pino é um ponto fixo da malha, levado pela matriz do objeto.
    """
    inversa = raiz.matrix_world.inverted()
    return tuple(round(v * 1000.0, 2)
                 for v in (inversa @ copo.matrix_world
                           @ Vector(tuple(v * 0.001 for v in pino_fechado_mm))))


def partes_por_dobradica(folha):
    """{número da dobradiça: (placa, copo, braço)} das peças da folha."""
    from caffmob_draw.armario_v2 import anim
    trios = {}
    for objeto in anim._dobradicas_da_porta(folha):
        numero = int(objeto.name.split(' da dobradiça ')[1].split(' ')[0])
        trios.setdefault(numero, {})[objeto.name.split(' ')[0]] = objeto
    return {numero: (pecas['Placa'], pecas['Copo'], pecas['Braço'])
            for numero, pecas in sorted(trios.items())}


def conferir_articulacao(raiz, folha, rotulo):
    """A articulada da folha: fechada, meio curso e aberta, com os pinos do oráculo puro."""
    from caffmob_draw.armario_v2 import anim, dobradica
    trios = partes_por_dobradica(folha)
    check(f"{rotulo}: 3 objetos por dobradiça (placa, copo, braço)",
          all(len(trio) == 3 for trio in trios.values()),
          f"{len(trios)} dobradiças, {[len(t) for t in trios.values()]}")
    nomes = [objeto.name for trio in trios.values() for objeto in trio]
    check(f"{rotulo}: nomes estáveis, sem '.001'", len(set(nomes)) == len(nomes), str(nomes[:3]))

    # Oráculo puro: os pinos estimados e a caixa do braço, da folha gerada.
    caixa_folha = caixa_folha_mm(folha, raiz)
    lado = 'ESQUERDA' if raiz.btm_armario.porta_dobradica in ('ESQUERDA', 'ALTERNADA') else 'DIREITA'
    itens = dobradica.pecas(caixa_folha, lado, 1, tipo='RETA', angulo=155,
                            traseira='traseira' in folha.name.lower())
    bracos = [item for item in itens if item['ferragem'] == dobradica.DOBRADICA_BRACO]
    check(f"{rotulo}: o oráculo puro tem 1 braço por dobradiça",
          len(bracos) == len(trios), f"{len(bracos)} braços, {len(trios)} dobradiças")
    pino_copo, pino_placa = bracos[0]['pinos']
    caixa_braco = bracos[0]['box']
    comprimento_braco = caixa_braco[1][1] - caixa_braco[0][1]
    y_perto = (caixa_braco[0][1] if abs(caixa_braco[0][1] - pino_copo[1]) < abs(caixa_braco[1][1] - pino_copo[1])
               else caixa_braco[1][1])
    ponta_copo_local = Vector(((caixa_braco[0][0] + caixa_braco[1][0]) / 2.0 * 0.001,
                               y_perto * 0.001,
                               (caixa_braco[0][2] + caixa_braco[1][2]) / 2.0 * 0.001))

    # Fechada: as medidas e os pinos derivados das malhas conferem com o oráculo puro.
    placa, copo, braco = trios[1]
    check(f"{rotulo}: placa 3,2×22×57 mm", tamanho(caixa_mm(placa, raiz)) == (3.2, 22.0, 57.0),
          str(tamanho(caixa_mm(placa, raiz))))
    check(f"{rotulo}: copo 34,5×12,7×34,5 mm", tamanho(caixa_mm(copo, raiz)) == (34.5, 12.7, 34.5),
          str(tamanho(caixa_mm(copo, raiz))))
    check(f"{rotulo}: braço 9,25×69,73×16,76 mm", tamanho(caixa_mm(braco, raiz)) == (9.25, 69.73, 16.76),
          str(tamanho(caixa_mm(braco, raiz))))
    caixa_copo = caixa_mm(copo, raiz)
    centro_x_copo = (caixa_copo[0][0] + caixa_copo[1][0]) / 2.0
    borda_folha = caixa_folha[0][0]
    check(f"{rotulo}: copo centrado no furo Ø35 (22,5 mm da borda da folha)",
          abs((centro_x_copo - borda_folha) - 22.5) < 0.5,
          f"centro a {centro_x_copo - borda_folha:.2f} mm da borda")
    pinos_cena = anim._pinos_articulados(braco, raiz)
    inversa = raiz.matrix_world.inverted()
    pinos_cena_mm = [tuple(round(v * 1000.0, 2) for v in (inversa @ p)) for p in pinos_cena]
    check(f"{rotulo}: os pinos derivados das malhas conferem com o oráculo puro (< 0,5 mm)",
          all(abs(pinos_cena_mm[0][i] - pino_placa[i]) < 0.5
              and abs(pinos_cena_mm[1][i] - pino_copo[i]) < 0.5 for i in range(3)),
          f"cena {pinos_cena_mm}, oráculo {pino_placa}, {pino_copo}")

    # Pivô e ângulo da folha (o giro que o braço acompanha).
    especificacao = anim._deslocamento_de(folha, raiz)
    assert especificacao is not None and especificacao[0] == 'girar', str(especificacao)
    pivo_mundo, angulo_total = especificacao[1], especificacao[2]
    pivo_mm = tuple(round(v * 1000.0, 2) for v in (inversa @ pivo_mundo))
    matriz_placa_fechada = placa.matrix_world.copy()
    matriz_copo_fechada = copo.matrix_world.copy()
    matriz_braco_fechada = braco.matrix_world.copy()

    for progresso, graus in ((0.5, 47.5), (1.0, 95.0)):
        assert anim.aplicar(folha, progresso), "aplicar não animou a folha"
        env.settle()
        angulo = angulo_total * suave(progresso)
        pino_copo_esperado = girar_xy(pino_copo[:2], pivo_mm[:2], angulo) + (pino_copo[2],)
        pino_copo_cena = pino_copo_na_cena(copo, pino_copo, raiz)
        erro_copo = math.dist(pino_copo_cena, pino_copo_esperado)
        check(f"{rotulo}: a {graus}° o copo gira com a folha (pino < 1 mm)",
              erro_copo < 1.0, f"erro {erro_copo:.2f} mm")
        diferenca_placa = max(abs(a - b) for linha_a, linha_b in zip(placa.matrix_world, matriz_placa_fechada)
                              for a, b in zip(linha_a, linha_b))
        check(f"{rotulo}: a {graus}° a placa fica parada (matriz idêntica à fechada)",
              diferenca_placa < 1e-9, f"diferença {diferenca_placa:.2e}")
        # O braço gira em torno do pino da placa: ele não se move.
        pino_placa_mundo = raiz.matrix_world @ Vector(tuple(v * 0.001 for v in pino_placa))
        pino_placa_depois = braco.matrix_world @ Vector(tuple(v * 0.001 for v in pino_placa))
        erro_placa = (pino_placa_depois - pino_placa_mundo).length * 1000.0
        check(f"{rotulo}: a {graus}° a ponta da placa do braço não se move (< 1 mm)",
              erro_placa < 1.0, f"erro {erro_placa:.2f} mm")
        # A ponta do copo fica a |comprimento − distância entre pinos| do pino do copo.
        ponta_copo = tuple(round(v * 1000.0, 2)
                           for v in (inversa @ braco.matrix_world @ ponta_copo_local))
        distancia_pinos = math.dist(pino_copo_esperado[:2], pino_placa[:2])
        erro_esperado = abs(comprimento_braco - distancia_pinos)
        erro_ponta = math.dist(ponta_copo, pino_copo_esperado)
        check(f"{rotulo}: a {graus}° a ponta do copo fica a {erro_esperado:.1f} mm do pino "
              f"(documentado, < 10 mm)",
              abs(erro_ponta - erro_esperado) < 2.0 and erro_ponta < 10.0,
              f"ponta a {erro_ponta:.2f} mm do pino, esperado {erro_esperado:.2f} mm")
        # O braço continua rígido: a ponta do copo fica a `comprimento_braco` do pino da placa.
        distancia_ponta_placa = math.dist(ponta_copo, pino_placa)
        check(f"{rotulo}: a {graus}° o braço continua rígido ({comprimento_braco:.2f} mm)",
              abs(distancia_ponta_placa - comprimento_braco) < 2.0,
              f"{distancia_ponta_placa:.2f} mm")

    # Fechar volta tudo à pose fechada.
    assert anim.aplicar(folha, 0.0), "aplicar não fechou a folha"
    env.settle()
    for nome, objeto, fechada in (("placa", placa, matriz_placa_fechada),
                                  ("copo", copo, matriz_copo_fechada),
                                  ("braço", braco, matriz_braco_fechada)):
        diferenca = max(abs(a - b) for linha_a, linha_b in zip(objeto.matrix_world, fechada)
                        for a, b in zip(linha_a, linha_b))
        check(f"{rotulo}: ao fechar, {nome} volta à matriz fechada", diferenca < 1e-6,
              f"diferença {diferenca:.2e}")


def script():
    from caffmob_draw.armario_v2 import anim, direcao, ops
    from caffmob_draw.cutting import hardware

    ctx = bpy.context
    env.clean_scene()

    # 1. Caminho procedural (RETA 155°): 3 objetos por dobradiça, nomes estáveis, regerar mantém.
    raiz = montar_armario(dobradica_tipo='RETA', dobradica_angulo='155')
    folha = direcao.folhas(raiz)[0]
    dobradicas = anim._dobradicas_da_porta(folha)
    check("procedural: 5 dobradiças × 3 partes = 15 objetos", len(dobradicas) == 15,
          f"{len(dobradicas)} objetos")
    gerou, avisos = ops.gerar_armario(raiz, ctx)
    env.settle()
    check("procedural: regerar gera", gerou, str(avisos))
    folha = direcao.folhas(raiz)[0]
    dobradicas = anim._dobradicas_da_porta(folha)
    check("procedural: regerar mantém 15 objetos", len(dobradicas) == 15, f"{len(dobradicas)} objetos")
    nomes = [objeto.name for objeto in dobradicas]
    check("procedural: regerar não cria '.001'", len(set(nomes)) == len(nomes), str(nomes))

    # 6. BOM: 1 item por dobradiça, não 3.
    itens_bom = hardware._armario_v2_hinges(ctx.scene)
    check("BOM: 1 item por dobradiça (5, não 15)", len(itens_bom) == 5, f"{len(itens_bom)} itens")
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
    check("dupla-face: a traseira tem 4 dobradiças × 3 partes = 12 objetos", len(dobradicas_tras) == 12,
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
