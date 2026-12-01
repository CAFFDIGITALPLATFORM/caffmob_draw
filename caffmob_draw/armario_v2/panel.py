"""Painel do construtor de armário v2 na vista 3D (feature 017, T023; feature 028, T001).

Desde a 028 o painel da barra lateral (N → CAFFMob Draw) é **só a porta de entrada**: a ferramenta mora inteira na
janela própria do construtor (`window.open_editor` + `panel_window`), com as sete abas, a lista de peças e as ações. O
painel mostra o essencial — o armário escolhido, as medidas e o aviso de chapa — e o botão que abre a janela. Nada de
abas, campos de divisória ou de gaveta aqui: eram duas superfícies para a mesma ferramenta e a barra lateral ficava
ilegível (RN-22 revisada).

- **Armário escolhido**: a seleção vence o recuo para a coleção do construtor (`raiz_da_selecao`, `raiz_da_cena`).
- **Módulo de biblioteca**: antes de converter, o painel mostra a aba do módulo (`ponte.desenhar_modulo`), que é quem
  oferece Gerar pelo motor novo e a conversão peça por peça (RN-21, D-13).
- **Móvel da construção antiga** (RN-23, RF-26): só o aviso de que a edição exige recriar pelo motor novo.
- **Sem armário**: o botão de abrir a janela e a caixa de conversão peça por peça (020), com a marcação de papel e a
  separação da malha.

O desenho do painel só lê: desenhar não escreve na cena.
"""

import bpy  # type: ignore

from ..data.i18n import tr
from . import build
from . import chapas as chapas_mod
from . import ops
from . import ponte
from . import validar
from . import window as win_mod

CATEGORIA = "CAFFMob Draw"
ABAS = win_mod.ABAS          # as sete abas da janela, na ordem do painel dela


# Armário da cena -------------------------------------------------------------------------------------------------
def raiz_da_selecao(context):
    """Armário v2 da seleção ativa, subindo a hierarquia; `None` quando a seleção não é de um armário v2."""
    return build.raiz_de(getattr(context, 'active_object', None))


def raiz_da_cena(context):
    """Armário v2 da seleção ativa ou, sem seleção de peça, o primeiro da coleção do construtor."""
    obj = raiz_da_selecao(context)
    if obj is not None:
        return obj
    colecao = bpy.data.collections.get(build.COLECAO)
    if colecao is None:
        return None
    for candidato in colecao.objects:
        if build.e_raiz(candidato):
            return candidato
    return None


def movel_antigo(context):
    """Móvel do construtor anterior na seleção: tem os grupos do editor 2D e não tem `btm_armario` (D-14).

    Módulo de biblioteca fica de fora: desde T026 ele é editável pelo motor novo, pela ponte de `ponte.py` (RN-21).
    """
    obj = getattr(context, 'active_object', None)
    if ponte.modulo_da_selecao(context) is not None:
        return False
    return ops.e_construcao_antiga(obj)


def peca_da_selecao(context):
    """Peça do armário v2 na seleção ativa, ou `None`.

    O grupo `btm_armario_parte` existe em **todo** `Object`, vazio por padrão, então testar se ele está preenchido
    aceitava qualquer objeto da cena. A peça é o objeto com papel gravado e a raiz v2 acima (`build.raiz_de`), o mesmo
    critério de root do resto do pacote (T033/T034).
    """
    obj = getattr(context, 'active_object', None)
    parte = getattr(obj, 'btm_armario_parte', None) if obj is not None else None
    if parte is None or not parte.papel:
        return None
    return obj if build.raiz_de(obj) is not None else None


def _peca_escolhida(context):
    obj = peca_da_selecao(context)
    return obj.name if obj is not None else ''


# Desenho ---------------------------------------------------------------------------------------------------------
def _cabecalho(layout, context, raiz, spec, contrato):
    """Título, medidas, estado da chapa e o botão que abre a ferramenta na janela própria."""
    topo = layout.box()
    titulo = topo.row(align=True)
    titulo.label(text=tr("Construtor de Armários"), icon='MESH_CUBE')
    medidas = topo.row(align=True)
    medidas.label(text=tr("{} × {} × {} mm").format(f"{spec.largura:g}", f"{spec.altura:g}",
                                                    f"{spec.profundidade:g}"), icon='FULLSCREEN_ENTER')

    motivos = chapas_mod.pode_gerar(contrato)
    erros = validar.violacoes_da_raiz(raiz) if raiz is not None else []
    if erros:
        topo.label(text=tr("{} erro(s) de geometria").format(len(erros)), icon='ERROR')
    elif motivos:
        topo.label(text=tr("Contrato de chapas pendente"), icon='INFO')
    else:
        topo.label(text=tr("Chapa OK ({}×{})").format(f"{contrato.comprimento_max:g}",
                                                      f"{contrato.largura_max:g}"), icon='CHECKMARK')

    # O botão grande: a ferramenta mora na janela, não na barra lateral.
    coluna = topo.column()
    coluna.scale_y = 1.4
    coluna.operator("caffmob.armario_v2_window_open", text=tr("Abrir Janela do Construtor"),
                    icon='FULLSCREEN_ENTER')


def _estado(layout, context, raiz):
    """Linha de estado enxuta: a peça escolhida e o vão ativo. O resto fica na janela."""
    escolhida = _peca_escolhida(context)
    caixa = layout.box()
    caixa.label(text=tr("Peça escolhida: {}").format(escolhida) if escolhida else tr("Nenhuma peça escolhida"),
                icon='RESTRICT_SELECT_OFF')
    caixa.label(text=tr("Vão ativo: {}").format(ops.vao_ativo(raiz.btm_armario)), icon='MOD_LENGTH')


def draw_painel(layout, context):
    """Corpo do painel: a porta de entrada do construtor, separada da classe para a fumaça desenhar num layout falso.

    A seleção vence o recuo para a coleção: com um módulo de biblioteca escolhido, a aba do módulo aparece mesmo que
    haja outro armário v2 na cena (RN-21, D-13).
    """
    raiz = raiz_da_selecao(context)
    modulo = ponte.modulo_da_selecao(context)
    if raiz is None and modulo is not None:
        ponte.desenhar_modulo(layout, context, modulo)
        return
    raiz = raiz_da_cena(context)
    if movel_antigo(context) and raiz is None:
        caixa = layout.box()
        caixa.label(text=tr("Este móvel é da construção antiga: recrie pelo construtor novo para editar"),
                    icon='ERROR')
        return
    if raiz is None:
        coluna = layout.column()
        coluna.scale_y = 1.4
        coluna.operator("caffmob.armario_v2_window_open", text=tr("Abrir Janela do Construtor"),
                        icon='FULLSCREEN_ENTER')
        ponte.desenhar_conversao(layout, context)
        return
    spec = ops.spec_do_armario(raiz)
    contrato = ops.contrato_da_cena(context.scene)
    _cabecalho(layout, context, raiz, spec, contrato)
    _estado(layout, context, raiz)


class BTM_PT_ArmarioV2(bpy.types.Panel):
    """Construtor do armário v2: a porta de entrada da ferramenta, que mora na janela própria"""

    bl_label = "Construtor de Armário v2"
    bl_idname = "BTM_PT_armario_v2"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORIA

    @classmethod
    def poll(cls, context):
        return (ponte.modulo_da_selecao(context) is not None or raiz_da_cena(context) is not None
                or movel_antigo(context))

    def draw(self, context):
        draw_painel(self.layout, context)


classes = (BTM_PT_ArmarioV2,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
