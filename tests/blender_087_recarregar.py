"""Hot-reload da árvore inteira no Blender (correção do erro 1 do update).

    blender --background --factory-startup --python tests/blender_087_recarregar.py

1. `recarregar_submodulos` recarrega os módulos carregados sob `caffmob_draw`
   (o objeto do módulo muda) sem nenhuma falha;
2. depois do reload, `operators.doors_windows` tem `parede_mais_proxima_xy`
   (o nome que o update 1.44.1 -> 1.45.0 não achava no módulo velho).
"""

import sys
from pathlib import Path

import bpy  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw import recarregar  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def main():
    from caffmob_draw.operators import doors_windows  # noqa: E402

    antes_funcao = doors_windows.parede_mais_proxima_xy
    antes = {nome: id(mod) for nome, mod in list(sys.modules.items())
             if nome == "caffmob_draw" or nome.startswith("caffmob_draw.")}
    check("há módulos carregados sob caffmob_draw", len(antes) >= 50,
          "{} módulos".format(len(antes)))
    recarregados, falhas = recarregar.recarregar_submodulos("caffmob_draw")
    check("reload sem falhas", not falhas, str(list(falhas)[:3]))
    check("reload cobriu os módulos carregados", len(recarregados) >= 50,
          "{} recarregados".format(len(recarregados)))
    # `importlib.reload` re-executa no mesmo objeto de módulo: a prova de que
    # recarregou é o objeto da função ter trocado, não o `id` do módulo.
    from caffmob_draw.operators import doors_windows as doors_windows_depois  # noqa: E402

    check("funções foram recriadas no reload",
          doors_windows_depois.parede_mais_proxima_xy is not antes_funcao)
    check("doors_windows tem parede_mais_proxima_xy",
          hasattr(doors_windows_depois, "parede_mais_proxima_xy"))

    if FAILURES:
        print("blender_087_recarregar: FALHOU")
        raise SystemExit(1)
    print("blender_087_recarregar: OK")


main()
