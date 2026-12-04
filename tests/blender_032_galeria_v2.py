"""Teste da galeria nativa v2 (`armario_v2/galeria_v2.py`), sem janela.

    blender --background --factory-startup --python tests/blender_032_galeria_v2.py

A galeria nativa lê o catálogo da biblioteca (`data/library_models.json`) e monta o armário direto no motor novo:

1. o catálogo agrupa os modelos em balcões, aéreos e torres;
2. o preset traduz o modelo (largura, frentes, prateleiras, gavetas, base do módulo);
3. inserir um balcão de 2 portas cria o armário v2 gerado, com as portas;
4. inserir o gaveteiro grava o bloco de 3 gavetas;
5. o aéreo nasce suspenso e na altura do padrão;
6. o balcão com prateleira grava a prateleira na estrutura;
7. o operador da aba GALERIA insere e seleciona; modelo desconhecido recusa sem criar nada.
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2, ops  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def pecas(root):
    return [filho for filho in root.children if getattr(filho, 'btm_armario_parte', None) is not None]


def papeis(root):
    return sorted(item.btm_armario_parte.papel for item in pecas(root))


def armarios(context):
    return [obj for obj in context.scene.objects if obj.get('btm_armario_v2_root')]


def script():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    grupos = galeria_v2.catalogo(ctx)
    check("catálogo tem balcões, aéreos e torres",
          {'BASE', 'WALL', 'TALL'} <= set(grupos), str({k: len(v) for k, v in grupos.items()}))
    total = sum(len(itens) for itens in grupos.values())
    todos = galeria_v2.modelos('')
    check("catálogo traz os modelos do arquivo da biblioteca",
          total >= 10 and len(todos) >= total, f"{total} modelos na linha COZ de {len(todos)} no catálogo")

    gaveteiro = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('gaveteiro_3g'))
    check("gaveteiro do catálogo vira 3 gavetas e nenhuma porta",
          gaveteiro['gavetas'] == 3 and gaveteiro['folhas'] == 0,
          f"gavetas={gaveteiro['gavetas']} folhas={gaveteiro['folhas']}")
    aereo = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('aereo_2p'))
    check("aéreo do catálogo vira 2 folhas, suspenso e na altura do padrão",
          aereo['folhas'] == 2 and aereo['base'] == 'SUSPENSO' and aereo['z'] > 0.0,
          f"folhas={aereo['folhas']} base={aereo['base']} z={aereo['z']}")

    balcao, gerou, avisos = galeria_v2.inserir(ctx, 'balcao_2p')
    check("balcão de 2 portas cria o armário v2 gerado",
          balcao is not None and gerou and balcao.btm_armario.gerado, f"avisos={avisos[:2]}")
    check("balcão fica com as duas folhas e a caixa",
          balcao is not None and balcao.btm_armario.porta_folhas == 2 and 'PORTA' in papeis(balcao),
          str(papeis(balcao)))

    gavetas, gerou, _avisos = galeria_v2.inserir(ctx, 'gaveteiro_3g')
    check("gaveteiro grava o bloco de 3 gavetas",
          gavetas is not None and gerou and len(gavetas.btm_armario.gavetas) == 3,
          str(len(gavetas.btm_armario.gavetas) if gavetas is not None else '?'))
    check("gaveteiro gera frente de gaveta", gavetas is not None and 'FRENTE_GAVETA' in papeis(gavetas),
          str(papeis(gavetas)))

    suspenso, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_1p')
    check("aéreo nasce suspenso e na altura do padrão",
          suspenso is not None and gerou and suspenso.btm_armario.base_tipo == 'SUSPENSO'
          and abs(suspenso.location.z - 1.5) < 0.01,
          f"base={suspenso.btm_armario.base_tipo if suspenso else '?'} z={suspenso.location.z if suspenso else '?'}")

    prateleira, _gerou, _avisos = galeria_v2.inserir(ctx, 'balcao_1p')
    check("balcão com prateleira grava a prateleira na estrutura",
          prateleira is not None and len(prateleira.btm_armario.divisoes) >= 1 and 'PRATELEIRA' in papeis(prateleira),
          f"{len(prateleira.btm_armario.divisoes) if prateleira else '?'} divisões; {papeis(prateleira) if prateleira else ''}")

    antes = len(armarios(ctx))
    resultado = bpy.ops.caffmob.armario_v2_galeria_inserir(modelo='torre', linha='COZ')
    depois = armarios(ctx)
    novo = ctx.view_layer.objects.active
    check("operador insere a torre e seleciona o armário",
          resultado == {'FINISHED'} and len(depois) == antes + 1 and novo.get('btm_armario_v2_root'),
          str(resultado))

    antes = len(armarios(ctx))
    recusa = bpy.ops.caffmob.armario_v2_galeria_inserir(modelo='nao_existe')
    check("modelo desconhecido recusa sem criar nada",
          recusa == {'CANCELLED'} and len(armarios(ctx)) == antes, str(recusa))

    check("todas as raízes criadas estão geradas",
          all(obj.btm_armario.gerado for obj in armarios(ctx)),
          str([(obj.name, obj.btm_armario.gerado) for obj in armarios(ctx)]))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_032_galeria_v2: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)