"""Direção de abertura da porta do armário v2: os quatro lados, inversão, atalho e overlay.

    blender --background --factory-startup --python tests/blender_044_direcao_armario.py

1. armário com 1 porta: inverter (operador, com a folha ativa) troca a dobradiça de lado e mantém o
   sentido, e a folha é remontada do lado certo — lido da geometria gerada, não só das props;
2. idem para 2 portas (alternada: inverter avisa e não altera nada) e para torre (2400 mm,
   5 dobradiças por folha);
3. escolher cada uma das 4 direções remonta a folha do lado/sentido certo (dobradiça, sinal da animação e arco);
4. a direção sobrevive a regerar o armário (persistência nas props);
5. o atalho é o mesmo Ctrl+Shift+I das aberturas: o poll passa com a porta de armário ativa e o operador executa;
6. a porta deslizante não tem dobradiça para inverter: o poll não passa e `definir` avisa sem alterar nada;
7. o overlay desenha o arco de abertura da porta selecionada e o arco vira junto com a direção;
8. regressão compacta: a abertura de parede continua funcionando (o 038 cobre o resto).
9. ilha dupla-face: a traseira espelha o sentido da frente (animação e arco); regerar mantém; inverter troca
   o lado e mantém o sentido.
10. misto: a escolha relativa da dobradiça vence o CTRL+SHIFT+I — no padrão inverte o lado e mantém o
    sentido; com Borda externa/Junto à divisória a folha não se move (nem a dobradiça, nem o giro) e o
    inverter avisa.
11. ilha dupla-face: cada folha tem as suas dobradiças — a traseira nasce com o braço para dentro (caixa
    espelhada em Y, sem ".001"), resolve para a folha dela (`_porta_da_dobradica`), `ler_da_folha` lê a
    direção efetiva dela (DENTRO_ESQ com a frente em FORA_ESQ) e a dobradiça gira junto com a folha; no
    caminho sem malha Hettich (RETA 155°) a traseira também nasce com dobradiça, com a malha virada.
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


def selecionar(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def montar_armario(largura=1000.0, altura=2400.0, profundidade=510.0, folhas=1, dobradica='ESQUERDA',
                   sentido='FORA', deslizante=False, dupla_face=False, **extras):
    """Armário v2 gerado a partir das props, como o construtor faz; devolve a raiz."""
    from caffmob_draw.armario_v2 import build, ops
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = largura, altura, profundidade
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = not deslizante
    armario.porta_folhas = folhas
    armario.porta_dobradica = dobradica
    armario.porta_sentido = sentido
    armario.deslizante_ativa = deslizante
    armario.deslizante_folhas = 2
    armario.dupla_face = dupla_face
    armario.fundo_ativo = not dupla_face    # a ilha dupla-face não tem fundo (só porta de abrir)
    for chave, valor in extras.items():
        setattr(armario, chave, valor)
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    env.settle()
    assert gerou, f"o armário não gerou: {avisos}"
    return raiz


def folhas_porta(raiz):
    from caffmob_draw.armario_v2 import direcao
    return direcao.folhas(raiz)


def angulo_animacao(folha, raiz):
    """Ângulo (graus, com sinal) que a animação aplica à folha fechada."""
    from caffmob_draw.armario_v2 import anim
    especificacao = anim._deslocamento_de(folha, raiz)
    assert especificacao is not None and especificacao[0] == 'girar', str(especificacao)
    return math.degrees(especificacao[2])


def lado_do_arco(folha):
    """+1 quando o arco abre para dentro do armário, −1 para fora, 0 sem arco (tudo em mundo)."""
    from caffmob_draw.selection import component_overlay
    dados = component_overlay.arco_da_porta(folha)
    if dados is None:
        return 0, None
    frente_y = min((folha.matrix_world @ Vector(c)).y for c in folha.bound_box)
    return (1 if dados['aberta'].y > frente_y else -1), dados


def folhas_dupla_face(raiz):
    """(frente, traseira): as folhas da frente (Y < 0) e as de trás (Y ≈ 0) da ilha dupla-face."""
    frente, traseira = [], []
    inversa = raiz.matrix_world.inverted()
    for folha in folhas_porta(raiz):
        pontos = [inversa @ folha.matrix_world @ Vector(c) for c in folha.bound_box]
        y_min = min(p[1] for p in pontos) * 1000.0
        (traseira if y_min >= -0.5 else frente).append(folha)
    return frente, traseira


def lado_da_folha_dupla(raiz, folha):
    """'FORA' quando a folha abre para fora do seu lado, 'DENTRO' para dentro (ilha dupla-face).

    A ponta aberta do arco, no referencial do armário: na frente, fora é Y < −profundidade; atrás, fora é
    Y > 0. A traseira é a folha com Y mínimo ≈ 0.
    """
    from caffmob_draw.selection import component_overlay
    dados = component_overlay.arco_da_porta(folha)
    if dados is None:
        return None
    profundidade = float(raiz.btm_armario.profundidade)
    ponta_y = (raiz.matrix_world.inverted() @ dados['aberta']).y * 1000.0
    inversa = raiz.matrix_world.inverted()
    pontos = [inversa @ folha.matrix_world @ Vector(c) for c in folha.bound_box]
    y_min = min(p[1] for p in pontos) * 1000.0
    if y_min >= -0.5:  # traseira: fora é +Y
        return 'FORA' if ponta_y > 0.0 else 'DENTRO'
    return 'FORA' if ponta_y < -profundidade else 'DENTRO'


def conferir_direcao(raiz, chave, rotulo):
    """A direção `chave` está na folha gerada: props, dobradiça na cena, animação e arco."""
    from caffmob_draw.armario_v2 import direcao
    folha = folhas_porta(raiz)[0]
    lado, sentido = direcao.lado_e_sentido(chave)
    check(f"{rotulo}: ler devolve {chave}", direcao.ler(raiz) == chave, direcao.ler(raiz))
    check(f"{rotulo}: a folha gerada lê {chave}", direcao.ler_da_folha(raiz, folha) == chave,
          direcao.ler_da_folha(raiz, folha))
    check(f"{rotulo}: a dobradiça está à {lado.lower()} na cena",
          direcao.lado_da_dobradica_na_cena(folha) == lado, direcao.lado_da_dobradica_na_cena(folha))
    esperado = direcao.sinal_de_giro(lado, sentido) * 95.0
    check(f"{rotulo}: a animação gira {esperado:g}°",
          abs(angulo_animacao(folha, raiz) - esperado) < 0.5, f"{angulo_animacao(folha, raiz):.1f}°")
    lado_arco, _dados = lado_do_arco(folha)
    check(f"{rotulo}: o arco aponta para {'dentro' if sentido == 'DENTRO' else 'fora'}",
          lado_arco == (1 if sentido == 'DENTRO' else -1), str(lado_arco))


def script():
    from caffmob_draw.armario_v2 import direcao
    from caffmob_draw.openings import direcao as direcao_abertura

    ctx = bpy.context
    env.clean_scene()

    check("as quatro direções do armário são as das aberturas",
          [c for c, _r, _i, _d, _s in direcao.DIRECOES] == [c for c, _r, _i, _d, _s in direcao_abertura.DIRECOES])

    # 1. Uma porta: inverter pelo operador troca a dobradiça e o sentido, e remonta a folha.
    raiz = montar_armario()
    folha = folhas_porta(raiz)[0]
    check("1 porta: o armário gerou 1 folha", len(folhas_porta(raiz)) == 1, str(len(folhas_porta(raiz))))
    conferir_direcao(raiz, 'FORA_ESQ', "1 porta, antes de inverter")
    selecionar(folha)
    check("1 porta: o poll de inverter passa com a folha ativa", bpy.ops.caffmob.door_inverter_lado.poll())
    check("1 porta: o poll de aplicar passa com a folha ativa", bpy.ops.caffmob.door_direcao_aplicar.poll())
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("1 porta: inverter executa", resultado == {'FINISHED'}, str(resultado))
    check("1 porta: inverter reativa uma folha", folhas_porta(raiz) and ctx.view_layer.objects.active in folhas_porta(raiz),
          str(ctx.view_layer.objects.active))
    conferir_direcao(raiz, 'FORA_DIR', "1 porta, depois de inverter")

    # 4. Persistência: regerar mantém a direção.
    from caffmob_draw.armario_v2 import ops
    gerou, avisos = ops.gerar_armario(raiz, ctx)
    env.settle()
    check("persistência: regerar gera", gerou, str(avisos))
    check("persistência: a direção sobrevive ao Gerar", direcao.ler(raiz) == 'FORA_DIR', direcao.ler(raiz))
    check("persistência: a dobradiça continua à direita na cena",
          direcao.lado_da_dobradica_na_cena(folhas_porta(raiz)[0]) == 'DIREITA')

    # 3. As quatro direções, uma a uma.
    for chave in ('DENTRO_ESQ', 'DENTRO_DIR', 'FORA_ESQ', 'FORA_DIR'):
        avisos = direcao.definir(raiz, chave, ctx)
        env.settle()
        check(f"escolher {chave} não avisa", not avisos, str(avisos))
        conferir_direcao(raiz, chave, f"escolher {chave}")

    # 5. O operador de aplicar: a direção entra pela janela dos quatro botões.
    folha = folhas_porta(raiz)[0]
    selecionar(folha)
    resultado = bpy.ops.caffmob.door_direcao_aplicar(direcao='FORA_ESQ')
    env.settle()
    check("aplicar direção executa com a folha ativa", resultado == {'FINISHED'}, str(resultado))
    check("aplicar direção grava FORA_ESQ", direcao.ler(raiz) == 'FORA_ESQ', direcao.ler(raiz))

    # 2a. Duas portas com dobradiça alternada: cada folha tem o seu lado; escolher a direção fixa um lado só.
    raiz2 = montar_armario(folhas=2, dobradica='ALTERNADA')
    folhas2 = folhas_porta(raiz2)
    check("2 portas: o armário gerou 2 folhas", len(folhas2) == 2, str(len(folhas2)))
    check("2 portas: a folha 1 tem a dobradiça à esquerda",
          direcao.lado_da_dobradica_na_cena(folhas2[0]) == 'ESQUERDA')
    check("2 portas: a folha 2 tem a dobradiça à direita",
          direcao.lado_da_dobradica_na_cena(folhas2[1]) == 'DIREITA')
    selecionar(folhas2[1])
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("2 portas: inverter alternada é recusado (CANCELLED)", resultado == {'CANCELLED'},
          str(resultado))
    check("2 portas: inverter alternada não altera nada (o padrão mantém a fase e o sentido)",
          raiz2.btm_armario.porta_dobradica == 'ALTERNADA'
          and raiz2.btm_armario.porta_sentido == 'FORA', f"{raiz2.btm_armario.porta_dobradica}/"
          f"{raiz2.btm_armario.porta_sentido}")
    avisos = direcao.inverter(raiz2, context=ctx)
    check("2 portas: inverter alternada direto avisa", len(avisos) == 1, str(avisos))
    folhas2 = folhas_porta(raiz2)
    check("2 portas: depois de inverter, a folha 1 continua à esquerda",
          direcao.lado_da_dobradica_na_cena(folhas2[0]) == 'ESQUERDA')
    check("2 portas: depois de inverter, a folha 2 continua à direita",
          direcao.lado_da_dobradica_na_cena(folhas2[1]) == 'DIREITA')
    avisos = direcao.definir(raiz2, 'FORA_DIR', ctx)
    env.settle()
    folhas2 = folhas_porta(raiz2)
    check("2 portas: escolher FORA_DIR não avisa", not avisos, str(avisos))
    check("2 portas: escolher FORA_DIR põe as duas dobradiças à direita",
          all(direcao.lado_da_dobradica_na_cena(f) == 'DIREITA' for f in folhas2),
          str([direcao.lado_da_dobradica_na_cena(f) for f in folhas2]))
    check("2 portas: ler devolve FORA_DIR", direcao.ler(raiz2) == 'FORA_DIR', direcao.ler(raiz2))

    # 2b. Torre (2400 mm): 5 dobradiças por folha e a inversão funciona.
    raiz3 = montar_armario(largura=600.0, altura=2400.0, profundidade=560.0)
    folha3 = folhas_porta(raiz3)[0]
    from caffmob_draw.armario_v2 import anim
    dobradicas = anim._dobradicas_da_porta(folha3)
    centros_z = {round((folha3.matrix_world.inverted() @ d.matrix_world
                        @ (sum((Vector(c) for c in d.bound_box), Vector()) / 8.0)).z, 3) for d in dobradicas}
    check("torre: 5 dobradiças por folha (altura 2400 mm)", len(centros_z) == 5,
          f"{len(dobradicas)} peças, {len(centros_z)} alturas")
    selecionar(folha3)
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("torre: inverter executa", resultado == {'FINISHED'}, str(resultado))
    check("torre: inverter vira FORA_DIR", direcao.ler(raiz3) == 'FORA_DIR', direcao.ler(raiz3))

    # 5. O atalho continua sendo o mesmo Ctrl+Shift+I das aberturas (um item só, sem duplicar).
    atalhos = [(item.type, bool(item.ctrl), bool(item.shift), item.idname)
               for _mapa, item in direcao_abertura._addon_keymaps]
    check("o atalho é Ctrl+Shift+I na inversão (o mesmo das aberturas)",
          atalhos == [('I', True, True, 'caffmob.door_inverter_lado')], str(atalhos))

    # 6. Porta deslizante: sem dobradiça para inverter.
    raiz4 = montar_armario(deslizante=True)
    folhas_deslizantes = [o for o in raiz4.children
                          if getattr(o, 'btm_armario_parte', None) is not None
                          and o.btm_armario_parte.papel == 'FOLHA']
    check("correr: o armário gerou 2 folhas deslizantes", len(folhas_deslizantes) == 2,
          str(len(folhas_deslizantes)))
    selecionar(folhas_deslizantes[0])
    check("correr: o poll de inverter não passa com a folha deslizante ativa",
          not bpy.ops.caffmob.door_inverter_lado.poll())
    avisos = direcao.definir(raiz4, 'FORA_ESQ', ctx)
    check("correr: escolher a direção avisa e não altera nada",
          len(avisos) == 1 and not raiz4.btm_armario.porta_ativa and raiz4.btm_armario.deslizante_ativa,
          str(avisos))
    avisos = direcao.inverter(raiz4, context=ctx)
    check("correr: inverter avisa e não altera nada", len(avisos) == 1, str(avisos))

    # 7. Overlay: o arco da porta selecionada existe, tem o raio da folha e vira com a direção.
    ctx.scene.btm_component_select = True
    raiz5 = montar_armario()
    folha5 = folhas_porta(raiz5)[0]
    selecionar(folha5)
    from caffmob_draw.selection import component_overlay
    dados = component_overlay.arco_da_porta(folha5)
    largura_folha = (max(c[0] for c in folha5.bound_box) - min(c[0] for c in folha5.bound_box)) * 1000.0
    check("overlay: o arco tem 25 pontos", dados is not None and len(dados['arco']) == 25,
          str(None if dados is None else len(dados['arco'])))
    if dados is not None:
        raios = {round((p - dados['dobradica']).length * 1000.0, 1) for p in dados['arco']}
        check("overlay: o arco tem o raio da folha", raios == {round(largura_folha, 1)},
              f"{raios} vs {largura_folha:.1f}")
        lado_antes, _d = lado_do_arco(folha5)
        check("overlay: o arco aponta para fora (FORA_ESQ)", lado_antes == -1, str(lado_antes))
    try:
        component_overlay._desenhar_linhas()
        component_overlay._desenhar_texto()
        check("overlay: a chamada de desenho roda sem exceção", True)
    except Exception as exc:  # noqa: BLE001 - o desenho engole os erros dele; aqui nada pode escapar
        check("overlay: a chamada de desenho roda sem exceção", False, str(exc))
    bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    folha5 = folhas_porta(raiz5)[0]
    selecionar(folha5)
    lado_depois, _d = lado_do_arco(folha5)
    check("overlay: depois de inverter, o arco continua apontando para fora", lado_depois == -1,
          str(lado_depois))

    # 9. Ilha dupla-face: a traseira espelha o sentido da frente (animação e arco); regerar mantém; inverter volta.
    raiz6 = montar_armario(largura=800.0, altura=2100.0, profundidade=560.0, folhas=2,
                           dobradica='ESQUERDA', sentido='FORA', dupla_face=True)
    frente6, tras6 = folhas_dupla_face(raiz6)
    check("dupla-face: o armário gerou 2 folhas na frente e 2 atrás",
          len(frente6) == 2 and len(tras6) == 2, f"{len(frente6)}+{len(tras6)}")
    check("dupla-face: ler devolve FORA_ESQ (a direção do armário é a da frente)",
          direcao.ler(raiz6) == 'FORA_ESQ', direcao.ler(raiz6))
    check("dupla-face: a frente abre para fora (FORA)",
          all(lado_da_folha_dupla(raiz6, f) == 'FORA' for f in frente6),
          str([lado_da_folha_dupla(raiz6, f) for f in frente6]))
    check("dupla-face: a traseira abre para fora do lado dela (FORA)",
          all(lado_da_folha_dupla(raiz6, f) == 'FORA' for f in tras6),
          str([lado_da_folha_dupla(raiz6, f) for f in tras6]))
    check("dupla-face: a animação gira a frente −95° e a traseira +95° (sentido espelhado)",
          all(abs(angulo_animacao(f, raiz6) + 95.0) < 0.5 for f in frente6)
          and all(abs(angulo_animacao(f, raiz6) - 95.0) < 0.5 for f in tras6),
          str([round(angulo_animacao(f, raiz6), 1) for f in frente6 + tras6]))
    avisos = direcao.definir(raiz6, 'DENTRO_ESQ', ctx)
    env.settle()
    check("dupla-face: definir DENTRO_ESQ não avisa", not avisos, str(avisos))
    frente6, tras6 = folhas_dupla_face(raiz6)    # o Gerar recria as folhas: as antigas ficam obsoletas
    check("dupla-face: com DENTRO, a frente abre para dentro",
          all(lado_da_folha_dupla(raiz6, f) == 'DENTRO' for f in frente6))
    check("dupla-face: com DENTRO, a traseira abre para dentro do lado dela",
          all(lado_da_folha_dupla(raiz6, f) == 'DENTRO' for f in tras6))
    from caffmob_draw.armario_v2 import ops as ops6
    gerou, avisos = ops6.gerar_armario(raiz6, ctx)
    env.settle()
    check("dupla-face: regerar gera", gerou, str(avisos))
    frente6, tras6 = folhas_dupla_face(raiz6)
    check("dupla-face: regerar mantém a traseira para dentro",
          all(lado_da_folha_dupla(raiz6, f) == 'DENTRO' for f in tras6))
    selecionar(frente6[0])
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("dupla-face: inverter executa", resultado == {'FINISHED'}, str(resultado))
    check("dupla-face: inverter troca o lado e mantém o sentido (DENTRO_DIR)",
          direcao.ler(raiz6) == 'DENTRO_DIR', direcao.ler(raiz6))
    frente6, tras6 = folhas_dupla_face(raiz6)
    check("dupla-face: depois de inverter, a frente continua abrindo para dentro",
          all(lado_da_folha_dupla(raiz6, f) == 'DENTRO' for f in frente6))
    check("dupla-face: depois de inverter, a traseira continua abrindo para dentro do lado dela",
          all(lado_da_folha_dupla(raiz6, f) == 'DENTRO' for f in tras6))

    # 10. Misto: a escolha relativa da dobradiça vence o CTRL+SHIFT+I (Leonardo, 2026-12-05) — às vezes é
    # um caso só para um lado. No padrão o inverter funciona como hoje; com Borda externa/Junto à
    # divisória a folha não se move (nem a dobradiça, nem o giro) e o inverter avisa.
    from caffmob_draw.armario_v2 import galeria_v2, misto as misto_mod
    from caffmob_draw.armario_v2 import ops as ops_misto
    raiz7, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_misto_1p_4g_400')
    check("misto: o preset monta com 1 porta", raiz7 is not None and gerou
          and len(folhas_porta(raiz7)) == 1, str(_avisos))

    def estado_misto(raiz):
        """(dobradiça efetiva, dobradiça na cena, ângulo da animação, global, sentido, ler)."""
        folha = folhas_porta(raiz)[0]
        armario = raiz.btm_armario
        return (misto_mod.dobradica_efetiva(armario.misto_lado, armario.misto_dobradica,
                                            armario.porta_dobradica),
                direcao.lado_da_dobradica_na_cena(folha),
                round(angulo_animacao(folha, raiz), 1),
                armario.porta_dobradica, armario.porta_sentido, direcao.ler(raiz))

    def base_misto(raiz, opcao):
        """Volta o misto à base (gavetas à direita, ESQUERDA/FORA) com a opção dada e regenera."""
        armario = raiz.btm_armario
        armario.misto_lado = 'DIREITA'
        armario.porta_dobradica = 'ESQUERDA'
        armario.porta_sentido = 'FORA'
        armario.misto_dobradica = opcao
        gerou, avisos = ops_misto.gerar_armario(raiz, ctx)
        env.settle()
        assert gerou, f"o misto não gerou com {opcao}: {avisos}"

    base_misto(raiz7, 'PADRAO')
    check("misto PADRAO: antes de inverter, a dobradiça efetiva é a do armário (ESQUERDA, −95°)",
          estado_misto(raiz7) == ('ESQUERDA', 'ESQUERDA', -95.0, 'ESQUERDA', 'FORA', 'FORA_ESQ'),
          str(estado_misto(raiz7)))
    selecionar(folhas_porta(raiz7)[0])
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("misto PADRAO: inverter executa", resultado == {'FINISHED'}, str(resultado))
    check("misto PADRAO: depois de inverter, a porta troca o lado e mantém o sentido (DIREITA, +95°)",
          estado_misto(raiz7) == ('DIREITA', 'DIREITA', 95.0, 'DIREITA', 'FORA', 'FORA_DIR'),
          str(estado_misto(raiz7)))

    base_misto(raiz7, 'EXTERNA')
    check("misto EXTERNA: antes de inverter, a dobradiça fica na borda externa (ESQUERDA, −95°)",
          estado_misto(raiz7) == ('ESQUERDA', 'ESQUERDA', -95.0, 'ESQUERDA', 'FORA', 'FORA_ESQ'),
          str(estado_misto(raiz7)))
    selecionar(folhas_porta(raiz7)[0])
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("misto EXTERNA: inverter é recusado (CANCELLED)", resultado == {'CANCELLED'}, str(resultado))
    check("misto EXTERNA: depois de inverter, a porta não se move (ESQUERDA, −95°)",
          estado_misto(raiz7) == ('ESQUERDA', 'ESQUERDA', -95.0, 'ESQUERDA', 'FORA', 'FORA_ESQ'),
          str(estado_misto(raiz7)))

    base_misto(raiz7, 'DIVISORIA')
    check("misto DIVISORIA: antes de inverter, a dobradiça fica junto à divisória (DIREITA, +95°)",
          estado_misto(raiz7) == ('DIREITA', 'DIREITA', 95.0, 'ESQUERDA', 'FORA', 'FORA_ESQ'),
          str(estado_misto(raiz7)))
    avisos = direcao.inverter(raiz7, context=ctx)
    env.settle()
    check("misto DIVISORIA: inverter avisa", len(avisos) == 1, str(avisos))
    check("misto DIVISORIA: depois de inverter, a porta não se move (DIREITA, +95°)",
          estado_misto(raiz7) == ('DIREITA', 'DIREITA', 95.0, 'ESQUERDA', 'FORA', 'FORA_ESQ'),
          str(estado_misto(raiz7)))

    # 11. Dobradiças da porta traseira (ilha dupla-face): cada folha tem as suas — a traseira nasce com o
    # braço para dentro (caixa espelhada em Y, sem ".001"), resolve para a folha dela, `ler_da_folha` lê
    # a direção efetiva dela e a dobradiça gira junto com a folha no pivô dela.
    from caffmob_draw.armario_v2 import anim as anim11

    def caixa_y_mm(raiz, obj):
        """(y mínimo, y máximo) da caixa do objeto no referencial do armário, em mm."""
        inversa = raiz.matrix_world.inverted()
        pontos = [inversa @ obj.matrix_world @ Vector(c) for c in obj.bound_box]
        ys = [p.y * 1000.0 for p in pontos]
        return round(min(ys), 1), round(max(ys), 1)

    def caixa_y_perto(raiz, obj, esperado, tolerancia=0.15):
        obtido = caixa_y_mm(raiz, obj)
        return (abs(obtido[0] - esperado[0]) <= tolerancia
                and abs(obtido[1] - esperado[1]) <= tolerancia)

    raiz8 = montar_armario(largura=800.0, altura=2100.0, profundidade=560.0, folhas=2,
                           dobradica='ESQUERDA', sentido='FORA', dupla_face=True)
    frente8, tras8 = folhas_dupla_face(raiz8)
    dobs_frente8 = [anim11._dobradicas_da_porta(f) for f in frente8]
    dobs_tras8 = [anim11._dobradicas_da_porta(f) for f in tras8]
    check("dobradiça traseira: cada folha da frente tem 4 dobradiças",
          all(len(d) == 4 for d in dobs_frente8), str([len(d) for d in dobs_frente8]))
    check("dobradiça traseira: cada folha de trás tem 4 dobradiças (antes: 0)",
          all(len(d) == 4 for d in dobs_tras8), str([len(d) for d in dobs_tras8]))
    todas_dob8 = [d for grupo in dobs_frente8 + dobs_tras8 for d in grupo]
    # O ".001" do Blender é a unicidade global de nomes (a cena do teste tem 8 armários): o que não
    # pode acontecer é a traseira colidir com o nome da frente — era isso que atribuía as 8 à frente.
    def nome_base(obj):
        return obj.name.split('.')[0]

    check("dobradiça traseira: 16 dobradiças no total, sem colisão de nome com a frente",
          len(todas_dob8) == 16
          and not ({nome_base(d) for grupo in dobs_tras8 for d in grupo}
                   & {nome_base(d) for grupo in dobs_frente8 for d in grupo}),
          str(sorted({nome_base(d) for grupo in dobs_tras8 for d in grupo})))
    check("dobradiça traseira: o nome é 'da porta traseira M'",
          all(' da porta traseira ' in d.name for grupo in dobs_tras8 for d in grupo),
          str([d.name for grupo in dobs_tras8 for d in grupo][:2]))
    check("dobradiça traseira: a caixa da frente não mudou (Y −572,8 a −489,0 mm)",
          all(caixa_y_perto(raiz8, d, (-572.8, -489.0)) for grupo in dobs_frente8 for d in grupo),
          str([caixa_y_mm(raiz8, d) for grupo in dobs_frente8 for d in grupo][:2]))
    check("dobradiça traseira: o braço entra no armário (Y −71,0 a 12,8 mm; antes: 2,2 a 86,0)",
          all(caixa_y_perto(raiz8, d, (-71.0, 12.8)) for grupo in dobs_tras8 for d in grupo),
          str([caixa_y_mm(raiz8, d) for grupo in dobs_tras8 for d in grupo][:2]))
    check("dobradiça traseira: tocar numa dobradiça de trás resolve para a folha de trás",
          all(anim11._porta_da_dobradica(d) is f
              for f, grupo in zip(tras8, dobs_tras8) for d in grupo))
    check("dobradiça traseira: tocar numa dobradiça da frente resolve para a folha da frente",
          all(anim11._porta_da_dobradica(d) is f
              for f, grupo in zip(frente8, dobs_frente8) for d in grupo))
    check("dobradiça traseira: ler_da_folha da frente lê FORA_ESQ",
          all(direcao.ler_da_folha(raiz8, f) == 'FORA_ESQ' for f in frente8),
          str([direcao.ler_da_folha(raiz8, f) for f in frente8]))
    check("dobradiça traseira: ler_da_folha de trás lê DENTRO_ESQ (o sentido efetivo, espelhado)",
          all(direcao.ler_da_folha(raiz8, f) == 'DENTRO_ESQ' for f in tras8),
          str([direcao.ler_da_folha(raiz8, f) for f in tras8]))
    folha_tras8, dob_tras8 = tras8[0], dobs_tras8[0][0]
    espec_folha8 = anim11._deslocamento_de(folha_tras8, raiz8)
    espec_dob8 = anim11._deslocamento_de(dob_tras8, raiz8)
    check("dobradiça traseira: a dobradiça gira no pivô da folha dela, +95° como a folha",
          espec_dob8 is not None and espec_dob8[0] == 'girar'
          and (espec_dob8[1] - espec_folha8[1]).length < 1e-6
          and abs(math.degrees(espec_dob8[2]) - 95.0) < 0.5,
          str(None if espec_dob8 is None else (espec_dob8[0], round(math.degrees(espec_dob8[2]), 1))))

    # Caminho sem malha Hettich (RETA 155°): a traseira também nasce com dobradiça — agora em 5 partes
    # (placa, copo, braço, elo 2, elo 3), com as medidas verificadas do Blum, e a malha vira em Y.
    raiz9 = montar_armario(largura=800.0, altura=2100.0, profundidade=560.0, folhas=2,
                           dobradica='ESQUERDA', sentido='FORA', dupla_face=True,
                           dobradica_angulo='155')
    frente9, tras9 = folhas_dupla_face(raiz9)
    dobs_tras9 = [anim11._dobradicas_da_porta(f) for f in tras9]
    check("dobradiça traseira procedural: cada folha de trás tem 4 dobradiças × 5 partes = 20 objetos",
          all(len(d) == 20 for d in dobs_tras9), str([len(d) for d in dobs_tras9]))
    esperados_y = {'Placa': (-68.03, -46.03), 'Copo': (0.0, 12.7), 'Braço': (-57.03, 12.7),
                   'Elo 2': (-1.66, 9.51), 'Elo 3': (-1.45, 1.66)}
    check("dobradiça traseira procedural: cada parte tem a sua caixa em Y (braço para dentro)",
          all(caixa_y_perto(raiz9, d, esperados_y[d.name.split(' da dobradiça')[0]])
              for grupo in dobs_tras9 for d in grupo),
          str([caixa_y_mm(raiz9, d) for grupo in dobs_tras9 for d in grupo][:3]))

    def centro_y(raiz, obj):
        """Centro em Y da caixa do objeto no referencial do armário, em mm."""
        y_min, y_max = caixa_y_mm(raiz, obj)
        return (y_min + y_max) / 2.0

    dob_frente9 = [d for d in anim11._dobradicas_da_porta(frente9[0]) if d.name.startswith('Copo ')][0]
    dob_tras9 = [d for d in dobs_tras9[0] if d.name.startswith('Copo ')][0]
    check("dobradiça traseira procedural: o copo de trás espelha o da frente em Y (meio da profundidade)",
          abs((centro_y(raiz9, dob_tras9) + centro_y(raiz9, dob_frente9)) + 560.0) < 0.3,
          f"{centro_y(raiz9, dob_frente9)} / {centro_y(raiz9, dob_tras9)}")

    # 8. Regressão compacta: a abertura de parede continua funcionando.
    from caffmob_draw import hb_types
    caixa = hb_types.GeoNodeCage()
    caixa.create("PortaTeste044")
    caixa.obj['IS_ENTRY_DOOR_BP'] = True
    caixa.set_input('Dim X', 0.8)
    caixa.set_input('Dim Y', 0.15)
    caixa.set_input('Dim Z', 2.1)
    env.settle()
    avisos = direcao_abertura.definir(caixa.obj, 'DENTRO_DIR')
    check("abertura: escolher DENTRO_DIR não avisa", not avisos, str(avisos))
    check("abertura: ler devolve DENTRO_DIR", direcao_abertura.ler(caixa.obj) == 'DENTRO_DIR',
          direcao_abertura.ler(caixa.obj))
    selecionar(caixa.obj)
    resultado = bpy.ops.caffmob.door_inverter_lado()
    check("abertura: inverter executa", resultado == {'FINISHED'}, str(resultado))
    check("abertura: inverter troca a dobradiça e mantém o sentido",
          direcao_abertura.ler(caixa.obj) == 'DENTRO_ESQ', direcao_abertura.ler(caixa.obj))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_044_direcao_armario: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
