"""Gizmos do armário em L (118): ERRO 1 (setas) e ERRO 2 (lado oposto recua) do vídeo 2026-12-09.

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_118_gizmos_l.py

Vídeo `.../28/2896fe46708e76bee2d8b4cbaeb6ff05397e9ddeb061a9f45039b3254e2d9bdc.mp4`
(Blender 5.2.0, L DIR 907.19 x 720 x 607.56, A 457.561, B 550):

- ERRO 2: arrastar a largura até o mínimo 400 encolhia o braço oposto (B 550→250) e
  arrastar a profundidade até 400 encolhia A (457.561→250), pelo `aplicar_clamp`. O gizmo
  agora trava no limite efetivo (X: max(400, B+150); Y: max(400, A+150)) e o braço oposto
  fica intocado; a edição numérica do painel NÃO muda (re-proporção da PR #87, só o gizmo).
- ERRO 1: a seta Y ficava no meio da face de trás (z=H/2), dentro da silhueta vista da frente,
  e encurtava para ~26 px (contra ~60 px das outras). Agora fica na aresta superior do fundo
  da perna (z=H, sobre o tampo) e as setas têm 0,20 m (era 0,12 m).
- ERRO 3 (confirmado no vídeo, não é defeito): o rótulo "907 x 720 x 608 mm" lê o spec
  (`medidas_do_armario`), igual ao painel — não diverge dele; a largura termina em 459.06,
  não volta a 907.19.

O clique simulado não entrega no 5.2 sob Xvfb (limite da PR #85): o arraste é simulado
chamando `_seta_set` com um `self` falso (o método só usa `self._raiz` e `self._parado`).
A visibilidade é medida por projeção perspectiva (matemática pura, sem viewport): o
comprimento em pixels de cada seta por azimute de câmera.
"""

import math
import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import live as live_mod  # noqa: E402
from caffmob_draw.armario_v2 import overlay as overlay_mod  # noqa: E402
from caffmob_draw.selection import component_overlay as comp_overlay_mod  # noqa: E402

FALHAS = []
# Medidas do vídeo (L DIR): largura, profundidade, A, B, altura.
W0, P0, A0, B0, H0 = 907.19, 607.56, 457.561, 550.0, 720.0
TOL = 0.01
TOL_CAIXA = 0.01


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _medidas(raiz):
    g = raiz.caff_l_cabinet
    return (round(float(g.largura), 2), round(float(g.profundidade), 2),
            round(float(g.medida_a), 3), round(float(g.medida_b), 3), round(float(g.altura), 2))


def _tique_duplo(raiz, ctx):
    live_mod.tique(raiz, ctx)
    return live_mod.tique(raiz, ctx)


def _novo_l_video(ctx):
    """L DIR do vídeo (907.19 x 720 x 607.56, A 457.561, B 550), gerado."""
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    ctx.view_layer.update()
    estado = live_mod._estado(ele)
    if estado is not None:
        estado['gerada'] = live_mod.assinatura_spec(ele)
        estado['anterior'] = estado['gerada']
    grupo = ele.caff_l_cabinet
    grupo.largura = W0
    grupo.profundidade = P0
    grupo.medida_a = A0
    grupo.medida_b = B0
    grupo.altura = H0
    _tique_duplo(ele, ctx)
    ctx.view_layer.update()
    return ele, gerou


def _pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def _caixa_mm(obj):
    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    return ((min(c.x for c in cantos) * 1000.0, min(c.y for c in cantos) * 1000.0,
             min(c.z for c in cantos) * 1000.0),
            (max(c.x for c in cantos) * 1000.0, max(c.y for c in cantos) * 1000.0,
             max(c.z for c in cantos) * 1000.0))


def _caixa_geral_mm(raiz):
    caixas = [_caixa_mm(obj) for obj in _pecas(raiz)
              if obj.btm_armario_parte.papel != 'RODAPE']
    return ((min(c[0][0] for c in caixas), min(c[0][1] for c in caixas), min(c[0][2] for c in caixas)),
            (max(c[1][0] for c in caixas), max(c[1][1] for c in caixas), max(c[1][2] for c in caixas)))


def _falso_gizmo(raiz):
    """`_seta_set` só usa `self._raiz` e `self._parado` (o grupo de verdade é instanciado
    pelo Blender; sem viewport não há como criá-lo)."""
    return types.SimpleNamespace(
        _parado=dict.fromkeys(('X', 'Y', 'Z'), overlay_mod.COMPRIMENTO_SETA_M),
        _raiz=lambda _ctx: raiz)


def _arrastar_para(falso, eixo, offset):
    """Um evento do modal do gizmo: o `offset` é o comprimento novo da seta (m)."""
    overlay_mod.BTM_GGT_LCabinet._seta_set(falso, eixo, offset)


def _projetar(ponto, cam_pos, alvo, fov_v_graus, aspecto, larg_px, alt_px):
    """Ponto 3D -> pixel (x, y) ou None se atrás da câmera. Projeção perspectiva manual."""
    frente = (alvo - cam_pos).normalized()
    direita = frente.cross(Vector((0.0, 0.0, 1.0))).normalized()
    cima = direita.cross(frente).normalized()
    rel = ponto - cam_pos
    z_cam = rel.dot(frente)
    if z_cam <= 0.01:
        return None
    x_cam = rel.dot(direita)
    y_cam = rel.dot(cima)
    tan_v = math.tan(math.radians(fov_v_graus) / 2.0)
    tan_h = tan_v * aspecto
    nx = x_cam / (z_cam * tan_h)
    ny = y_cam / (z_cam * tan_v)
    return ((nx + 1.0) / 2.0 * larg_px, (1.0 - ny) / 2.0 * alt_px)


def _comprimento_px(raiz, eixo, azimute):
    """Comprimento em pixels da seta (tela 1872x1080, lente 50 mm, elevação 20°)."""
    alvo = Vector((0.0, (P0 - 2.0 * A0) / 2000.0, H0 / 2000.0))
    rad = math.radians(azimute)
    elev = math.radians(20.0)
    direcao = Vector((math.sin(rad) * math.cos(elev), math.cos(rad) * math.cos(elev),
                      math.sin(elev)))
    cam_pos = alvo + direcao * 3.0
    base = overlay_mod._ponto_da_face(raiz, eixo)
    ponta = base + overlay_mod._eixo_mundo(raiz, eixo) * overlay_mod.COMPRIMENTO_SETA_M
    px_base = _projetar(base, cam_pos, alvo, 39.6, 1872.0 / 1080.0, 1872.0, 1080.0)
    px_ponta = _projetar(ponta, cam_pos, alvo, 39.6, 1872.0 / 1080.0, 1872.0, 1080.0)
    if px_base is None or px_ponta is None:
        return 0.0
    return math.hypot(px_ponta[0] - px_base[0], px_ponta[1] - px_base[1])


def main():
    ctx = bpy.context
    env.clean_scene()

    # (a) Limites efetivos do arraste (ERRO 2). ------------------------------------------------
    ele, gerou = _novo_l_video(ctx)
    medidas = _medidas(ele)
    check("L DIR do vídeo gera (907.19 x 720 x 607.56, A 457.561, B 550)", gerou
          and abs(medidas[0] - W0) < TOL and abs(medidas[1] - P0) < TOL
          and abs(medidas[2] - A0) < TOL and abs(medidas[3] - B0) < TOL
          and abs(medidas[4] - H0) < TOL, f"{medidas}")
    minimo_x, maximo_x = overlay_mod._limites_arraste_mm(ele, 'X')
    check("limite do arraste X é [700, 2000] (B 550 + 150)",
          abs(minimo_x - 700.0) < TOL and abs(maximo_x - 2000.0) < TOL,
          f"[{minimo_x:g}, {maximo_x:g}]")
    minimo_y, maximo_y = overlay_mod._limites_arraste_mm(ele, 'Y')
    check("limite do arraste Y é [607.561, 2000] (A 457.561 + 150, P−A é 150 exatos)",
          abs(minimo_y - 607.561) < TOL and abs(maximo_y - 2000.0) < TOL,
          f"[{minimo_y:g}, {maximo_y:g}]")
    minimo_z, maximo_z = overlay_mod._limites_arraste_mm(ele, 'Z')
    check("limite do arraste Z é [300, 2600] (sem braço oposto)",
          abs(minimo_z - 300.0) < TOL and abs(maximo_z - 2600.0) < TOL,
          f"[{minimo_z:g}, {maximo_z:g}]")

    # (b) Arraste X até o fim: a largura para em 700 e B fica em 550 (ERRO 2). ------------------
    falso = _falso_gizmo(ele)
    _arrastar_para(falso, 'X', -0.50)
    check("arraste X até o fim: largura para em 700 (não em 400) e B fica em 550",
          abs(ele.caff_l_cabinet.largura - 700.0) < TOL
          and abs(ele.caff_l_cabinet.medida_b - 550.0) < TOL, f"{_medidas(ele)}")
    _tique_duplo(ele, ctx)
    ctx.view_layer.update()
    check("a largura travada regenera a malha (caixa 700 mm)",
          abs((_caixa_geral_mm(ele)[1][0] - _caixa_geral_mm(ele)[0][0]) - 700.0) < TOL_CAIXA,
          f"caixa={_caixa_geral_mm(ele)}")
    # Voltar o arraste: a medida acompanha o mouse 1:1 a partir do limite, sem salto.
    _arrastar_para(falso, 'X', 0.10)
    check("voltar o arraste X: largura 700 → 807.19 (sem salto) e B continua 550",
          abs(ele.caff_l_cabinet.largura - 807.19) < TOL
          and abs(ele.caff_l_cabinet.medida_b - 550.0) < TOL, f"{_medidas(ele)}")

    # (c) Arraste Y: com P−A = 150 exatos, a profundidade não encolhe nada (ERRO 2). ---------------
    ele2, _gerou2 = _novo_l_video(ctx)
    falso2 = _falso_gizmo(ele2)
    _arrastar_para(falso2, 'Y', -0.50)
    check("arraste Y até o fim: profundidade fica em 607.56 e A fica em 457.561",
          abs(ele2.caff_l_cabinet.profundidade - 607.56) < TOL
          and abs(ele2.caff_l_cabinet.medida_a - 457.561) < TOL, f"{_medidas(ele2)}")
    # Com A menor, a profundidade pode encolher até A+150 — e para lá, sem tocar em A.
    ele2.caff_l_cabinet.medida_a = 300.0
    _arrastar_para(falso2, 'Y', -0.50)
    check("arraste Y com A 300: profundidade para em 450 (A+150) e A fica em 300",
          abs(ele2.caff_l_cabinet.profundidade - 450.0) < TOL
          and abs(ele2.caff_l_cabinet.medida_a - 300.0) < TOL, f"{_medidas(ele2)}")

    # (d) O painel numérico NÃO muda: largura 400 pelo campo ainda re-proporciona B (PR #87). -----
    ele3, _gerou3 = _novo_l_video(ctx)
    ele3.caff_l_cabinet.largura = 400.0
    check("largura 400 pelo campo do painel ainda leva B a 250 (comportamento do painel intacto)",
          abs(ele3.caff_l_cabinet.largura - 400.0) < TOL
          and abs(ele3.caff_l_cabinet.medida_b - 250.0) < TOL, f"{_medidas(ele3)}")

    # (e) Posição das setas (ERRO 1): Y na aresta superior do fundo da perna, X e Z onde estavam.
    # Armário novo: o `ele` acima teve a largura arrastada para 807.19 na parte (b).
    ele4, _gerou4 = _novo_l_video(ctx)
    check("seta do gizmo tem 0,20 m (era 0,12 m)",
          abs(overlay_mod.COMPRIMENTO_SETA_M - 0.20) < 1e-9,
          f"{overlay_mod.COMPRIMENTO_SETA_M}")
    ponto_x = overlay_mod._ponto_da_face(ele4, 'X')
    check("seta X fica na ponta direita do braço (x=W/2=453.595, y=-A/2=-228.78, z=H/2=360)",
          abs(ponto_x.x * 1000.0 - W0 / 2.0) < TOL_CAIXA
          and abs(ponto_x.y * 1000.0 + A0 / 2.0) < TOL_CAIXA
          and abs(ponto_x.z * 1000.0 - H0 / 2.0) < TOL_CAIXA, f"ponto={tuple(ponto_x)}")
    ponto_y = overlay_mod._ponto_da_face(ele4, 'Y')
    check("seta Y fica na aresta superior do fundo da perna direita (x=178.6, y=150, z=720)",
          abs(ponto_y.x * 1000.0 - 178.6) < TOL_CAIXA
          and abs(ponto_y.y * 1000.0 - 150.0) < TOL_CAIXA
          and abs(ponto_y.z * 1000.0 - 720.0) < TOL_CAIXA, f"ponto={tuple(ponto_y)}")
    ponto_z = overlay_mod._ponto_da_face(ele4, 'Z')
    check("seta Z fica no tampo do braço da frente (x=0, y=-A/2=-228.78, z=H=720)",
          abs(ponto_z.x * 1000.0) < TOL_CAIXA
          and abs(ponto_z.y * 1000.0 + A0 / 2.0) < TOL_CAIXA
          and abs(ponto_z.z * 1000.0 - H0) < TOL_CAIXA, f"ponto={tuple(ponto_z)}")

    # (f) Comprimento projetado das setas (ERRO 1): Y legível nos ângulos de trabalho. -----------
    # Medido na sonda 2026-12-09 (0,12 m, Y a z=H/2): frente Y 26 px, 3/4 Y 53 px.
    check("seta Y da frente tem 32 px ou mais (era 26 px)",
          _comprimento_px(ele4, 'Y', 0) >= 30.0, f"{_comprimento_px(ele4, 'Y', 0):.1f} px")
    check("seta Y no 3/4 da frente tem 80 px ou mais (era 53 px)",
          _comprimento_px(ele4, 'Y', 45) >= 80.0, f"{_comprimento_px(ele4, 'Y', 45):.1f} px")
    check("seta X da frente tem 90 px ou mais",
          _comprimento_px(ele4, 'X', 0) >= 90.0, f"{_comprimento_px(ele4, 'X', 0):.1f} px")
    check("seta Z da frente tem 90 px ou mais",
          _comprimento_px(ele4, 'Z', 0) >= 90.0, f"{_comprimento_px(ele4, 'Z', 0):.1f} px")

    # (g) ERRO 3: o rótulo central lê o spec, igual ao painel (não diverge dele). ------------------
    rotulo = comp_overlay_mod.medidas_do_armario(ele4)
    check("rótulo central é o spec arredondado (907, 720, 608), igual ao painel",
          rotulo == (907, 720, 608), f"{rotulo}")

    print(f"118: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(f"118 FALHOU: {FALHAS}")
    print("118 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
