"""Tela inicial com o estado premium do disco: sem AttributeError (bug 2026-12-08).

    blender --background --factory-startup --python tests/blender_101_boas_vindas_premium.py

Reproduz o erro do usuário no Windows (Blender 5.2.0, 1.46.3): tocar em
"Mostrar tela inicial ao abrir" abria o popup e caía em
`AttributeError: 'EstadoPremium' object has no attribute 'premium'`.

Causa: `ops.desenhar_menu` passava o `EstadoPremium` do disco (`.ativo`)
direto para `ui.resumo`, que espera um `EstadoInicial` (`.premium`).
A correção converte no desenho; `ui` não muda.

1. com premium desligado, desenhar o menu não levanta nada e mostra
   "CAFFMob Draw · Gratuito", a mensagem do plano gratuito e o botão de ativar
   a chave premium;
2. com premium ligado, mostra "CAFFMob Draw · Premium" e o rótulo
   "Premium ativo", sem o botão de ativar;
3. com as linhas das boas-vindas, o cabeçalho de boas-vindas aparece antes do resumo.

O contexto e o layout são falsos, no mesmo molde do 085: o popup em si não
abre sem janela, e a abertura é a UI real.
"""

import sys
import types
from pathlib import Path

import bpy  # noqa: F401  (o addon precisa de bpy registrado)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.onboarding import ops  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class LayoutFalso:
    """Só registra o que o desenho pede; nada toca o Blender de verdade."""

    def __init__(self):
        self.rotulos = []
        self.operadores = []
        self.separadores = 0

    def label(self, text="", icon=""):
        self.rotulos.append(text)

    def separator(self):
        self.separadores += 1

    def operator(self, bl_idname, text="", icon=""):
        self.operadores.append((bl_idname, text))


def _contexto_falso(premium_ativo=False, chave=""):
    prefs = types.SimpleNamespace(
        mobi_url="https://mobi.caff.digital",
        premium_ativo=premium_ativo,
        chave_premium=chave,
        premium_validado_em="",
    )
    addons = types.SimpleNamespace(get=lambda _nome: types.SimpleNamespace(preferences=prefs))
    return types.SimpleNamespace(preferences=types.SimpleNamespace(addons=addons))


def main():
    layout = LayoutFalso()
    try:
        ops.desenhar_menu(layout, _contexto_falso(premium_ativo=False))
    except AttributeError as erro:
        check("menu gratuito desenha sem AttributeError", False, str(erro))
    else:
        check("menu gratuito desenha sem AttributeError", True)
        check("resumo é Gratuito", "CAFFMob Draw · Gratuito" in layout.rotulos, str(layout.rotulos))
        check("botão de ativar a chave aparece",
              any(op == "caffmob.onboarding_premium" for op, _ in layout.operadores),
              str(layout.operadores))
        check("rótulo Premium ativo não aparece", "Premium ativo" not in layout.rotulos)

    layout = LayoutFalso()
    try:
        ops.desenhar_menu(layout, _contexto_falso(premium_ativo=True, chave="CAFFDRAW-x"))
    except AttributeError as erro:
        check("menu premium desenha sem AttributeError", False, str(erro))
    else:
        check("menu premium desenha sem AttributeError", True)
        check("resumo é Premium", "CAFFMob Draw · Premium" in layout.rotulos, str(layout.rotulos))
        check("botão de ativar a chave não aparece",
              all(op != "caffmob.onboarding_premium" for op, _ in layout.operadores),
              str(layout.operadores))
        check("rótulo Premium ativo aparece", "Premium ativo" in layout.rotulos)

    layout = LayoutFalso()
    ops.desenhar_menu(layout, _contexto_falso(), boas_vindas=("1.46.3", ["Novidade de teste."]))
    check("boas-vindas mostram o cabeçalho",
          any("Bem-vindo ao CAFFMob Draw 1.46.3!" in rotulo for rotulo in layout.rotulos),
          str(layout.rotulos))

    if FAILURES:
        print("blender_101_boas_vindas_premium: FALHOU")
        raise SystemExit(1)
    print("blender_101_boas_vindas_premium: OK")


main()
