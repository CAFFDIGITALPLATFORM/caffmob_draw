"""Inverter a folha do armário v2: troca o lado da dobradiça e mantém o sentido (item 4).

    blender --background --factory-startup --python tests/blender_051_inverter_mantem_fora.py

1. porta FORA_ESQ: inverter pelo operador (o botão "Inverter folha") leva a FORA_DIR — o sentido
   FORA se mantém, a dobradiça vai para a direita na cena, a animação gira +95° e o arco continua
   apontando para fora; inverter de novo volta a FORA_ESQ;
2. porta DENTRO_ESQ: inverter leva a DENTRO_DIR — o sentido DENTRO também se mantém;
3. porta alternada: inverter avisa e não altera nada (não há um lado só para inverter).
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
                   sentido='FORA'):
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
        return 0
    frente_y = min((folha.matrix_world @ Vector(c)).y for c in folha.bound_box)
    return 1 if dados['aberta'].y > frente_y else -1


def script():
    from caffmob_draw.armario_v2 import direcao

    ctx = bpy.context
    env.clean_scene()

    # 1. FORA_ESQ: inverter troca o lado, o sentido FORA fica.
    raiz = montar_armario()
    folha = folhas_porta(raiz)[0]
    check("fora: o armário gerou 1 folha", len(folhas_porta(raiz)) == 1, str(len(folhas_porta(raiz))))
    check("fora: ler devolve FORA_ESQ", direcao.ler(raiz) == 'FORA_ESQ', direcao.ler(raiz))
    check("fora: a dobradiça está à esquerda na cena",
          direcao.lado_da_dobradica_na_cena(folha) == 'ESQUERDA')
    check("fora: a animação gira −95°", abs(angulo_animacao(folha, raiz) + 95.0) < 0.5,
          f"{angulo_animacao(folha, raiz):.1f}°")
    check("fora: o arco aponta para fora", lado_do_arco(folha) == -1, str(lado_do_arco(folha)))
    selecionar(folha)
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("fora: inverter executa", resultado == {'FINISHED'}, str(resultado))
    folha = folhas_porta(raiz)[0]
    check("fora: depois de inverter, ler devolve FORA_DIR", direcao.ler(raiz) == 'FORA_DIR',
          direcao.ler(raiz))
    check("fora: o sentido continua FORA", raiz.btm_armario.porta_sentido == 'FORA',
          raiz.btm_armario.porta_sentido)
    check("fora: a dobradiça foi para a direita",
          raiz.btm_armario.porta_dobradica == 'DIREITA', raiz.btm_armario.porta_dobradica)
    check("fora: a dobradiça está à direita na cena",
          direcao.lado_da_dobradica_na_cena(folha) == 'DIREITA')
    check("fora: a animação gira +95°", abs(angulo_animacao(folha, raiz) - 95.0) < 0.5,
          f"{angulo_animacao(folha, raiz):.1f}°")
    check("fora: o arco continua apontando para fora", lado_do_arco(folha) == -1,
          str(lado_do_arco(folha)))
    selecionar(folha)
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("fora: inverter de novo executa", resultado == {'FINISHED'}, str(resultado))
    check("fora: inverter de novo volta a FORA_ESQ", direcao.ler(raiz) == 'FORA_ESQ',
          direcao.ler(raiz))
    check("fora: depois de voltar, o arco aponta para fora",
          lado_do_arco(folhas_porta(raiz)[0]) == -1)

    # 2. DENTRO_ESQ: inverter leva a DENTRO_DIR — o sentido DENTRO também se mantém.
    avisos = direcao.definir(raiz, 'DENTRO_ESQ', ctx)
    env.settle()
    check("dentro: definir DENTRO_ESQ não avisa", not avisos, str(avisos))
    folha = folhas_porta(raiz)[0]
    check("dentro: o arco aponta para dentro", lado_do_arco(folha) == 1, str(lado_do_arco(folha)))
    selecionar(folha)
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("dentro: inverter executa", resultado == {'FINISHED'}, str(resultado))
    check("dentro: depois de inverter, ler devolve DENTRO_DIR", direcao.ler(raiz) == 'DENTRO_DIR',
          direcao.ler(raiz))
    check("dentro: o sentido continua DENTRO", raiz.btm_armario.porta_sentido == 'DENTRO',
          raiz.btm_armario.porta_sentido)
    check("dentro: a dobradiça está à direita na cena",
          direcao.lado_da_dobradica_na_cena(folhas_porta(raiz)[0]) == 'DIREITA')
    check("dentro: o arco continua apontando para dentro",
          lado_do_arco(folhas_porta(raiz)[0]) == 1)

    # 3. Alternada: não há um lado só para inverter — avisa e não altera nada.
    raiz2 = montar_armario(folhas=2, dobradica='ALTERNADA')
    folhas2 = folhas_porta(raiz2)
    check("alternada: o armário gerou 2 folhas", len(folhas2) == 2, str(len(folhas2)))
    selecionar(folhas2[1])
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check("alternada: inverter é recusado (CANCELLED)", resultado == {'CANCELLED'}, str(resultado))
    check("alternada: a dobradiça continua ALTERNADA",
          raiz2.btm_armario.porta_dobradica == 'ALTERNADA', raiz2.btm_armario.porta_dobradica)
    check("alternada: o sentido continua FORA", raiz2.btm_armario.porta_sentido == 'FORA',
          raiz2.btm_armario.porta_sentido)
    folhas2 = folhas_porta(raiz2)
    check("alternada: a folha 1 continua à esquerda",
          direcao.lado_da_dobradica_na_cena(folhas2[0]) == 'ESQUERDA')
    check("alternada: a folha 2 continua à direita",
          direcao.lado_da_dobradica_na_cena(folhas2[1]) == 'DIREITA')
    avisos = direcao.inverter(raiz2, context=ctx)
    check("alternada: inverter direto avisa", len(avisos) == 1, str(avisos))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_051_inverter_mantem_fora: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}",
      flush=True)
os._exit(1 if FAILURES else 0)
