"""Onda 1 do editor de armário v2 no Blender: identidade, menu único de contexto, vistas, edição e desfazer
(029, T022; bug 043).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_janela.py

Sem sessão gráfica o ensaio cobre a máquina de estados da janela (sessão, menu de contexto, vistas, edição pelo
núcleo e cancelamento), como já acontece na 028. A aparência do menu e das vistas não é conferida aqui: para isso,
abrir a janela com interface e olhar a tela.

Cobre: exclusão de peça selecionada resolvida por `origem`, menu de contexto único com as 11 opções, as quatro
vistas e o desfazer de um passo por gesto.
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
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.armario_v2 import window  # noqa: E402
from caffmob_draw.selection import component_props, component_select  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA ') + nome + (f' ({detalhe})' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _contexto():
    """Contexto de uma área qualquer com janela, para os operadores nativos do Blender."""
    janela = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
    if janela is None:
        return None
    area = next(iter(janela.screen.areas), None)
    if area is None:
        return None
    regiao = next((r for r in area.regions if r.type == 'WINDOW'), None)
    return bpy.context.temp_override(window=janela, area=area, region=regiao)


def registrar_propriedades():
    """Registra os grupos de propriedades que o ensaio usa (com --factory-startup o add-on não está ligado)."""
    if not hasattr(bpy.types.Object, 'btm_armario'):
        props_mod.register()
    if not hasattr(bpy.types.Scene, 'btm_component_select'):
        component_props.register()


def montar_armario():
    """Armário de 1000 × 2000 × 560 mm com uma divisória e uma prateleira, já gerado."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 1000.0
    armario.altura = 2000.0
    armario.profundidade = 560.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    ops.semear_contrato(cena, forcar=True)
    ops.gravar_divisoes(armario, [vaos.Divisao('div-1', vaos.VERTICAL, 's0', 400.0, vaos.MOVEL, 15.0),
                                  vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0.b', 650.0, vaos.MOVEL, 15.0)])
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('armário gerado com as duas peças', gerou, '; '.join(avisos))
    return raiz


def peca_com_origem(raiz, uid):
    """Objeto de chapa cuja `origem` é o `uid` da divisão."""
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and getattr(parte, 'origem', '') == uid:
            return filho
    return None


def ensaio_identidade(raiz, sessao):
    objeto = peca_com_origem(raiz, 'div-1')
    check('a chapa da divisória traz a origem', objeto is not None)
    if objeto is None:
        return
    item = {'nome': objeto.name, 'vista': 'FRONTAL', 'papel': objeto.btm_armario_parte.papel}
    window.definir_selecao(sessao, [item])
    check('uid_selecionado resolve pelo origem', window.uid_selecionado(sessao) == 'div-1',
          window.uid_selecionado(sessao))
    check('os objetos da seleção são resolvidos', [o.name for o in window.objetos_da_selecao(raiz, sessao)] ==
          [objeto.name])


def ensaio_exclusao_fresca(raiz, sessao):
    """T043: a divisória recém-gerada resolve pelo `origem` antes de qualquer edição."""
    from caffmob_draw.armario_v2 import ops_window

    objeto = peca_com_origem(raiz, 'div-1')
    if objeto is None:
        check('exclusão de divisória recém-gerada', False, 'peça da divisória ausente')
        return
    item = {'nome': objeto.name, 'vista': 'FRONTAL', 'papel': objeto.btm_armario_parte.papel}
    window.definir_selecao(sessao, [item])
    root, alvo, _divisao = ops_window._estrutura_da_selecao(sessao)
    check('a divisória recém-gerada resolve para a estrutura', root is raiz and alvo is not None
          and alvo.uid == 'div-1', f'{root} {alvo}')
    check('o uid da divisória recém-gerada é o esperado', window.uid_selecionado(sessao) == 'div-1',
          window.uid_selecionado(sessao))


def ensaio_exclusao(raiz, sessao):
    objeto = peca_com_origem(raiz, 'div-1')
    if objeto is None:
        check('exclusão da peça selecionada', False, 'peça da divisória ausente')
        return
    armario = raiz.btm_armario
    antes = len(armario.divisoes)
    ops.gravar_divisoes(armario, vaos.remover(ops.divisoes_do_armario(armario), 'div-1'))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('exclusão por uid remove só a divisória', gerou and len(armario.divisoes) == antes - 1,
          '; '.join(avisos))
    check('a chapa da divisória sumiu da cena', peca_com_origem(raiz, 'div-1') is None)
    check('a seleção obsoleta tem mensagem própria', bool(window.recusa_da_selecao(raiz, sessao)))
    check('a seleção obsoleta não devolve uid', window.uid_selecionado(sessao) == '')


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


def ensaio_menu(sessao):
    # Bug 043: o menu branco de toque longo (4 s) foi removido; o menu de contexto da janela é só o preto, com as
    # opções dos dois menus reunidas (mais Adicionar prateleira/gaveta no vão ativo).
    for nome in ('iniciar_toque', 'toque_expirou', 'abrir_menu', 'fechar_menu', 'menu_aberto'):
        check(f'o toque longo não existe mais ({nome})', not hasattr(window, nome))
    for nome in ('ITENS_LONGO', 'layout_longo', 'acao_no_ponto'):
        check(f'o desenho do menu branco não existe mais ({nome})', not hasattr(menu, nome))
    menu_classe = ops_window.BTM_MT_ArmarioV2WindowContext
    window.definir_selecao(sessao, [{'nome': 'Prateleira', 'vista': 'FRONTAL', 'papel': 'PRATELEIRA',
                                     'origem_uid': 'prat-1'}])
    falso = _LayoutFalso()
    menu_classe.draw(_MenuFalso(falso), bpy.context)
    esperados = ['caffmob.armario_v2_window_girar', 'caffmob.armario_v2_window_duplicar',
                 'caffmob.armario_v2_window_medida', 'caffmob.armario_v2_window_mover',
                 'caffmob.armario_v2_window_rotacionar', 'caffmob.armario_v2_window_redimensionar',
                 'caffmob.armario_v2_window_fixar_largura', 'caffmob.armario_v2_window_lote',
                 'caffmob.armario_v2_window_lote', 'caffmob.armario_v2_inserir_prateleira',
                 'caffmob.armario_v2_criar_bloco_gavetas']
    check('o menu da peça traz as 11 opções na ordem', falso.operadores == esperados, str(falso.operadores))
    window.definir_selecao(sessao, [])
    falso = _LayoutFalso()
    menu_classe.draw(_MenuFalso(falso), bpy.context)
    check('o menu do vazio traz prateleira, divisória, matriz e gaveta',
          falso.operadores == ['caffmob.armario_v2_inserir_prateleira',
                               'caffmob.armario_v2_inserir_divisoria',
                               'caffmob.armario_v2_inserir_matriz',
                               'caffmob.armario_v2_criar_bloco_gavetas'], str(falso.operadores))


def ensaio_vistas(sessao):
    check('a frontal é a única no começo', window.vistas_da_sessao(sessao) == ('FRONTAL',))
    for vista in ('PLANTA', 'DIREITA', 'ESQUERDA'):
        window.alternar_vista(sessao, vista)
    quatro = window.vistas_da_sessao(sessao)
    check('as quatro vistas ficam ligadas', quatro == ('FRONTAL', 'PLANTA', 'DIREITA', 'ESQUERDA'), str(quatro))
    caixas = interacao.layout_em_grade(len(quatro), 900.0, 600.0)
    check('a grade desenha as quatro vistas', len(caixas) == 4)
    window.alternar_vista(sessao, 'FRONTAL')
    check('a frontal não pode ser removida', window.vistas_da_sessao(sessao)[0] == 'FRONTAL')
    window.definir_atalho_de_vista(sessao, 'SPLIT')
    check('o atalho SPLIT volta a frontal + direita',
          window.vistas_da_sessao(sessao) == ('FRONTAL', 'DIREITA'), str(window.vistas_da_sessao(sessao)))


def ensaio_edicao(raiz, sessao):
    objeto = next((f for f in raiz.children
                   if getattr(f, 'btm_armario_parte', None) is not None
                   and f.btm_armario_parte.papel == 'PRATELEIRA'), None)
    if objeto is None:
        check('edição da prateleira', False, 'prateleira ausente')
        return
    window.definir_selecao(sessao, [{'nome': objeto.name, 'vista': 'FRONTAL', 'papel': 'PRATELEIRA'}])
    ok, motivo = window.iniciar_edicao(sessao, 'MOVER')
    check('Mover começa na peça escolhida', ok, motivo)
    antes = next((d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-1'), 0.0)
    ok, motivo = window.editar_por_delta(sessao, 25.0)
    depois = next((d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-1'), 0.0)
    check('Mover anda na grade de 5 mm', ok and abs((depois - antes) - 25.0) < 1e-6, f'{antes} -> {depois} {motivo}')
    contexto = _contexto()
    if contexto is None:
        check('confirmação num passo de desfazer', False, 'sem janela para o desfazer')
        return
    with contexto:
        ok, avisos = window.encerrar_edicao(sessao, bpy.context, confirmar=True)
    check('soltar confirma a edição', ok and sessao.edicao is None, '; '.join(avisos))

    ok, motivo = window.iniciar_edicao(sessao, 'MOVER')
    check('a segunda edição começa', ok, motivo)
    window.editar_por_delta(sessao, 50.0)
    window.encerrar_edicao(sessao, bpy.context, confirmar=False)
    voltou = next((d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == 'prat-1'), 0.0)
    check('Esc devolve a posição da partida', abs(voltou - depois) < 1e-6, f'{voltou} != {depois}')

    with contexto:
        try:
            resultado = bpy.ops.ed.undo()
        except RuntimeError as erro:
            resultado = str(erro)
    if bpy.app.background:
        # O desfazer do Blender não roda em `--background` (poll exige janela com interface): o passo de desfazer é
        # empilhado por `encerrar_edicao`, mas só a execução com interface prova o Ctrl+Z.
        print('PULADO desfazer do Blender: indisponível em --background; conferir com a janela aberta', flush=True)
    else:
        check('o desfazer do Blender responde', resultado == {'FINISHED'}, str(resultado))


def ensaio_componente(raiz, sessao):
    cena = bpy.context.scene
    cena.btm_component_select = True
    hits = [{'nome': f.name, 'vista': 'FRONTAL', 'modulo': 'm1',
             'papel': f.btm_armario_parte.papel}
            for f in raiz.children if getattr(f, 'btm_armario_parte', None) is not None]
    hits.append({'nome': 'fora-do-modulo', 'vista': 'FRONTAL', 'modulo': 'm2', 'papel': 'PRATELEIRA'})
    expandidos = component_select.expandir_componente(hits, hits[0] if hits else None)
    check('a seleção por componente inscreve a subárvore do módulo', len(expandidos) == len(hits) - 1,
          f'{len(expandidos)} != {len(hits) - 1}')
    cena.btm_component_select = False


def main():
    registrar_propriedades()
    raiz = montar_armario()
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    try:
        ensaio_identidade(raiz, sessao)
        ensaio_exclusao_fresca(raiz, sessao)
        ensaio_menu(sessao)
        ensaio_vistas(sessao)
        ensaio_edicao(raiz, sessao)
        ensaio_exclusao(raiz, sessao)
        ensaio_componente(raiz, sessao)
    finally:
        window.encerrar_sessao()
        if hasattr(bpy.types.Scene, 'btm_component_select'):
            component_props.unregister()
        if hasattr(bpy.types.Object, 'btm_armario'):
            props_mod.unregister()
    print(f'\n{len(FALHAS)} falha(s)' + (': ' + ', '.join(FALHAS) if FALHAS else ''), flush=True)
    if FALHAS:
        sys.exit(1)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
