"""Assistente de conversão peça por peça em armário v2, desenhado na própria vista 3D (feature 028, item 4).

O caminho antigo da conversão (`ponte.desenhar_conversao`) exigia abrir o menu de cada peça e marcar o papel num
`operator_menu_enum`, uma peça por vez, sem dizer qual era o próximo papel. Aqui o usuário escolhe **Converter em →
Armário** no botão direito e a própria vista passa a guiar:

- um cartão no canto superior esquerdo mostra o papel da vez, a lista dos seis papéis com ✓ nos já marcados e a dica
  dos atalhos;
- cada clique esquerdo marca a malha sob o cursor com o papel da vez e avança para o próximo;
- **Espaço** pula o papel da vez (um armário sem fundo ou sem porta é válido), **Enter** converte com o que está
  marcado (chama `caffmob.armario_v2_converter_pecas`, o mesmo operador da aba do painel) e **Esc** cancela.

O assistente só escreve a marca de papel (`ponte.PROP_PAPEL`) nos objetos clicados; a conversão em si continua no
operador de `ponte`, que não gera peças nem move nada (RN-02). Ao sair por qualquer caminho as marcas que ele mesmo
pôs são limpas e o handler de desenho é removido — nada sobra no Blender depois do Esc ou da conversão.
"""

import bpy  # type: ignore
from bpy_extras import view3d_utils  # type: ignore

from ..canvas2d import draw
from ..data.i18n import tr
from ..hb_gpu_draw import get_visible_window_bounds
from . import ponte

PAPEIS = (
    ('lateral_esq', "Lateral esquerda"),
    ('lateral_dir', "Lateral direita"),
    ('base_inf', "Base inferior"),
    ('base_sup', "Base superior"),
    ('fundo', "Fundo"),
    ('porta', "Porta"),
)
PAPEIS_VALIDOS = tuple(chave for chave, _rotulo in PAPEIS)

LARGURA_CARTAO = 356          # pixels (cabe a dica inteira, medida em 12 px)
MARGEM = 16
ALTURA_LINHA = 16
ENCHIMENTO = 10
TITULO = "Converter em armário"

_state = [None]               # {'passo': int, 'marcadas': [nomes], 'handler': handle}


# Contexto ----------------------------------------------------------------------------------------------------------
def _area_de_vista(context):
    """Área `VIEW_3D` para o cartão: a do evento, ou a primeira da tela quando o modal nasce de um popup.

    O menu de contexto desenha e executa em contexto sem área (`context.area is None`); sem esta busca o assistente
    abria sem redesenhar a vista e o cartão só aparecia no próximo movimento do mouse (029).
    """
    area = getattr(context, 'area', None)
    if area is not None and area.type == 'VIEW_3D':
        return area
    janela = getattr(context, 'window', None)
    if janela is None:
        janelas = getattr(getattr(context, 'window_manager', None), 'windows', ())
        janela = janelas[0] if janelas else None
    tela = getattr(janela, 'screen', None) if janela is not None else None
    for candidata in getattr(tela, 'areas', ()) or ():
        if candidata.type == 'VIEW_3D':
            return candidata
    return None


# Estado -----------------------------------------------------------------------------------------------------------
def marcadas():
    """Nomes das peças que o assistente marcou nesta sessão."""
    return list(_state[0]['marcadas']) if _state[0] is not None else []


def papel_da_vez():
    """Chave do papel da vez, ou None quando os seis já foram percorridos."""
    estado = _state[0]
    if estado is None or estado['passo'] >= len(PAPEIS):
        return None
    return PAPEIS[estado['passo']][0]


def _limpar_marcas(context):
    """Tira a marca de papel só dos objetos que o assistente marcou (as marcas do usuário ficam)."""
    for nome in marcadas():
        obj = bpy.data.objects.get(nome)
        if obj is not None and obj.get(ponte.PROP_PAPEL):
            del obj[ponte.PROP_PAPEL]
    if context is not None and context.view_layer is not None:
        context.view_layer.update()


# Desenho ----------------------------------------------------------------------------------------------------------
def _cartao(context):
    """(x, y, w, h) do cartão, em pixels da região, dentro da parte visível da vista.

    A vista desenha o `POST_PIXEL` **antes** de compor as sobreposições, e com "Região sobreposta" (padrão do Blender)
    a região da janela se estende por baixo da barra de ferramentas e do cabeçalho. Ancorado na borda crua, o cartão
    nascia escondido: o título ficava sob o cabeçalho e o começo de cada linha sob a barra da esquerda (028, A001).
    `get_visible_window_bounds` é o mesmo cálculo que o HUD e a biblioteca usam para não cair nessa armadilha.
    """
    linhas = len(PAPEIS) + 4
    altura = linhas * ALTURA_LINHA + 2 * ENCHIMENTO
    x_min, x_max, _y_min, y_max = get_visible_window_bounds(getattr(context, 'area', None))
    if x_max <= x_min or y_max <= 0:                 # sem área (ou desenho fora da vista): borda da região
        regiao = getattr(context, 'region', None)
        if regiao is None:                           # nem área nem região: não há onde ancorar o cartão
            return None
        x_min, x_max, y_max = 0, regiao.width, regiao.height
    largura = min(LARGURA_CARTAO, max(120.0, x_max - x_min - 2 * MARGEM))
    return (x_min + MARGEM, y_max - MARGEM - altura, largura, altura)


def desenhar():
    """Corpo do handler `POST_PIXEL`: o cartão do assistente. Só lê a cena."""
    estado = _state[0]
    context = bpy.context
    if estado is None or getattr(context, 'region', None) is None:
        return
    if getattr(getattr(context, 'space_data', None), 'type', None) != 'VIEW_3D':
        return
    retangulo = _cartao(context)
    if retangulo is None:
        return
    sh = draw.begin()
    try:
        draw.rect(sh, retangulo, draw.COLORS['panel'])
        draw.outline(sh, retangulo, draw.COLORS['border'])
        x = retangulo[0] + ENCHIMENTO
        y = retangulo[1] + retangulo[3] - ENCHIMENTO - ALTURA_LINHA
        draw.text(x, y, TITULO, draw.COLORS['text'])
        y -= ALTURA_LINHA
        atual = papel_da_vez()
        for chave, rotulo in PAPEIS:
            feito = chave in estado['marcadas_papeis']
            prefixo = "✓" if feito else ("→" if chave == atual else "·")
            cor = draw.COLORS['text'] if chave == atual else draw.COLORS['muted']
            draw.text(x, y, f"{prefixo} {rotulo}", cor)
            y -= ALTURA_LINHA
        y -= ALTURA_LINHA / 2.0
        dica = ("Clique nas peças · Espaço pula · Enter converte · Esc cancela"
                if atual is not None else "Enter converte · Esc cancela")
        draw.text(x, y, dica, draw.COLORS['muted'])
    finally:
        draw.end()


def _desenhar():
    try:
        desenhar()
    except (ReferenceError, RuntimeError):
        return


# Operador ---------------------------------------------------------------------------------------------------------
class BTM_OT_ArmarioV2ConverterAssistente(bpy.types.Operator):
    """Converte peças soltas em armário v2 com um passo a passo desenhado na vista 3D"""
    bl_idname = "caffmob.armario_v2_converter_assistente"
    bl_label = "Converter em armário (assistente)"

    _timer = None

    @classmethod
    def poll(cls, context):
        """Só exige o modo objeto: o assistente se abre pelo menu de contexto, onde `context.area` é `None`.

        Exigir `VIEW_3D` no `poll` era o que mantinha o item "Armário" fora do submenu "Converter em" (029); a vista
        para desenhar o cartão é resolvida no `invoke`, por `_area_de_vista`.
        """
        if context.mode != 'OBJECT':
            cls.poll_message_set(tr("Saia do modo de edição para converter em armário"))
            return False
        return True

    def invoke(self, context, event):
        self._area = _area_de_vista(context)
        if _state[0] is not None:
            self.report({'WARNING'}, tr("O assistente de conversão já está aberto"))
            return {'CANCELLED'}
        _state[0] = {'passo': 0, 'marcadas': [], 'marcadas_papeis': set()}
        # A peça ativa entra como primeira lateral: é o caminho que o usuário já descreveu (peça escolhida primeiro).
        self._marcar(context, context.active_object)
        _state[0]['handler'] = bpy.types.SpaceView3D.draw_handler_add(_desenhar, (), 'WINDOW', 'POST_PIXEL')
        context.window_manager.modal_handler_add(self)
        # Timer próprio (028, item 9): sem ele o modal só terminava no próximo evento da janela, e um estado já
        # encerrado por outra via deixava o operador pendurado na sessão.
        self._timer = context.window_manager.event_timer_add(0.25, window=context.window)
        self._redesenhar()
        return {'RUNNING_MODAL'}

    def _redesenhar(self):
        area = getattr(self, '_area', None) or _area_de_vista(bpy.context)
        if area is not None:
            area.tag_redraw()

    def _parar_timer(self, context):
        if self._timer is None:
            return
        try:
            context.window_manager.event_timer_remove(self._timer)
        except (RuntimeError, AttributeError):
            pass
        self._timer = None

    def _marcar(self, context, obj):
        """Marca o objeto com o papel da vez e avança; devolve o papel marcado, ou None."""
        estado = _state[0]
        papel = papel_da_vez()
        if estado is None or papel is None or obj is None or obj.type != 'MESH':
            return None
        if obj.name in estado['marcadas']:
            return None
        # Um papel aceita uma peça só: a marca anterior do mesmo papel cai (o mesmo critério do operador de marcar).
        for outro in context.scene.objects:
            if outro is not obj and outro.get(ponte.PROP_PAPEL) == papel:
                del outro[ponte.PROP_PAPEL]
        obj[ponte.PROP_PAPEL] = papel
        estado['marcadas'].append(obj.name)
        estado['marcadas_papeis'].add(papel)
        estado['passo'] += 1
        return papel

    def _pick(self, context, event):
        """Malha sob o cursor, pelo raio da vista."""
        coord = (getattr(event, 'mouse_region_x', 0), getattr(event, 'mouse_region_y', 0))
        try:
            origem = view3d_utils.region_2d_to_origin_3d(context.region, context.region_data, coord)
            direcao = view3d_utils.region_2d_to_vector_3d(context.region, context.region_data, coord)
            acertou, _loc, _normal, _index, obj, _matriz = context.scene.ray_cast(
                context.evaluated_depsgraph_get(), origem, direcao)
        except (AttributeError, RuntimeError, ValueError):
            return None
        return obj if acertou and obj is not None and obj.type == 'MESH' else None

    def _encerrar(self, context):
        estado = _state[0]
        if estado is not None and estado.get('handler') is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(estado['handler'], 'WINDOW')
            except (ValueError, RuntimeError):
                pass
        _state[0] = None
        if context.area is not None:
            context.area.tag_redraw()

    def _converter(self, context):
        """Converte com o que está marcado e fecha; sem nenhuma peça marcada, avisa e continua aberto."""
        nomes = marcadas()
        if not nomes:
            self.report({'WARNING'}, tr("Marque ao menos uma peça: clique nas peças do armário"))
            return {'RUNNING_MODAL'}
        _state[0]['marcadas'] = []          # as marcas agora são do operador de conversão, não do assistente
        try:
            resultado = bpy.ops.caffmob.armario_v2_converter_pecas()
        except RuntimeError as erro:
            # O operador de conversão reprova medidas fora de faixa com `report({'ERROR'})`, e o `bpy.ops` transforma
            # isso em exceção. Sem tratar, ela escapava do modal e o assistente ficava preso em "já está aberto"
            # (o estado nunca voltava a vazio). Aqui o assistente fecha e a mensagem chega ao usuário.
            self._encerrar(context)
            self.report({'ERROR'}, str(erro))
            return {'CANCELLED'}
        self._encerrar(context)
        self._parar_timer(context)
        if 'FINISHED' not in resultado:
            self.report({'WARNING'}, tr("A conversão não aceitou as peças marcadas"))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Armário criado com {} peça(s)").format(len(nomes)))
        return {'FINISHED'}

    def modal(self, context, event):
        estado = _state[0]
        if estado is None:
            self._parar_timer(context)
            return {'CANCELLED'}
        if event.type == 'TIMER':
            return {'PASS_THROUGH'}
        if event.type == 'ESC' and event.value == 'PRESS':
            _limpar_marcas(context)
            self._encerrar(context)
            self._parar_timer(context)
            self.report({'INFO'}, tr("Conversão cancelada"))
            return {'CANCELLED'}
        if event.type in {'RIGHTMOUSE'} and event.value == 'PRESS':
            _limpar_marcas(context)
            self._encerrar(context)
            self._parar_timer(context)
            return {'CANCELLED'}
        if event.type in {'RET', 'NUMPAD_ENTER'} and event.value == 'PRESS':
            return self._converter(context)
        if event.type == 'SPACE' and event.value == 'PRESS':
            estado['passo'] += 1
            self._redesenhar()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            obj = self._pick(context, event)
            if obj is None:
                self.report({'WARNING'}, tr("Nenhuma malha sob o cursor"))
                return {'RUNNING_MODAL'}
            papel = self._marcar(context, obj)
            if papel is None:
                self.report({'INFO'}, tr("Todas as peças já foram marcadas: Enter converte"))
            self._redesenhar()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


classes = (BTM_OT_ArmarioV2ConverterAssistente,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    _state[0] = None
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
