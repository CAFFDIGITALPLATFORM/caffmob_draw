"""Direção de abertura da porta do armário v2: os quatro lados, inversão, atalho e overlay.

    blender --background --factory-startup --python tests/blender_044_direcao_armario.py

1. armário com 1 porta: inverter (operador, com a folha ativa) troca a dobradiça de lado e o sentido, e a folha é
   remontada do lado certo — lido da geometria gerada, não só das props;
2. idem para 2 portas (alternada) e para torre (2400 mm, 5 dobradiças por folha);
3. escolher cada uma das 4 direções remonta a folha do lado/sentido certo (dobradiça, sinal da animação e arco);
4. a direção sobrevive a regerar o armário (persistência nas props);
5. o atalho é o mesmo Ctrl+Shift+I das aberturas: o poll passa com a porta de armário ativa e o operador executa;
6. a porta deslizante não tem dobradiça para inverter: o poll não passa e `definir` avisa sem alterar nada;
7. o overlay desenha o arco de abertura da porta selecionada e o arco vira junto com a direção;
8. regressão compacta: a abertura de parede continua funcionando (o 038 cobre o resto).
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
                   sentido='FORA', deslizante=False):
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
    conferir_direcao(raiz, 'DENTRO_DIR', "1 porta, depois de inverter")

    # 4. Persistência: regerar mantém a direção.
    from caffmob_draw.armario_v2 import ops
    gerou, avisos = ops.gerar_armario(raiz, ctx)
    env.settle()
    check("persistência: regerar gera", gerou, str(avisos))
    check("persistência: a direção sobrevive ao Gerar", direcao.ler(raiz) == 'DENTRO_DIR', direcao.ler(raiz))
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
    check("2 portas: inverter com a folha 2 ativa executa", resultado == {'FINISHED'}, str(resultado))
    check("2 portas: inverter alternada só vira o sentido (o padrão mantém a fase)",
          raiz2.btm_armario.porta_dobradica == 'ALTERNADA'
          and raiz2.btm_armario.porta_sentido == 'DENTRO', f"{raiz2.btm_armario.porta_dobradica}/"
          f"{raiz2.btm_armario.porta_sentido}")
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
    check("torre: inverter vira DENTRO_DIR", direcao.ler(raiz3) == 'DENTRO_DIR', direcao.ler(raiz3))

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
    check("overlay: depois de inverter, o arco aponta para dentro", lado_depois == 1, str(lado_depois))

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
