"""079: Regressão de "Substituir pelo selecionado" em armário v2 (bug do Leonardo, 2026-12-04).

Antes da correção, selecionar um armário v2 e clicar em "Substituir pelo selecionado" era recusado
("não é uma porta, janela ou móvel substituível"), porque o resolvedor não reconhecia a raiz v2; e a
troca reto -> canto inicializava o segundo braço com a largura padrão (800 mm). Agora a largura (e o
segundo braço do canto) vêm do que está na cena: reto -> canto L usa a largura do armário (920 mm),
canto reto usa o vão cego do modelo (350 mm), e canto -> reto zera o segundo braço.

Decisão 10 (Leonardo, 2026-12-05): reto estreito -> canto L ajusta sozinho em vez de recusar — a segunda
perna vira a do modelo (900 mm) quando cabe, senão profundidade + largura — com aviso de 5 segundos.

Vizinho da decisão 10: reto estreito -> canto reto (CR) ajusta sozinho em vez de recusar — o vão cego
vira `largura - 300 mm` (zona aberta de 300 mm, a largura do armário de 1 porta mais estreito do
catálogo), com aviso de 5 segundos; sem ajuste possível (largura <= 300 mm) a recusa fica.
"""

import os
import sys
import tempfile
from pathlib import Path

import bpy

sys.stdout.reconfigure(line_buffering=True)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_TMP_STANDARDS = tempfile.TemporaryDirectory()
os.environ.setdefault("CAFFMOB_DRAW_STANDARDS_DB", os.path.join(_TMP_STANDARDS.name, "padroes.sqlite3"))

import caffmob_draw as addon  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import ops_replace  # noqa: E402
from caffmob_draw.ui import save_feedback  # noqa: E402

addon.register()
addon.load_file_post(None)

FALHAS = []


def check(nome, condicao, detalhe=""):
    print(("OK  " if condicao else "FALHA ") + nome + ("" if condicao else " :: " + str(detalhe)), flush=True)
    if not condicao:
        FALHAS.append(nome)


def _selecionar_unico(obj):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    if obj is not None:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _largura_x_mm(obj):
    xs = [c[0] for c in obj.bound_box]
    return (max(xs) - min(xs)) * 1000.0


# Armário v2 fora do padrão: 920 × 870 × 560 mm
raiz, gerou, _avisos = galeria_v2.inserir(
    bpy.context, "balcao_1p", linha="COZ", largura=920.0, altura=870.0, profundidade=560.0)
check("insere armário v2 920 mm", raiz is not None and gerou, str(gerou))
check("spec v2 com 920 mm", abs(raiz.btm_armario.largura - 920.0) < 1e-6, raiz.btm_armario.largura)
posicao = tuple(raiz.location)

# 1. Balcão 1P -> Gaveteiro 4G: troca e mantém 920 × 870 × 560 mm, sem sair do lugar
_selecionar_unico(raiz)
res = bpy.ops.caffmob.library_replace_selected(model_id="gaveteiro_4g")
check("substituir v2 por gaveteiro executa", res == {"FINISHED"}, str(res))
check("v2 continua raiz v2", bool(raiz.get("btm_armario_v2_root")))
check("v2 mantém a largura da cena", abs(raiz.btm_armario.largura - 920.0) < 1e-6, raiz.btm_armario.largura)
check("v2 mantém a altura da cena", abs(raiz.btm_armario.altura - 870.0) < 1e-6, raiz.btm_armario.altura)
check("v2 mantém a profundidade da cena",
      abs(raiz.btm_armario.profundidade - 560.0) < 1e-6, raiz.btm_armario.profundidade)
check("v2 não sai do lugar", tuple(raiz.location) == posicao, raiz.location)
check("v2 vira gaveteiro", raiz.get("btm_model_id") == "gaveteiro_4g", raiz.get("btm_model_id"))

# 2. Gaveteiro (reto) -> Canto L: segundo braço com a largura da cena (920 mm), não com o padrão
_selecionar_unico(raiz)
res = bpy.ops.caffmob.library_replace_selected(model_id="canto_l_balcao")
check("substituir v2 por canto L executa", res == {"FINISHED"}, str(res))
check("v2 vira canto L", raiz.btm_armario.corner_kind == "L", raiz.btm_armario.corner_kind)
check("v2 mantém a largura no canto L", abs(raiz.btm_armario.largura - 920.0) < 1e-6,
      raiz.btm_armario.largura)
check("segundo braço usa a largura da cena",
      abs(float(raiz.btm_armario.right_width_mm or 0.0) - 920.0) < 1e-4, raiz.btm_armario.right_width_mm)

# 3. Canto L -> Canto reto: segundo braço é o vão cego do modelo (350 mm), largura mantida
_selecionar_unico(raiz)
res = bpy.ops.caffmob.library_replace_selected(model_id="canto_cr_esq_950")
check("substituir v2 por canto reto executa", res == {"FINISHED"}, str(res))
check("v2 vira canto reto", raiz.btm_armario.corner_kind == "CR", raiz.btm_armario.corner_kind)
check("vão cego usa o do modelo", abs(float(raiz.btm_armario.right_width_mm or 0.0) - 350.0) < 1e-4,
      raiz.btm_armario.right_width_mm)
check("v2 mantém a largura no canto reto", abs(raiz.btm_armario.largura - 920.0) < 1e-6,
      raiz.btm_armario.largura)

# 4. Canto reto -> Balcão 2P reto: zera o segundo braço e mantém a largura
_selecionar_unico(raiz)
res = bpy.ops.caffmob.library_replace_selected(model_id="balcao_2p")
check("substituir v2 por balcão reto executa", res == {"FINISHED"}, str(res))
check("v2 volta a reto", raiz.btm_armario.corner_kind == "NONE", raiz.btm_armario.corner_kind)
check("segundo braço zerado", abs(float(raiz.btm_armario.right_width_mm or 0.0)) < 1e-4,
      raiz.btm_armario.right_width_mm)
check("v2 mantém a largura no reto", abs(raiz.btm_armario.largura - 920.0) < 1e-6, raiz.btm_armario.largura)

# 5. Clicar numa peça filha (prateleira/lateral) resolve a raiz e substitui do mesmo jeito
filha = next((o for o in raiz.children if o.type == "MESH"), None)
check("armário v2 tem peça filha", filha is not None)
if filha is not None:
    _selecionar_unico(filha)
    res = bpy.ops.caffmob.library_replace_selected(model_id="gaveteiro_4g")
    check("substituir pela peça filha executa", res == {"FINISHED"}, str(res))
    check("largura mantida pela peça filha", abs(raiz.btm_armario.largura - 920.0) < 1e-6,
          raiz.btm_armario.largura)

# 6. Decisão 10: reto estreito 400 × 560 -> canto L ajusta sozinho (não recusa): a segunda perna vira a do
# modelo (900 mm, que cabe) e o aviso de 5 s é armado na barra de status.
raiz2, gerou2, _avisos2 = galeria_v2.inserir(
    bpy.context, "balcao_1p", linha="COZ", largura=400.0, altura=870.0, profundidade=560.0)
check("insere reto estreito 400 mm", raiz2 is not None and gerou2, str(gerou2))
_selecionar_unico(raiz2)
res = bpy.ops.caffmob.library_replace_selected(model_id="canto_l_balcao")
check("substituir reto estreito por canto L executa", res == {"FINISHED"}, str(res))
check("reto estreito vira canto L", raiz2.btm_armario.corner_kind == "L",
      raiz2.btm_armario.corner_kind)
check("reto estreito mantém a largura", abs(raiz2.btm_armario.largura - 400.0) < 1e-6,
      raiz2.btm_armario.largura)
check("reto estreito mantém a profundidade", abs(raiz2.btm_armario.profundidade - 560.0) < 1e-6,
      raiz2.btm_armario.profundidade)
check("segunda perna ajustada para a do modelo",
      abs(float(raiz2.btm_armario.right_width_mm or 0.0) - 900.0) < 1e-4,
      raiz2.btm_armario.right_width_mm)
check("aviso de 5 segundos", ops_replace.AVISO_AJUSTE_SEGUNDOS == 5.0,
      ops_replace.AVISO_AJUSTE_SEGUNDOS)
check("limpeza do aviso armada no timer",
      bpy.app.timers.is_registered(save_feedback._clear))

# 7. Nem a perna do modelo cabe (profundidade 1000 > 900): profundidade + largura (1400 mm).
raiz3, gerou3, _avisos3 = galeria_v2.inserir(
    bpy.context, "balcao_1p", linha="COZ", largura=400.0, altura=870.0, profundidade=1000.0)
check("insere reto estreito fundo 1000 mm", raiz3 is not None and gerou3, str(gerou3))
_selecionar_unico(raiz3)
res = bpy.ops.caffmob.library_replace_selected(model_id="canto_l_balcao")
check("substituir reto fundo por canto L executa", res == {"FINISHED"}, str(res))
check("reto fundo vira canto L", raiz3.btm_armario.corner_kind == "L",
      raiz3.btm_armario.corner_kind)
check("segunda perna ajustada para profundidade + largura",
      abs(float(raiz3.btm_armario.right_width_mm or 0.0) - 1400.0) < 1e-4,
      raiz3.btm_armario.right_width_mm)

# 8. Vizinho da decisão 10: reto estreito 340 × 560 -> canto reto ajusta sozinho (não recusa): o vão
# cego vira 40 mm (zona aberta de 300 mm, a largura do armário de 1 porta mais estreito do catálogo) e
# o aviso de 5 s é armado na barra de status. A folha é uma porta de verdade (270 mm).
raiz4, gerou4, _avisos4 = galeria_v2.inserir(
    bpy.context, "balcao_1p", linha="COZ", largura=340.0, altura=870.0, profundidade=560.0)
check("insere reto estreito 340 mm", raiz4 is not None and gerou4, str(gerou4))
_selecionar_unico(raiz4)
res = bpy.ops.caffmob.library_replace_selected(model_id="canto_cr_esq_950")
check("substituir reto estreito por canto reto executa", res == {"FINISHED"}, str(res))
check("reto estreito vira canto reto", raiz4.btm_armario.corner_kind == "CR",
      raiz4.btm_armario.corner_kind)
check("reto estreito mantém a largura", abs(raiz4.btm_armario.largura - 340.0) < 1e-6,
      raiz4.btm_armario.largura)
check("vão cego ajustado para 40 mm",
      abs(float(raiz4.btm_armario.right_width_mm or 0.0) - 40.0) < 1e-4,
      raiz4.btm_armario.right_width_mm)
check("limpeza do aviso armada no timer",
      bpy.app.timers.is_registered(save_feedback._clear))
porta1 = next((o for o in raiz4.children_recursive if o.type == "MESH"
               and o.name.startswith("Porta 1")), None)
check("folha da porta existe", porta1 is not None)
if porta1 is not None:
    check("folha é uma porta de verdade (270 mm)",
          abs(_largura_x_mm(porta1) - 270.0) < 0.5, _largura_x_mm(porta1))
cega = next((o for o in raiz4.children_recursive if o.type == "MESH"
             and o.name.startswith("Porta cega")), None)
check("painel cego existe", cega is not None)
if cega is not None:
    check("painel cego tem a largura do vão cego ajustado",
          abs(_largura_x_mm(cega) - 40.0) < 0.5, _largura_x_mm(cega))

# 9. Sem ajuste possível (300 mm): o substituir continua recusando e o armário fica intacto.
raiz5, gerou5, _avisos5 = galeria_v2.inserir(
    bpy.context, "balcao_1p", linha="COZ", largura=300.0, altura=870.0, profundidade=560.0)
check("insere reto estreito 300 mm", raiz5 is not None and gerou5, str(gerou5))
_selecionar_unico(raiz5)
res = bpy.ops.caffmob.library_replace_selected(model_id="canto_cr_esq_950")
check("substituir reto 300 por canto reto recusa", res == {"CANCELLED"}, str(res))
check("reto 300 continua reto", raiz5.btm_armario.corner_kind == "NONE",
      raiz5.btm_armario.corner_kind)
check("reto 300 mantém a largura", abs(raiz5.btm_armario.largura - 300.0) < 1e-6,
      raiz5.btm_armario.largura)
check("reto 300 mantém o segundo braço zerado",
      abs(float(raiz5.btm_armario.right_width_mm or 0.0)) < 1e-4,
      raiz5.btm_armario.right_width_mm)

print("blender_079_substituir_v2: " + ("OK" if not FALHAS else "FALHAS: " + ", ".join(FALHAS)), flush=True)
os._exit(1 if FALHAS else 0)
