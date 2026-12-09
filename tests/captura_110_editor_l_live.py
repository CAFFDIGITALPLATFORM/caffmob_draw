"""Captura visual do editor live de armário em L (110, Fase 2).

Roda COM janela real sob xvfb e salva PNGs (viewport com overlay+gizmos e N-Panel do L).
Padrão da auditoria (sonda_c_hud.py): `screen.screenshot` sai preto neste Xvfb — a captura é
via `ffmpeg -f x11grab` de dentro do próprio roteiro.

    xvfb-run -a -s "-screen 0 1366x768x24" blender --factory-startup --enable-event-simulate \
        --python tests/captura_110_editor_l_live.py

Os PNGs ficam em ~/workspace/capturas-fase2-l-live/ (fora do repo).
"""

import os
import subprocess
import sys
import traceback
from math import radians
from pathlib import Path

import bpy  # type: ignore
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402

SAIDA = Path.home() / "workspace" / "capturas-fase2-l-live"
SAIDA.mkdir(parents=True, exist_ok=True)
FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome + (f" — {detalhe}" if detalhe and not ok else ""), flush=True)
    if not ok:
        FALHAS.append(nome)


def _area_3d(ctx):
    win = ctx.window_manager.windows[0]
    area = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return win, area, region


def shot(nome):
    """Captura a tela X inteira via ffmpeg x11grab (o screen.screenshot sai preto neste Xvfb)."""
    caminho = SAIDA / nome
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "x11grab",
                    "-video_size", "1366x768", "-i", os.environ.get("DISPLAY", ":0"),
                    "-frames:v", "1", str(caminho)], check=False)
    print(f"captura {nome} bytes={caminho.stat().st_size if caminho.exists() else 0}", flush=True)


def _redesenhar(ctx):
    for window in ctx.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


def _vista_34(area, region):
    """Vista 3/4 (de frente, da direita, por cima) enquadrando o armário."""
    dados = region.data
    dados.view_rotation = Euler((radians(63.0), 0.0, radians(38.0))).to_quaternion()
    dados.view_location = (0.0, 0.0, 1.45)
    dados.view_distance = 3.2


def roteiro():
    ctx = bpy.context
    win, area, region = _area_3d(ctx)
    win.event_simulate('ESC', 'PRESS', x=10, y=10)
    win.event_simulate('ESC', 'RELEASE', x=10, y=10)
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    yield 0.5

    # Cena: L 900x900 (A=450, B=300, H=700) a 1100 mm do piso, afastado 200 mm da parede.
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    armario = ele.btm_armario
    armario.largura = 900.0
    armario.profundidade = 900.0
    armario.medida_a_mm = 450.0
    armario.medida_b_mm = 300.0
    armario.altura = 700.0
    gerou, _avisos = ops.gerar_armario(ele, ctx)
    check("L 900x900 gera na cena", gerou, "")
    ele.caff_l_cabinet.cota_inferior = 1100.0
    ele.caff_l_cabinet.afastamento_parede = 200.0
    ctx.view_layer.objects.active = ele
    ele.select_set(True)
    ctx.view_layer.update()
    print(f"DIAG raiz location={tuple(ele.location)} "
          f"dimensoes={[round(v, 3) for v in ele.dimensions]}", flush=True)
    espaco = area.spaces.active
    try:
        espaco.shading.type = 'SOLID'
    except Exception as exc:
        print("DIAG shading", exc, flush=True)
    _vista_34(area, region)
    with ctx.temp_override(window=win, area=area, region=region):
        bpy.ops.view3d.view_all()
    # Afasta para o piso e o teto (e os textos das cotas) caberem no quadro.
    region.data.view_distance *= 2.0
    print(f"DIAG vista loc={tuple(region.data.view_location)} "
          f"dist={region.data.view_distance:.2f}", flush=True)
    _redesenhar(ctx)
    yield 0.8
    shot("viewport-overlay-gizmos.png")
    # Diagnóstico: onde os textos das cotas projetam nesta vista (fora da tela = não desenha).
    from caffmob_draw.armario_v2 import overlay as overlay_mod  # noqa: E402
    from bpy_extras import view3d_utils  # noqa: E402
    dados_ov = overlay_mod.dados_overlay(ele)
    for chave in ('cota_inferior', 'cota_superior', 'guia'):
        inicio, fim = dados_ov[chave]
        meio = (inicio + fim) / 2.0
        proj = view3d_utils.location_3d_to_region_2d(region, region.data, meio, default=None)
        print(f"DIAG texto {chave}: meio={tuple(round(v, 3) for v in meio)} proj={proj}", flush=True)

    # Vista de costas: a seta Y fica no fundo da perna (face de trás, oculta da frente).
    dados_vista = region.data
    dados_vista.view_rotation = Euler((radians(63.0), 0.0, radians(218.0))).to_quaternion()
    with ctx.temp_override(window=win, area=area, region=region):
        bpy.ops.view3d.view_all()
    region.data.view_distance *= 2.0
    _redesenhar(ctx)
    yield 0.8
    shot("viewport-costas-gizmos.png")

    # N-Panel na categoria CAFFMob Draw (sem clique: a categoria é escrita direto, como na sonda C3).
    espaco = area.spaces.active
    espaco.show_region_ui = True
    yield 0.4
    ui = next(r for r in area.regions if r.type == 'UI')
    print(f"regiao UI: largura={ui.width}px", flush=True)
    ui.active_panel_category = "CAFFMob Draw"
    yield 0.6
    _redesenhar(ctx)
    yield 0.5
    shot("painel-0.png")
    # Rola a barra lateral para procurar o painel do L (BTM_PT_LCabinet).
    x = ui.x + ui.width // 2
    for i in (1, 2, 3):
        for _ in range(10):
            win.event_simulate('WHEELDOWNMOUSE', 'PRESS', x=x, y=400)
        yield 0.6
        _redesenhar(ctx)
        yield 0.5
        shot(f"painel-{i}.png")
    # Re-tira o painel-3 após pausa longa (checa se o botão era fantasma de redraw).
    yield 1.5
    _redesenhar(ctx)
    yield 0.5
    shot("painel-3b.png")
    # O clique simulado no botão ▶ do "Avançado" NÃO entrega neste Blender 5.2 sob Xvfb
    # (sonda /tmp/sonda_clique.py: PRESS/RELEASE sobre o botão não dispara o operador; só
    # ESC e a roda funcionam) — a abertura da seção fica para a confirmação do Leonardo na
    # UI real. O toggle em si é o `layout.prop` padrão do bool (a sonda prova o desenho ▶).


_gen = roteiro()


def tick():
    try:
        return next(_gen)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
        FALHAS.append("exceção no roteiro")
    print(f"captura_110: {'OK' if not FALHAS else 'FALHAS: ' + ', '.join(FALHAS)}", flush=True)
    os._exit(1 if FALHAS else 0)


bpy.app.timers.register(tick, first_interval=2.0)
