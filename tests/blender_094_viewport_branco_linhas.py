"""Viewport branco com arestas pretas engrossadas quando o Linhas está ligado (2026-12-08).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_094_viewport_branco_linhas.py

- Frente 2: o fundo é branco por padrão com ou sem Linhas (o Linhas controla só as arestas); com o Linhas ligado
  a aresta sai engrossada (no mínimo 2 px, preta, pelo handler próprio; o wireframe do Blender continua desligado);
- com o fundo escuro (preferência), Linhas desligado devolve o fundo que a vista tinha antes (THEME, ou o VIEWPORT
  vermelho do ensaio) e não há nenhuma aresta visível — nem as nossas nem o wireframe do Blender;
- trocar o modo (Sólido/Textura) com o Linhas ligado mantém o fundo branco;
- a barra lateral desenha o controle sem erro.
"""

import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
from caffmob_draw.overlays import arestas  # noqa: E402
from caffmob_draw.ui import layout_probe, sidebar_build, view_mode  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def spaces():
    return [s for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D'
            for s in a.spaces if s.type == 'VIEW_3D']


def fundo(space):
    return space.shading.background_type, tuple(round(v, 6) for v in space.shading.background_color)


def main():
    scene = bpy.context.scene
    check("há vista 3D", bool(spaces()))
    for space in spaces():
        space.shading.background_type = 'THEME'
        space.shading.background_color = (0.05, 0.05, 0.05)
    check("espessura padrão da aresta é 2,0 px", abs(arestas.espessura() - 2.0) < 1e-9, str(arestas.espessura()))
    check("Linhas desenha a aresta engrossada (mínimo 2 px)", arestas.largura_linhas() >= 2.0,
          str(arestas.largura_linhas()))

    scene.btm_view_lines = True
    check("Linhas ligado deixa o fundo branco em todas as vistas",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()),
          str([fundo(s) for s in spaces()]))
    check("Linhas ligado guarda o fundo anterior (THEME)", scene.btm_view_prev_bg_type == 'THEME',
          scene.btm_view_prev_bg_type)
    check("o wireframe do Blender continua desligado", not any(s.overlay.show_wireframes for s in spaces()))
    check("handler das arestas pretas registrado", arestas._handler is not None)

    scene.btm_view_mode = 'TEXTURE'
    check("trocar para Textura com o Linhas ligado mantém o fundo branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()))
    scene.btm_view_mode = 'SOLID'
    check("voltar a Sólido com o Linhas ligado mantém o fundo branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()))

    scene.btm_view_lines = False
    check("Linhas desligado mantém o fundo branco (fundo claro é o padrão, com ou sem Linhas)",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()),
          str([fundo(s) for s in spaces()]))
    check("Linhas desligado não mostra nenhuma aresta",
          not scene.btm_view_lines and not any(s.overlay.show_wireframes for s in spaces()))

    for space in spaces():
        space.shading.background_type = 'VIEWPORT'
        space.shading.background_color = (1.0, 0.0, 0.0)
    scene.btm_view_lines = True
    check("fundo anterior personalizado: Linhas ligado põe o branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()))
    check("fundo anterior personalizado fica guardado", scene.btm_view_prev_bg_type == 'VIEWPORT'
          and tuple(round(v, 6) for v in scene.btm_view_prev_bg_color) == (1.0, 0.0, 0.0),
          f"{scene.btm_view_prev_bg_type} {tuple(scene.btm_view_prev_bg_color)}")
    scene.btm_view_lines = False
    check("Linhas desligado com fundo claro mantém o branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()),
          str([fundo(s) for s in spaces()]))

    # Frente 2: com o fundo escuro, desligar Linhas devolve o fundo que a vista tinha antes.
    fundo_real = view_mode._fundo_viewport
    try:
        view_mode._fundo_viewport = lambda _ctx: 'ESCURO'
        scene.btm_view_lines = True
        scene.btm_view_lines = False
        check("fundo escuro: Linhas desligado devolve o fundo anterior personalizado (vermelho)",
              all(fundo(s) == ('VIEWPORT', (1.0, 0.0, 0.0)) for s in spaces()),
              str([fundo(s) for s in spaces()]))
        check("fundo escuro: nenhuma aresta do Blender visível",
              not any(s.overlay.show_wireframes for s in spaces()))
    finally:
        view_mode._fundo_viewport = fundo_real
    view_mode.apply(bpy.context)
    check("de volta ao fundo claro, a vista fica branca",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()),
          str([fundo(s) for s in spaces()]))

    probe = layout_probe.Probe()
    sidebar_build.draw_view_mode(probe, bpy.context)
    check("a barra lateral desenha o modo de vista", True)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(f"blender_094_viewport_branco_linhas: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}",
          flush=True)
    sys.exit(1 if FAILURES else 0)
