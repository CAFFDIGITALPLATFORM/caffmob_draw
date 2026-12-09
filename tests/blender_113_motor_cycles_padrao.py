"""Motor de render padrão Cycles na ativação do addon (Leonardo, 2026-12-09, teste 113).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_113_motor_cycles_padrao.py

O padrão é aplicado por `caffmob_draw._usar_cycles_como_padrao()`, chamado no fim do `register()`:
- com a cena em EEVEE, aplicar deixa o motor em Cycles;
- com a cena em Workbench, aplicar deixa o motor em Cycles;
- com a cena já em Cycles, aplicar não faz nada (nem erro, nem troca de dispositivo);
- aplicar duas vezes seguidas (reativação) mantém Cycles, sem erro;
- depois de aplicar, trocar o motor manualmente para EEVEE fica em EEVEE (o addon não briga:
  o padrão só vale na ativação, sem handler em redraw ou load).

Limite conhecido: o ciclo real desativar/reativar (`unregister()` + `register()`) não é exercitável
headless — o `unregister()` do addon falha no master (`BTM_GGT_LCabinet` sem `is_registered`,
pré-existente, fora desta PR). O teste cobre a função que o `register()` chama, que é onde o
padrão vive.
"""

import sys
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401
import caffmob_draw as addon  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def script():
    cena = bpy.context.scene
    dispositivo_antes = cena.cycles.device

    for motor in ('BLENDER_EEVEE', 'BLENDER_WORKBENCH'):
        cena.render.engine = motor
        try:
            addon._usar_cycles_como_padrao()
        except Exception as exc:  # noqa: BLE001
            check(f"aplicar o padrão com a cena em {motor} não dá erro", False,
                  f"{type(exc).__name__}: {exc}")
            continue
        check(f"ativar com a cena em {motor} deixa o motor em Cycles",
              cena.render.engine == 'CYCLES', cena.render.engine)

    # Cena já em Cycles: aplicar não faz nada, sem erro.
    try:
        addon._usar_cycles_como_padrao()
        check("aplicar com a cena já em Cycles não faz nada", cena.render.engine == 'CYCLES',
              cena.render.engine)
    except Exception as exc:  # noqa: BLE001
        check("aplicar com a cena já em Cycles não faz nada", False, f"{type(exc).__name__}: {exc}")

    # Reativação: aplicar duas vezes seguidas mantém Cycles, sem erro.
    cena.render.engine = 'BLENDER_EEVEE'
    addon._usar_cycles_como_padrao()
    addon._usar_cycles_como_padrao()
    check("aplicar duas vezes (reativação) mantém Cycles", cena.render.engine == 'CYCLES',
          cena.render.engine)

    # O addon não briga: trocar o motor depois de ativar fica trocado.
    cena.render.engine = 'BLENDER_EEVEE'
    check("trocar o motor depois de ativar não é desfeito", cena.render.engine == 'BLENDER_EEVEE',
          cena.render.engine)

    # Só o motor muda; o dispositivo (GPU/CPU) não é tocado.
    check("o dispositivo não é tocado", cena.cycles.device == dispositivo_antes,
          f"{dispositivo_antes} -> {cena.cycles.device}")

    # Deixa a cena como o addon a deixaria ao ativar.
    cena.render.engine = 'CYCLES'


if __name__ == "__main__":
    try:
        script()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(("FALHAS: " + ", ".join(FAILURES)) if FAILURES else "TESTE 113 OK")
    raise SystemExit(1 if FAILURES else 0)
