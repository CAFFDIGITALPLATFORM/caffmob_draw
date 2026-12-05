"""Sincronização do editor de armário com a cena (046).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_046_editor_sync.py

Requisito: cada edição aplicada FORA do editor tem de aparecer DENTRO dele — posição, duplicação, medida — sem
fechar e reabrir o Blender; e a edição feita dentro continua refletindo na cena. O ensaio cobre o núcleo
(sessão, assinatura, adoção em ajustes, handler de depsgraph), como na 043: o timer do modal e o desenho GPU
não são simuláveis headless, então o consumo do timer é exercido pela chamada direta a `window.sincronizar`
e a bandeira do handler, e o desenho pela leitura de `preview.estado_da_raiz` (o que `desenhar_preview` usa).
"""

import json
import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

RAIZ_PROJETO = str(Path(__file__).resolve().parents[1])
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import selecao  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.armario_v2 import window  # noqa: E402
from caffmob_draw.selection import component_props, component_select  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA ') + nome + (f' ({detalhe})' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def registrar_propriedades():
    """Registra os grupos de propriedades e os operadores que o ensaio usa (com --factory-startup nada está ligado)."""
    if not hasattr(bpy.types.Object, 'btm_armario'):
        props_mod.register()
    if not hasattr(bpy.types.Scene, 'btm_component_select'):
        component_props.register()
    if not ops_window.BTM_OT_ArmarioV2WindowDuplicar.is_registered:
        ops_window.register()
    if not ops.BTM_OT_ArmarioV2InserirPrateleira.is_registered:
        ops.register()


def montar_armario(largura=600.0, altura=800.0, profundidade=150.0, divisoes=()):
    """Armário gerado nas medidas pedidas, com sessão da janela aberta nele."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.btm_component_select = True
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = largura
    armario.altura = altura
    armario.profundidade = profundidade
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0     # a corrediça de 300 mm não cabe em 150 mm de profundidade (RN02)
    ops.semear_contrato(cena, forcar=True)
    ops.gravar_divisoes(armario, list(divisoes))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('armário gerado', gerou, '; '.join(avisos))
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    return raiz, sessao


def peca_por_origem(raiz, uid):
    """Peças do preview (estado_da_raiz, o que o desenho usa) com esta origem_uid."""
    _spec, pecas = preview_mod.estado_da_raiz(raiz)
    return [p for p in pecas if p.get('origem_uid') == uid]


def objeto_por_origem(raiz, uid):
    """Objeto da cena cuja `origem` é o uid da divisão."""
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and getattr(parte, 'origem', '') == uid:
            return filho
    return None


def caixa_x(peca):
    """(x0, x1) da caixa em mm, com 1 casa — o ruído float32 da location não pode falhar o ensaio."""
    (x0, _y0, _z0), (x1, _y1, _z1) = peca['box']
    return (round(x0, 1), round(x1, 1))


def caixa_xz(peca):
    """(x0, x1, z0, z1) da caixa em mm, com 1 casa."""
    (x0, _y0, z0), (x1, _y1, z1) = peca['box']
    return (round(x0, 1), round(x1, 1), round(z0, 1), round(z1, 1))


def hits_espelhados(raiz):
    """Hits como o preview os gravaria na frontal (escala 1 px/mm, sem pan/zoom): rect do box, com origem_uid."""
    spec = ops.spec_do_armario(raiz)
    hits = []
    for dados in build.pecas(spec, ops.divisoes_do_armario(raiz.btm_armario), [], []):
        (x0, _y0, z0), (x1, _y1, z1) = dados['box']
        hits.append({'nome': dados['nome'], 'papel': dados['papel'], 'vista': 'FRONTAL',
                     'componente': dados.get('componente', ''), 'rect': (x0, z0, x1, z1),
                     'origem_uid': dados.get('origem_uid', '')})
    return hits


def clicar(sessao, x, y):
    """Seleção pelo mesmo caminho de `window.selecionar_no_ponto`, sem a área da janela (indisponível headless)."""
    itens = selecao.aplicar_clique(sessao.hits, x, y, sessao.selecionados)
    if itens:
        itens = component_select.expandir_componente(sessao.hits, itens[-1])
    window.definir_selecao(sessao, itens)
    return sessao.selecionado


def editar_fora(raiz):
    """As três edições externas do requisito: mover a prateleira, duplicá-la, mudar a medida e a posição."""
    prateleira = objeto_por_origem(raiz, 'prat-1')
    prateleira.location.z += 0.050          # sobe 50 mm na viewport (cabe no vão; +100 mm em X não caberia:
                                            # a prateleira tem a largura cheia e o Gerar a devolveria)
    copia = prateleira.copy()               # duplica fora do editor
    copia.data = prateleira.data.copy()
    bpy.context.scene.collection.objects.link(copia)
    copia.parent = raiz
    copia.name = 'Prateleira (cópia fora)'
    copia.location.x += 0.200               # a cópia fica 200 mm à direita da original
    raiz.btm_armario.largura = 900.0        # ajuste de medida fora
    raiz.location.x = 1.5                   # move o armário na viewport
    bpy.context.view_layer.update()
    return prateleira, copia


def ensaio_releitura_e_adocao(raiz, sessao):
    """Reabrir/focar relê; mover/duplicar/medir fora aparece dentro; a adoção salva no Gerar."""
    mudou, _info = window.sincronizar(sessao, forcar=True)
    check('a primeira leitura estabelece a linha de base', mudou and sessao.assinatura is not None)
    mudou, _info = window.sincronizar(sessao, forcar=True)
    check('a segunda leitura não vê mudança', not mudou)
    check('o preview começa com 6 peças', len(preview_mod.estado_da_raiz(raiz)[1]) == 6)

    editar_fora(raiz)
    # O preview lê o estado vivo: a prateleira movida e a cópia aparecem SEM sincronizar (a leitura é o desenho).
    prat1 = peca_por_origem(raiz, 'prat-1')
    check('o preview mostra a prateleira movida (spec 900, +50 mm em Z)',
          len(prat1) == 2 and caixa_xz(prat1[0]) == (-435.0, 435.0, 315.0, 330.0),
          f'{[caixa_xz(p) for p in prat1]}')
    check('o preview mostra a cópia feita fora como peça a mais',
          any(p.get('nome') == 'Prateleira (cópia fora)' and caixa_xz(p) == (-235.0, 635.0, 315.0, 330.0)
              for p in prat1),
          f'{[caixa_xz(p) for p in prat1]}')
    check('o preview passa a ter 7 peças', len(preview_mod.estado_da_raiz(raiz)[1]) == 7)
    check('ainda não há ajuste antes de sincronizar', len(raiz.btm_armario.ajustes) == 0)

    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a sincronização vê a mudança fora', mudou, str(info))
    check('a sincronização aponta as seções que mudaram',
          {'spec', 'cena', 'raiz'} <= set(info.get('secoes', ())), str(info.get('secoes')))
    check('a sincronização adota 1 posição', info.get('posicoes_adotadas') == 1, str(info))
    check('a sincronização adota 1 duplicata', info.get('duplicatas_adotadas') == 1, str(info))
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == 'Prateleira'), None)
    check('o ajuste adotado é 0,05 m em Z',
          ajuste is not None and abs(ajuste.dz - 0.05) < 1e-6, f'{getattr(ajuste, "dz", None)}')
    # A cópia da prateleira vira uma divisão nova no spec (a cópia ao lado não cabe: largura cheia do vão).
    divisoes = ops.divisoes_do_armario(raiz.btm_armario)
    check('a duplicata adotada vira uma terceira divisão no spec', len(divisoes) == 3,
          f'{[d.uid for d in divisoes]}')
    estado = json.loads(sessao.snapshot)
    ajuste_no_snapshot = next((a for a in estado.get('ajustes', ()) if a.get('nome') == 'Prateleira'), None)
    check('o instantâneo do Cancelar passa a incluir a edição externa',
          ajuste_no_snapshot is not None and abs(ajuste_no_snapshot.get('dz', 0.0) - 0.05) < 1e-6
          and len(estado.get('divisoes', ())) == 3, str(ajuste_no_snapshot))

    # Sem a adoção, o Gerar apagava a cópia e zerava o movimento (a sonda 046 provou): agora ficam.
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar depois da adoção funciona', gerou, '; '.join(avisos))
    prateleira = objeto_por_origem(raiz, 'prat-1')
    check('o Gerar mantém a prateleira movida', prateleira is not None
          and abs(prateleira.location.z - 0.05) < 1e-6, f'{getattr(prateleira, "location", None)}')
    check('o Gerar gera a terceira prateleira adotada',
          len([o for o in raiz.children
               if getattr(o, 'btm_armario_parte', None) is not None
               and o.btm_armario_parte.papel == 'PRATELEIRA']) == 3)


def ensaio_remocao_adotada(raiz, sessao):
    """A peça apagada fora do editor é adotada como remoção: o Gerar não a recria."""
    window.sincronizar(sessao, forcar=True)
    sessao.snapshot = ops.snapshot_de(raiz)   # ponto de retorno da abertura, como o operador de abrir faz
    check('a linha de base tem 2 divisões', len(ops.divisoes_do_armario(raiz.btm_armario)) == 2)

    prat2 = objeto_por_origem(raiz, 'prat-2')
    bpy.data.objects.remove(prat2, do_unlink=True)
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a sincronização adota 1 remoção', mudou and info.get('remocoes_adotadas') == 1, str(info))
    check('a remoção tira a divisão do spec',
          [d.uid for d in ops.divisoes_do_armario(raiz.btm_armario)] == ['prat-1'],
          str([d.uid for d in ops.divisoes_do_armario(raiz.btm_armario)]))
    check('o preview não mostra mais a peça apagada', peca_por_origem(raiz, 'prat-2') == [])
    estado = json.loads(sessao.snapshot)
    check('o instantâneo do Cancelar passa a incluir a remoção', len(estado.get('divisoes', ())) == 1)

    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar depois da adoção funciona', gerou, '; '.join(avisos))
    check('o Gerar não recria a peça apagada fora', objeto_por_origem(raiz, 'prat-2') is None
          and len([o for o in raiz.children
                   if getattr(o, 'btm_armario_parte', None) is not None
                   and o.btm_armario_parte.papel == 'PRATELEIRA']) == 1)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('sincronizar depois da remoção adotada não reescreve',
          not info.get('remocoes_adotadas') and not info.get('posicoes_adotadas')
          and not info.get('duplicatas_adotadas'), str(info))

    # Peça rodada não é dada como apagada: o objeto existe, fora do mapa de chapas legíveis.
    prat1 = objeto_por_origem(raiz, 'prat-1')
    prat1.rotation_euler = (0.0, 0.0, 0.26)
    prat1.location.x += 0.010
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a peça rodada não é adotada como remoção',
          not info.get('remocoes_adotadas') and len(ops.divisoes_do_armario(raiz.btm_armario)) == 1,
          str(info))
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar mantém a peça rodada', gerou and objeto_por_origem(raiz, 'prat-1') is not None)

    # Peça presente com ajuste de remoção antigo: o desfazer trouxe a peça de volta, a remoção é desfeita.
    prat1 = objeto_por_origem(raiz, 'prat-1')
    ajuste = window._ajuste_de(raiz, prat1)
    ajuste.removida = True
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a peça presente tem a remoção desfeita',
          info.get('remocoes_restauradas') == 1 and not ajuste.removida, str(info))
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar mantém a peça restaurada', gerou and objeto_por_origem(raiz, 'prat-1') is not None)

    # Cancelar: preserva a remoção adotada e reverte o movimento feito dentro do editor.
    sessao.hits = hits_espelhados(raiz)
    window.definir_selecao(sessao, [{'nome': 'Prateleira', 'papel': 'PRATELEIRA', 'vista': 'FRONTAL',
                                     'origem_uid': 'prat-1'}])
    objeto = objeto_por_origem(raiz, 'prat-1')
    x_antes = objeto.location.x
    quantas = window.aplicar_lote(raiz, sessao, 'MOVER_DIR', 10.0)
    check('o mover em lote dentro do editor anda 10 mm',
          quantas == 1 and abs(objeto.location.x - (x_antes + 0.01)) < 1e-6, f'{objeto.location.x}')
    ops.aplicar_snapshot(raiz, sessao.snapshot)
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Cancelar preserva a remoção adotada',
          len(ops.divisoes_do_armario(raiz.btm_armario)) == 1 and objeto_por_origem(raiz, 'prat-2') is None)
    check('o Cancelar reverte o movimento feito dentro',
          abs(objeto_por_origem(raiz, 'prat-1').location.x - x_antes) < 1e-6,
          f'{objeto_por_origem(raiz, "prat-1").location.x}')


def ensaio_remocao_peca_estrutural(raiz, sessao):
    """A peça estrutural apagada fora é adotada como remoção (ajuste): o Gerar não a recria."""
    window.sincronizar(sessao, forcar=True)
    sessao.snapshot = ops.snapshot_de(raiz)   # ponto de retorno da abertura, como o operador de abrir faz
    lateral = next(o for o in raiz.children
                   if getattr(o, 'btm_armario_parte', None) is not None
                   and o.btm_armario_parte.papel == 'LATERAL' and o.name == 'Lateral esquerda')
    bpy.data.objects.remove(lateral, do_unlink=True)
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a sincronização adota 1 remoção estrutural', mudou and info.get('remocoes_adotadas') == 1,
          str(info))
    check('a lateral apagada fora some do preview',
          not any(p.get('nome') == 'Lateral esquerda' for p in preview_mod.estado_da_raiz(raiz)[1]))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar depois da adoção funciona', gerou, '; '.join(avisos))
    check('o Gerar não recria a lateral apagada fora',
          not any(getattr(o, 'btm_armario_parte', None) is not None
                  and o.btm_armario_parte.papel == 'LATERAL' and o.name == 'Lateral esquerda'
                  for o in raiz.children))
    check('a outra lateral continua',
          any(getattr(o, 'btm_armario_parte', None) is not None
              and o.btm_armario_parte.papel == 'LATERAL' and o.name == 'Lateral direita'
              for o in raiz.children))


def ensaio_sem_loop(raiz, sessao):
    """Sincronizar de novo não reescreve: a adoção converge e a leitura seguinte já não vê diferença."""
    mudou, _info = window.sincronizar(sessao, forcar=True)
    check('a sincronização depois do Gerar vê a cena nova', mudou)
    antes = len(raiz.btm_armario.ajustes)
    for _vez in range(3):
        mudou, info = window.sincronizar(sessao, forcar=True)
        check('sincronizar sem mudança não reescreve', not mudou and not info.get('posicoes_adotadas')
              and not info.get('duplicatas_adotadas'), str(info))
    check('os ajustes não crescem a cada leitura', len(raiz.btm_armario.ajustes) == antes,
          f'{antes} -> {len(raiz.btm_armario.ajustes)}')

    # Edição DENTRO do editor: o lote move a peça e grava o ajuste; a releitura não reescreve nada.
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 522.0)      # prateleira de cima (prat-2)
    objeto = objeto_por_origem(raiz, 'prat-2')
    x_antes = objeto.location.x
    quantas = window.aplicar_lote(raiz, sessao, 'MOVER_DIR', 10.0)
    check('o mover em lote dentro do editor anda 10 mm',
          quantas == 1 and abs(objeto.location.x - (x_antes + 0.01)) < 1e-6, f'{objeto.location.x}')
    check('o preview mostra o movimento feito dentro',
          caixa_x(peca_por_origem(raiz, 'prat-2')[0]) == (-425.0, 445.0),
          f'{[caixa_x(p) for p in peca_por_origem(raiz, "prat-2")]}')
    mudou, info = window.sincronizar(sessao, forcar=True)
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == objeto.name), None)
    check('a releitura depois da edição interna não reescreve o ajuste',
          info.get('posicoes_adotadas') in (0, None) and ajuste is not None
          and abs(ajuste.dx - (x_antes + 0.01)) < 1e-6, f'{str(info)} dx={getattr(ajuste, "dx", None)}')


def ensaio_handler(raiz, sessao):
    """O handler de depsgraph levanta a bandeira ao vivo e some quando a sessão termina."""
    check('sem ativar, não há handler de sincronização',
          not any(getattr(h, '__name__', '') == '_ao_atualizar_depsgraph'
                  for h in bpy.app.handlers.depsgraph_update_post))
    window.sincronizar(sessao, forcar=True)
    window.ativar_sincronizacao()
    check('ativar registra o handler',
          any(getattr(h, '__name__', '') == '_ao_atualizar_depsgraph'
              for h in bpy.app.handlers.depsgraph_update_post))
    prateleira = objeto_por_origem(raiz, 'prat-1')
    prateleira.location.z += 0.050
    bpy.context.view_layer.update()
    check('mover fora com o handler ativo levanta a bandeira', sessao.precisa_sincronizar)
    mudou, info = window.sincronizar(sessao)
    check('a sincronização consome a bandeira', mudou and not sessao.precisa_sincronizar, str(info))
    check('a sincronização adota o movimento visto pelo handler',
          info.get('posicoes_adotadas') == 1, str(info))
    window.encerrar_sessao()
    check('encerrar a sessão remove o handler',
          not any(getattr(h, '__name__', '') == '_ao_atualizar_depsgraph'
                  for h in bpy.app.handlers.depsgraph_update_post))


def ensaio_propriedade_sem_callback(raiz, sessao):
    """Edição de propriedade sem callback: o depsgraph não a vê, mas o check por tique (0,1 s) sim.

    A atribuição via API (`armario.largura = 900`) não gera nenhuma atualização no depsgraph — a sonda
    046 provou (lista de updates vazia mesmo após `view_layer.update()`). Antes, a sincronização só
    conferia a assinatura a cada 10 tiques (~1 s); agora confere a cada tique, então a medida nova aparece
    no editor no tique seguinte e o Gerar a reflete.
    """
    window.sincronizar(sessao, forcar=True)
    window.ativar_sincronizacao()
    raiz.btm_armario.largura = 900.0     # sem callback de update, sem view_layer.update()
    check('a edição de propriedade não levanta a bandeira do handler', not sessao.precisa_sincronizar)
    mudou, info = window.sincronizar(sessao)   # 1 tique do timer (0,1 s)
    check('no 1º tique (0,1 s), a sincronização vê a medida nova',
          mudou and 'spec' in info.get('secoes', ()), str(info))
    check('o preview reflete a largura nova (900 mm)',
          caixa_x(peca_por_origem(raiz, 'prat-1')[0]) == (-435.0, 435.0),
          f'{[caixa_x(p) for p in peca_por_origem(raiz, "prat-1")]}')
    # Segunda propriedade, também sem callback: o check por tique pega na hora, sem esperar.
    raiz.btm_armario.altura = 1000.0
    mudou, info = window.sincronizar(sessao)
    check('a segunda propriedade também é vista no 1º tique',
          mudou and 'spec' in info.get('secoes', ()), str(info))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar depois da edição de propriedade funciona', gerou, '; '.join(avisos))
    check('o Gerar reflete a largura nova no preview',
          caixa_x(peca_por_origem(raiz, 'prat-1')[0]) == (-435.0, 435.0),
          f'{[caixa_x(p) for p in peca_por_origem(raiz, "prat-1")]}')
    window.encerrar_sessao()


def ensaio_gesto_adia(raiz, sessao):
    """Com um gesto de edição ativo, a sincronização adia — a base do gesto é dona das divisões."""
    window.sincronizar(sessao, forcar=True)
    ok, _motivo = window.iniciar_edicao(sessao, 'MOVER', 'prat-1')
    check('a edição começa', ok)
    prateleira = objeto_por_origem(raiz, 'prat-2')
    prateleira.location.x += 0.050
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('com o gesto ativo, a sincronização adia sem escrever',
          not mudou and info.get('adiado') is True, str(info))
    check('o gesto adiado não adota o movimento', len(raiz.btm_armario.ajustes) == 0)
    window.encerrar_edicao(sessao, bpy.context, confirmar=False)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('depois do gesto, a sincronização adota o que ficou pendente',
          mudou and info.get('posicoes_adotadas') == 1, str(info))


def ensaio_selecao_podada(raiz, sessao):
    """A seleção não vira fantasma: a peça apagada fora sai da seleção na sincronização."""
    window.sincronizar(sessao, forcar=True)
    window.definir_selecao(sessao, [{'nome': 'Prateleira', 'papel': 'PRATELEIRA', 'vista': 'FRONTAL',
                                     'origem_uid': 'prat-2'}])
    check('a seleção começa com a prat-2', window.uid_selecionado(sessao) == 'prat-2')
    divisoes = [d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid != 'prat-2']
    ops.gravar_divisoes(raiz.btm_armario, divisoes)      # apaga a divisão fora do editor
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a sincronização poda a seleção da peça apagada',
          mudou and info.get('selecao_podada') == 1 and not sessao.selecionados, str(info))


def ensaio_reabrir(raiz, sessao):
    """Reabrir (sessão nova, sem reiniciar o Blender) relê e adota o que mudou fora."""
    editar_fora(raiz)
    nova = window.JanelaSessao()
    nova.armario_root = raiz
    window.iniciar_sessao(nova)
    mudou, info = window.sincronizar(nova, forcar=True)
    check('a sessão nova vê as edições externas', mudou and info.get('posicoes_adotadas') == 1
          and info.get('duplicatas_adotadas') == 1, str(info))
    check('a sessão nova mostra a cópia no preview',
          any(p.get('extra_cena') for p in preview_mod.estado_da_raiz(raiz)[1]))


def ensaio_operador(raiz, sessao):
    """O operador manual sincroniza e relata; sem mudança, diz que já está sincronizado."""
    window.sincronizar(sessao, forcar=True)
    resultado = bpy.ops.caffmob.armario_v2_window_sincronizar()
    check('o operador manual roda sem mudança', resultado == {'FINISHED'}, str(resultado))
    objeto_por_origem(raiz, 'prat-1').location.y += 0.020
    bpy.context.view_layer.update()
    resultado = bpy.ops.caffmob.armario_v2_window_sincronizar()
    check('o operador manual adota a mudança', resultado == {'FINISHED'}
          and len(raiz.btm_armario.ajustes) == 1, str(resultado))


def ensaio_clamp_corrige_ajuste(raiz, sessao):
    """Movimento fora do vão: o Gerar clampa o objeto E corrige o ajuste; voltar a zero fora zera o ajuste."""
    prat2 = objeto_por_origem(raiz, 'prat-2')
    prat2.location.z += 0.5              # +500 mm para cima, para fora do vão
    bpy.context.view_layer.update()
    _mudou, info = window.sincronizar(sessao, forcar=True)
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat2.name), None)
    check('a sincronização adota o movimento para fora em Z', info.get('posicoes_adotadas') == 1
          and ajuste is not None and abs(ajuste.dz - 0.5) < 1e-6,
          f"{info} / {getattr(ajuste, 'dz', None)}")
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    prat2 = objeto_por_origem(raiz, 'prat-2')        # o Gerar refaz as peças: a referência antiga morreu
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat2.name), None) if prat2 else None
    check('o Gerar devolve a peça para dentro em Z', gerou and prat2 is not None
          and abs(prat2.location.z) < 0.5, f'{avisos} / {getattr(prat2, "location", None)}')
    check('o Gerar corrige o ajuste para o valor clampado (objeto e spec concordam)',
          ajuste is not None and abs(ajuste.dz - prat2.location.z) < 1e-6 and ajuste.dz < 0.5,
          f'{getattr(ajuste, "dz", None)} / {prat2.location.z}')
    caixa = peca_por_origem(raiz, 'prat-2')[0]
    check('a peça clampada cabe no vão (topo dentro da altura)',
          caixa['box'][1][2] <= 800.0, str(caixa['box']))
    loc_antes, dz_antes = prat2.location.z, ajuste.dz
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    prat2 = objeto_por_origem(raiz, 'prat-2')
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat2.name), None)
    check('o 2º Gerar é idempotente (não empurra a peça para fora de novo)',
          gerou and abs(prat2.location.z - loc_antes) < 1e-6 and abs(ajuste.dz - dz_antes) < 1e-6,
          f'{prat2.location.z} / {ajuste.dz}')
    # Mover a peça de volta a zero fora do editor zera o ajuste na sincronização seguinte.
    prat2.location.z = 0.0
    bpy.context.view_layer.update()
    _mudou, info = window.sincronizar(sessao, forcar=True)
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat2.name), None)
    check('voltar a zero fora zera o ajuste velho', info.get('posicoes_adotadas') == 1
          and ajuste is not None and abs(ajuste.dz) < 1e-6, f'{info} / {getattr(ajuste, "dz", None)}')
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    prat2 = objeto_por_origem(raiz, 'prat-2')
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat2.name), None)
    check('depois de zerar, o Gerar mantém a peça no lugar do spec',
          gerou and abs(prat2.location.z) < 1e-6 and abs(ajuste.dz) < 1e-6,
          f'{prat2.location.z} / {ajuste.dz}')


def ensaio_edicao_dentro(raiz, sessao):
    """Editar dentro (MOVER pelo núcleo) muda o spec e regenera — o sentido inverso continua valendo."""
    window.sincronizar(sessao, forcar=True)
    ok, motivo = window.iniciar_edicao(sessao, 'MOVER', 'prat-2')
    check('o mover dentro começa', ok, motivo)
    ok, motivo = window.editar_por_delta(sessao, 50.0)
    check('o arraste dentro move 50 mm', ok, motivo)
    ok, _avisos = window.encerrar_edicao(sessao, bpy.context, confirmar=True)
    check('o mover dentro confirma e regenera', ok)
    divisoes = {d.uid: d for d in ops.divisoes_do_armario(raiz.btm_armario)}
    check('a divisão mudou no spec', abs(divisoes['prat-2'].posicao - 550.0) < 1e-6,
          f"{divisoes['prat-2'].posicao}")
    prat2 = peca_por_origem(raiz, 'prat-2')[0]
    check('a cena regenerada mostra a prateleira no lugar novo',
          abs(prat2['box'][0][2] - 565.0) < 1e-6 and abs(prat2['box'][1][2] - 580.0) < 1e-6,
          str(prat2['box']))


def ensaio_duplicata_sem_espaco(raiz, sessao):
    """A duplicata sem espaço é recusada com aviso — e não some em silêncio no Gerar.

    Vão cheio (prateleira a cada 100 mm): o maior vão livre tem 85 mm e duplicar exige 80 mm livres de cada
    lado do meio (VAO_LIVRE_MINIMO) mais a espessura. A cópia recusada continua na cena e no preview, marcada
    como descartada; o Gerar a apaga, mas avisado. A cópia renomeada não vira a principal: sem o nome mais
    curto primeiro, a sincronização gravava o deslocamento da cópia como ajuste da original.
    """
    window.sincronizar(sessao, forcar=True)
    check('o vão cheio tem 7 divisões', len(ops.divisoes_do_armario(raiz.btm_armario)) == 7)
    original = objeto_por_origem(raiz, 'prat-4')
    copia = original.copy()
    copia.data = original.data.copy()
    bpy.context.scene.collection.objects.link(copia)
    copia.parent = raiz
    copia.location.x += 0.200
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a cópia sem espaço não é adotada', info.get('duplicatas_adotadas') in (0, None)
          and len(ops.divisoes_do_armario(raiz.btm_armario)) == 7, str(info))
    check('a sincronização conta 1 cópia descartada, com o nome',
          info.get('duplicatas_descartadas') == 1
          and info.get('duplicatas_descartadas_nomes') == [copia.name], str(info))
    check('a cópia recusada não grava ajuste fantasma',
          info.get('posicoes_adotadas') in (0, None) and len(raiz.btm_armario.ajustes) == 0,
          f'{str(info)} / {len(raiz.btm_armario.ajustes)}')
    _spec, pecas = preview_mod.estado_da_raiz(raiz)
    preview_mod.marcar_descartadas(pecas, sessao.duplicatas_descartadas)
    copia_no_preview = [p for p in pecas if p.get('nome') == copia.name]
    check('o preview marca a cópia recusada como descartada no Gerar',
          len(copia_no_preview) == 1 and copia_no_preview[0].get('descartada_no_gerar') is True,
          f'{[p.get("nome") for p in pecas if p.get("extra_cena")]}')

    # A cópia renomeada (nome que ordena antes da original) continua recusada — e não vira a principal.
    copia.name = 'Prateleira (cópia sem espaço)'
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a cópia renomeada continua recusada', info.get('duplicatas_descartadas') == 1, str(info))
    check('a cópia renomeada não vira a principal (nenhum ajuste de posição)',
          info.get('posicoes_adotadas') in (0, None) and len(raiz.btm_armario.ajustes) == 0, str(info))

    # A saída: apagar outra prateleira fora e levar a cópia para o vão livre — a próxima leitura adota.
    prat2 = objeto_por_origem(raiz, 'prat-2')
    bpy.data.objects.remove(prat2, do_unlink=True)
    copia.location.z = -0.200      # a caixa da cópia (400–415 mm) vai para 200–215 mm, o vão da prat-2
    bpy.context.view_layer.update()
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('a remoção libera o vão e a cópia é adotada',
          info.get('remocoes_adotadas') == 1 and info.get('duplicatas_adotadas') == 1, str(info))
    divisoes = ops.divisoes_do_armario(raiz.btm_armario)
    check('a cópia adotada vira divisão no lugar livre (200 mm)',
          len(divisoes) == 7 and any(abs(d.posicao - 200.0) < 1e-6 for d in divisoes),
          str([d.posicao for d in divisoes]))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar depois da adoção funciona', gerou, '; '.join(avisos))
    _spec, pecas = preview_mod.estado_da_raiz(raiz)
    prateleiras = [p for p in pecas if p.get('papel') == 'PRATELEIRA']
    check('o Gerar mantém a cópia adotada no lugar livre',
          len(prateleiras) == 7 and any(caixa_xz(p)[2] == 215.0 for p in prateleiras),
          f'{[caixa_xz(p) for p in prateleiras]}')


def main():
    try:
        divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                    vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_releitura_e_adocao(raiz, sessao)
        ensaio_sem_loop(raiz, sessao)   # mesmo armário: a releitura alargou para 900 mm, e o ensaio conta com isso
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_remocao_adotada(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_remocao_peca_estrutural(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_handler(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_propriedade_sem_callback(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_gesto_adia(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_selecao_podada(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_reabrir(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_operador(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_edicao_dentro(raiz, sessao)
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_clamp_corrige_ajuste(raiz, sessao)
        divisoes_cheias = [vaos.Divisao(f'prat-{i}', vaos.HORIZONTAL, 's0', float(100 * i), vaos.MOVEL, 15.0)
                           for i in range(1, 8)]
        raiz, sessao = montar_armario(divisoes=divisoes_cheias)
        ensaio_duplicata_sem_espaco(raiz, sessao)
    except Exception:
        traceback.print_exc()
        FALHAS.append('exceção não tratada no ensaio')
    finally:
        try:
            window.encerrar_sessao()
        except Exception:
            pass
        try:
            ops_window.unregister()
        except Exception:
            pass
        try:
            ops.unregister()
        except Exception:
            pass
        try:
            component_props.unregister()
        except Exception:
            pass
        try:
            props_mod.unregister()
        except Exception:
            pass
    if FALHAS:
        print(f'\nFALHOU: {len(FALHAS)} falha(s)', flush=True)
        sys.exit(1)
    print('\nOK: todos os ensaios 046 passaram', flush=True)


main()
