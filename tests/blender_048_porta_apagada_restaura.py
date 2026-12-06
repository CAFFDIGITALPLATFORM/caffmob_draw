"""Folha apagada no editor volta quando a porta é ligada de novo com mais folhas (bug 048).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_048_porta_apagada_restaura.py

Sequência do Leonardo: no editor ele apagou uma porta; depois "porta off" (sumiu); depois DUAS
folhas + "porta on" — só a folha NOVA aparece, a ANTIGA não volta.

Causa-raiz: o uid da peça é posicional (`raiz/PAPEL/índice`, `build.gerar`); apagar a folha grava
`ajuste.removida` nesse uid e, com porta off, não há folhas; ao ligar com 2 folhas o Gerar recria a
"Porta 1" com o MESMO uid e a apaga na hora (`build.py`, `if ajuste.removida`). O caminho de
restauração do sync só limpa `removida` quando a peça EXISTE na cena — ela nunca existe depois do
Gerar apagá-la. A correção (`ops.restaurar_portas_apagadas`, chamada por `gerar_armario`) limpa
`removida` das folhas quando a ação explícita muda a porta (ligar `porta_ativa` ou mudar
`porta_folhas`) desde a última geração — e só então. Sem mudança na porta, apagar e gerar mantém a
folha apagada (exclusão externa adotada como remoção, commit 1ee0d56).

O ensaio FALHA no código antigo (prove com `git stash`): a folha antiga não volta.
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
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
    if not ops_window.BTM_OT_ArmarioV2WindowDuplicar.is_registered:
        ops_window.register()
    if not ops.BTM_OT_ArmarioV2InserirPrateleira.is_registered:
        ops.register()


def montar_armario():
    """Armário com 1 folha de porta, gerado, com sessão do editor aberta nele."""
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
    armario.porta_ativa = True
    armario.porta_folhas = 1
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check("armário gerado", gerou, "; ".join(avisos))
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    return raiz, sessao


def folhas(raiz):
    """Objetos-folha de porta (papel PORTA) na cena, por nome."""
    return sorted(filho.name for filho in raiz.children
                  if getattr(filho, "btm_armario_parte", None) is not None
                  and filho.btm_armario_parte.papel == "PORTA")


def apagar_folha_no_editor(raiz, sessao, nome):
    """Apaga a folha pelo caminho do editor (lote APAGAR) e gera de novo."""
    folha = next((f for f in raiz.children if f.name == nome), None)
    check("folha a apagar existe", folha is not None, nome)
    if folha is None:
        return
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    folha.select_set(True)
    bpy.context.view_layer.objects.active = folha
    window.aplicar_lote(raiz, sessao, "APAGAR")
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("gerou depois de apagar", gerou)


def main():
    env.clean_scene()
    raiz, sessao = montar_armario()
    check("1 folha depois de gerar", folhas(raiz) == ["Porta 1"], str(folhas(raiz)))

    # Sequência do Leonardo: apaga a folha no editor, porta off, 2 folhas + porta on.
    apagar_folha_no_editor(raiz, sessao, "Porta 1")
    check("folha apagada some da cena", folhas(raiz) == [], str(folhas(raiz)))
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.papel == "PORTA"), None)
    check("apagar gravou ajuste.removida", ajuste is not None and ajuste.removida)

    # Apagar sem mudar a porta continua apagado (1ee0d56): gerar de novo não traz a folha de volta.
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("sem mudar a porta, gerar mantém apagado", gerou and folhas(raiz) == [], str(folhas(raiz)))

    raiz.btm_armario.porta_ativa = False
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("porta off some com as folhas", gerou and folhas(raiz) == [], str(folhas(raiz)))
    raiz.btm_armario.porta_folhas = 2
    raiz.btm_armario.porta_ativa = True
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("2 folhas + porta on: as 2 folhas voltam", gerou and folhas(raiz) == ["Porta 1", "Porta 2"],
          str(folhas(raiz)))

    # Ligar a porta sozinha também restaura: apaga a Porta 1, desliga e liga (1 folha).
    apagar_folha_no_editor(raiz, sessao, "Porta 1")
    check("segunda exclusão: só a Porta 2 fica", folhas(raiz) == ["Porta 2"], str(folhas(raiz)))
    raiz.btm_armario.porta_ativa = False
    ops.gerar_armario(raiz, bpy.context)
    raiz.btm_armario.porta_ativa = True
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("ligar a porta restaura a folha apagada", gerou and folhas(raiz) == ["Porta 1", "Porta 2"],
          str(folhas(raiz)))

    # Cancelar continua revertendo: apaga, muda as folhas, cancela — volta o estado da abertura.
    apagar_folha_no_editor(raiz, sessao, "Porta 1")
    raiz.btm_armario.porta_folhas = 1
    ops.gerar_armario(raiz, bpy.context)
    check("mudar folhas restaura (1 folha)", folhas(raiz) == ["Porta 1"], str(folhas(raiz)))
    raiz.btm_armario.snapshot = ops.snapshot_de(raiz)
    apagar_folha_no_editor(raiz, sessao, "Porta 1")
    raiz.btm_armario.porta_folhas = 2
    ops.gerar_armario(raiz, bpy.context)
    check("antes do Cancelar: 2 folhas", folhas(raiz) == ["Porta 1", "Porta 2"], str(folhas(raiz)))
    ops.aplicar_snapshot(raiz, raiz.btm_armario.snapshot)
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check("Cancelar volta ao estado do instantâneo (1 folha)", gerou and folhas(raiz) == ["Porta 1"],
          str(folhas(raiz)))

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("blender_048: tudo OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
