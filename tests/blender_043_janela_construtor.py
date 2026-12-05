"""Janela do construtor de armários: regressão dos bugs 1-6 (043).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_043_janela_construtor.py

Cenário do vídeo do Leonardo (armário 600 x 800 x 150 mm, 2 prateleiras): clicar numa prateleira seleciona só
ela, a cota é da peça clicada, apagar/mover atingem a peça certa, o menu de contexto é só o preto com as 11
opções, o toggle de portas oculta sem destruir, duplicar 3x não gera erro GEO e o mover em lote anda 10 mm.

Sem sessão gráfica o ensaio cobre o núcleo (sessão, seleção, menu, edição, validação), como na 029: o clique real
de mouse e o desenho GPU não são simuláveis headless (a sonda provou a falha de `gpu.init`), então os hits do
preview são espelhados da conta de `preview._vista` e a seleção passa por `selecao.aplicar_clique` +
`component_select.expandir_componente`, o mesmo caminho de `window.selecionar_no_ponto`.
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

RAIZ_PROJETO = str(Path(__file__).resolve().parents[1])
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import interacao  # noqa: E402
from caffmob_draw.armario_v2 import menu  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.armario_v2 import panel_window  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import selecao  # noqa: E402
from caffmob_draw.armario_v2 import validar  # noqa: E402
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
    # A guarda é `is_registered`: `hasattr(bpy.types, 'BTM_OT_...')` é False mesmo com a classe registrada.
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


def peca_com_origem(raiz, uid):
    """Objeto de chapa cuja `origem` é o `uid` da divisão."""
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and getattr(parte, 'origem', '') == uid:
            return filho
    return None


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


class _LayoutFalso:
    """Layout falso que só registra os operadores do menu, sem desenhar nada (o draw real não roda sem janela)."""
    def __init__(self):
        self.operadores = []

    def operator(self, idname, text='', icon=''):
        self.operadores.append(idname)
        return _OperadorFalso()

    def label(self, text=''):
        return None

    def separator(self):
        return None


class _OperadorFalso:
    """Propriedades do operador falso: o menu atribui `.acao` nos itens de lote."""


class _MenuFalso:
    def __init__(self, layout):
        self.layout = layout


def ensaio_selecao_cota(raiz, sessao):
    """Bug 1: clicar numa prateleira seleciona só ela e a cota é da peça clicada."""
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 522.0)      # prateleira de cima (prat-2, z 515..530)
    check('o clique na prateleira de cima escolhe 1 peça', len(sessao.selecionados) == 1,
          f"{len(sessao.selecionados)} peças")
    check('a peça escolhida é a de cima (prat-2)',
          (sessao.selecionado or {}).get('origem_uid') == 'prat-2', str(sessao.selecionado))
    check('o rótulo diz 1 peça, não 6', selecao.rotulo_conjunto(sessao.selecionados) == 'Prateleira',
          selecao.rotulo_conjunto(sessao.selecionados))
    check('o uid resolvido é o da peça clicada', window.uid_selecionado(sessao) == 'prat-2',
          window.uid_selecionado(sessao))
    divisoes = ops.divisoes_do_armario(raiz.btm_armario)
    spec = ops.spec_do_armario(raiz)
    check('a cota é da peça clicada',
          interacao.distancias_adjacentes(divisoes, spec, 'prat-2') == {'baixo': 235.0, 'cima': 255.0},
          str(interacao.distancias_adjacentes(divisoes, spec, 'prat-2')))
    clicar(sessao, 0.0, 272.0)      # prateleira de baixo (prat-1, z 265..280)
    check('trocar de prateleira não acumula',
          len(sessao.selecionados) == 1 and window.uid_selecionado(sessao) == 'prat-1',
          f"{len(sessao.selecionados)} {window.uid_selecionado(sessao)}")
    check('a cota acompanha a troca',
          interacao.distancias_adjacentes(divisoes, spec, 'prat-1') == {'baixo': 250.0, 'cima': 235.0},
          str(interacao.distancias_adjacentes(divisoes, spec, 'prat-1')))
    hit1 = next(h for h in sessao.hits if h.get('origem_uid') == 'prat-1')
    hit2 = next(h for h in sessao.hits if h.get('origem_uid') == 'prat-2')
    check('as chaves de seleção distinguem as prateleiras', selecao.chave(hit1) != selecao.chave(hit2))


def ensaio_menu_unico(sessao):
    """Bug 2: só existe o menu preto, com as 11 opções (o branco de toque longo foi removido)."""
    for nome in ('iniciar_toque', 'toque_expirou', 'abrir_menu', 'fechar_menu', 'menu_aberto'):
        check(f'o toque longo não existe mais ({nome})', not hasattr(window, nome))
    for nome in ('ITENS_LONGO', 'layout_longo', 'acao_no_ponto'):
        check(f'o desenho do menu branco não existe mais ({nome})', not hasattr(menu, nome))
    menu_classe = ops_window.BTM_MT_ArmarioV2WindowContext
    window.definir_selecao(sessao, [{'nome': 'Prateleira', 'vista': 'FRONTAL', 'papel': 'PRATELEIRA',
                                     'origem_uid': 'prat-2'}])
    falso = _LayoutFalso()
    menu_classe.draw(_MenuFalso(falso), bpy.context)
    esperados = ['caffmob.armario_v2_window_girar', 'caffmob.armario_v2_window_duplicar',
                 'caffmob.armario_v2_window_medida', 'caffmob.armario_v2_window_mover',
                 'caffmob.armario_v2_window_rotacionar', 'caffmob.armario_v2_window_redimensionar',
                 'caffmob.armario_v2_window_fixar_largura', 'caffmob.armario_v2_window_lote',
                 'caffmob.armario_v2_window_lote', 'caffmob.armario_v2_inserir_prateleira',
                 'caffmob.armario_v2_inserir_gaveta']
    check('o menu da peça traz as 11 opções na ordem', falso.operadores == esperados, str(falso.operadores))
    window.definir_selecao(sessao, [])
    falso = _LayoutFalso()
    menu_classe.draw(_MenuFalso(falso), bpy.context)
    check('o menu do vazio traz prateleira, divisória, matriz e gaveta',
          falso.operadores == ['caffmob.armario_v2_inserir_prateleira',
                               'caffmob.armario_v2_inserir_divisoria',
                               'caffmob.armario_v2_inserir_matriz',
                               'caffmob.armario_v2_inserir_gaveta'], str(falso.operadores))


def ensaio_menu_operadores(raiz, sessao):
    """Bug 2: cada opção do menu preto chama seu operador sem erro."""
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 522.0)      # prat-2 (z 515..530)
    resultado = bpy.ops.caffmob.armario_v2_window_medida('EXEC_DEFAULT', medida=600.0, eixo='LARGURA')
    check('Medida do armário executa', resultado == {'FINISHED'}, str(resultado))
    resultado = bpy.ops.caffmob.armario_v2_window_mover()
    check('Mover começa a edição', resultado == {'FINISHED'}
          and (sessao.edicao or {}).get('modo') == 'MOVER', str(resultado))
    window.encerrar_edicao(sessao, bpy.context, confirmar=False)
    resultado = bpy.ops.caffmob.armario_v2_window_redimensionar()
    check('Redimensionar começa a edição', resultado == {'FINISHED'}
          and (sessao.edicao or {}).get('modo') == 'REDIMENSIONAR', str(resultado))
    ok, motivo = window.editar_por_delta(sessao, 10.0)     # 15 -> 25 mm, chapa padrão (a grade é de 5 mm)
    check('Redimensionar para chapa padrão anda', ok, motivo)
    ok, avisos = window.encerrar_edicao(sessao, bpy.context, confirmar=True)
    espessura = next(d.espessura for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('Redimensionar grava 25 mm', ok and abs(espessura - 25.0) < 1e-6, f'{espessura}')
    resultado = bpy.ops.caffmob.armario_v2_window_redimensionar()
    ok, motivo = window.editar_por_delta(sessao, -5.0)     # 25 -> 20 mm, decimal válido (decisão 11: 6–25 mm)
    check('Redimensionar para 20 mm aceita', ok, motivo)
    espessura = next(d.espessura for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('a espessura vira 20 mm depois do redimensionar', abs(espessura - 20.0) < 1e-6, f'{espessura}')
    window.encerrar_edicao(sessao, bpy.context, confirmar=False)
    espessura = next(d.espessura for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('cancelar o gesto volta a espessura para 25 mm', abs(espessura - 25.0) < 1e-6, f'{espessura}')
    resultado = bpy.ops.caffmob.armario_v2_window_fixar_largura()
    check('Fixar largura na prateleira recusa sem quebrar', resultado == {'CANCELLED'}, str(resultado))
    espessura = next(d.espessura for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('a prateleira não vira um bloco de 270 mm', abs(espessura - 25.0) < 1e-6, f'{espessura}')
    antes = len(ops.divisoes_do_armario(raiz.btm_armario))
    resultado = bpy.ops.caffmob.armario_v2_inserir_prateleira()
    check('Adicionar prateleira executa', resultado == {'FINISHED'}
          and len(ops.divisoes_do_armario(raiz.btm_armario)) == antes + 1, str(resultado))
    resultado = bpy.ops.caffmob.armario_v2_window_lote(acao='ESPELHAR')
    check('Espelhar executa', resultado == {'FINISHED'}, str(resultado))
    # A gaveta avulsa é o que o menu "Adicionar gaveta" chama: vem depois do inserir, no mesmo fluxo.
    resultado = bpy.ops.caffmob.armario_v2_inserir_gaveta()
    check('Adicionar gaveta responde sem erro', resultado in ({'FINISHED'}, {'CANCELLED'}), str(resultado))
    resultado = bpy.ops.caffmob.armario_v2_window_lote(acao='APAGAR')
    check('Apagar executa', resultado == {'FINISHED'}, str(resultado))
    check('Apagar remove a peça clicada da cena', peca_com_origem(raiz, 'prat-2') is None)


def ensaio_girar_rotacionar(raiz, sessao):
    """Bug 2: Girar e Rotacionar trocam o papel da peça sem erro (o uid é mantido).

    Decisão 12 (2026-12-05): o giro PRESERVA a posição e a espessura — a peça nova fica centrada na linha
    do centro da antiga (vão interno 570 x 770 mm), com a mesma espessura. A volta devolve o papel e a
    espessura, não a posição exata ao longo do eixo.
    """
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 522.0)      # prat-2 (z 515..530)
    resultado = bpy.ops.caffmob.armario_v2_window_girar()
    divisao = next(d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('Girar troca prateleira por divisória', resultado == {'FINISHED'} and divisao.eixo == vaos.VERTICAL,
          f'{resultado} {divisao.eixo}')
    check('Girar preserva a espessura', abs(divisao.espessura - 15.0) < 1e-6, f'{divisao.espessura}')
    check('Girar centra a divisória no meio da largura',
          abs(divisao.posicao + divisao.espessura / 2.0 - 570.0 / 2.0) < 5.0, f'pos {divisao.posicao}')
    resultado = bpy.ops.caffmob.armario_v2_window_rotacionar()
    divisao = next(d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('Rotacionar devolve divisória a prateleira', resultado == {'FINISHED'} and divisao.eixo == vaos.HORIZONTAL,
          f'{resultado} {divisao.eixo}')
    check('Rotacionar preserva a espessura', abs(divisao.espessura - 15.0) < 1e-6, f'{divisao.espessura}')
    check('Rotacionar centra a prateleira no meio da altura',
          abs(divisao.posicao + divisao.espessura / 2.0 - 770.0 / 2.0) < 5.0, f'pos {divisao.posicao}')
    check('o uid sobrevive ao giro', peca_com_origem(raiz, 'prat-2') is not None)


def ensaio_girar_espessura_decimal(raiz, sessao):
    """Decisão 12: a peça de 15,5 mm gira sem perder o decimal — nem no Girar, nem no Rotacionar, nem na cena.

    Montagem de uma prateleira só: com outra prateleira no mesmo vão, a divisória girada ocupa só a faixa
    abaixo dela (regra pré-existente da repartição do vão), e a altura da cena não seria a do vão inteiro.
    """
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 522.0)      # prat-2 (z 515..530,5)
    check('a prateleira decimal é a prat-2', window.uid_selecionado(sessao) == 'prat-2',
          window.uid_selecionado(sessao))
    resultado = bpy.ops.caffmob.armario_v2_window_girar()
    divisao = next(d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('Girar troca a prateleira decimal por divisória',
          resultado == {'FINISHED'} and divisao.eixo == vaos.VERTICAL, f'{resultado} {divisao.eixo}')
    check('Girar preserva os 15,5 mm', abs(divisao.espessura - 15.5) < 1e-6, f'{divisao.espessura}')
    objeto = peca_com_origem(raiz, 'prat-2')
    dim = tuple(round(v * 1000.0, 1) for v in objeto.dimensions) if objeto is not None else ()
    check('a divisória mede 15,5 x 150 x 770 mm na cena', dim == (15.5, 150.0, 770.0), str(dim))
    resultado = bpy.ops.caffmob.armario_v2_window_rotacionar()
    divisao = next(d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-2')
    check('Rotacionar devolve a prateleira decimal',
          resultado == {'FINISHED'} and divisao.eixo == vaos.HORIZONTAL, f'{resultado} {divisao.eixo}')
    check('Rotacionar preserva os 15,5 mm', abs(divisao.espessura - 15.5) < 1e-6, f'{divisao.espessura}')
    objeto = peca_com_origem(raiz, 'prat-2')
    dim = tuple(round(v * 1000.0, 1) for v in objeto.dimensions) if objeto is not None else ()
    check('a prateleira mede 570 x 150 x 15,5 mm na cena', dim == (570.0, 150.0, 15.5), str(dim))


def ensaio_fixar_divisoria(raiz, sessao):
    """Bug 2: Fixar largura numa divisória vertical fecha a folga sem mudar a espessura."""
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 22.0, 400.0)     # div-1 (x 15..30, z 15..785)
    check('a divisória a fixar é a div-1', window.uid_selecionado(sessao) == 'div-1',
          window.uid_selecionado(sessao))
    resultado = bpy.ops.caffmob.armario_v2_window_fixar_largura()
    divisao = next(d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'div-1')
    check('Fixar largura na divisória executa', resultado == {'FINISHED'}, str(resultado))
    check('a divisória encosta na lateral sem mudar a espessura',
          abs(divisao.posicao - 555.0) < 1e-6 and abs(divisao.espessura - 15.0) < 1e-6,
          f'pos {divisao.posicao} esp {divisao.espessura}')


def ensaio_apagar_mover(raiz, sessao):
    """Bug 3 + sequência do vídeo: apagar a prateleira de cima apaga ela; mover a de baixo move ela."""
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 522.0)      # prat-2 (z 515..530)
    _root, item, alvo = ops_window._estrutura_da_selecao(sessao)
    check('apagar resolve a peça clicada', item is not None and item.uid == 'prat-2',
          getattr(item, 'uid', None))
    antes = len(ops.divisoes_do_armario(raiz.btm_armario))
    ops.gravar_divisoes(raiz.btm_armario, vaos.remover(ops.divisoes_do_armario(raiz.btm_armario), 'prat-2'))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('apagar remove só a segunda', gerou and len(ops.divisoes_do_armario(raiz.btm_armario)) == antes - 1,
          '; '.join(avisos))
    check('a segunda sumiu da cena', peca_com_origem(raiz, 'prat-2') is None)
    check('a primeira continua', peca_com_origem(raiz, 'prat-1') is not None)
    spec = ops.spec_do_armario(raiz)
    check('o preview reflete na hora (sem a peça)',
          all(d.get('origem_uid') != 'prat-2'
              for d in build.pecas(spec, ops.divisoes_do_armario(raiz.btm_armario), [], [])))
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 272.0)      # prat-1 (z 265..280)
    alvos = window.objetos_da_selecao(raiz, sessao)
    check('o arraste pega a peça clicada (não a outra)',
          len(alvos) == 1 and alvos[0].btm_armario_parte.origem == 'prat-1',
          [o.name for o in alvos])
    ok, motivo = window.iniciar_edicao(sessao, 'MOVER')
    check('mover inline começa', ok, motivo)
    ok, motivo = window.editar_por_delta(sessao, 50.0)
    check('mover inline anda', ok, motivo)
    ok, avisos = window.encerrar_edicao(sessao, bpy.context, confirmar=True)
    pos = next(d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-1')
    check('mover inline muda a posição certa', ok and abs(pos - 300.0) < 1e-6, f'{pos}')


def ensaio_portas(raiz, sessao):
    """Bug 4: Off oculta sem destruir, On restaura a MESMA porta, o botão bate com a cena."""
    armario = raiz.btm_armario
    check('sem porta, o botão fica desabilitado', not window.portas_do_armario(armario))
    resultado = bpy.ops.caffmob.armario_v2_window_toggle(alvo='PORTAS')
    check('o toggle recusa sem porta', resultado == {'CANCELLED'}, str(resultado))
    armario.porta_ativa = True
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o armário com porta gera', gerou, '; '.join(avisos))
    porta = peca_com_origem(raiz, 'PORTA 1') or next(
        (o for o in raiz.children if getattr(o, 'btm_armario_parte', None) is not None
         and o.btm_armario_parte.papel in ('PORTA', 'FOLHA')), None)
    check('a porta existe na cena', porta is not None)
    check('com porta, o botão vale', window.portas_do_armario(armario))
    nome = porta.name if porta is not None else ''
    loc = tuple(porta.location) if porta is not None else ()
    dim = tuple(porta.dimensions) if porta is not None else ()
    resultado = bpy.ops.caffmob.armario_v2_window_toggle(alvo='PORTAS')
    check('o toggle desliga', resultado == {'FINISHED'} and not sessao.mostrar_portas, str(resultado))
    check('a porta continua na cena com Off', peca_com_origem(raiz, 'PORTA 1') is not None
          or next((o for o in raiz.children if o.name == nome), None) is not None)
    check('a porta continua ativa no spec com Off', bool(armario.porta_ativa))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o Gerar com Off não destrói a porta', gerou and next(
        (o for o in raiz.children if o.name == nome), None) is not None, '; '.join(avisos))
    spec = ops.spec_do_armario(raiz)
    todas = build.pecas(spec, ops.divisoes_do_armario(armario), [], [])
    check('o preview tem a porta na lista sem filtro',
          any(d['papel'] in preview_mod.PAPEIS_PORTA for d in todas))
    # A mesma conta de `preview.desenhar_preview`: com Off, as peças de porta saem da lista desenhada.
    desenhadas = [d for d in todas if sessao.mostrar_portas or d['papel'] not in preview_mod.PAPEIS_PORTA]
    check('o preview esconde a porta com Off',
          all(d['papel'] not in preview_mod.PAPEIS_PORTA for d in desenhadas))
    resultado = bpy.ops.caffmob.armario_v2_window_toggle(alvo='PORTAS')
    check('o toggle religa', resultado == {'FINISHED'} and sessao.mostrar_portas, str(resultado))
    depois = next((o for o in raiz.children if o.name == nome), None)
    check('a mesma porta volta', depois is not None and tuple(depois.location) == loc
          and tuple(depois.dimensions) == dim, getattr(depois, 'name', None))


def ensaio_duplicar(raiz, sessao):
    """Bug 5: duplicar a mesma prateleira 3x pelo menu preto, com arraste entre cada uma."""
    sessao.hits = hits_espelhados(raiz)
    clicar(sessao, 0.0, 672.0)      # prat-1 (z 665..680)
    check('a prateleira a duplicar é a prat-1', window.uid_selecionado(sessao) == 'prat-1',
          window.uid_selecionado(sessao))
    for indice, arraste in enumerate((300.0, 150.0, 100.0)):
        resultado = bpy.ops.caffmob.armario_v2_window_duplicar()
        check(f'duplicar #{indice + 1} pelo menu preto', resultado == {'FINISHED'}, str(resultado))
        check(f'a edição DUPLICAR abre na cópia #{indice + 1}',
              (sessao.edicao or {}).get('modo') == 'DUPLICAR', str(sessao.edicao))
        ok, motivo = window.editar_por_delta(sessao, arraste)
        check(f'a cópia #{indice + 1} afasta com o arraste', ok, motivo)
        ok, avisos = window.encerrar_edicao(sessao, bpy.context, confirmar=True)
        check(f'a duplicação #{indice + 1} confirma', ok, '; '.join(avisos))
        sessao.hits = hits_espelhados(raiz)
        clicar(sessao, 0.0, 672.0)  # selecionar a original de novo para a próxima duplicação
    divisoes = ops.divisoes_do_armario(raiz.btm_armario)
    posicoes = sorted(d.posicao for d in divisoes)
    check('as 3 cópias existem em posições distintas', posicoes == [650.0, 765.0, 815.0, 965.0], str(posicoes))
    check('as cópias têm uids próprios', len({d.uid for d in divisoes}) == 4)
    check('sem erro GEO depois de duplicar 3x', validar.violacoes_da_raiz(raiz) == [],
          str(validar.violacoes_da_raiz(raiz)))
    check('o salvar não fica bloqueado', panel_window._erros(raiz) == [], str(panel_window._erros(raiz)))
    spec = ops.spec_do_armario(raiz)
    for divisao in divisoes:
        if divisao.uid == 'prat-1':
            continue
        _novas, movida, motivo = vaos.mover(list(divisoes), spec, divisao.uid, 5.0)
        check(f'a cópia a {divisao.posicao:g} mm move', movida is not None, motivo)


def ensaio_divisoria_dentro(raiz, sessao):
    """Bug 6: a divisória nasce dentro do armário e o mover em lote anda 10 mm, não 10 m."""
    resultado = bpy.ops.caffmob.armario_v2_inserir_divisoria()
    check('inserir divisória pelo menu', resultado == {'FINISHED'}, str(resultado))
    divisoes = ops.divisoes_do_armario(raiz.btm_armario)
    check('uma divisória no meio do vão', len(divisoes) == 1 and abs(divisoes[0].posicao - 285.0) < 1e-6,
          str([(d.uid, d.posicao) for d in divisoes]))
    objeto = peca_com_origem(raiz, divisoes[0].uid) if divisoes else None
    check('a divisória existe na cena', objeto is not None)
    if objeto is not None:
        dim = tuple(round(v * 1000.0, 1) for v in objeto.dimensions)
        check('a divisória mede 15 x 150 x 770 mm', dim == (15.0, 150.0, 770.0), str(dim))
        import mathutils
        mundos = [objeto.matrix_world @ mathutils.Vector(c) for c in objeto.bound_box]
        cx = (min(v.x for v in mundos) + max(v.x for v in mundos)) / 2.0
        cz = (min(v.z for v in mundos) + max(v.z for v in mundos)) / 2.0
        check('a divisória fica dentro da caixa (centro a menos de meia largura)',
              abs(cx) < 0.3 and 0.0 <= cz <= 0.8, f'centro ({cx:.3f}, {cz:.3f})')
        sessao.hits = hits_espelhados(raiz)
        clicar(sessao, 7.0, 400.0)      # dentro do rect da divisória (x 0..15, z 15..785)
        x_antes = objeto.location.x
        quantas = window.aplicar_lote(raiz, sessao, 'MOVER_DIR', 10.0)
        check('o mover em lote anda 10 mm (não 10 m)',
              quantas == 1 and abs(objeto.location.x - (x_antes + 0.01)) < 1e-6,
              f'{x_antes} -> {objeto.location.x}')
        check('a peça continua dentro do armário depois do toque', abs(objeto.location.x) < 0.3,
              f'{objeto.location.x}')
        ajuste = next((a for a in raiz.btm_armario.ajustes
                       if a.uid == objeto.btm_armario_parte.uid), None)
        check('o ajuste gravado é 0,01 m (não 10 m)',
              ajuste is not None and abs(ajuste.dx - 0.01) < 1e-6,
              f'{getattr(ajuste, "dx", None)}')
        window.aplicar_lote(raiz, sessao, 'MOVER_ESQ', 10.0)
        check('o mover de volta devolve a peça', abs(objeto.location.x - x_antes) < 1e-6,
              f'{objeto.location.x}')


def main():
    try:
        # Bug 1 + Bug 2: armário 600 x 800 x 150 com 2 prateleiras (o do vídeo).
        divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                    vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_selecao_cota(raiz, sessao)
        ensaio_menu_unico(sessao)
        ensaio_menu_operadores(raiz, sessao)
        # Bug 2: Girar/Rotacionar numa montagem própria (o giro move a peça, então o inserir não cabe depois dele).
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_girar_rotacionar(raiz, sessao)
        # Decisão 12: Girar/Rotacionar numa prateleira de 15,5 mm (o giro não pode zerar o decimal).
        raiz, sessao = montar_armario(divisoes=[
            vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.5)])
        ensaio_girar_espessura_decimal(raiz, sessao)
        # Bug 2: Fixar largura numa divisória vertical (montagem própria, 1 divisória a 300 mm).
        raiz, sessao = montar_armario(
            divisoes=[vaos.Divisao('div-1', vaos.VERTICAL, 's0', 300.0, vaos.MOVEL, 15.0)])
        ensaio_fixar_divisoria(raiz, sessao)
        # Bug 3 + sequência do vídeo: apagar a de cima, mover a de baixo.
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_apagar_mover(raiz, sessao)
        # Bug 4: armário com porta.
        raiz, sessao = montar_armario(divisoes=divisoes)
        ensaio_portas(raiz, sessao)
        # Bug 5: armário 1000 x 2000 x 560 com uma prateleira a 650 mm.
        raiz, sessao = montar_armario(largura=1000.0, altura=2000.0, profundidade=560.0,
                                      divisoes=[vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 650.0,
                                                            vaos.MOVEL, 15.0)])
        ensaio_duplicar(raiz, sessao)
        # Bug 6: armário 600 x 800 x 150 sem divisões, inserir uma.
        raiz, sessao = montar_armario()
        ensaio_divisoria_dentro(raiz, sessao)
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
    print('\nOK: todos os ensaios 043 passaram', flush=True)


main()
