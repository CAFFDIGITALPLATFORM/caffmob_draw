"""Porta OFF no editor desativa a porta de verdade; ligar/desligar não multiplica prateleiras (093).

Relato do Leonardo (2026-12-07): no editor, apertar "Portas: Off" + Aplicar + sair deixava a porta
no armário; apertar OFF e depois ON parecia multiplicar as prateleiras. Antes da correção:
(a) o botão só virava o flag de preview `mostrar_portas` e a porta seguia na cena e no orçamento;
(b) o caminho de reserva do Duplicar (cópia de objeto + `ajuste.duplicada`) + ciclos Gerar+sync
adotava a cópia como divisão nova a cada ciclo (+1 divisão por ciclo).

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_093_porta_off.py
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

from caffmob_draw.armario_v2 import build, ops, preview as preview_mod, vaos, window  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.selection import component_props  # noqa: E402

FALHAS = []


def registrar_propriedades():
    if not hasattr(bpy.types.Object, "btm_armario"):
        props_mod.register()
    if not hasattr(bpy.types.Scene, "btm_component_select"):
        component_props.register()
    if not ops_window.BTM_OT_ArmarioV2WindowToggle.is_registered:
        ops_window.register()
    if not ops.BTM_OT_ArmarioV2InserirPrateleira.is_registered:
        ops.register()


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def montar_armario(divisoes, porta='GIRO', deslizante_folhas=2):
    """Armário 800 x 800 x 150, 2 prateleiras + divisões pedidas, porta de giro ou deslizante, sessão aberta."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.btm_component_select = True
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 800.0
    armario.altura = 800.0
    armario.profundidade = 150.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0
    if porta == 'GIRO':
        armario.porta_ativa = True
        armario.porta_folhas = 1
    elif porta == 'DESLIZANTE':
        armario.deslizante_ativa = True
        armario.deslizante_folhas = deslizante_folhas
    ops.gravar_divisoes(armario, list(divisoes))
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('armário gerado', gerou, '; '.join(avisos))
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    sessao.snapshot = ops.snapshot_de(raiz)
    return raiz, sessao


def pecas(raiz):
    _spec, lista = preview_mod.estado_da_raiz(raiz)
    return lista


def conta(raiz, papel):
    return sum(1 for p in pecas(raiz) if p['papel'] == papel)


def cena_conta(raiz, prefixo):
    return sum(1 for f in raiz.children if f.name.startswith(prefixo))


def prateleiras(raiz):
    return sorted(d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario)
                  if d.eixo == vaos.HORIZONTAL)


def verticais(raiz):
    return sorted(d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario)
                  if d.eixo == vaos.VERTICAL)


def toggle_portas():
    """O botão real do painel: operador de alternar, não a função interna."""
    resultado = bpy.ops.caffmob.armario_v2_window_toggle(alvo='PORTAS')
    check('botão Portas executou', resultado == {'FINISHED'}, str(resultado))


def test_porta_giro_off_on():
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]
    raiz, sessao = montar_armario(divisoes, porta='GIRO')
    check('porta na cena antes', cena_conta(raiz, 'Porta') == 1, str([f.name for f in raiz.children]))
    check('porta no orçamento antes', conta(raiz, 'PORTA') == 1, str(conta(raiz, 'PORTA')))
    check('2 prateleiras antes', prateleiras(raiz) == [250.0, 500.0], str(prateleiras(raiz)))

    toggle_portas()
    check('OFF: porta some da cena', cena_conta(raiz, 'Porta') == 0, str([f.name for f in raiz.children]))
    check('OFF: porta sai do orçamento', conta(raiz, 'PORTA') == 0, str(conta(raiz, 'PORTA')))
    check('OFF: prateleiras intactas', prateleiras(raiz) == [250.0, 500.0], str(prateleiras(raiz)))
    check('OFF: guarda o tipo para o ON', raiz.btm_armario.porta_off_tipo == 'GIRO',
          str(raiz.btm_armario.porta_off_tipo))
    check('OFF: botão segue habilitado', window.portas_do_armario(raiz.btm_armario))
    check('OFF: botão mostra Off', not sessao.mostrar_portas)
    removidas = [a for a in raiz.btm_armario.ajustes if a.removida]
    check('OFF não apaga nada', not removidas, str([(a.uid, a.papel) for a in removidas]))

    toggle_portas()
    check('ON: porta volta à cena', cena_conta(raiz, 'Porta') == 1, str([f.name for f in raiz.children]))
    check('ON: porta volta ao orçamento', conta(raiz, 'PORTA') == 1, str(conta(raiz, 'PORTA')))
    check('ON: prateleiras intactas', prateleiras(raiz) == [250.0, 500.0], str(prateleiras(raiz)))
    check('ON: marca limpa', raiz.btm_armario.porta_off_tipo == 'NENHUMA',
          str(raiz.btm_armario.porta_off_tipo))
    check('ON: botão mostra On', sessao.mostrar_portas)

    # OFF e Cancelar: volta ao estado da abertura — porta ligada E botão On (não fica "Off" mentiroso).
    toggle_portas()
    check('OFF de novo: porta some', cena_conta(raiz, 'Porta') == 0)
    resultado = bpy.ops.caffmob.armario_v2_window_cancelar()
    check('Cancelar executou', resultado == {'FINISHED'}, str(resultado))
    check('Cancelar: porta volta', cena_conta(raiz, 'Porta') == 1, str([f.name for f in raiz.children]))
    check('Cancelar: botão volta a On', sessao.mostrar_portas)
    check('Cancelar: marca limpa', raiz.btm_armario.porta_off_tipo == 'NENHUMA',
          str(raiz.btm_armario.porta_off_tipo))


def test_porta_deslizante_off_on():
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0)]
    raiz, sessao = montar_armario(divisoes, porta='DESLIZANTE', deslizante_folhas=2)
    check('deslizante na cena antes', cena_conta(raiz, 'Folha') == 2, str([f.name for f in raiz.children]))
    check('deslizante no orçamento antes', conta(raiz, 'FOLHA') == 2, str(conta(raiz, 'FOLHA')))
    toggle_portas()
    check('OFF: deslizante some da cena', cena_conta(raiz, 'Folha') == 0)
    check('OFF: deslizante sai do orçamento', conta(raiz, 'FOLHA') == 0, str(conta(raiz, 'FOLHA')))
    check('OFF: guarda DESLIZANTE', raiz.btm_armario.porta_off_tipo == 'DESLIZANTE',
          str(raiz.btm_armario.porta_off_tipo))
    check('OFF: não ligou a porta de giro', not raiz.btm_armario.porta_ativa)
    toggle_portas()
    check('ON: deslizante volta (2 folhas)', cena_conta(raiz, 'Folha') == 2,
          str([f.name for f in raiz.children]))
    check('ON: volta como deslizante', bool(raiz.btm_armario.deslizante_ativa)
          and not raiz.btm_armario.porta_ativa)
    check('ON: volta ao orçamento', conta(raiz, 'FOLHA') == 2, str(conta(raiz, 'FOLHA')))


def test_folha_apagada_on_restaura():
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0)]
    raiz, sessao = montar_armario(divisoes, porta='GIRO')
    # A folha apagada de verdade continua apagada até a ação explícita (048); ligar a porta é essa ação.
    folha = next(f for f in raiz.children if f.name.startswith('Porta'))
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    folha.select_set(True)
    bpy.context.view_layer.objects.active = folha
    window.aplicar_lote(raiz, sessao, "APAGAR")
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check('folha apagada some', gerou and cena_conta(raiz, 'Porta') == 0)
    check('folha apagada fica fora do orçamento', conta(raiz, 'PORTA') == 0)
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    check('Gerar sem ação não traz a folha de volta', gerou and cena_conta(raiz, 'Porta') == 0)
    toggle_portas()  # OFF
    check('OFF com folha apagada: continua sem porta', cena_conta(raiz, 'Porta') == 0)
    toggle_portas()  # ON: a ação explícita que restaura a folha apagada
    check('ON traz a folha apagada de volta', cena_conta(raiz, 'Porta') == 1,
          str([f.name for f in raiz.children]))
    check('ON: volta ao orçamento', conta(raiz, 'PORTA') == 1, str(conta(raiz, 'PORTA')))


def test_duplicar_nao_multiplica():
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0),
                vaos.Divisao('div-1', vaos.VERTICAL, 's0', 400.0, vaos.MOVEL, 15.0)]
    raiz, sessao = montar_armario(divisoes, porta='GIRO')
    check('1 divisão vertical antes', verticais(raiz) == [400.0], str(verticais(raiz)))
    # O caminho de reserva antigo: cópia de objeto + `ajuste.duplicada` (o Duplicar de reserva fazia isto
    # com a divisão sem uid). O Gerar recria a cópia a cada vez; o sync não pode adotá-la de novo.
    original = next(f for f in raiz.children if f.name.startswith('Divisória'))
    copia = original.copy()
    copia.data = original.data.copy()
    raiz.users_collection[0].objects.link(copia)
    copia.parent = raiz
    window.registrar_duplicata(raiz, original)
    for ciclo in range(1, 5):
        gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
        mudou, info = window.sincronizar(sessao, forcar=True)
        check(f'ciclo {ciclo}: 1 divisão vertical', gerou and verticais(raiz) == [400.0],
              f"divisoes={verticais(raiz)} info={info}")
        check(f'ciclo {ciclo}: sem divisão adotada de novo', info.get('duplicatas_adotadas', 0) == 0,
              str(info))
        check(f'ciclo {ciclo}: 2 prateleiras', prateleiras(raiz) == [250.0, 500.0], str(prateleiras(raiz)))
        check(f'ciclo {ciclo}: 2 divisórias na cena (original + cópia)',
              cena_conta(raiz, 'Divisória') == 2, str([f.name for f in raiz.children]))

    # A adoção de cópia feita fora continua valendo (1ee0d56): cópia sem `ajuste.duplicada` vira divisão.
    env.clean_scene()
    raiz, sessao = montar_armario(divisoes, porta='GIRO')
    original = next(f for f in raiz.children if f.name.startswith('Divisória'))
    copia = original.copy()
    copia.data = original.data.copy()
    raiz.users_collection[0].objects.link(copia)
    copia.parent = raiz
    copia.location.x += 0.2
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('cópia fora sem ajuste é adotada como divisão', mudou
          and info.get('duplicatas_adotadas') == 1 and verticais(raiz) == [400.0, 600.0],
          f"divisoes={verticais(raiz)} info={info}")

    # O Duplicar de reserva agora cria a divisão na estrutura, sem cópia nem `ajuste.duplicada`.
    env.clean_scene()
    raiz, sessao = montar_armario(divisoes, porta='GIRO')
    divisoria = next(f for f in raiz.children if f.name.startswith('Divisória'))
    for f in list(bpy.context.selected_objects):
        f.select_set(False)
    divisoria.select_set(True)
    bpy.context.view_layer.objects.active = divisoria
    resultado = bpy.ops.caffmob.armario_v2_window_duplicar()
    check('Duplicar de reserva executou', resultado == {'FINISHED'}, str(resultado))
    check('Duplicar cria a divisão no spec', verticais(raiz) == [400.0, 415.0], str(verticais(raiz)))
    check('Duplicar não registra duplicata', not any(a.duplicada for a in raiz.btm_armario.ajustes),
          str([(a.uid, a.duplicada) for a in raiz.btm_armario.ajustes]))
    gerou, _avisos = ops.gerar_armario(raiz, bpy.context)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('Gerar+sync depois do Duplicar não multiplica', gerou and verticais(raiz) == [400.0, 415.0],
          f"divisoes={verticais(raiz)} info={info}")


def main():
    env.clean_scene()
    test_porta_giro_off_on()
    env.clean_scene()
    test_porta_deslizante_off_on()
    env.clean_scene()
    test_folha_apagada_on_restaura()
    env.clean_scene()
    test_duplicar_nao_multiplica()

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("blender_093: tudo OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
