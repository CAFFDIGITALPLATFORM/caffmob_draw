"""Apoio dos ensaios da 067 que precisam de janela (Desfazer da tela): roda `body(ctx_janela)`, conta as conferências e
encerra o Blender com o código certo.

Com janela, o corpo roda num timer, depois do primeiro desenho (como na interface).

    xvfb-run -a blender --factory-startup --enable-event-simulate --python tests/<ensaio>.py

Sem janela (`--background`), o timer nunca dispara e o ensaio terminava sem imprimir conferência nenhuma — um "passou"
falso. Em fundo o corpo roda na hora, e o `Window` devolve um contexto sem sobreposição quando não há área 3D: o que
precisa de janela de verdade é pulado com aviso, o resto continua sendo conferido.

    blender --background --factory-startup --python-exit-code 1 --python tests/<ensaio>.py
"""

import contextlib
import os
import sys
import traceback

import bpy

FAILURES = []


def check(ok, label, detail=""):
    print(("OK   " if ok else "FALHA ") + label + (f" ({detail})" if detail and not ok else ""), flush=True)
    if not ok:
        FAILURES.append(label)


class Window:
    """A janela real e a área 3D, para `ed.undo` e operadores que pedem área.

    Sem janela (`--background`) não há área 3D: `override` devolve o contexto do próprio Blender e `janela_real` fica
    False, para o ensaio saber o que não dá para conferir em fundo.
    """

    def __init__(self):
        ctx = bpy.context
        janelas = getattr(ctx.window_manager, 'windows', None) or []
        self.window = janelas[0] if janelas else None
        areas = self.window.screen.areas if self.window is not None else []
        self.area = next((a for a in areas if a.type == 'VIEW_3D'), None)
        self.regions = self.area.regions if self.area is not None else []
        self.region = next((r for r in self.regions if r.type == 'WINDOW'), None)
        self.janela_real = self.window is not None and self.area is not None and self.region is not None

    @contextlib.contextmanager
    def override(self):
        if not self.janela_real:
            yield bpy.context
            return
        with bpy.context.temp_override(window=self.window, area=self.area, region=self.region) as ctx:
            yield ctx

    def undo(self):
        with self.override():
            bpy.ops.ed.undo()

    def push(self, message):
        with self.override():
            bpy.ops.ed.undo_push(message=message)


def skip(label, motivo="sem janela"):
    """Conferência que só faz sentido com janela: aparece no relatório como pulada, nunca como aprovada."""
    print(f"PULADO {label} ({motivo})", flush=True)


def _executar(name, body):
    try:
        body(Window())
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(f"{name}: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)


def run(name, body, fundo=False):
    """Roda `body` e encerra com o código certo.

    Em fundo o timer nunca dispara. Com `fundo=True` o corpo roda na hora (é o caso do ensaio de tipos); sem isso, o
    ensaio declara que precisa de janela em vez de terminar em silêncio como antes.
    """
    if bpy.app.background:
        if fundo:
            _executar(name, body)
        else:
            print(f"{name}: PULADO (precisa de janela; rode com xvfb-run ou numa sessão gráfica)", flush=True)
        sys.exit(1 if FAILURES else 0)

    def tick():
        _executar(name, body)
        os._exit(1 if FAILURES else 0)
    bpy.app.timers.register(tick, first_interval=2.0)


def refresh():
    """Atualiza o depsgraph: os handlers refazem o snapshot do alvo, como na interface."""
    bpy.context.view_layer.update()
    from caffmob_draw.target import snapshot
    return snapshot.ensure(bpy.context)
