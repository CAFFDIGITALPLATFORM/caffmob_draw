"""Duplicar a prateleira fora do editor: a cópia nasce junto à original (bug 050).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_050_duplicata_prateleira.py

Sequência do Leonardo: armário com DUAS prateleiras; ele duplicou uma MANUALMENTE fora do
editor (na vista 3D, duplicando o objeto); ao abrir o editor, ele mostra TRÊS — "as duas + uma
mais em cima". A contagem 3 está certa (2 + 1 duplicada); o defeito é ONDE a terceira aparece.

Causa-raiz: a cópia nasce no lugar (delta ~ 0) e `_adotar_edicoes_externas` caía em
`vaos.duplicar` sem distância — o meio do maior vão livre (642,5 mm, acima da prateleira de
cima). O gesto Duplicar do próprio editor nasce junto à original (`distancia=0.0`); a adoção
agora faz o mesmo, com a folga mínima (20 mm), e recusa com aviso quando não há lugar junto à
original (17766b7) em vez de teleportar a cópia para o topo.

O ensaio FALHA no código antigo (prove com `git stash`): a terceira nasce em 642,5 mm.
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.armario_v2 import window  # noqa: E402
from caffmob_draw.selection import component_props  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def registrar_propriedades():
    if not hasattr(bpy.types.Object, "btm_armario"):
        props_mod.register()
    if not hasattr(bpy.types.Scene, "btm_component_select"):
        component_props.register()


def montar_armario(divisoes):
    """Armário 600 x 800 x 150 com as divisórias pedidas, gerado, com sessão aberta nele."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.btm_component_select = True
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 600.0
    armario.altura = 800.0
    armario.profundidade = 150.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0
    ops.gravar_divisoes(armario, list(divisoes))
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check("armário gerado", gerou, "; ".join(avisos))
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    return raiz, sessao


def posicoes(raiz):
    return sorted(d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario))


def caixas_prateleiras(raiz):
    """(z0, z1) das prateleiras no preview, em mm."""
    _spec, pecas = preview_mod.estado_da_raiz(raiz)
    return sorted((round(p['box'][0][2], 1), round(p['box'][1][2], 1)) for p in pecas
                  if p['papel'] == 'PRATELEIRA')


def duplicar_na_vista(raiz, nome, deslocamento_z=0.0):
    """Duplica o objeto na vista 3D (Shift+D): cópia com os mesmos dados, no lugar ou deslocada."""
    original = next(f for f in raiz.children if f.name == nome)
    copia = original.copy()
    copia.data = original.data.copy()
    raiz.users_collection[0].objects.link(copia)
    copia.parent = raiz
    copia.location = original.location.copy()
    copia.location.z += deslocamento_z
    return copia


def main():
    env.clean_scene()
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]
    raiz, sessao = montar_armario(divisoes)
    check("2 prateleiras antes", posicoes(raiz) == [250.0, 500.0], str(posicoes(raiz)))

    # Sequência do Leonardo: duplica a prat-1 no lugar, abre o editor (sincroniza).
    duplicar_na_vista(raiz, 'Prateleira')
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("sync adota 1 duplicata", mudou and info.get('duplicatas_adotadas') == 1, str(info))
    check("a terceira nasce junto à original (285 mm), não no topo (642,5 mm)",
          posicoes(raiz) == [250.0, 285.0, 500.0], str(posicoes(raiz)))
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("gerou com 3 prateleiras", gerou
          and caixas_prateleiras(raiz) == [(265.0, 280.0), (300.0, 315.0), (515.0, 530.0)],
          str(caixas_prateleiras(raiz)))

    # A cópia movida para um lugar livre é adotada onde ela está (comportamento antigo mantido).
    duplicar_na_vista(raiz, 'Prateleira', deslocamento_z=0.1)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("cópia movida +100 mm é adotada em 350 mm",
          mudou and posicoes(raiz) == [250.0, 285.0, 350.0, 500.0], str(posicoes(raiz)))

    # Sem lugar junto à original, a cópia é recusada com aviso (17766b7) — não teleporta para o topo.
    divisoes_cheias = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 50.0, vaos.MOVEL, 15.0),
                       vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 150.0, vaos.MOVEL, 15.0)]
    raiz, sessao = montar_armario(divisoes_cheias)
    copia = duplicar_na_vista(raiz, 'Prateleira')
    mudou, info = window.sincronizar(sessao, forcar=True)
    check("sem lugar junto à original, a cópia é recusada",
          posicoes(raiz) == [50.0, 150.0]
          and info.get('duplicatas_descartadas_nomes') == [copia.name],
          f"{posicoes(raiz)} {info}")

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("blender_050: tudo OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
