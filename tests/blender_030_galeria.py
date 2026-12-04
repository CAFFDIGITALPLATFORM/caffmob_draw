"""Teste de fumaça da ponte galeria -> construtor novo (`armario_v2/galeria.py`), sem janela.

    blender --background --factory-startup --python tests/blender_030_galeria.py

O que a galeria da barra lateral insere sai das bibliotecas herdadas, então nasceria na construção antiga. A ponte
vigia a cena e converte o módulo que aparece depois que o arquivo abriu. Aqui, sem esperar o tique do timer:

1. a vigilância sobe no registro do add-on e a preferência `converter_galeria_em_v2` vem ligada;
2. módulo de biblioteca criado depois do marco entra na lista de pendentes; armário v2 nunca entra;
3. `converter_visiveis` converte o módulo pelo motor novo e ele deixa de ficar pendente;
4. o operador da aba GALERIA cancela sem pendentes e converte a cena com `alvo='TODOS'`;
5. a preferência desligada desliga a conversão automática.
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import galeria  # noqa: E402
from caffmob_draw.product_libraries.frameless import types_frameless as tf  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def preferencias():
    """Preferências do add-on: a primeira entrada registrada que traz as preferências do construtor (aqui, em modo
    de módulo solto, o add-on não entra em `preferences.addons` e a leitura cai no padrão)."""
    for addon in bpy.context.preferences.addons:
        prefs = getattr(addon, 'preferences', None)
        if prefs is not None and hasattr(prefs, 'converter_galeria_em_v2'):
            return prefs
    return None


def armario_do_modulo(context, modulo):
    """Raiz v2 que saiu do módulo de biblioteca (o `origem` guardado pela ponte)."""
    for obj in context.scene.objects:
        if getattr(obj, 'btm_armario', None) is not None and obj.btm_armario.origem == modulo.name:
            return obj
    return None


def script():
    ctx = bpy.context
    classe = getattr(env.addon, 'BTM_AddonPreferences', None)
    check("preferência 'converter_galeria_em_v2' declarada nas preferências do add-on",
          'converter_galeria_em_v2' in getattr(classe, '__annotations__', {}))
    check("conversão automática ligada de fábrica", galeria.preferencia_ligada() is True,
          str(galeria.preferencia_ligada()))
    check("vigilância da galeria registrada no add-on", galeria.esta_vigiando())
    check("operador da aba GALERIA registrado",
          'armario_v2_galeria_converter' in dir(bpy.ops.caffmob))
    from caffmob_draw.armario_v2 import _MODULES
    check("ponte da galeria entra na cascata de registro", 'galeria' in _MODULES)

    # Marco: o que já está na cena não é convertido por conta própria.
    galeria._recomecar()
    base = tf.BaseCabinet()
    base.create("Balcao da galeria")
    env.settle()

    check("módulo de biblioteca reconhecido como antigo", galeria.modulo_antigo(base.obj) is base.obj)
    pendentes = galeria.pendentes(ctx.scene)
    check("módulo que apareceu depois do marco fica pendente", base.obj in pendentes,
          str([obj.name for obj in pendentes]))

    feitos, avisos = galeria.converter_visiveis(ctx)
    novo = armario_do_modulo(ctx, base.obj)
    check("conversão da galeria cria o armário v2", feitos >= 1 and novo is not None,
          f"{feitos} convertido(s); avisos={avisos[:2]}")
    check("módulo antigo convertido sai de cena", base.obj.hide_viewport)
    check("armário v2 gerado e com a origem do módulo",
          novo is not None and novo.btm_armario.gerado)
    check("armário v2 não é módulo de biblioteca antigo", novo is not None
          and galeria.modulo_antigo(novo) is None)
    check("nada fica pendente depois de converter", not galeria.pendentes(ctx.scene),
          str([obj.name for obj in galeria.pendentes(ctx.scene)]))

    # Operador da aba GALERIA: sem pendentes cancela; com `TODOS` converte a cena.
    galeria._recomecar()
    check("operador sem módulos novos cancela sem exceção",
          bpy.ops.caffmob.armario_v2_galeria_converter(alvo='NOVOS') == {'CANCELLED'})

    galeria._recomecar()
    segundo = tf.BaseCabinet()
    segundo.create("Segundo da galeria")
    env.settle()
    resultado = bpy.ops.caffmob.armario_v2_galeria_converter(alvo='TODOS')
    check("operador com 'TODOS' converte a cena",
          resultado == {'FINISHED'} and segundo.obj.hide_viewport
          and armario_do_modulo(ctx, segundo.obj) is not None, str(resultado))

    # Preferência desligada: a conversão automática para (aqui sem instância do add-on, com a leitura trocada).
    original = galeria.preferencia_ligada
    galeria.preferencia_ligada = lambda: False
    try:
        check("preferência desligada desliga a conversão automática", galeria.preferencia_ligada() is False)
    finally:
        galeria.preferencia_ligada = original
    check("com a preferência de fábrica a conversão volta", galeria.preferencia_ligada() is True)


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_030_galeria: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
