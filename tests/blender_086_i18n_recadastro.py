"""Traduções idempotentes no Blender: registrar duas vezes não pode falhar.

    blender --background --factory-startup --python tests/blender_086_i18n_recadastro.py

Reprodução do erro 2 do update 1.44.1 -> 1.45.0: `register()` rodando sem o
`unregister()` correspondente levantava
`ValueError: translations message cache already contains some data for addon
'...data.i18n'`. Depois da correção, registrar duas vezes, desregistrar e
registrar de novo, e desregistrar duas vezes, tudo sem erro.
"""

import sys
from pathlib import Path

import bpy  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.data import i18n  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def main():
    try:
        i18n.register()
        i18n.register()
        check("register() duas vezes sem erro", True)
    except Exception as erro:  # noqa: BLE001
        check("register() duas vezes sem erro", False, str(erro))
    try:
        i18n.unregister()
        i18n.register()
        check("unregister() + register() sem erro", True)
    except Exception as erro:  # noqa: BLE001
        check("unregister() + register() sem erro", False, str(erro))
    try:
        i18n.unregister()
        i18n.unregister()
        check("unregister() duas vezes sem erro", True)
    except Exception as erro:  # noqa: BLE001
        check("unregister() duas vezes sem erro", False, str(erro))

    if FAILURES:
        print("blender_086_i18n_recadastro: FALHOU")
        raise SystemExit(1)
    print("blender_086_i18n_recadastro: OK")


main()
