"""Galeria de cores da abertura (porta e janela): branca (padrão), madeira, alumínio e vidro.

A porta e a janela nascem **brancas** — o acabamento padrão. A galeria é a mesma para as duas e aparece:
- na aba CONSTRUTOR, na seção Aberturas (escolhe o acabamento da próxima abertura a colocar);
- com uma abertura selecionada (aplica na hora, sem refazer a colocação).

O acabamento mora em dois lugares, e a galeria escreve nos dois: no estado da biblioteca (`btm_library.opening_material`,
o padrão das próximas) e em `btm_opening_real.opening_material` de cada abertura selecionada, cujo `update` já remonta
as peças (`openings.sync`).
"""

import bpy  # type: ignore

from ..data.i18n import tr
from . import props as props_mod

PADRAO = 'branca'
# (chave, rótulo, ícone): o ícone dá a pinta da cor no botão, sem precisar de imagem.
ACABAMENTOS = (
    ('branca', "Branca", 'COLOR_WHITE'),
    ('madeira', "Madeira", 'COLOR_BROWN'),
    ('aluminio', "Alumínio", 'COLOR_LIGHT'),
    ('blindex', "Blindex", 'COLOR_BLUE'),
)


def estado_da_biblioteca(context):
    """`btm_library` da sessão (o mesmo objeto do painel BIBLIOTECA), ou None."""
    gerenciador = getattr(context, 'window_manager', None)
    return getattr(gerenciador, 'btm_library', None) if gerenciador is not None else None


def atual(context):
    """Acabamento escolhido para a próxima abertura (o da biblioteca, com reserva no padrão)."""
    estado = estado_da_biblioteca(context)
    return str(getattr(estado, 'opening_material', '') or PADRAO)


def aberturas_da_selecao(context):
    """Aberturas (porta/janela) na seleção, considerando a raiz do componente."""
    achadas = []
    for obj in getattr(context, 'selected_objects', ()) or ():
        alvo = obj
        while alvo is not None:
            if getattr(alvo, 'btm_opening_real', None) is not None and alvo.get('IS_OPENING'):
                break
            if alvo.get('IS_ENTRY_DOOR_BP') or alvo.get('IS_WINDOW_BP') or alvo.get('caffmob_tipo') == 'abertura':
                break
            alvo = alvo.parent
        if alvo is not None and alvo not in achadas:
            achadas.append(alvo)
    return achadas


def aplicar(context, acabamento):
    """Grava o acabamento nas próximas aberturas e nas que estão selecionadas; devolve quantas mudaram."""
    acabamento = str(acabamento or PADRAO)
    estado = estado_da_biblioteca(context)
    if estado is not None and hasattr(estado, 'opening_material'):
        try:
            estado.opening_material = acabamento
        except TypeError:            # sessão aberta com o enum antigo: passa a valer no próximo carregamento
            pass
    mudadas = 0
    for abertura in aberturas_da_selecao(context):
        dados = getattr(abertura, 'btm_opening_real', None)
        if dados is None or not hasattr(dados, 'opening_material'):
            continue
        try:
            if dados.opening_material != acabamento:
                dados.opening_material = acabamento      # o update remonta as peças com o material novo
                mudadas += 1
        except TypeError:            # idem: enum antigo na memória desta sessão
            continue
    return mudadas


class BTM_OT_OpeningFinish(bpy.types.Operator):
    """Escolhe o acabamento da abertura: branca, madeira, alumínio ou vidro"""

    bl_idname = "caffmob.opening_finish"
    bl_label = "Acabamento da abertura"
    bl_options = {'REGISTER', 'UNDO'}

    acabamento: bpy.props.EnumProperty(name="Acabamento", items=props_mod.MATERIAL_ITEMS,
                                       default=PADRAO)  # type: ignore

    def execute(self, context):
        mudadas = aplicar(context, self.acabamento)
        rotulo = dict((chave, texto) for chave, texto, _icone in ACABAMENTOS).get(self.acabamento, self.acabamento)
        if mudadas:
            self.report({'INFO'}, tr("Acabamento {} em {} abertura(s)").format(rotulo, mudadas))
        else:
            self.report({'INFO'}, tr("Acabamento das próximas aberturas: {}").format(rotulo))
        return {'FINISHED'}


def draw(layout, context):
    """Caixa da galeria de cores: quatro botões, o atual marcado."""
    caixa = layout.box()
    caixa.label(text=tr("Acabamento da abertura"), icon='COLOR')
    escolhido = atual(context)
    grade = caixa.grid_flow(columns=4, even_columns=True, align=True)
    for chave, rotulo, icone in ACABAMENTOS:
        botao = grade.operator("caffmob.opening_finish", text=rotulo, icon=icone,
                               depress=(chave == escolhido))
        botao.acabamento = chave
    if aberturas_da_selecao(context):
        caixa.label(text=tr("Aplicar muda a abertura selecionada"), icon='INFO')
    else:
        caixa.label(text=tr("Vale para a próxima porta ou janela"), icon='INFO')


classes = (BTM_OT_OpeningFinish,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
