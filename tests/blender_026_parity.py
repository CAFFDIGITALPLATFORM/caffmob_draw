"""Ensaios dirigidos da paridade 026 no Blender, sem GUI e sem `--background`.

    blender --factory-startup --enable-event-simulate --python-exit-code 1 --python tests/blender_026_parity.py

Prova por execução: export JSON/cutlist, vista, tema, Apenas Laterais, medida, duplicata que sobrevive ao Gerar,
menu de contexto e o caminho modal do arraste (press → move → release) por hook, sem depender de screenshot.
"""

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))
import _blender_env  # noqa: F401,E402

from caffmob_draw.armario_v2 import build, ops_window, panel_window, validar, window  # noqa: E402

FAILURES = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FAILURES.append(nome)


def pecas(root):
    return [filho for filho in root.children if getattr(filho, 'btm_armario_parte', None) is not None]


def selecionar(obj):
    for outro in bpy.context.selected_objects:
        outro.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def run():
    _blender_env.clean_scene()
    scene = bpy.context.scene
    scene.btm_armario_contrato.configurado = True
    root = build.criar_raiz(scene)
    selecionar(root)
    bpy.ops.caffmob.armario_v2_montar_caixa()
    s = window.JanelaSessao()
    s.armario_root = root
    window.iniciar_sessao(s)
    check("Montar Caixa antes da 026", len(pecas(root)) >= 5, len(pecas(root)))

    # Export JSON + cutlist -----------------------------------------------------------------------------------------
    # O operador tem dois esquemas: V2 (padrão, estado do editor) e V1 (spec + cutlist). A seção C02/C08 prova o
    # caminho V1, então o esquema é passado explicitamente — sem ele o padrão V2 não tem `pecas`/`cutlist`
    # (KeyError: 'cutlist' no C08) e o teste quebra desde a criação (2e435c1), sem que o módulo esteja errado.
    caminho = os.path.join(tempfile.gettempdir(), "caffmob_armario_026.json")
    resultado = bpy.ops.caffmob.armario_v2_window_export_json('EXEC_DEFAULT', filepath=caminho, esquema='V1')
    with open(caminho, encoding='utf-8') as arquivo:
        dados = json.load(arquivo)
    check("C02 export JSON grava o arquivo", resultado == {'FINISHED'} and os.path.exists(caminho), str(resultado))
    check("C02 payload tem peças e cutlist", dados.get("schema") == "caffmob.armario.v1"
          and dados.get("pecas") and dados.get("cutlist"), list(dados))
    check("C08 cutlist cobre as peças geradas", sum(g["quantidade"] for g in dados["cutlist"]) == len(dados["pecas"]))
    os.unlink(caminho)

    # O padrão (sem esquema) continua sendo o V2 — travado aqui para ninguém trocar o default sem ver.
    caminho_v2 = os.path.join(tempfile.gettempdir(), "caffmob_armario_026_v2.json")
    resultado_v2 = bpy.ops.caffmob.armario_v2_window_export_json('EXEC_DEFAULT', filepath=caminho_v2)
    with open(caminho_v2, encoding='utf-8') as arquivo:
        dados_v2 = json.load(arquivo)
    check("C02 export padrão é V2 (caff_mob_armario_v2)", resultado_v2 == {'FINISHED'}
          and dados_v2.get("schema") == "caff_mob_armario_v2" and dados_v2.get("dimensions_mm"),
          dados_v2.get("schema"))
    os.unlink(caminho_v2)

    # Botão "Exportar cutlist JSON" do painel de peças: o rótulo promete cutlist, então o botão já nasce com V1.
    class LayoutPecas:
        def __init__(self):
            self.operadores = []

        def label(self, **_kw):
            pass

        def operator(self, idname, **_kw):
            op = SimpleNamespace(idname=idname)
            self.operadores.append(op)
            return op

        def column(self, **_kw):
            return self

    lay_pecas = LayoutPecas()
    panel_window.BTM_PT_ArmarioV2WindowPecas.draw(SimpleNamespace(layout=lay_pecas), bpy.context)
    export_op = next((o for o in lay_pecas.operadores
                      if o.idname == "caffmob.armario_v2_window_export_json"), None)
    check("C02 botão Exportar cutlist JSON usa o esquema V1", export_op is not None
          and getattr(export_op, 'esquema', None) == 'V1',
          None if export_op is None else getattr(export_op, 'esquema', None))

    # Vista / tema --------------------------------------------------------------------------------------------------
    bpy.ops.caffmob.armario_v2_window_vista(vista='LATERAL')
    check("C01 vista lateral", s.vista == 'LATERAL', s.vista)
    bpy.ops.caffmob.armario_v2_window_vista(vista='FRONTAL')
    check("C01 vista frontal", s.vista == 'FRONTAL', s.vista)
    bpy.ops.caffmob.armario_v2_window_tema()
    check("C10 tema alterna para Dark", s.tema == 'DARK', s.tema)
    bpy.ops.caffmob.armario_v2_window_tema()
    check("C10 tema volta para Light", s.tema == 'LIGHT', s.tema)

    # Duplicata manual + Gerar --------------------------------------------------------------------------------------
    # O alvo é uma lateral: a primeira peça (Base inferior) ocupa toda a largura e o Duplicar recusa por falta de
    # lugar ao lado (BUG-20261204-CHOC, 839eb27) — o teste nasceu antes dessa recusa e nunca chegou a rodar o C05.
    alvo = next(o for o in pecas(root) if o.btm_armario_parte.papel == 'LATERAL')
    window.definir_selecao(s, [{"nome": alvo.name, "vista": "FRONTAL"}])
    antes = len(pecas(root))
    bpy.ops.caffmob.armario_v2_window_duplicar()
    check("C05 duplicar cria a cópia", len(pecas(root)) == antes + 1, f"{antes} -> {len(pecas(root))}")
    check("C05 duplicata fica gravada", any(a.duplicada for a in root.btm_armario.ajustes))
    bpy.ops.caffmob.armario_v2_gerar()
    nomes = {o.name for o in pecas(root)}
    check("C05 Gerar preserva a duplicata", any("(cópia)" in n for n in nomes), sorted(nomes)[:4])

    # Popover de medida ---------------------------------------------------------------------------------------------
    bpy.ops.caffmob.armario_v2_window_medida('EXEC_DEFAULT', medida=800.0, eixo='LARGURA')
    check("C06 medida altera a largura e regenera", abs(root.btm_armario.largura - 800.0) < 1e-6,
          root.btm_armario.largura)

    # Apenas Laterais -----------------------------------------------------------------------------------------------
    bpy.ops.caffmob.armario_v2_window_apenas_laterais(criar=True)
    a = root.btm_armario
    check("C09 Apenas Laterais liga as duas laterais e desliga base/fundo",
          a.lateral_esq_ativa and a.lateral_dir_ativa and not a.base_inf_ativa and not a.base_sup_ativa
          and not a.fundo_ativo)
    check("C09 preview filtra para laterais", s.apenas_laterais is True)
    papeis = {p.btm_armario_parte.papel for p in pecas(root)
              if p.btm_armario_parte.ferragem == 'NENHUMA'}
    check("C09 geração só tem laterais", papeis == {'LATERAL'}, papeis)

    # Menu de contexto ----------------------------------------------------------------------------------------------
    class Layout:
        def __init__(self):
            self.itens = []

        def label(self, **_kw):
            pass

        def separator(self):
            pass

        def operator(self, idname, **_kw):
            self.itens.append(idname)
            return SimpleNamespace(acao=None)

    lay = Layout()
    ops_window.BTM_MT_ArmarioV2WindowContext.draw(SimpleNamespace(layout=lay), bpy.context)
    ids = [i for i in lay.itens]
    # P7: o menu reflete o tipo da peça — a lateral (peça da carcaça) não leva as ações de divisória nem
    # a medida do armário (ação do armário, não da peça): só Duplicar/Espelhar/Apagar.
    check("C05 menu da lateral traz só duplicar/espelhar/apagar",
          ids == ['caffmob.armario_v2_window_duplicar', 'caffmob.armario_v2_window_lote',
                  'caffmob.armario_v2_window_lote'], ids)

    # Arraste pelo caminho modal ------------------------------------------------------------------------------------
    window.definir_selecao(s, [{"nome": pecas(root)[0].name, "vista": "FRONTAL"}])
    obj = pecas(root)[0]
    s.escala_frontal = 100.0                     # 100 px por mm
    original_ativa = window.janela_ativa
    original_selecionar = window.selecionar_no_ponto
    original_area = window._area_da_sessao
    window.janela_ativa = lambda _ctx, _s: True
    window.selecionar_no_ponto = lambda _ctx, _s, *_a, **_k: {"nome": obj.name, "vista": "FRONTAL"}
    window._area_da_sessao = lambda: (None, None, None)
    try:
        # O modal falso espelha o estado de classe do operador (_drag/_pan/_tab_pronta/_timer); sem eles o modal
        # quebra ao ler o atributo que o invoke real zeraria.
        modal = SimpleNamespace(_drag=None, _pan=None, _tab_pronta=False, _timer=None)
        # O evento real do Blender sempre traz os modificadores; o modal lê `event.alt` (seleção por componente).
        ev = SimpleNamespace(type='LEFTMOUSE', value='PRESS', mouse_x=100, mouse_y=100, shift=False, ctrl=False,
                              alt=False)
        ops_window.BTM_OT_ArmarioV2WindowModal.modal(modal, bpy.context, ev)
        ev = SimpleNamespace(type='MOUSEMOVE', value='NOTHING', mouse_x=120, mouse_y=110, shift=False, ctrl=False,
                              alt=False)
        ops_window.BTM_OT_ArmarioV2WindowModal.modal(modal, bpy.context, ev)
        moveu = obj.location.x
        ev = SimpleNamespace(type='LEFTMOUSE', value='RELEASE', mouse_x=120, mouse_y=110, shift=False, ctrl=False,
                              alt=False)
        ops_window.BTM_OT_ArmarioV2WindowModal.modal(modal, bpy.context, ev)
        ajuste = next((x for x in root.btm_armario.ajustes if x.nome == obj.name), None)
        check("C07 modal arrasta a peça", abs(moveu) > 1e-9, moveu)
        check("C07 modal grava dx/dz", ajuste is not None and abs(ajuste.dx) > 1e-9 and abs(ajuste.dz) > 1e-9,
              None if ajuste is None else (ajuste.dx, ajuste.dz))
    finally:
        window.janela_ativa = original_ativa
        window.selecionar_no_ponto = original_selecionar
        window._area_da_sessao = original_area

    # Ferramentas restantes existem e o painel lateral troca ---------------------------------------------------------
    check("C01 abrir/fechar tudo registrado", hasattr(bpy.ops.caffmob, 'armario_v2_window_abrir_tudo'))
    check("C01 painel lateral registrado", hasattr(bpy.ops.caffmob, 'armario_v2_window_painel'))
    check("C03 titlebar tem export/tema", hasattr(bpy.ops.caffmob, 'armario_v2_window_export_json')
          and hasattr(bpy.ops.caffmob, 'armario_v2_window_tema'))
    spec, itens = validar.pecas_da_raiz(root)
    check("C08 lista de peças/cutlist", spec is not None and itens, len(itens))


try:
    run()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")
finally:
    print(f"blender_026_parity: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
    os._exit(1 if FAILURES else 0)
