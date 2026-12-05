"""Janela da biblioteca resolve `detail='DOOR'` com `kind='WINDOW'` (pendência).

    blender --background --factory-startup --python tests/blender_067_biblioteca_aberturas.py

- a janela da biblioteca classifica como WINDOW e resolve `detail='WINDOW'` (antes: `detail='DOOR'`);
- a porta da biblioteca classifica como ROOM_DOOR e resolve `detail='DOOR'` (antes: `kind='WINDOW'`);
- o painel mostra "Janela" para a janela e "Porta" para a porta, sem a nota "Porta sem folha gerada." na janela;
- a inserção grava o tipo nos dois campos (`btm_opening.opening_type` e `btm_opening_real.kind`).
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.selection import classify as cls  # noqa: E402
from caffmob_draw.target import resolver as r  # noqa: E402
from caffmob_draw.target.adapters import room as room_adapter  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def _rotulo_secao(target):
    secoes = room_adapter.sections(target)
    return secoes[0].label if secoes else ""


def _tem_nota(target, trecho):
    for secao in room_adapter.sections(target):
        for item in secao.items:
            if hasattr(item, 'text') and trecho in str(item.text):
                return True
    return False


def script():
    env.clean_scene()
    res = bpy.ops.caffmob.library_insert_model(model_id='janela_correr_2f', line='COZ')
    check("inserir janela da biblioteca", res == {'FINISHED'}, str(res))
    janela = bpy.context.view_layer.objects.active
    check("a janela grava opening_type='WINDOW'",
          janela.btm_opening.opening_type == 'WINDOW', janela.btm_opening.opening_type)
    check("a janela grava btm_opening_real.kind='WINDOW'",
          janela.btm_opening_real.kind == 'WINDOW', janela.btm_opening_real.kind)
    info = cls.classify(janela)
    check("a janela classifica kind='WINDOW'", info.kind == cls.WINDOW, info.kind)
    alvo = r.resolve(janela, [janela])
    check("a janela resolve detail='WINDOW'", alvo.detail == 'WINDOW', alvo.detail)
    check("o painel mostra 'Janela' para a janela", _rotulo_secao(alvo) == "Janela", _rotulo_secao(alvo))
    check("a janela não ganha a nota de porta sem folha",
          not _tem_nota(alvo, "Porta sem folha gerada."))

    env.clean_scene()
    res = bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    check("inserir porta da biblioteca", res == {'FINISHED'}, str(res))
    porta = bpy.context.view_layer.objects.active
    check("a porta grava opening_type='DOOR'",
          porta.btm_opening.opening_type == 'DOOR', porta.btm_opening.opening_type)
    check("a porta grava btm_opening_real.kind='DOOR'",
          porta.btm_opening_real.kind == 'DOOR', porta.btm_opening_real.kind)
    info = cls.classify(porta)
    check("a porta classifica kind='ROOM_DOOR'", info.kind == cls.ROOM_DOOR, info.kind)
    alvo = r.resolve(porta, [porta])
    check("a porta resolve detail='DOOR'", alvo.detail == 'DOOR', alvo.detail)
    check("o painel mostra 'Porta' para a porta", _rotulo_secao(alvo) == "Porta", _rotulo_secao(alvo))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_067_biblioteca_aberturas: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
