"""Abrir Portas e Gavetas sem acumular: o toque alterna fechado/aberto no ângulo certo (045).

    blender --background --factory-startup --python tests/blender_045_abrir_portas_gavetas.py

Bug 7 (GEISE, "Porta da sala"): com o modo "Abrir Portas e Gavetas" ativo, tocar na porta abria 180° e a cada
toque ela abria e movia mais. Causa raiz, medida aqui:

1. `inspection/adapters/armario_v2.py` passava graus para `anim.definir` como se fossem fração
   (`1.0 if value >= 0.5`): qualquer valor acima de 0,5° já contava como "abrir". No meio de um tween de fechar,
   cada quadro mandava abrir de novo — a porta só acumulava abertura a cada toque, sem nunca fechar enquanto o
   usuário tocava (12 toques a 100 ms levavam a porta de 14° a 95° sem fechar nenhuma vez);
2. `aggregates/leaf.py` gravava `btm_open_fraction` sem travar em [0, 1] e a varredura de fechar travava no
   obstáculo em que a folha já estava encostada — `commit(0)` com a porta aberta a 90° deixava ela presa a ~90°.

A correção: o toque alterna fechado (fração 0) e o ângulo configurado da dobradiça, com a pose sempre absoluta a
partir do repouso (`anim.aplicar` / `leaf.apply_fraction`) e a fração travada em [0, 1].

Parte 1: porta do armário v2 sintético — 5 toques completos alternam 0 ↔ 95° (curso), fração 0/1, rotação final
igual à do primeiro toque, nunca 180°.
Parte 2: mesma porta com o curso a 110° (dobradiça de 110°) — 5 toques alternam 0 ↔ 110°, nunca 180°.
Parte 3: 12 toques rápidos (100 ms) na porta — o ângulo fica dentro de [0, curso], cada toque inverte o sentido e,
ao assentar, a porta fecha (0°).
Parte 4: gaveta do armário v2 sintético — 5 toques alternam 0 ↔ curso (mm), sem acumular; toques rápidos limitados.
Parte 5: folha de abertura sintética — 5 toques alternam 0 ↔ 90°, fração exatamente 0/1, e `apply_fraction` trava
valores fora de [0, 1].
Parte 6: cena real do usuário (`GEISE_drive_ok.blend`, ao lado do repositório, em `~/workspace/user/files/`), quando
o arquivo existe — a folha da "Porta da sala" alterna sem derivar, o `commit(0)` com ela aberta a 90° destrava
(antes ficava presa a ~90°) e a gaveta alterna 0 ↔ curso. Sem ele, a parte 6 é pulada e as partes 1–5 decidem.
"""

import math
import sys
import time
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []
PULADOS = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


# Operador de inspeção sem janela: só `_toggle`/`_step`, com o relógio falso --------------------------------------
def _operador_inspecao():
    from caffmob_draw.inspection import ops_inspect
    op = types.SimpleNamespace(_tweens={}, _timer=None, _exit_timer=None, _exit_requested=False)
    cls = ops_inspect.BTM_OT_InspectFronts
    for nome in ('_toggle', '_step', '_current'):
        setattr(op, nome, getattr(cls, nome).__get__(op, cls))
    return op, ops_inspect


class Relogio:
    """Relógio falso do modo de inspeção: o tween avança com o tempo, como na vida real."""

    def __init__(self, ops_inspect):
        self.agora = time.perf_counter()
        self._original = time.perf_counter
        ops_inspect.time.perf_counter = lambda: self.agora

    def restaurar(self, ops_inspect):
        ops_inspect.time.perf_counter = self._original


def passo_tempo(op, relogio, segundos):
    """Avança o tempo em passos de 16 ms: 1 quadro do timer da animação v2 e, a cada ~16,7 ms, 1 passo do modo."""
    from caffmob_draw.armario_v2 import anim
    fim = relogio.agora + segundos
    prox_inspecao = relogio.agora + 1.0 / 60.0
    while relogio.agora < fim:
        relogio.agora += 0.016
        for nome in list(anim._handles):
            funcao = anim._handles.get(nome)
            if funcao is not None:
                funcao()
        if relogio.agora >= prox_inspecao:
            prox_inspecao += 1.0 / 60.0
            op._step(bpy.context)
    bpy.context.view_layer.update()


def tocar(op, relogio, frente, esperar=0.45):
    op._toggle(bpy.context, frente)
    passo_tempo(op, relogio, esperar)


# Medidas ----------------------------------------------------------------------------------------------------------------
def angulo_relativo(obj, fechada):
    """Rotação da peça em relação à pose fechada, em graus."""
    bpy.context.view_layer.update()
    return math.degrees((fechada.inverted() @ obj.matrix_world).to_quaternion().angle)


def centro(obj):
    pontos = [obj.matrix_world @ vertice.co for vertice in obj.data.vertices]
    return sum(pontos, Vector()) / len(pontos)


# Peças ------------------------------------------------------------------------------------------------------------------
def montar_armario(porta=True, folhas=1):
    """Armário v2 gerado a partir das props, como o construtor faz; devolve a raiz."""
    from caffmob_draw.armario_v2 import build, ops
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = 1000.0, 2400.0, 510.0
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = porta
    armario.porta_folhas = folhas
    armario.porta_dobradica = 'ESQUERDA'
    armario.porta_sentido = 'FORA'
    armario.deslizante_ativa = False
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    env.settle()
    assert gerou, f"o armário não gerou: {avisos}"
    return raiz


def montar_armario_gavetas():
    """Armário v2 com um bloco de uma gaveta (o mesmo que `blender_017_armario_smoke.run_gavetas`)."""
    from caffmob_draw.armario_v2 import build, ops
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = 1000.0, 2400.0, 510.0
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = False
    gaveta = armario.gavetas.add()
    gaveta.vao, gaveta.indice, gaveta.altura, gaveta.modelo = 's0', 0, 700.0, 's_cf_reta'
    gaveta.corredica_3d = True
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    env.settle()
    assert gerou, f"o armário não gerou: {avisos}"
    frentes = [obj for obj in raiz.children_recursive
               if getattr(getattr(obj, 'btm_armario_parte', None), 'papel', '') == 'FRENTE_GAVETA']
    assert frentes, "o armário não gerou a frente da gaveta"
    return raiz, frentes[0]


def montar_folha(nome='Folha', maximo=90.0):
    """Folha de abertura sintética: caixa 0,8 × 0,035 × 2,0 m, dobradiça à esquerda, sem obstáculos."""
    from caffmob_draw.aggregates import leaf
    pai = bpy.data.objects.new('Pai da folha', None)
    # Longe dos armários das partes anteriores (a varredura de contato da folha testa a cena toda).
    pai.location = (10.0, 10.0, 0.0)
    bpy.context.scene.collection.objects.link(pai)
    cantos = [(x, y, z) for x in (0.0, 0.8) for y in (-0.035, 0.0) for z in (0.0, 2.0)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (1, 5, 7, 3), (2, 3, 7, 6), (0, 2, 6, 4)]
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata(cantos, [], faces)
    malha.update()
    folha = bpy.data.objects.new(nome, malha)
    bpy.context.scene.collection.objects.link(folha)
    folha.parent = pai
    bpy.context.view_layer.update()
    leaf.make_leaf(folha, pai, motion='SWING', hinge='LEFT', swing_sign='OUT', max_angle=maximo)
    bpy.context.view_layer.update()
    return folha


# Partes -----------------------------------------------------------------------------------------------------------------
def parte_porta(op, relogio):
    from caffmob_draw.armario_v2 import anim, direcao
    from caffmob_draw.inspection import fronts
    raiz = montar_armario()
    porta = direcao.folhas(raiz)[0]
    curso = float(porta.btm_armario_parte.curso_mm)
    frente = fronts.front_for_object(porta, bpy.context.scene)
    check("porta: a inspeção acha a frente do armário v2", frente is not None and frente.library == 'V2',
          str(frente.library if frente else None))
    bpy.context.view_layer.update()
    fechada = porta.matrix_world.copy()
    angulos, valores = [], []
    for toque in range(1, 6):
        tocar(op, relogio, frente)
        angulos.append(angulo_relativo(porta, fechada))
        valores.append(frente.get())
    esperado = [curso if toque % 2 == 1 else 0.0 for toque in range(1, 6)]
    check("porta: 5 toques alternam fechado/aberto no curso",
          all(abs(a - e) < 0.01 for a, e in zip(angulos, esperado)),
          " ".join(f"{a:.2f}" for a in angulos) + f" (curso {curso})")
    check("porta: a rotação final é igual à do primeiro toque",
          abs(angulos[4] - angulos[0]) < 0.01, f"{angulos[4]:.2f} x {angulos[0]:.2f}")
    check("porta: nunca passa do curso nem chega a 180°",
          all(a <= curso + 0.01 for a in angulos), f"máximo {max(angulos):.2f} de {curso}")
    check("porta: o valor da frente alterna 0/curso e o estado do armário acompanha",
          all(abs(v - e) < 0.01 for v, e in zip(valores, esperado)) and raiz.btm_armario.aberto is True,
          " ".join(f"{v:.2f}" for v in valores) + f" aberto={raiz.btm_armario.aberto}")
    check("porta: nenhum timer sobrou de pé", not anim._handles and not anim._animacoes and not op._tweens,
          f"handles={list(anim._handles)} tweens={list(op._tweens)}")
    return raiz, porta, frente, fechada


def parte_porta_110(op, relogio, porta, frente, fechada):
    """A mesma porta com o curso a 110° (dobradiça de 110°): o toque abre até 110°, nunca 180°."""
    porta.btm_armario_parte.curso_mm = 110.0
    from caffmob_draw.armario_v2 import anim
    anim.aplicar(porta, 0.0)      # fecha a partir do repouso com o novo curso
    bpy.context.view_layer.update()
    check("porta 110°: o teto da frente segue o curso configurado",
          abs(frente.max_value - 110.0) < 1e-9 and abs(frente.open_value() - 110.0) < 1e-9,
          f"max={frente.max_value} open={frente.open_value()}")
    angulos = []
    for _toque in range(5):
        tocar(op, relogio, frente)
        angulos.append(angulo_relativo(porta, fechada))
    check("porta 110°: 5 toques alternam 0 ↔ 110°",
          all(abs(a - e) < 0.01 for a, e in zip(angulos, [110.0, 0.0, 110.0, 0.0, 110.0])),
          " ".join(f"{a:.2f}" for a in angulos))
    check("porta 110°: nunca chega a 180°", all(a < 180.0 for a in angulos), f"máximo {max(angulos):.2f}")
    anim.aplicar(porta, 0.0)


def parte_porta_rapida(op, relogio, porta, frente, fechada):
    """12 toques a 100 ms: cada toque inverte o sentido e, ao assentar, a porta fecha (045)."""
    from caffmob_draw.armario_v2 import anim
    porta.btm_armario_parte.curso_mm = 95.0
    anim.aplicar(porta, 0.0)
    bpy.context.view_layer.update()
    angulos = []
    for _toque in range(12):
        op._toggle(bpy.context, frente)
        passo_tempo(op, relogio, 0.10)
        angulos.append(angulo_relativo(porta, fechada))
    curso = float(porta.btm_armario_parte.curso_mm)
    check("porta rápida: o ângulo fica dentro de [0, curso]",
          all(-0.01 <= a <= curso + 0.01 for a in angulos),
          " ".join(f"{a:.1f}" for a in angulos))
    check("porta rápida: cada toque inverte o sentido (fecha depois de abrir)",
          angulos[1] < angulos[0] and angulos[3] < angulos[2] and angulos[5] < angulos[4],
          " ".join(f"{a:.1f}" for a in angulos[:6]))
    passo_tempo(op, relogio, 1.0)
    check("porta rápida: ao assentar, a porta fecha",
          abs(angulo_relativo(porta, fechada)) < 0.01, f"{angulo_relativo(porta, fechada):.2f}")


def parte_gaveta(op, relogio):
    from caffmob_draw.armario_v2 import anim
    from caffmob_draw.inspection import fronts
    _raiz, gaveta = montar_armario_gavetas()
    curso = float(gaveta.btm_armario_parte.curso_mm)
    frente = fronts.front_for_object(gaveta, bpy.context.scene)
    check("gaveta: a inspeção acha a frente", frente is not None and frente.kind == fronts.DRAWER,
          str(frente.kind if frente else None))
    bpy.context.view_layer.update()
    fechado = centro(gaveta)
    deslocamentos = []
    for _toque in range(5):
        tocar(op, relogio, frente)
        deslocamentos.append((centro(gaveta) - fechado).length * 1000.0)
    check("gaveta: 5 toques alternam fechado/aberto no curso",
          all(abs(d - e) < 0.01 for d, e in zip(deslocamentos, [curso, 0.0, curso, 0.0, curso])),
          " ".join(f"{d:.2f}" for d in deslocamentos) + f" (curso {curso})")
    check("gaveta: o deslocamento nunca passa do curso",
          all(d <= curso + 0.01 for d in deslocamentos), f"máximo {max(deslocamentos):.2f} de {curso}")
    maximo = 0.0
    for _toque in range(12):
        op._toggle(bpy.context, frente)
        passo_tempo(op, relogio, 0.10)
        maximo = max(maximo, (centro(gaveta) - fechado).length * 1000.0)
    passo_tempo(op, relogio, 1.0)
    check("gaveta rápida: o deslocamento fica dentro do curso e assenta aberta",
          maximo <= curso + 0.01 and abs((centro(gaveta) - fechado).length * 1000.0 - curso) < 0.01,
          f"máximo {maximo:.2f} de {curso} (12 toques a partir de aberta terminam aberta)")
    check("gaveta: nenhum timer sobrou de pé", not anim._handles and not anim._animacoes and not op._tweens,
          f"handles={list(anim._handles)} tweens={list(op._tweens)}")


def parte_folha(op, relogio):
    import math
    from caffmob_draw.aggregates import leaf
    from caffmob_draw.inspection import fronts
    folha = montar_folha()
    pivo = leaf.pivot_of(folha)
    frente = fronts.front_for_object(folha, bpy.context.scene)
    check("folha: a inspeção acha a frente", frente is not None and frente.library == 'AGGREGATE',
          str(frente.library if frente else None))

    def rotacao():
        bpy.context.view_layer.update()
        return abs(math.degrees(pivo.matrix_basis.to_euler().z))

    rotacoes, fracoes = [], []
    for _toque in range(5):
        tocar(op, relogio, frente)
        rotacoes.append(rotacao())
        fracoes.append(leaf.current_fraction(folha))
    check("folha: 5 toques alternam 0 ↔ 90°",
          all(abs(r - e) < 0.01 for r, e in zip(rotacoes, [90.0, 0.0, 90.0, 0.0, 90.0])),
          " ".join(f"{r:.2f}" for r in rotacoes))
    check("folha: a fração é exatamente 0 ou 1",
          all(f in (0.0, 1.0) for f in fracoes), " ".join(f"{f:.3f}" for f in fracoes))
    check("folha: a rotação final é igual à do primeiro toque",
          abs(rotacoes[4] - rotacoes[0]) < 0.01, f"{rotacoes[4]:.2f} x {rotacoes[0]:.2f}")
    leaf.apply_fraction(folha, 1.5)
    check("folha: apply_fraction trava em 1.0", leaf.current_fraction(folha) == 1.0,
          str(leaf.current_fraction(folha)))
    leaf.apply_fraction(folha, -0.5)
    check("folha: apply_fraction trava em 0.0", leaf.current_fraction(folha) == 0.0,
          str(leaf.current_fraction(folha)))
    pivo['btm_open_fraction'] = 2.0
    check("folha: current_fraction trava a leitura em 1.0", leaf.current_fraction(folha) == 1.0,
          str(leaf.current_fraction(folha)))
    leaf.apply_fraction(folha, 0.0)


def parte_real(op, relogio):
    import math
    from caffmob_draw.aggregates import leaf
    from caffmob_draw.inspection import fronts
    caminho = Path(__file__).resolve().parents[2] / 'user' / 'files' / 'GEISE_drive_ok.blend'
    if not caminho.exists():
        PULADOS.append('cena real (sem GEISE_drive_ok.blend ao lado do repositório)')
        print('PULADO cena real: sem GEISE_drive_ok.blend', flush=True)
        return
    bpy.ops.wm.open_mainfile(filepath=str(caminho))
    bpy.context.view_layer.update()
    folha = bpy.data.objects["Porta da sala - folha 1"]
    pivo = bpy.data.objects["Porta da sala - folha 1 - Eixo"]
    frente = fronts.front_for_object(bpy.data.objects["Porta da sala Folha 1"], bpy.context.scene)
    check("real: a inspeção acha a folha da Porta da sala",
          frente is not None and frente.library == 'AGGREGATE', str(frente.library if frente else None))

    def rotacao():
        bpy.context.view_layer.update()
        return abs(math.degrees(pivo.matrix_basis.to_euler().z))

    rotacoes = []
    for _toque in range(5):
        tocar(op, relogio, frente)
        rotacoes.append(rotacao())
    check("real: 5 toques alternam fechado/aberto sem derivar",
          abs(rotacoes[0] - rotacoes[2]) < 0.5 and abs(rotacoes[2] - rotacoes[4]) < 0.5
          and rotacoes[1] < 0.01 and rotacoes[3] < 0.01,
          " ".join(f"{r:.2f}" for r in rotacoes))
    check("real: a rotação final é igual à do primeiro toque",
          abs(rotacoes[4] - rotacoes[0]) < 0.5, f"{rotacoes[4]:.2f} x {rotacoes[0]:.2f}")
    check("real: a fração fica em [0, 1]",
          0.0 <= leaf.current_fraction(folha) <= 1.0, str(leaf.current_fraction(folha)))
    # Fechar direto com a porta aberta: antes ficava presa a ~90° (a varredura travava no contato em que a folha
    # já estava encostada); agora destrava e anda para o repouso.
    frente.apply(90.0)
    frente.commit(0.0)
    check("real: commit(0) com a porta aberta destrava (não fica presa a 90°)",
          rotacao() < 85.0, f"{rotacao():.2f}")
    tocar(op, relogio, frente)   # o toque fecha até o repouso
    check("real: o toque fecha a porta até o repouso", rotacao() < 0.01, f"{rotacao():.2f}")
    # Gaveta do armário da cena.
    gaveta = bpy.data.objects["Frente da gaveta 1"]
    frente_gaveta = fronts.front_for_object(gaveta, bpy.context.scene)
    curso = float(gaveta.btm_armario_parte.curso_mm)
    bpy.context.view_layer.update()
    fechado = centro(gaveta)
    deslocamentos = []
    for _toque in range(5):
        tocar(op, relogio, frente_gaveta)
        deslocamentos.append((centro(gaveta) - fechado).length * 1000.0)
    check("real: a gaveta alterna 0 ↔ curso sem acumular",
          all(abs(d - e) < 0.01 for d, e in zip(deslocamentos, [curso, 0.0, curso, 0.0, curso])),
          " ".join(f"{d:.2f}" for d in deslocamentos) + f" (curso {curso})")


try:
    op, ops_inspect = _operador_inspecao()
    relogio = Relogio(ops_inspect)
    try:
        _raiz, porta, frente, fechada = parte_porta(op, relogio)
        parte_porta_110(op, relogio, porta, frente, fechada)
        parte_porta_rapida(op, relogio, porta, frente, fechada)
        parte_gaveta(op, relogio)
        parte_folha(op, relogio)
        parte_real(op, relogio)
    finally:
        relogio.restaurar(ops_inspect)
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print(f"blender_045_abrir_portas_gavetas: {'OK' if not FAILURES else str(len(FAILURES)) + ' FALHAS'}"
      + (f" (pulados: {', '.join(PULADOS)})" if PULADOS else ""), flush=True)
sys.exit(1 if FAILURES else 0)
