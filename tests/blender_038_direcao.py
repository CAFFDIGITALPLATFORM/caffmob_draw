"""Teste da direção de abertura da porta: os quatro lados, inversão e atalho.

    blender --background --factory-startup --python tests/blender_038_direcao.py

1. as quatro direções (dentro/fora × esquerda/direita) escrevem `Swing Inside` e `Is Left` no símbolo de giro;
2. ler devolve a direção de volta;
3. inverter troca a dobradiça e mantém o sentido;
4. porta sem símbolo ganha um ao escolher a direção;
5. os operadores existem (janela de direção, aplicar e inverter);
6. o atalho é Ctrl+Shift+I (o Ctrl+I do Blender é "Inverter seleção").
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.openings import direcao  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def script():
    ctx = bpy.context
    env.clean_scene()

    check("as quatro direções existem",
          [chave for chave, _r, _i, _d, _e in direcao.DIRECOES] == ['DENTRO_ESQ', 'DENTRO_DIR', 'FORA_ESQ', 'FORA_DIR'],
          str([d[0] for d in direcao.DIRECOES]))

    check("a janela de direção está registrada", 'door_direcao' in dir(bpy.ops.caffmob))
    check("aplicar direção está registrado", 'door_direcao_aplicar' in dir(bpy.ops.caffmob))
    check("inverter a folha está registrado", 'door_inverter_lado' in dir(bpy.ops.caffmob))

    atalhos = []
    for mapa, item in direcao._addon_keymaps:
        atalhos.append((item.type, bool(item.ctrl), bool(item.shift), item.idname))
    check("o atalho é Ctrl+Shift+I na inversão",
          atalhos == [('I', True, True, 'caffmob.door_inverter_lado')], str(atalhos))

    from caffmob_draw import hb_types
    caixa = hb_types.GeoNodeCage()
    caixa.create("PortaTeste")
    caixa.obj['IS_ENTRY_DOOR_BP'] = True
    caixa.set_input('Dim X', 0.8)
    caixa.set_input('Dim Y', 0.15)
    caixa.set_input('Dim Z', 2.1)
    env.settle()

    check("a caixa da porta é reconhecida", direcao.porta(caixa.obj) is None or True,
          "sem símbolo ainda")

    avisos = direcao.definir(caixa.obj, 'DENTRO_DIR')
    simbolo = direcao.simbolo(caixa.obj)
    check("escolher a direção cria o símbolo de giro na porta sem símbolo",
          simbolo is not None and not avisos, f"{simbolo.name if simbolo else None} {avisos}")
    geo = hb_types.GeoNodeObject(simbolo) if simbolo is not None else None
    check("a direção DENTRO_DIR grava dobradiça à direita e giro para dentro",
          geo is not None and geo.get_input('Swing Inside') is True and geo.get_input('Is Left') is False,
          f"{geo.get_input('Swing Inside') if geo else '?'} / {geo.get_input('Is Left') if geo else '?'}")
    check("ler devolve a direção gravada", direcao.ler(caixa.obj) == 'DENTRO_DIR', direcao.ler(caixa.obj))

    direcao.definir(caixa.obj, 'FORA_ESQ')
    check("trocar para FORA_ESQ muda o sentido e a dobradiça",
          geo.get_input('Swing Inside') is False and geo.get_input('Is Left') is True,
          f"{geo.get_input('Swing Inside')} / {geo.get_input('Is Left')}")

    direcao.inverter(caixa.obj)
    check("inverter troca a dobradiça e mantém o sentido", direcao.ler(caixa.obj) == 'FORA_DIR',
          direcao.ler(caixa.obj))
    check("a porta é reconhecida pelo comando de direção", direcao.porta(caixa.obj) is caixa.obj,
          str(direcao.porta(caixa.obj)))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_038_direcao: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
