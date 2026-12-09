"""Origin do armário em L (119): o origin sai do centro da caixa e vai para onde o usuário quiser.

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_119_origem_l.py

Vídeo `.../35/35ec094a14e2de2a255fada04ddf6dfa3ba8429c8ec67ae0ce325fa0a1be2fbd.mp4`
(Blender 5.2.0, aéreo em L 650 x 650 x 607.56, A/B 300): o origin fica no centro da bounding box —
no L, esse centro cai no vão morto, onde não dá para agarrar nem usar como pivô. O "Affect Only
Origins" nativo não resolve: ele compensa as matrizes locais das filhas, mas a regeneração
seguinte reconstrói as filhas no referencial padrão e o armário salta; e o pivô continua no centro
da caixa.

Correção (`armario_v2/ops_origem.py`, `props.py`, `build.py`): o deslocamento do origin fica
guardado no spec (`btm_armario.origem_dx_mm/dy_mm/dz_mm`, em mm, no referencial local da raiz);
definir o origin move a raiz e desloca cada peça de -deslocamento, sem mover a geometria no mundo;
o `gerar` nasce cada peça deslocada de -offset, então o origin sobrevive à regeneração. Ao definir,
o pivô vai para "Active Element" e a raiz fica ativa: escalar/mover o conjunto pivota no origin.

O clique na viewport (modal com raycast + snap) só fecha ao vivo — sem janela, o `invoke` recusa;
o teste cobre os alvos nomeados, a matemática do deslocamento, o snap, a persistência e o pivô.
"""

import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2, live as live_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops_origem as origem_mod  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402

FALHAS = []
TOL = 0.01


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _pecas(raiz):
    return [o for o in raiz.children if o.type == 'MESH']


def _caixa_mundo(raiz):
    """Caixa envolvente de todas as peças em mm no mundo (precisa de `view_layer.update()` antes)."""
    mins, maxs = [1e18] * 3, [-1e18] * 3
    for obj in _pecas(raiz):
        for canto in obj.bound_box:
            mundo = obj.matrix_world @ Vector(canto)
            for i in range(3):
                mins[i] = min(mins[i], mundo[i] * 1000.0)
                maxs[i] = max(maxs[i], mundo[i] * 1000.0)
    return (tuple(mins), tuple(maxs))


def _caixas_iguais(a, b):
    return all(abs(a[0][i] - b[0][i]) < TOL and abs(a[1][i] - b[1][i]) < TOL for i in range(3))


def _tique_duplo(raiz, ctx):
    live_mod.tique(raiz, ctx)
    return live_mod.tique(raiz, ctx)


def _perto(a, b, tol=1e-6):
    """Vectores/locations iguais dentro da precisão float32 do Blender."""
    return all(abs(float(x) - float(y)) < tol for x, y in zip(a, b))


def _offset_mm(raiz):
    armario = raiz.btm_armario
    return (armario.origem_dx_mm, armario.origem_dy_mm, armario.origem_dz_mm)


def main():
    ctx = bpy.context
    env.clean_scene()

    # L do vídeo (650 x 650 x 607.56, A/B 300).
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    ctx.view_layer.update()
    estado = live_mod._estado(ele)
    if estado is not None:
        estado['gerada'] = live_mod.assinatura_spec(ele)
        estado['anterior'] = estado['gerada']
    grupo = ele.caff_l_cabinet
    grupo.largura = 650.0
    grupo.profundidade = 607.56
    grupo.medida_a = 300.0
    grupo.medida_b = 300.0
    grupo.altura = 650.0
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()
    check("L do vídeo gera", gerou)
    ctx.view_layer.objects.active = ele
    ele.select_set(True)
    caixa0 = _caixa_mundo(ele)
    quina_mundo = ele.matrix_world @ Vector((0.025, 0.0, 0.0))  # quina (25, 0) mm no local padrão

    # (a) Estado padrão + alvos puros. -------------------------------------------------------------
    check("o offset do origin começa em zero", _offset_mm(ele) == (0.0, 0.0, 0.0), f"{_offset_mm(ele)}")
    pegada = origem_mod._pegada_local(ele)
    check("a pegada do L DIR tem 6 cantos, com a quina (25, 0) e o canto (-325, -300)",
          len(pegada) == 6 and (25.0, 0.0) in pegada and (-325.0, -300.0) in pegada, f"{pegada}")
    check("o alvo quina interna é (25, 0, 0) mm",
          origem_mod._alvo_local(ele, 'QUINA_INTERNA') == (25.0, 0.0, 0.0),
          f"{origem_mod._alvo_local(ele, 'QUINA_INTERNA')}")
    check("o alvo canto da parede é (325, 307.56, 0) mm",
          _perto(origem_mod._alvo_local(ele, 'CANTO_PAREDE'), (325.0, 307.56, 0.0), TOL),
          f"{origem_mod._alvo_local(ele, 'CANTO_PAREDE')}")
    check("o alvo centro é (0, 0, 0) mm",
          origem_mod._alvo_local(ele, 'CENTRO') == (0.0, 0.0, 0.0), "")
    check("o snap agarra o canto a menos de 50 mm e deixa o ponto longe onde está",
          origem_mod._snap(Vector((0.03, 0.01, 0.0)), origem_mod._pontos_snap_mundo(ele))
          == Vector((0.025, 0.0, 0.0))
          and origem_mod._snap(Vector((0.5, 0.5, 0.0)), origem_mod._pontos_snap_mundo(ele))
          == Vector((0.5, 0.5, 0.0)), "")

    # (b) Quina interna: a raiz vai para a quina e a geometria não se move. -------------------------
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='QUINA_INTERNA')
    ctx.view_layer.update()
    check("definir a quina interna termina FINISHED", resultado == {'FINISHED'}, f"{resultado}")
    check("a raiz vai para a quina (25, 0, 0) mm no mundo",
          _perto(ele.location, quina_mundo),
          f"location={tuple(ele.location)}, quina={tuple(quina_mundo)}")
    check("a geometria não se move ao definir o origin", _caixas_iguais(_caixa_mundo(ele), caixa0),
          f"{_caixa_mundo(ele)} != {caixa0}")
    check("o offset guardado é (25, 0, 0) mm",
          all(abs(a - b) < TOL for a, b in zip(_offset_mm(ele), (25.0, 0.0, 0.0))), f"{_offset_mm(ele)}")
    check("o pivô vai para o elemento ativo (o gizmo senta no origin)",
          ctx.scene.tool_settings.transform_pivot_point == 'ACTIVE_ELEMENT',
          f"{ctx.scene.tool_settings.transform_pivot_point}")
    check("a raiz fica ativa depois de definir o origin",
          ctx.view_layer.objects.active is ele, "")

    # (c) Escalar o conjunto pivota no origin: o ponto do origin fica parado. ------------------------
    ele.scale = (2.0, 1.0, 1.0)
    ctx.view_layer.update()
    caixa_escalada = _caixa_mundo(ele)
    check("escalar x2 não move o origin",
          _perto(ele.location, quina_mundo),
          f"location={tuple(ele.location)}")
    check("escalar x2 dobra a largura em torno do origin",
          abs((caixa_escalada[1][0] - caixa_escalada[0][0]) - 2.0 * (caixa0[1][0] - caixa0[0][0])) < TOL
          and abs((caixa_escalada[0][0] - quina_mundo.x * 1000.0)
                  - 2.0 * (caixa0[0][0] - quina_mundo.x * 1000.0)) < TOL,
          f"{caixa_escalada}")
    check("escalar x2 não muda a profundidade",
          abs((caixa_escalada[1][1] - caixa_escalada[0][1]) - (caixa0[1][1] - caixa0[0][1])) < TOL,
          f"{caixa_escalada}")
    ele.scale = (1.0, 1.0, 1.0)
    ctx.view_layer.update()

    # (d) Regenerar não devolve o origin para o centro (ida e volta de largura). ---------------------
    grupo.largura = 700.0
    _tique_duplo(ele, ctx)
    ctx.view_layer.update()
    grupo.largura = 650.0
    _tique_duplo(ele, ctx)
    ctx.view_layer.update()
    check("depois da regeneração a geometria volta igual",
          _caixas_iguais(_caixa_mundo(ele), caixa0), f"{_caixa_mundo(ele)} != {caixa0}")
    check("depois da regeneração o origin continua na quina",
          _perto(ele.location, quina_mundo),
          f"location={tuple(ele.location)}")
    check("depois da regeneração o offset continua (25, 0, 0) mm",
          all(abs(a - b) < TOL for a, b in zip(_offset_mm(ele), (25.0, 0.0, 0.0))), f"{_offset_mm(ele)}")

    # (e) Redefinir volta ao centro, sem mover a geometria. ------------------------------------------
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='CENTRO')
    ctx.view_layer.update()
    check("redefinir termina FINISHED e zera o offset",
          resultado == {'FINISHED'} and _offset_mm(ele) == (0.0, 0.0, 0.0),
          f"{resultado} {_offset_mm(ele)}")
    check("redefinir volta a raiz para (0, 0, 0) sem mover a geometria",
          _perto(ele.location, (0.0, 0.0, 0.0)) and _caixas_iguais(_caixa_mundo(ele), caixa0),
          f"location={tuple(ele.location)}")

    # (f) Cursor 3D. ----------------------------------------------------------------------------------
    ctx.scene.cursor.location = (0.5, -0.2, 1.0)
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='CURSOR_3D')
    ctx.view_layer.update()
    check("definir no Cursor 3D põe a raiz no cursor sem mover a geometria",
          resultado == {'FINISHED'}
          and _perto(ele.location, (0.5, -0.2, 1.0))
          and _caixas_iguais(_caixa_mundo(ele), caixa0),
          f"{resultado} location={tuple(ele.location)}")

    # (g) Seleção por componente ligada, com uma peça ativa: resolve a raiz da peça. ------------------
    ctx.scene.btm_component_select = True
    lateral = next(o for o in _pecas(ele) if o.name.startswith("Lateral"))
    ctx.view_layer.objects.active = lateral
    lateral.select_set(True)
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='QUINA_INTERNA')
    ctx.view_layer.update()
    check("com seleção por componente, definir pela peça ativa funciona e volta à quina",
          resultado == {'FINISHED'}
          and _perto(ele.location, quina_mundo)
          and _caixas_iguais(_caixa_mundo(ele), caixa0),
          f"{resultado} location={tuple(ele.location)}")
    # Idempotência: definir a quina de novo, já estando nela, não move nada.
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='QUINA_INTERNA')
    ctx.view_layer.update()
    check("definir a quina duas vezes não move nada (idempotente)",
          resultado == {'FINISHED'}
          and _perto(ele.location, quina_mundo)
          and _caixas_iguais(_caixa_mundo(ele), caixa0),
          f"{resultado} location={tuple(ele.location)}")

    # (h) Menu do objeto, clique sem viewport e alvo inválido. ----------------------------------------
    info = menu_mod.conteudo_menu(ele)
    acoes = {acao[0]: acao[1] for acao in info['acoes']}
    check("o menu do L tem Definir origem",
          acoes.get('ORIGEM') == 'caffmob.origem_definir', f"{info['acoes']}")
    ctx.view_layer.objects.active = ele
    resultado = bpy.ops.caffmob.origem_definir('INVOKE_DEFAULT', alvo='CLIQUE')
    check("o clique sem viewport é CANCELLED (só fecha ao vivo)",
          resultado == {'CANCELLED'}, f"{resultado}")
    resultado = bpy.ops.caffmob.origem_definir('EXEC_DEFAULT', alvo='CLIQUE')
    check("executar o clique sem clicar é CANCELLED", resultado == {'CANCELLED'}, f"{resultado}")

    print(f"119: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(f"119 FALHOU: {FALHAS}")
    print("119 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
