"""Clicar para abrir porta e janela no modo "Abrir Portas e Gavetas", com a deslizante deslizando.

    blender --background --factory-startup --python tests/blender_096_clicar_abrir_janela_deslizante.py

Antes, a porta/janela da biblioteca solta na cena (raiz EMPTY com `btm_plane.object_kind == 'OPENING'`,
sem gaiola e sem montagem real) não tinha frente nenhuma: o modo "Abrir Portas e Gavetas" não achava nada
e o toque não fazia nada — caso do GEISE, com a "Janela de correr 2 folhas" e a "Porta de giro lisa"
soltas. A janela real da parede (feature 010) e a folha deslizante do armário v2 já abriam certo.

Agora o primeiro toque converte a folha da biblioteca numa folha de verdade (`aggregates/leaf.make_leaf`,
como o `sync` faz na montagem real): a de correr desliza no trilho (`SLIDE`, curso de `window_core.travel` /
`door_core.door_travel`) e a de giro gira na dobradiça (`SWING`); as ferragens da folha passam a filhas
dela. O segundo toque fecha.

1. Janela da biblioteca (correr 2 folhas): o clique na folha acha a frente SLIDING; o toque desliza o curso
   (0,535 m para 1,2 m de vão) sem girar; o segundo toque fecha; as ferragens andam com a folha.
2. Janela da biblioteca: o clique nas ferragens da folha 2 abre a folha 2; `front_for_object` no marco continua
   None (duas folhas: o contrato de uma frente não sabe qual abrir), mas `fronts_for_object` devolve uma frente
   por folha (106: o marco é parte da porta, então o toque nele abre as duas).
3. Porta da biblioteca (giro lisa, 1 folha): o toque abre 90°; o clique no marco abre a folha única.
4. Porta da biblioteca de correr (2 folhas): o toque desliza o curso, sem girar.
5. Folha deslizante do armário v2 no modo de inspeção: desliza 0,400 m sem girar e volta (não é regressão).
6. Cena real do usuário (`GEISE_drive_v2.blend`, quando existe): a "Janela de correr 2 folhas" e a
   "Porta de giro lisa" soltas abrem no toque.
"""

import math
import sys
import time
import traceback
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []
PULADOS = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


# Operador de inspeção sem janela: só `_toggle`/`_step`, com o relógio falso (padrão 045) -------------------------
def _operador_inspecao():
    from caffmob_draw.inspection import ops_inspect
    op = types.SimpleNamespace(_tweens={}, _timer=None, _exit_timer=None, _exit_requested=False)
    cls = ops_inspect.BTM_OT_InspectFronts
    for nome in ('_toggle', '_step', '_current'):
        setattr(op, nome, getattr(cls, nome).__get__(op, cls))
    return op, ops_inspect


class Relogio:
    def __init__(self, ops_inspect):
        self.agora = time.perf_counter()
        self._original = time.perf_counter
        ops_inspect.time.perf_counter = lambda: self.agora

    def restaurar(self, ops_inspect):
        ops_inspect.time.perf_counter = self._original


def passo_tempo(op, relogio, segundos):
    from caffmob_draw.armario_v2 import anim
    fim = relogio.agora + segundos
    prox = relogio.agora + 1.0 / 60.0
    while relogio.agora < fim:
        relogio.agora += 0.016
        for nome in list(anim._handles):
            funcao = anim._handles.get(nome)
            if funcao is not None:
                funcao()
        if relogio.agora >= prox:
            prox += 1.0 / 60.0
            op._step(bpy.context)
    bpy.context.view_layer.update()


def tocar(op, relogio, frente, esperar=0.45):
    op._toggle(bpy.context, frente)
    passo_tempo(op, relogio, esperar)


def delta(fechada, obj):
    """(translação em m, giro em graus) do objeto em relação à pose fechada."""
    rel = fechada.inverted() @ obj.matrix_world
    return rel.translation.length, math.degrees(rel.to_quaternion().angle)


# Montagem da biblioteca (os mesmos passos de `library_panel/popover.py`) -----------------------------------------
def montar_biblioteca(nome, tipo, modelo, largura, altura):
    """Raiz solta da porta/janela da biblioteca, como nasce no Cursor 3D; devolve a raiz."""
    from caffmob_draw.openings import build, door_core, window_core
    col = bpy.context.scene.collection
    if tipo == 'WINDOW':
        parts = window_core.window_parts(largura, altura, 0.15, model=modelo, material='branca')
    else:
        lw, lh = door_core.leaf_size(largura, altura, model=modelo)
        parts = door_core.door_parts(lw, lh, 0.15, model=modelo)
    raiz = bpy.data.objects.new(nome, None)
    col.objects.link(raiz)
    raiz.btm_plane.object_kind = 'OPENING'
    raiz.btm_opening_real['opening_model'] = modelo
    raiz['btm_opening_w'] = float(largura)
    raiz['btm_opening_h'] = float(altura)
    raiz.btm_opening_real.kind = tipo
    raiz.btm_opening.opening_type = tipo
    for chave, filho in build.build(parts, col, window=(tipo == 'WINDOW')).items():
        filho.parent = raiz
        filho['caffmob_papel'] = str(chave)
    bpy.context.view_layer.update()
    return raiz


def filho(raiz, nome):
    return next((o for o in raiz.children if o.name.split('.')[0] == nome), None)


# Partes ----------------------------------------------------------------------------------------------------------------
def parte_janela_correr(op, relogio):
    from caffmob_draw.inspection import fronts
    from caffmob_draw.openings import window_core
    raiz = montar_biblioteca('Janela de correr 2 folhas', 'WINDOW', 'janela_correr_2f', 1.2, 1.0)
    curso = window_core.travel(1.2, model='janela_correr_2f')
    folha1 = filho(raiz, 'Folha 1')
    folha2 = filho(raiz, 'Folha 2')
    check("janela: 2 folhas + marco", folha1 is not None and folha2 is not None
          and filho(raiz, 'Marco') is not None,
          f"filhos={[o.name for o in raiz.children]}")
    check("janela: sem frente antes do toque (folha ainda não convertida)",
          not any(f.library == 'AGGREGATE' for f in fronts.iter_fronts(bpy.context.scene)),
          "")
    frente = fronts.front_for_object(folha1, bpy.context.scene)
    check("janela: o clique na folha acha a frente SLIDING",
          frente is not None and frente.kind == fronts.SLIDING, str(frente.kind if frente else None))
    check("janela: a folha virou LEAF na conversão",
          getattr(folha1.btm_aggregate, 'is_aggregate', False)
          and folha1.btm_aggregate.kind == 'LEAF', "")
    ferragens = filho(folha1, 'Ferragens da folha 1')
    check("janela: as ferragens passaram a filhas da folha",
          ferragens is not None and ferragens.parent is folha1, "")
    fechada = folha1.matrix_world.copy()
    fechada2 = folha2.matrix_world.copy()
    tocar(op, relogio, frente)
    transl, giro = delta(fechada, folha1)
    check("janela: o toque desliza o curso sem girar",
          abs(transl - curso) < 0.02 and giro < 2.0, f"transl={transl:.3f} curso={curso:.3f} giro={giro:.1f}")
    check("janela: a folha 2 não se mexeu", delta(fechada2, folha2)[0] < 0.001, "")
    tocar(op, relogio, frente)
    transl2, giro2 = delta(fechada, folha1)
    check("janela: o segundo toque fecha", transl2 < 0.005 and giro2 < 2.0,
          f"transl={transl2:.4f} giro={giro2:.1f}")
    frente2 = fronts.front_for_object(filho(raiz, 'Ferragens da folha 2'), bpy.context.scene)
    check("janela: o clique nas ferragens da folha 2 abre a folha 2",
          frente2 is not None and frente2.obj is folha2, "")
    check("janela: o clique no marco não abre nada (2 folhas)",
          fronts.front_for_object(filho(raiz, 'Marco'), bpy.context.scene) is None, "")
    frentes_marco = fronts.fronts_for_object(filho(raiz, 'Marco'), bpy.context.scene)
    check("janela: o marco traz uma frente por folha (106: o toque no marco abre as duas)",
          len(frentes_marco) == 2 and {f.obj for f in frentes_marco} == {folha1, folha2},
          f"n={len(frentes_marco)}")
    check("janela: depois do toque, a frente entra no 'Abrir tudo'",
          any(f.obj is folha1 for f in fronts.iter_fronts(bpy.context.scene)), "")


def parte_porta_giro(op, relogio):
    from caffmob_draw.inspection import fronts
    raiz = montar_biblioteca('Porta de giro lisa', 'DOOR', 'porta_giro_lisa', 0.8, 2.1)
    folha = filho(raiz, 'Folha 1')
    frente = fronts.front_for_object(folha, bpy.context.scene)
    check("porta giro: o clique na folha acha a frente DOOR",
          frente is not None and frente.kind == fronts.DOOR, str(frente.kind if frente else None))
    fechada = folha.matrix_world.copy()
    tocar(op, relogio, frente)
    transl, giro = delta(fechada, folha)
    check("porta giro: o toque abre 90° (a origem da malha anda no arco do giro, sem medir translação)",
          abs(giro - 90.0) < 2.0, f"giro={giro:.1f} transl={transl:.3f}")
    tocar(op, relogio, frente)
    transl2, giro2 = delta(fechada, folha)
    check("porta giro: o segundo toque fecha", transl2 < 0.005 and giro2 < 2.0,
          f"transl={transl2:.4f} giro={giro2:.1f}")
    frente_marco = fronts.front_for_object(filho(raiz, 'Marco'), bpy.context.scene)
    check("porta giro: o clique no marco abre a folha única",
          frente_marco is not None and frente_marco.obj is folha, "")


def parte_porta_correr(op, relogio):
    from caffmob_draw.inspection import fronts
    from caffmob_draw.openings import door_core
    raiz = montar_biblioteca('Porta de correr 2 folhas', 'DOOR', 'porta_correr_2f', 1.6, 2.1)
    curso = door_core.door_travel(1.6, model='porta_correr_2f')
    folha = filho(raiz, 'Folha 1')
    frente = fronts.front_for_object(folha, bpy.context.scene)
    check("porta correr: o clique na folha acha a frente SLIDING",
          frente is not None and frente.kind == fronts.SLIDING, str(frente.kind if frente else None))
    fechada = folha.matrix_world.copy()
    tocar(op, relogio, frente)
    transl, giro = delta(fechada, folha)
    check("porta correr: o toque desliza o curso sem girar",
          abs(transl - curso) < 0.02 and giro < 2.0, f"transl={transl:.3f} curso={curso:.3f} giro={giro:.1f}")
    tocar(op, relogio, frente)
    transl2, giro2 = delta(fechada, folha)
    check("porta correr: o segundo toque fecha", transl2 < 0.005 and giro2 < 2.0,
          f"transl={transl2:.4f} giro={giro2:.1f}")


def parte_v2_correr(op, relogio):
    """A folha deslizante do armário v2 no modo de inspeção: 0,400 m, sem girar (não é regressão)."""
    from caffmob_draw.armario_v2 import build, ops
    from caffmob_draw.inspection import fronts
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = 1000.0, 2400.0, 510.0
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = False
    armario.deslizante_ativa = True
    armario.deslizante_folhas = 2
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    env.settle()
    assert gerou, f"o armário não gerou: {avisos}"
    folha = [o for o in raiz.children_recursive
             if getattr(getattr(o, 'btm_armario_parte', None), 'papel', '') == 'FOLHA'][0]
    frente = fronts.front_for_object(folha, bpy.context.scene)
    check("v2 correr: a inspeção acha a frente SLIDING",
          frente is not None and frente.kind == fronts.SLIDING, "")
    fechada = folha.matrix_world.copy()
    tocar(op, relogio, frente)
    transl, giro = delta(fechada, folha)
    check("v2 correr: o toque desliza 0,400 m sem girar",
          abs(transl - 0.400) < 0.02 and giro < 2.0, f"transl={transl:.3f} giro={giro:.1f}")
    tocar(op, relogio, frente)
    transl2, giro2 = delta(fechada, folha)
    check("v2 correr: o segundo toque fecha", transl2 < 0.005 and giro2 < 2.0,
          f"transl={transl2:.4f} giro={giro2:.1f}")


def parte_real(op, relogio):
    """A cena real do usuário: a janela e a porta da biblioteca soltas no GEISE abrem no toque."""
    from caffmob_draw.inspection import fronts
    caminho = Path(__file__).resolve().parents[2] / 'user' / 'files' / 'GEISE_drive_v2.blend'
    if not caminho.exists():
        PULADOS.append('cena real (sem GEISE_drive_v2.blend ao lado do repositório)')
        print('PULADO cena real: sem GEISE_drive_v2.blend', flush=True)
        return
    bpy.ops.wm.open_mainfile(filepath=str(caminho))
    bpy.context.view_layer.update()
    janela = bpy.data.objects.get('Janela de correr 2 folhas')
    check("real: a janela da biblioteca existe", janela is not None, "")
    if janela is not None:
        folha = next((o for o in janela.children if o.name.split('.')[0] == 'Folha 1'), None)
        frente = fronts.front_for_object(folha, bpy.context.scene)
        check("real: o clique na folha da janela acha a frente SLIDING",
              frente is not None and frente.kind == fronts.SLIDING,
              str(frente.kind if frente else None))
        if frente is not None:
            fechada = folha.matrix_world.copy()
            tocar(op, relogio, frente)
            transl, giro = delta(fechada, folha)
            check("real: a janela desliza o curso sem girar",
                  transl > 0.05 and giro < 2.0, f"transl={transl:.3f} giro={giro:.1f}")
            tocar(op, relogio, frente)
            transl2, giro2 = delta(fechada, folha)
            check("real: a janela fecha no segundo toque", transl2 < 0.005 and giro2 < 2.0,
                  f"transl={transl2:.4f} giro={giro2:.1f}")
    porta = bpy.data.objects.get('Porta de giro lisa')
    check("real: a porta da biblioteca existe", porta is not None, "")
    if porta is not None:
        folha_p = next((o for o in porta.children if o.name.split('.')[0] == 'Folha 1'), None)
        frente_p = fronts.front_for_object(folha_p, bpy.context.scene)
        check("real: o clique na folha da porta acha a frente DOOR",
              frente_p is not None and frente_p.kind == fronts.DOOR,
              str(frente_p.kind if frente_p else None))
        if frente_p is not None:
            fechada_p = folha_p.matrix_world.copy()
            tocar(op, relogio, frente_p)
            transl_p, giro_p = delta(fechada_p, folha_p)
            check("real: a porta abre no toque", giro_p > 10.0,
                  f"giro={giro_p:.1f} transl={transl_p:.3f}")
            tocar(op, relogio, frente_p)
            transl_p2, giro_p2 = delta(fechada_p, folha_p)
            check("real: a porta fecha no segundo toque", transl_p2 < 0.005 and giro_p2 < 2.0,
                  f"transl={transl_p2:.4f} giro={giro_p2:.1f}")


try:
    op, ops_inspect = _operador_inspecao()
    relogio = Relogio(ops_inspect)
    try:
        parte_janela_correr(op, relogio)
        parte_porta_giro(op, relogio)
        parte_porta_correr(op, relogio)
        parte_v2_correr(op, relogio)
        parte_real(op, relogio)
    finally:
        relogio.restaurar(ops_inspect)
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print(f"096: {len(FAILURES)} falha(s)" + (f" (pulados: {', '.join(PULADOS)})" if PULADOS else ""), flush=True)
if FAILURES:
    print("FALHAS: " + ", ".join(FAILURES), flush=True)
    sys.exit(1)
print("blender_096_clicar_abrir_janela_deslizante: OK", flush=True)
