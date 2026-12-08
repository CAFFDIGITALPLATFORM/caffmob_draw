"""Direção de abertura da porta: os quatro lados, no símbolo de giro (`GeoNodeDoorSwing`).

O símbolo guarda três entradas — `Is Left` (dobradiça), `Swing Inside` (sentido) e `Is Double` (porta dupla) — que
juntas dão **quatro direções** para a folha simples:

    Dentro e esquerda · Dentro e direita · Fora e esquerda · Fora e direita

É o que o "Modo de abrir" da porta promete; aqui a direção é lida e escrita direto nessas entradas, e a porta é
remontada (`openings.sync`) para a folha e o arco acompanharem. A janela `caffmob.door_direcao` mostra os quatro
lados para o usuário clicar — o mesmo espírito do editor de armário, com poucas opções.
"""

import bpy  # type: ignore

from ..data.i18n import tr

# chave: (rótulo, ícone, Is Left, Swing Inside)
DIRECOES = (
    ('DENTRO_ESQ', "↖ Dentro esq.", 'TRIA_UP_LEFT', True, True),
    ('DENTRO_DIR', "↗ Dentro dir.", 'TRIA_UP_RIGHT', True, False),
    ('FORA_ESQ', "↙ Fora esq.", 'TRIA_DOWN_LEFT', False, True),
    ('FORA_DIR', "↘ Fora dir.", 'TRIA_DOWN_RIGHT', False, False),
)
PADRAO = 'DENTRO_ESQ'


def _por_chave(chave):
    for dados in DIRECOES:
        if dados[0] == chave:
            return dados
    return DIRECOES[0]


def simbolo(cage):
    """Objeto do símbolo de giro da porta (o único 2D com `Swing Inside`), ou None."""
    from .. import hb_types
    for filho in getattr(cage, 'children', ()) or ():
        if not filho.get('IS_2D_ANNOTATION'):
            continue
        geo = hb_types.GeoNodeObject(filho)
        if geo.has_modifier() and geo.has_input('Swing Inside'):
            return filho
    return None


def porta(obj):
    """Caixa da porta que contém `obj`, subindo da folha ou da peça.

    O símbolo de giro não é exigido: a porta real pode não ter um (folha gerada por versão antiga ou por
    script) e mesmo assim a direção pode ser escolhida ou invertida — `definir` cria o símbolo quando falta.
    """
    while obj is not None:
        if obj.get('IS_ENTRY_DOOR_BP'):
            return obj
        obj = obj.parent
    return None


def _alvo_armario(context):
    """(raiz, folha) do armário v2 da seleção ativa, ou `(None, None)` fora de uma porta de armário.

    A folha de porta de abrir (ou a dobradiça dela) resolve para o armário dono; a raiz com porta de abrir vale
    porque o painel do armário trabalha com o armário inteiro. A porta deslizante não é alvo: ela não tem
    dobradiça para inverter (`armario_v2.direcao` avisa nesse caso).
    """
    try:
        from ..armario_v2 import direcao as direcao_armario
    except (ImportError, AttributeError):
        return None, None
    try:
        return direcao_armario.alvo(context)
    except (AttributeError, ReferenceError, TypeError):
        return None, None


def _alvo(context):
    """('abertura', caixa) ou ('armario', raiz) da seleção ativa, ou `(None, None)` sem porta."""
    ativo = getattr(context, 'active_object', None)
    caixa = porta(ativo)
    if caixa is not None:
        return 'abertura', caixa
    raiz, _folha = _alvo_armario(context)
    if raiz is not None:
        return 'armario', raiz
    return None, None


def _poll_biblioteca(context):
    """A porta da biblioteca solta também inverte (106): a folha de giro vira a dobradiça de lado."""
    try:
        from ..inspection.adapters import library_openings as lib_mod
    except (ImportError, AttributeError):
        return False
    ativo = getattr(context, 'active_object', None)
    return lib_mod.raiz_da_porta_biblioteca(ativo) is not None


def _poll_direcao(context):
    """A direção vale para a porta de parede ou para a porta de armário selecionada (044)."""
    return _alvo(context)[0] is not None


def _reativar_folha(context, raiz):
    """Ativa a primeira folha do armário regenerado, quando a folha ativa foi recriada pelo Gerar.

    O `definir`/`inverter` do armário remove as peças e as recria: o objeto ativo antigo deixa de existir e o
    Blender fica sem ativo. A reativação é o melhor esforço — sem folha (porta removida) não faz nada.
    """
    try:
        from ..armario_v2 import direcao as direcao_armario
        folha = direcao_armario.primeira_folha(raiz)
        camada = getattr(context, 'view_layer', None)
        if folha is not None and camada is not None:
            camada.objects.active = folha
    except (AttributeError, ReferenceError, TypeError):
        pass


def ler(cage):
    """Chave da direção atual (uma de `DIRECOES`), ou `None` sem símbolo."""
    from .. import hb_types
    alvo = simbolo(cage) if cage is not None else None
    if alvo is None:
        return None
    geo = hb_types.GeoNodeObject(alvo)
    dentro = bool(geo.get_input('Swing Inside'))
    esquerda = bool(geo.get_input('Is Left'))
    for chave, _rotulo, _icone, swing_inside, is_left in DIRECOES:
        if bool(swing_inside) is dentro and bool(is_left) is esquerda:
            return chave
    return None


def _direcao_da_folha(cage):
    """Direção atual lida da folha gerada (dobradiça + sentido), sem precisar do símbolo.

    A montagem grava na folha (`openings/sync`): `hinge` RIGHT quando `Is Left` e `swing_sign` OUT quando
    `Swing Inside`. Sem folha (vão vazio, portal) ou sem esses dados, None.
    """
    if cage is None:
        return None
    from . import sync
    try:
        folhas = sync.door_leaves(cage)
    except (AttributeError, ReferenceError, TypeError):
        return None
    if not folhas:
        return None
    agg = getattr(folhas[0], 'btm_aggregate', None)
    if agg is None:
        return None
    dobradica = getattr(agg, 'hinge', None)
    sentido = getattr(agg, 'swing_sign', None)
    if dobradica not in ('LEFT', 'RIGHT') or sentido not in ('IN', 'OUT'):
        return None
    esquerda = dobradica == 'RIGHT'
    dentro = sentido == 'OUT'
    for chave, _rotulo, _icone, swing_inside, is_left in DIRECOES:
        if bool(swing_inside) is dentro and bool(is_left) is esquerda:
            return chave
    return None


def _criar_simbolo(cage):
    """Cria o símbolo de giro na porta que não tem (porta feita por script ou arquivo antigo).

    Mesmo caminho do `create_placed_object` do modal: símbolo 2D filho da caixa, com os drivers das medidas.
    """
    from .. import hb_types
    if cage is None:
        return None
    novo = hb_types.GeoNodeDoorSwing()
    novo.create('Door Swing Annotation')
    novo.obj.parent = cage
    try:
        geo = hb_types.GeoNodeCage(cage)
        dim_x, dim_y = geo.var_input('Dim X', 'dim_x'), geo.var_input('Dim Y', 'dim_y')
        novo.driver_input('Dim X', 'dim_x', [dim_x])
        novo.driver_input('Dim Y', 'dim_y', [dim_y])
    except Exception:
        pass
    return novo.obj


def definir(cage, chave):
    """Escreve a direção no símbolo e remonta a porta; devolve os avisos."""
    from .. import hb_types
    from . import sync
    alvo = simbolo(cage) if cage is not None else None
    if alvo is None:
        alvo = _criar_simbolo(cage)          # porta sem símbolo: cria um para poder escolher a direção
    if alvo is None:
        return [tr("A porta não tem símbolo de giro: use o modo de abertura ao colocar, ou Duplicar")]
    _chave, _rotulo, _icone, swing_inside, is_left = _por_chave(chave)
    geo = hb_types.GeoNodeObject(alvo)
    geo.set_input('Swing Inside', bool(swing_inside))
    geo.set_input('Is Left', bool(is_left))
    try:
        sync.sync(bpy.context, cage, force=True)
    except Exception as exc:              # a caixa e a folha continuam valendo mesmo se a remontagem falhar
        return [tr("Não foi possível remontar a porta ({})").format(exc)]
    return []


def inverter(cage):
    """Troca a dobradiça de lado (esquerda ↔ direita), mantendo o sentido de abertura.

    Sem símbolo, a direção atual é lida da folha gerada (`_direcao_da_folha`) e o símbolo é criado por
    `definir`, como ao escolher a direção; sem folha para ler, avisa como antes.
    """
    atual = ler(cage)
    if atual is None:
        atual = _direcao_da_folha(cage)
    if atual is None:
        return [tr("A porta não tem símbolo de giro para inverter")]
    oposto = {'DENTRO_ESQ': 'DENTRO_DIR', 'DENTRO_DIR': 'DENTRO_ESQ',
              'FORA_ESQ': 'FORA_DIR', 'FORA_DIR': 'FORA_ESQ'}[atual]
    return definir(cage, oposto)



class BTM_OT_DoorDirecaoAplicar(bpy.types.Operator):
    """Aplica a direção escolhida na porta (chamado pelos quatro botões da janela)"""

    bl_idname = "caffmob.door_direcao_aplicar"
    bl_label = "Aplicar direção da porta"
    bl_options = {'REGISTER', 'UNDO'}

    direcao: bpy.props.EnumProperty(
        name="Direção", items=[(chave, rotulo, "") for chave, rotulo, _icone, _i, _l in DIRECOES],
        default=PADRAO)  # type: ignore

    @classmethod
    def poll(cls, context):
        return _poll_direcao(context)

    def execute(self, context):
        tipo, alvo = _alvo(context)
        if tipo is None:
            self.report({'WARNING'}, tr("Selecione uma porta"))
            return {'CANCELLED'}
        if tipo == 'armario':
            from ..armario_v2 import direcao as direcao_armario
            for aviso in direcao_armario.definir(alvo, self.direcao, context):
                self.report({'WARNING'}, aviso)
            _reativar_folha(context, alvo)
            return {'FINISHED'}
        for aviso in definir(alvo, self.direcao):
            self.report({'WARNING'}, aviso)
        return {'FINISHED'}


class BTM_OT_DoorDirecao(bpy.types.Operator):
    """Escolhe para que lado a porta abre: os quatro lados, como no editor de armário"""

    bl_idname = "caffmob.door_direcao"
    bl_label = "Escolher direção da porta"
    bl_options = {'REGISTER', 'UNDO'}

    direcao: bpy.props.EnumProperty(
        name="Direção", items=[(chave, rotulo, "") for chave, rotulo, _icone, _i, _l in DIRECOES],
        default=PADRAO)  # type: ignore

    @classmethod
    def poll(cls, context):
        return _poll_direcao(context)

    def invoke(self, context, event):
        tipo, alvo = _alvo(context)
        atual = None
        if tipo == 'abertura':
            atual = ler(alvo)
        elif tipo == 'armario':
            from ..armario_v2 import direcao as direcao_armario
            atual = direcao_armario.ler(alvo)
        if atual:
            self.direcao = atual
        return context.window_manager.invoke_props_dialog(self, width=300)

    def draw(self, context):
        tipo, alvo = _alvo(context)
        atual = None
        if tipo == 'abertura':
            atual = ler(alvo)
        elif tipo == 'armario':
            from ..armario_v2 import direcao as direcao_armario
            atual = direcao_armario.ler(alvo)
        coluna = self.layout.column(align=True)
        coluna.label(text=tr("Para que lado a folha abre"), icon='ANIM')
        grade = coluna.grid_flow(columns=2, even_columns=True, align=True)
        for chave, rotulo, icone, _dentro, _esq in DIRECOES:
            botao = grade.operator("caffmob.door_direcao_aplicar", text=rotulo, icon=icone,
                                   depress=(chave == atual))
            botao.direcao = chave
        coluna.separator()
        if tipo == 'armario':
            coluna.label(text=tr("A dobradiça vai para o lado escolhido e o arco do overlay acompanha"),
                         icon='INFO')
        else:
            coluna.label(text=tr("A dobradiça vai para o lado escolhido e o arco acompanha"), icon='INFO')
        coluna.operator("caffmob.door_inverter_lado", text=tr("Inverter a folha"), icon='ARROW_LEFTRIGHT')

    def execute(self, context):          # OK do diálogo aplica a direção do campo
        return bpy.ops.caffmob.door_direcao_aplicar(direcao=self.direcao)


class BTM_OT_DoorInverterLado(bpy.types.Operator):
    """Troca a dobradiça de lado: o giro inverte (horário ↔ anti-horário) e o sentido se mantém"""

    bl_idname = "caffmob.door_inverter_lado"
    bl_label = "Inverter a folha"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if _poll_direcao(context):
            return True
        return _poll_biblioteca(context)

    def execute(self, context):
        tipo, alvo = _alvo(context)
        if tipo is None:
            return self._inverter_biblioteca(context)
        if tipo == 'armario':
            from ..armario_v2 import direcao as direcao_armario
            antes = direcao_armario.ler(alvo)
            avisos = direcao_armario.inverter(alvo, context=context)
            if avisos:
                for aviso in avisos:
                    self.report({'WARNING'}, aviso)
                return {'CANCELLED'}
            _reativar_folha(context, alvo)
            self.report({'INFO'}, tr("{} → {}").format(antes, direcao_armario.ler(alvo)))
            return {'FINISHED'}
        antes = ler(alvo)
        avisos = inverter(alvo)
        if avisos:
            for aviso in avisos:
                self.report({'WARNING'}, aviso)
            return {'CANCELLED'}
        self.report({'INFO'}, tr("{} → {}").format(antes, ler(alvo)))
        return {'FINISHED'}

    def _inverter_biblioteca(self, context):
        """Inverte a porta da biblioteca solta (106): vira a dobradiça de cada folha de giro.

        A folha vira folha de verdade no primeiro toque (o adaptador converte); a de correr não tem
        dobradiça para inverter e avisa. A folha fecha antes de virar, como o inverter do armário, que
        regenera fechado; com o pivô movido à mão (`btm_leaf_manual_base`) o inverter recusa, porque o
        pivô não acompanharia a dobradiça.
        """
        from ..aggregates import apply as apply_mod
        from ..inspection import fronts as fronts_mod
        from ..inspection.adapters import library_openings as lib_mod
        ativo = getattr(context, 'active_object', None)
        if lib_mod.raiz_da_porta_biblioteca(ativo) is None:
            self.report({'WARNING'}, tr("Selecione uma porta"))
            return {'CANCELLED'}
        frentes = lib_mod.fronts_for_object(ativo, context.scene)
        if not frentes:
            self.report({'WARNING'}, tr("Selecione uma porta"))
            return {'CANCELLED'}
        if any(frente.kind == fronts_mod.SLIDING for frente in frentes):
            self.report({'WARNING'}, tr("A porta deslizante não tem dobradiça para inverter"))
            return {'CANCELLED'}
        viradas = 0
        for frente in frentes:
            folha = frente.obj
            if getattr(folha.btm_aggregate, 'hinge', '') not in ('LEFT', 'RIGHT'):
                self.report({'WARNING'}, tr("A folha não tem dobradiça para inverter"))
                return {'CANCELLED'}
            if 'btm_leaf_manual_base' in folha:
                self.report({'WARNING'},
                            tr("O pivô da folha foi movido à mão: o inverter não move a folha"))
                return {'CANCELLED'}
            apply_mod._write(folha, 'open_value', 0.0)          # fecha antes de virar
            folha.btm_aggregate.hinge = ('RIGHT' if folha.btm_aggregate.hinge == 'LEFT'
                                         else 'LEFT')          # o update refaz o pivô
            viradas += 1
        self.report({'INFO'}, tr("{} folha(s) invertida(s)").format(viradas))
        return {'FINISHED'}


classes = (BTM_OT_DoorDirecaoAplicar, BTM_OT_DoorDirecao, BTM_OT_DoorInverterLado)
_addon_keymaps = []


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    # Atalho: Ctrl+Shift+I. O Ctrl+I do Blender é "Inverter seleção" (3D View), então não pode ser usado.
    gerenciador = bpy.context.window_manager
    config = gerenciador.keyconfigs.addon if gerenciador else None
    if config is not None:
        mapa = config.keymaps.new(name='Object Mode', space_type='EMPTY')
        # Recarregar o módulo zera `_addon_keymaps` e o item antigo fica órfão no keymap: tira qualquer item
        # com este operador antes de pôr o novo, para não acumular atalhos duplicados.
        for item in [i for i in mapa.keymap_items if i.idname == BTM_OT_DoorInverterLado.bl_idname]:
            mapa.keymap_items.remove(item)
        _addon_keymaps.clear()
        item = mapa.keymap_items.new(BTM_OT_DoorInverterLado.bl_idname, 'I', 'PRESS', ctrl=True, shift=True)
        _addon_keymaps.append((mapa, item))


def unregister():
    for mapa, item in _addon_keymaps:
        try:
            mapa.keymap_items.remove(item)
        except (ReferenceError, RuntimeError):
            pass
    _addon_keymaps.clear()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
