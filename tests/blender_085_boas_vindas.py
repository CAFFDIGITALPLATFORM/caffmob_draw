"""Boas-vindas por versão no Blender: decisão, gravação e o operador registrado.

    blender --background --factory-startup --python tests/blender_085_boas_vindas.py

1. com a versão vista antiga, `verificar_boas_vindas` diz para mostrar, com as
   linhas das novidades da versão corrente;
2. `registrar_boas_vindas` grava a versão vista e a segunda verificação não mostra;
3. o operador `caffmob.onboarding` continua registrado.

O contexto é falso (a sessão de teste registra o addon direto, sem entrada em
`preferences.addons`); a busca real da preferência é conferida no ensaio de
update instalado. O popup em si não abre sem janela: a abertura é a UI real.
"""

import sys
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.onboarding import ops, state  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def _contexto_falso(prefs):
    addons = types.SimpleNamespace(get=lambda _nome: types.SimpleNamespace(preferences=prefs))
    return types.SimpleNamespace(preferences=types.SimpleNamespace(addons=addons))


def main():
    prefs = types.SimpleNamespace(versao_boas_vindas="1.44.1", mostrar_tela_inicial=True)
    contexto = _contexto_falso(prefs)
    versao_real = ops.versao_atual
    try:
        ops.versao_atual = lambda: state.NOVIDADES_VERSAO
        mostrar, versao, linhas = ops.verificar_boas_vindas(contexto)
        check("versão vista antiga mostra as boas-vindas", mostrar, "versão={}".format(versao))
        check("versão é a corrente", versao == state.NOVIDADES_VERSAO, versao)
        check("linhas das novidades não vazias", len(linhas) >= 1, "{} linhas".format(len(linhas)))
        ops.registrar_boas_vindas(contexto, versao)
        check("versão vista gravada", prefs.versao_boas_vindas == state.NOVIDADES_VERSAO,
              prefs.versao_boas_vindas)
        mostrar2, _, _ = ops.verificar_boas_vindas(contexto)
        check("segunda verificação não mostra", not mostrar2)
    finally:
        ops.versao_atual = versao_real

    check("operador caffmob.onboarding registrado",
          hasattr(bpy.ops.caffmob, "onboarding"))

    if FAILURES:
        print("blender_085_boas_vindas: FALHOU")
        raise SystemExit(1)
    print("blender_085_boas_vindas: OK")


main()
