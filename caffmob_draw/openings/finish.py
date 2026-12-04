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


def _e_abertura(obj):
    """`obj` é abertura: caixa da parede (modal) ou raiz vinda da biblioteca (`btm_plane` = OPENING)."""
    if obj is None:
        return False
    if obj.get('IS_ENTRY_DOOR_BP') or obj.get('IS_WINDOW_BP') or obj.get('caffmob_tipo') == 'abertura':
        return True
    if getattr(getattr(obj, 'btm_opening_real', None), 'kind', 'NONE') in ('DOOR', 'DOUBLE_DOOR', 'WINDOW',
                                                                          'OPEN_DOOR'):
        return True
    plano = getattr(obj, 'btm_plane', None)
    return bool(plano is not None and getattr(plano, 'object_kind', '') == 'OPENING')


def aberturas_da_selecao(context):
    """Aberturas (porta/janela) na seleção, subindo da peça até a raiz."""
    achadas = []
    for obj in getattr(context, 'selected_objects', ()) or ():
        alvo = obj
        while alvo is not None and not _e_abertura(alvo):
            alvo = alvo.parent
        if alvo is not None and alvo not in achadas:
            achadas.append(alvo)
    return achadas


def _remontar_da_biblioteca(abertura, acabamento):
    """Refaz as peças da abertura vinda da biblioteca com o acabamento pedido.

    A abertura da biblioteca é uma raiz simples (não é a caixa da parede), então o `update` do
    `btm_opening_real` não a remonta: aqui as malhas são refeitas pelo mesmo caminho do insert.
    """
    import bpy  # type: ignore
    from . import build, door_core, window_core
    dados = getattr(abertura, 'btm_opening_real', None)
    if dados is None:
        return False
    pecas = [filho for filho in abertura.children if filho.type == 'MESH']
    if not pecas:
        return False
    from mathutils import Vector  # type: ignore
    guardada_w = float(abertura.get('btm_opening_w') or 0.0)
    guardada_h = float(abertura.get('btm_opening_h') or 0.0)
    if guardada_w > 0.0 and guardada_h > 0.0:
        largura, altura = guardada_w, guardada_h
    else:
        cantos = [filho.matrix_world @ Vector(canto) for filho in pecas for canto in filho.bound_box]
        largura = max(ponto.x for ponto in cantos) - min(ponto.x for ponto in cantos)
        altura = max(ponto.z for ponto in cantos) - min(ponto.z for ponto in cantos)
        abertura['btm_opening_w'] = float(largura)      # grava para as próximas trocas não crescerem a peça
        abertura['btm_opening_h'] = float(altura)
    modelo = dados.opening_model or 'porta_giro_almofadada'
    janela = dados.kind == 'WINDOW'
    parede = 0.15
    if janela:
        partes = window_core.window_parts(largura, altura, parede, model=modelo, material=acabamento)
    else:
        folha_l, folha_a = door_core.leaf_size(largura, altura, model=modelo)
        partes = door_core.door_parts(folha_l, folha_a, parede, model=modelo, material=acabamento)
    colecao = (abertura.users_collection or (bpy.context.scene.collection,))[0]
    for filho in pecas:
        malha = filho.data
        bpy.data.objects.remove(filho, do_unlink=True)
        if malha is not None and malha.users == 0:
            bpy.data.meshes.remove(malha)
    for chave, objeto in build.build(partes, colecao, window=janela).items():
        objeto.parent = abertura
        objeto['caffmob_papel'] = str(chave)
    return True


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
                dados.opening_material = acabamento      # caixa da parede: o update remonta as peças
                mudadas += 1
        except TypeError:            # idem: enum antigo na memória desta sessão
            continue
        # Abertura da biblioteca (raiz simples): o update não remonta, então as peças são refeitas aqui.
        if not abertura.get('IS_ENTRY_DOOR_BP') and not abertura.get('IS_WINDOW_BP'):
            if _remontar_da_biblioteca(abertura, acabamento):
                mudadas += 1 if dados.opening_material != acabamento else 0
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
