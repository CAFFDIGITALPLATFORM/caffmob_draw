"""Slot de material None não quebra o Gerar; peça apagada não vaza a malha (117, PR 2).

Causa (investigação do crash, 2026-12-09): o `render_entry` do `render_thumbnails` libera, no
`finally`, os materiais criados no render; a malha compartilhada das corrediças (fake-user) já
tinha recebido o material e fica com o slot em None. O próximo `gerar()` levantava
`AttributeError: 'NoneType' object has no attribute 'name'` em `build.py:1285` (o mesmo
`listcomp` sem guarda em `exibicao.py:174`) e deixava o armário meio-gerado — o sintoma das
09:37 ("só linhas vermelhas, sem armário"). O slot None em si não crasha o depsgraph (o
`build_materials` o pula); a correção é só não quebrar na comparação, sem remover o slot (remover
deslocaria os índices de material das faces).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_117_material_none.py

- Slot None na malha compartilhada: `gerar_armario` gera sem levantar e repõe o material.
- Peça apagada pelo operador: a malha fresca some junto com o objeto (sem órfã).
- Peça apagada pelo lote da janela (`aplicar_lote` APAGAR): idem.
- `exibicao.migrar` com slot None na filha: não levanta.
"""

import sys
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import exibicao as exibicao_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import window as win_mod  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _compartilhadas():
    """Malhas fake-user das ferragens (as que recebem o material do Gerar)."""
    return [m for m in bpy.data.meshes if m.use_fake_user]


def _pecas_por_papel(raiz, papel):
    return [filho for filho in raiz.children
            if getattr(filho, 'btm_armario_parte', None) is not None
            and filho.btm_armario_parte.papel == papel and filho.type == 'MESH']


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # (a) A cadeia do crash: Gerar → batch_remove do material → slot None → Gerar de novo. ----
    raiz, gerou, _avisos = galeria_v2.inserir(ctx, 'gaveteiro_3g')
    check("gaveteiro 3 gavetas gera na cena", gerou, "")
    ctx.view_layer.update()
    compartilhadas = _compartilhadas()
    check("há malhas compartilhadas das corrediças",
          len(compartilhadas) >= 1, f"{len(compartilhadas)}")
    alu = bpy.data.materials.get("Armário v2 alumínio")
    check("material alumínio existe depois do Gerar", alu is not None, "")
    check("malha compartilhada tem o alumínio no slot",
          any(alu in list(m.materials) for m in compartilhadas), "")
    bpy.data.batch_remove([alu])
    check("batch_remove deixa o slot em None (o Blender anula, não dangling)",
          any(slot is None for m in _compartilhadas() for slot in m.materials), "")
    try:
        gerou2, avisos2 = ops.gerar_armario(raiz, ctx)
        erro = None
    except Exception as exc:  # noqa: BLE001
        gerou2, erro = False, exc
    check("gerar_armario com slot None não levanta AttributeError",
          erro is None, f"{erro}")
    check("gerar_armario com slot None gera", gerou2, f"{avisos2}")
    check("Gerar repõe o alumínio no slot da malha compartilhada",
          any(bpy.data.materials.get("Armário v2 alumínio") in list(m.materials)
              for m in _compartilhadas()), "")

    # (b) Apagar peça pelo operador: a malha some junto, sem órfã. ----------------------------
    frentes = _pecas_por_papel(raiz, 'FRENTE_GAVETA')
    check("gaveteiro tem 3 frentes de gaveta", len(frentes) == 3, f"{len(frentes)}")
    porta = frentes[0]
    nome_porta = porta.name
    nome_malha = porta.data.name
    ctx.view_layer.objects.active = porta
    porta.select_set(True)
    resultado = bpy.ops.caffmob.armario_v2_apagar_peca()
    check("apagar peça executa", 'FINISHED' in resultado, f"{resultado}")
    check("peça apagada some da cena", bpy.data.objects.get(nome_porta) is None, "")
    check("malha da peça apagada não fica órfã em bpy.data.meshes",
          bpy.data.meshes.get(nome_malha) is None, f"órfã: {nome_malha}")

    # (c) Apagar peça pelo lote da janela: idem. ----------------------------------------------
    # O Gerar do (b) recriou as peças: recolhe as frentes de novo (sobraram 2).
    frentes2 = _pecas_por_papel(raiz, 'FRENTE_GAVETA')
    check("depois do (b) sobraram 2 frentes de gaveta", len(frentes2) == 2, f"{len(frentes2)}")
    prateleira = frentes2[0]
    nome_malha_prat = prateleira.data.name
    sessao = win_mod.JanelaSessao()
    sessao.armario_root = raiz
    sessao.selecionados = []
    for obj in list(ctx.view_layer.objects.selected):
        obj.select_set(False)
    ctx.view_layer.objects.active = prateleira
    prateleira.select_set(True)
    apagadas = win_mod.aplicar_lote(raiz, sessao, 'APAGAR')
    check("aplicar_lote APAGAR apaga 1 peça", apagadas == 1, f"{apagadas}")
    check("malha da peça do lote não fica órfã",
          bpy.data.meshes.get(nome_malha_prat) is None, f"órfã: {nome_malha_prat}")

    # (d) exibicao.migrar com slot None na filha: não levanta. --------------------------------
    filho = None
    for candidato in raiz.children:
        if candidato.type == 'MESH' and len(candidato.data.materials) > 0:
            filho = candidato
            break
    check("há filha com material para o teste da migração", filho is not None, "")
    extra = bpy.data.materials.new("117_teste_extra")
    filho.data.materials.append(extra)
    bpy.data.batch_remove([extra])
    check("filha ficou com slot None",
          any(slot is None for slot in filho.data.materials), "")
    raiz.btm_armario.exibicao_versao = 0
    try:
        migrados = exibicao_mod.migrar(ctx.scene)
        erro = None
    except Exception as exc:  # noqa: BLE001
        migrados, erro = -1, exc
    check("exibicao.migrar com slot None não levanta", erro is None, f"{erro}")
    check("exibicao.migrar migra a raiz", migrados >= 1, f"{migrados}")

    print(f"117: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(f"117 FALHOU: {FALHAS}")
    print("117 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
