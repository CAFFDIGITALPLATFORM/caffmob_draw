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

    # Linha de ambiente: filtra os modelos e é dela que saem altura e pé.
    check("cena tem a linha da galeria, em Cozinha",
          hasattr(ctx.scene, 'btm_galeria_linha') and ctx.scene.btm_galeria_linha == 'COZ'
          and galeria_v2.linha_da_cena(ctx) == 'COZ', str(getattr(ctx.scene, 'btm_galeria_linha', '?')))
    prop_linha = bpy.types.Scene.bl_rna.properties['btm_galeria_linha']
    itens_linha = [item.identifier for item in prop_linha.enum_items]
    check("linhas da cena batem com as da galeria", tuple(itens_linha) == galeria_v2.LINHAS, str(itens_linha))
    ctx.scene.btm_galeria_linha = 'DOR'
    dormitorio = galeria_v2.catalogo(ctx)
    ids_dor = {dados['id'] for itens in dormitorio.values() for dados in itens}
    check("linha Dormitório mostra os modelos de dormitório e esconde os de cozinha",
          {'roupeiro_2p', 'comoda_4g'} <= ids_dor and 'balcao_2p' not in ids_dor, str(sorted(ids_dor)))
    roupeiro, gerou, _avisos = galeria_v2.inserir(ctx, 'roupeiro_2p', 'DOR')
    check("roupeiro do dormitório entra gerado",
          roupeiro is not None and gerou and roupeiro.btm_armario.gerado,
          f"{roupeiro.btm_armario.largura if roupeiro else '?'} mm")
    ctx.scene.btm_galeria_linha = 'COZ'
    check("voltar para Cozinha volta a lista da cozinha",
          'balcao_2p' in {dados['id'] for itens in galeria_v2.catalogo(ctx).values() for dados in itens})

    gaveteiro = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('gaveteiro_3g'))
    check("gaveteiro do catálogo vira 3 gavetas e nenhuma porta",
          gaveteiro['gavetas'] == 3 and gaveteiro['folhas'] == 0,
          f"gavetas={gaveteiro['gavetas']} folhas={gaveteiro['folhas']}")
    aereo = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('aereo_2p'))
    check("aéreo do catálogo vira 2 folhas, suspenso e na altura do padrão",
          aereo['folhas'] == 2 and aereo['base'] == 'SUSPENSO' and aereo['z'] > 0.0,
          f"folhas={aereo['folhas']} base={aereo['base']} z={aereo['z']}")

    # Profundidade: vem do Padrão de Dimensões da linha e do tipo, não de uma tabela fixa.
    from caffmob_draw.operators.cabinet_builder import standard_defaults
    padrao_base = round(standard_defaults(ctx, 'COZ', 'BASE')[0].depth * 1000.0, 1)
    padrao_aereo = round(standard_defaults(ctx, 'COZ', 'WALL')[0].depth * 1000.0, 1)
    balcao_preset = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('balcao_2p'))
    check("profundidade sai do Padrão de Dimensões (balcão e aéreo)",
          abs(balcao_preset['profundidade'] - padrao_base) < 0.5 and abs(aereo['profundidade'] - padrao_aereo) < 0.5,
          f"balcão {balcao_preset['profundidade']} (padrão {padrao_base}), aéreo {aereo['profundidade']} "
          f"(padrão {padrao_aereo})")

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

    # Layout de frente do bloco (spec 3.1): o catálogo não traz o campo, então o modelo manda.
    painel = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('gaveteiro_pan'))
    quatro = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('gaveteiro_4g'))
    check("layout do bloco sai do modelo (1 gaveta + 2 gavetões, 4 gavetas iguais)",
          painel['layout'] == 'GAVETA_2_GAVETOES' and quatro['layout'] == 'GAVETAS_4',
          f"{painel['layout']} / {quatro['layout']}")
    misto, gerou, _avisos = galeria_v2.inserir(ctx, 'gaveteiro_pan')
    alturas = [gaveta.altura for gaveta in misto.btm_armario.gavetas] if misto is not None else []
    check("gaveteiro misto gera a gaveta baixa em cima dos dois gavetões",
          misto is not None and gerou and misto.btm_armario.layout_frentes == 'GAVETA_2_GAVETOES'
          and len(alturas) == 3 and alturas[0] < alturas[1] and abs(alturas[1] - alturas[2]) < 0.5,
          f"layout={misto.btm_armario.layout_frentes if misto else '?'} alturas={[round(a, 1) for a in alturas]}")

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

    # O painel BIBLIOTECA CAFFMob (card e arrastar) usa este operador: agora ele insere pelo motor novo.
    from caffmob_draw.armario_v2 import galeria
    nomes = {obj.name for obj in armarios(ctx)}
    resultado = bpy.ops.caffmob.library_insert_model(model_id='balcao_2p', line='COZ', width_mm=900.0,
                                                     height_mm=750.0, depth_mm=560.0)
    novas = [obj for obj in armarios(ctx) if obj.name not in nomes]
    novo = novas[0] if novas else None
    check("painel BIBLIOTECA insere no construtor v2 com as medidas do card",
          resultado == {'FINISHED'} and novo is not None
          and abs(novo.btm_armario.largura - 900.0) < 0.5 and abs(novo.btm_armario.altura - 750.0) < 0.5
          and novo.get('btm_model_id') == 'balcao_2p',
          f"{resultado} {novo.btm_armario.largura if novo else '?'}×{novo.btm_armario.altura if novo else '?'}")

    original = galeria.preferencia_ligada
    galeria.preferencia_ligada = lambda: False
    try:
        nomes = {obj.name for obj in armarios(ctx)}
        try:
            bpy.ops.caffmob.library_insert_model(model_id='aereo_1p', line='COZ')
            antigo = "sem exceção"
        except RuntimeError as erro:                        # o construtor antigo pode recusar sem parede
            antigo = str(erro)[:40]
        novas = [obj for obj in armarios(ctx) if obj.name not in nomes]
        check("preferência desligada devolve o caminho da construção antiga", not novas,
              f"{len(novas)} armário(s) v2 novos ({antigo})")
    finally:
        galeria.preferencia_ligada = original

    # Módulo Rápido do painel: agora é o construtor novo, com as medidas digitadas.
    nomes = {obj.name for obj in armarios(ctx)}
    resultado = bpy.ops.caffmob.armario_v2_modulo_rapido(largura=600.0, altura=800.0, profundidade=500.0,
                                                         portas=2, prateleiras=1)
    novas = [obj for obj in armarios(ctx) if obj.name not in nomes]
    rapido = novas[0] if novas else None
    check("Módulo Rápido cria o armário v2 com as medidas digitadas",
          resultado == {'FINISHED'} and rapido is not None
          and abs(rapido.btm_armario.largura - 600.0) < 0.5 and abs(rapido.btm_armario.altura - 800.0) < 0.5
          and abs(rapido.btm_armario.profundidade - 500.0) < 0.5 and rapido.btm_armario.gerado
          and rapido.btm_armario.porta_folhas == 2 and 'PORTA' in papeis(rapido),
          f"{resultado} {rapido.btm_armario.largura if rapido else '?'}×"
          f"{rapido.btm_armario.altura if rapido else '?'}×{rapido.btm_armario.profundidade if rapido else '?'}")


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_032_galeria_v2: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
