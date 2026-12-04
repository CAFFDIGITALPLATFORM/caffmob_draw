"""Teste das medidas editáveis do componente selecionado (`selection/medidas.py`), sem janela.

    blender --background --factory-startup --python tests/blender_033_medidas.py

Com a seleção por componente ligada, o overlay já mostrava a caixa e o texto das medidas; agora o número também é
campo na barra lateral e redimensiona a peça. O alvo é o vazio pai do conjunto (o caso da cama importada) ou uma
malha solta; o armário v2 e as peças dele ficam de fora porque têm construtor próprio.
"""

import os
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.selection import medidas  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class _Layout:
    """Layout de mentira: anota as chamadas e devolve filho, como o layout do Blender."""

    def __init__(self, registro):
        self.registro = registro
        self.enabled = True

    def _filho(self, nome, *args, **kwargs):
        self.registro.append((nome, args, kwargs))
        return _Layout(self.registro)

    def box(self):
        return self._filho('box')

    def row(self, **kwargs):
        return self._filho('row', **kwargs)

    def column(self, **kwargs):
        return self._filho('column', **kwargs)

    def label(self, **kwargs):
        self.registro.append(('label', (), kwargs))

    def prop(self, obj, nome, **kwargs):
        self.registro.append(('prop', (nome,), kwargs))

    def operator(self, idname, **kwargs):
        self.registro.append(('operator', (idname,), kwargs))
        return SimpleNamespace()


def caixa(nome, dimensoes, local):
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
                      [], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    objeto = bpy.data.objects.new(nome, malha)
    bpy.context.scene.collection.objects.link(objeto)
    objeto.scale = dimensoes
    objeto.location = local
    return objeto


def cama():
    """Vazio pai com duas peças, como o móvel importado (a cama do cliente)."""
    raiz = bpy.data.objects.new("Modern King Bed", None)
    bpy.context.scene.collection.objects.link(raiz)
    colchao = caixa("Mattress", (2.0, 1.9, 0.3), (0.0, 0.0, 0.4))
    colchao.parent = raiz
    colchao.matrix_parent_inverse.identity()
    cabec = caixa("Headboard", (2.0, 0.1, 1.1), (0.0, -1.0, 0.0))
    cabec.parent = raiz
    cabec.matrix_parent_inverse.identity()
    env.settle()
    return raiz


def ativar(obj):
    for outro in list(bpy.context.view_layer.objects):
        outro.select_set(False)
    if obj is None:
        bpy.context.view_layer.objects.active = None
        return
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj



def script():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.btm_component_select = True

    raiz = cama()
    ativar(raiz)
    check("vazio pai do conjunto é o alvo", medidas.alvo(ctx) is raiz)
    tamanho = medidas.medidas(raiz)
    check("medidas saem da caixa envolvente das peças",
          tamanho is not None and abs(tamanho[0] - 2000.0) < 1.0 and abs(tamanho[2] - 2900.0) < 1.0
          and abs(tamanho[1] - 1100.0) < 1.0,
          f"largura/altura/profundidade = {tamanho}")

    campos = ctx.scene.btm_medida_componente
    check("campos leem o tamanho atual em metros",
          abs(campos.largura - 2.0) < 1e-4 and abs(campos.profundidade - 2.9) < 1e-4
          and abs(campos.altura - 1.1) < 1e-4,
          f"largura={campos.largura:.3f} altura={campos.altura:.3f} profundidade={campos.profundidade:.3f}")

    campos.largura = 1.6
    tamanho = medidas.medidas(raiz)
    check("editar a largura redimensiona o conjunto", abs(tamanho[0] - 1600.0) < 1.0, f"{tamanho[0]} mm")
    campos.profundidade = 2.0
    campos.altura = 1.0
    env.settle()
    tamanho = medidas.medidas(raiz)
    check("editar altura e profundidade também vale",
          abs(tamanho[1] - 1000.0) < 1.0 and abs(tamanho[2] - 2000.0) < 1.0, f"{tamanho}")

    solta = caixa("Banco", (0.9, 0.4, 0.5), (3.0, 0.0, 0.0))
    ativar(solta)
    check("malha solta também é alvo", medidas.alvo(ctx) is solta)
    campos.largura = 1.2
    check("malha solta é redimensionada", abs(medidas.medidas(solta)[0] - 1200.0) < 1.0,
          f"{medidas.medidas(solta)}")

    # Trava de proporção (passo 1): editar um eixo escala os outros dois pelo mesmo fator.
    campos.travar_proporcao = True
    antes = medidas.medidas(solta)
    campos.altura = antes[1] / 1000.0 * 2.0
    depois = medidas.medidas(solta)
    check("com a proporção travada os três eixos acompanham",
          abs(depois[0] - antes[0] * 2.0) < 2.0 and abs(depois[1] - antes[1] * 2.0) < 2.0
          and abs(depois[2] - antes[2] * 2.0) < 2.0, f"{antes} -> {depois}")
    campos.travar_proporcao = False
    antes = medidas.medidas(solta)
    campos.largura = 0.6
    depois = medidas.medidas(solta)
    check("com a proporção solta só a largura muda",
          abs(depois[0] - 600.0) < 1.0 and abs(depois[1] - antes[1]) < 1.0 and abs(depois[2] - antes[2]) < 1.0,
          f"{antes} -> {depois}")

    # Aplicar na seleção (passo 2): a medida do ativo vale para os outros componentes selecionados.
    mesa = caixa("Mesa", (0.5, 0.5, 0.5), (5.0, 0.0, 0.0))
    ativar(solta)
    mesa.select_set(True)
    campos.largura, campos.altura, campos.profundidade = 1.8, 0.9, 0.8
    resultado = bpy.ops.caffmob.medida_componente_aplicar()
    na_mesa = medidas.medidas(mesa)
    check("aplicar na seleção leva a medida do ativo aos outros componentes",
          resultado == {'FINISHED'} and abs(na_mesa[0] - 1800.0) < 2.0 and abs(na_mesa[1] - 900.0) < 2.0
          and abs(na_mesa[2] - 800.0) < 2.0, f"{resultado} {na_mesa}")

    armario = build.criar_raiz(ctx.scene, nome="Armário de teste")
    ativar(armario)
    check("armário v2 não é alvo das medidas do componente", medidas.alvo(ctx) is None)

    ativar(raiz)
    ctx.scene.btm_component_select = False
    check("sem a seleção por componente não há alvo", medidas.alvo(ctx) is None)
    registro = []
    medidas.draw(_Layout(registro), ctx)
    check("sem alvo o painel não desenha nada", not registro, str(registro[:3]))

    ctx.scene.btm_component_select = True
    registro = []
    medidas.draw(_Layout(registro), ctx)
    desenhados = [args[0] for nome, args, _kw in registro if nome == 'prop']
    textos = [kw.get('text', '') for nome, _args, kw in registro if nome == 'label']
    check("painel desenha as três medidas e a trava",
          desenhados[:3] == ['largura', 'altura', 'profundidade'] and 'travar_proporcao' in desenhados,
          str(desenhados))
    check("painel mostra o texto com os números", any('mm' in str(texto) for texto in textos), str(textos[:3]))

    # O texto do overlay (em cima do objeto) tem de acompanhar o redimensionar, como a barra lateral.
    from caffmob_draw.selection import component_overlay
    campos.travar_proporcao = False
    campos.largura = 2.5
    caixa_local = component_overlay.caixa(raiz)
    sem_escala = component_overlay.medidas_mm(*caixa_local)
    com_escala = component_overlay.medidas_mm(*caixa_local, escala=raiz.scale)
    medidas_do_painel = medidas.medidas(raiz)
    check("o texto do overlay usa a escala do objeto",
          abs(com_escala[0] - 2500.0) < 2.0 and abs(com_escala[0] - medidas_do_painel[0]) < 2.0,
          f"overlay {com_escala} x painel {medidas_do_painel}")
    check("sem a escala o texto ficaria no tamanho original", abs(sem_escala[0] - 2000.0) < 2.0,
          f"{sem_escala[0]} mm (o valor de antes de redimensionar)")

    # Registrar duas vezes não pode duplicar o desenhador (o antigo desenharia o texto velho por cima).
    component_overlay.unregister()
    component_overlay.register()
    primeiro = component_overlay._registro()[1]
    component_overlay.register()
    segundo = component_overlay._registro()[1]
    check("registrar o overlay duas vezes não duplica o desenhador",
          primeiro is not None and primeiro == segundo, f"{primeiro} / {segundo}")


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_033_medidas: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
