"""Menu de contexto das peças do armário v2 (feature 017, T024; RN-10, RN-11, RN-22, D-06, RF-25).

Um gancho só em `VIEW3D_MT_object_context_menu`, por `_append`/`_remove` como o resto do pacote, com os itens filtrados
pelo armário da seleção: o objeto ativo sobe a hierarquia até quem tem `btm_armario` e, sem armário, o menu não desenha
nada.

- **Abrir/Fechar** na gaveta, na folha deslizante e na porta, com o rótulo da ação oposta ao estado (`anim.rotulo`,
  RN-10). O operador é o de `anim`, então o menu só decide o texto e o ícone. Na porta e na folha deslizante o
  item vive dentro do submenu **"Portas"** (`BTM_MT_ArmarioV2Portas`, só Abrir/Fechar — nada de terceira opção);
  na gaveta ele continua avulso, como antes.
- **Duplicar** e **Excluir** só em divisória e prateleira (RN-11). A peça de cena não guarda o `uid` da divisão que a
  gerou: a ligação é feita pelo índice do `uid` da peça na lista de `build.pecas`, contando quantas peças de divisão
  vieram antes dela — as divisões e prateleiras entram antes dos internos, então a contagem para na coleção de
  divisórias. Peça de interno cai em `posicao >= len(divisoes)` e fica sem os dois itens.
- Duplicar usa `vaos.duplicar` (meio do maior vão livre, mínimo de 80 mm de cada lado) e Excluir usa `vaos.remover`;
  as duas regravam a coleção com `ops.gravar_divisoes` e refazem as peças quando o armário já estava gerado. Se a
  geração recusar, a coleção volta ao que era.

O menu não aparece em móvel da construção antiga: sem `btm_armario` na hierarquia, nenhum item é desenhado (RN-23).
"""

import bpy  # type: ignore

from ..data.i18n import tr
from . import anim
from . import build
from . import ops
from . import vaos as vaos_mod

PAPEIS_DIVISAO = ('DIVISORIA', 'PRATELEIRA')
PAPEIS_PORTA = ('PORTA', 'FOLHA')          # a porta de giro e a folha deslizante; a gaveta não é porta


def _raiz(obj):
    """Armário v2 dono do objeto (o vazio da coleção, `build.raiz_de`)."""
    return build.raiz_de(obj)


def _peca(context):
    obj = getattr(context, 'active_object', None)
    if obj is None or getattr(obj, 'btm_armario_parte', None) is None:
        return None
    return obj


def _alvo(context):
    """(armário, peça) da seleção; `(None, None)` quando não há peça do armário v2 sob a seleção."""
    peca = _peca(context)
    if peca is None:
        return None, None
    return _raiz(peca), peca


def divisao_da_peca(raiz, obj):
    """(divisão, posição na coleção) da peça escolhida, ou `(None, None)` para interno e outros papéis.

    A linha é resolvida por `parte.origem` (RN-11); sem ela, `vaos.resolver_por_origem` cai na ordem das chapas do
    mesmo papel. O índice estrutural da chapa não identifica a divisão quando a ordem muda.
    """
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is None or parte.papel not in PAPEIS_DIVISAO:
        return None, None
    armario = raiz.btm_armario
    divisoes = ops.divisoes_do_armario(armario)
    mapa, _motivo = vaos_mod.resolver_por_origem(ops.descritores_das_pecas(raiz), divisoes)
    uid = mapa.get(obj.name)
    if not uid:
        return None, None
    for posicao, divisao in enumerate(divisoes):
        if divisao.uid == uid:
            return divisao, posicao
    return None, None


def _alvo_de_divisao(context):
    """(armário, divisão, posição) quando a seleção é divisória ou prateleira do armário."""
    raiz, peca = _alvo(context)
    if raiz is None:
        return None, None, None
    divisao, posicao = divisao_da_peca(raiz, peca)
    return raiz, divisao, posicao


def _regerar(raiz, context, anteriores, avisos_do_operador, acao):
    """Refaz as peças depois de mexer na coleção; se a geração recusar, devolve a coleção anterior."""
    if not raiz.btm_armario.gerado:
        return True
    gerou, avisos = ops.gerar_armario(raiz, context)
    for aviso in avisos:
        avisos_do_operador(aviso)
    if gerou:
        return True
    ops.gravar_divisoes(raiz.btm_armario, anteriores)
    acao.report({'WARNING'}, tr("A geração recusou a mudança: a divisória voltou ao que era"))
    return False


class BTM_OT_ArmarioV2Duplicar(bpy.types.Operator):
    """Duplica a divisória ou a prateleira no maior vão livre disponível"""

    bl_idname = "caffmob.armario_v2_duplicar"
    bl_label = "Duplicar"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _alvo_de_divisao(context)[1] is not None

    def execute(self, context):
        raiz, divisao, _posicao = _alvo_de_divisao(context)
        if raiz is None or divisao is None:
            return {'CANCELLED'}
        anteriores = ops.divisoes_do_armario(raiz.btm_armario)
        divisoes, nova, motivo = vaos_mod.duplicar(anteriores, divisao.uid, ops.spec_do_armario(raiz))
        if nova is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        ops.gravar_divisoes(raiz.btm_armario, divisoes)
        if not _regerar(raiz, context, anteriores, lambda aviso: self.report({'WARNING'}, aviso), self):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2Excluir(bpy.types.Operator):
    """Exclui a divisória ou a prateleira escolhida do armário"""

    bl_idname = "caffmob.armario_v2_excluir"
    bl_label = "Excluir"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        # A peça pode ter ficado sem linha (seleção obsoleta): o operador roda e explica, em vez de responder
        # "Nenhuma peça encontrada" (RN-11).
        peca = _peca(context)
        return peca is not None and getattr(peca.btm_armario_parte, 'papel', '') in PAPEIS_DIVISAO

    def execute(self, context):
        raiz, divisao, _posicao = _alvo_de_divisao(context)
        if raiz is None or divisao is None:
            self.report({'WARNING'},
                        tr("Seleção desatualizada: a peça não corresponde mais à estrutura do armário"))
            return {'CANCELLED'}
        anteriores = ops.divisoes_do_armario(raiz.btm_armario)
        ops.gravar_divisoes(raiz.btm_armario, vaos_mod.remover(anteriores, divisao.uid))
        if not _regerar(raiz, context, anteriores, lambda aviso: self.report({'WARNING'}, aviso), self):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2Girar(bpy.types.Operator):
    """Troca a divisoria por prateleira e a prateleira por divisoria, mantendo a proporcao no vao"""

    bl_idname = "caffmob.armario_v2_girar"
    bl_label = "Girar (divisória <-> prateleira)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _alvo_de_divisao(context)[1] is not None

    def execute(self, context):
        raiz, divisao, _posicao = _alvo_de_divisao(context)
        if raiz is None or divisao is None:
            self.report({'WARNING'}, tr("Selecione uma divisória ou prateleira do armário"))
            return {'CANCELLED'}
        anteriores = ops.divisoes_do_armario(raiz.btm_armario)
        divisoes, nova, motivo = vaos_mod.girar(anteriores, divisao.uid, ops.spec_do_armario(raiz))
        if nova is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        ops.gravar_divisoes(raiz.btm_armario, divisoes)
        if not _regerar(raiz, context, anteriores, lambda aviso: self.report({'WARNING'}, aviso), self):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2ApagarPeca(bpy.types.Operator):
    """Apaga a peca para valer: grava o ajuste de remocao e regera, entao o Gerar nao traz a peca de volta"""

    bl_idname = "caffmob.armario_v2_apagar_peca"
    bl_label = "Apagar peça"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        raiz, peca = _alvo(context)
        return raiz is not None and peca is not None

    def execute(self, context):
        from . import window as win
        raiz, peca = _alvo(context)
        if raiz is None or peca is None:
            self.report({'WARNING'}, tr("Selecione uma peça do armário"))
            return {'CANCELLED'}
        ajuste = win._ajuste_de(raiz, peca)
        if ajuste is None:
            self.report({'WARNING'}, tr("Esta peça não tem ajuste para gravar"))
            return {'CANCELLED'}
        ajuste.removida = True
        ops.gerar_armario(raiz, context)
        return {'FINISHED'}


def desenhar_menu(layout, context):
    """Itens do menu de contexto para a peça sob a seleção; sem armário v2, nada é desenhado."""
    raiz, peca = _alvo(context)
    if raiz is None or peca is None:
        return
    layout.separator()
    layout.operator("caffmob.armario_v2_window_open", text=tr("Abrir janela do construtor"), icon='WINDOW')
    if peca is not None:
        layout.operator("caffmob.armario_v2_apagar_peca", text=tr("Apagar peça"), icon='TRASH')
    if anim.animavel(peca):
        layout.separator()
        if getattr(peca.btm_armario_parte, 'papel', '') in PAPEIS_PORTA:
            # A porta (giro ou correr) abre/fecha dentro do submenu "Portas": só o item de alternância, com o
            # rótulo da ação oposta ao estado — sem terceira opção de animação (a animação é o próprio abrir).
            layout.menu(BTM_MT_ArmarioV2Portas.bl_idname, text=tr("Portas"),
                        icon='TRIA_DOWN' if anim.estado(peca) else 'TRIA_RIGHT')
        else:
            # Gaveta (e o resto animável que não é porta): o item avulso de antes, sem submenu.
            layout.operator("caffmob.armario_v2_alternar", text=anim.rotulo(peca),
                            icon='TRIA_DOWN' if anim.estado(peca) else 'TRIA_RIGHT')
    if divisao_da_peca(raiz, peca)[0] is not None:
        layout.separator()
        layout.operator("caffmob.armario_v2_duplicar", text=tr("Duplicar"), icon='DUPLICATE')
        layout.operator("caffmob.armario_v2_excluir", text=tr("Excluir"), icon='X')
        layout.operator("caffmob.armario_v2_girar", text=tr("Girar (divisória <-> prateleira)"),
                        icon='LOOP_BACK')


class BTM_MT_ArmarioV2Portas(bpy.types.Menu):
    """Submenu "Portas" do botão direito: só Abrir/Fechar, com o rótulo da ação oposta ao estado.

    Um único item de alternância (`caffmob.armario_v2_alternar`, o mesmo da janela do construtor): porta fechada
    mostra "Abrir", porta aberta mostra "Fechar", e apertar anima a porta abrindo/fechando — a animação é o
    próprio abrir, não há opção separada de "animar". Sem porta animável sob a seleção o submenu nem é oferecido
    (ver `desenhar_menu`); sem curso a porta não anima e o item some em vez de fingir que abriu.
    """

    bl_idname = "BTM_MT_ArmarioV2Portas"
    bl_label = "Portas"

    def draw(self, context):
        layout = self.layout
        _raiz, peca = _alvo(context)
        if peca is None or not anim.animavel(peca):
            return
        if getattr(peca.btm_armario_parte, 'papel', '') not in PAPEIS_PORTA:
            return
        layout.operator("caffmob.armario_v2_alternar", text=anim.rotulo(peca),
                        icon='TRIA_DOWN' if anim.estado(peca) else 'TRIA_RIGHT')


def _menu(self, context):
    desenhar_menu(self.layout, context)


classes = (BTM_OT_ArmarioV2Duplicar, BTM_OT_ArmarioV2Excluir, BTM_OT_ArmarioV2Girar,
           BTM_OT_ArmarioV2ApagarPeca, BTM_MT_ArmarioV2Portas)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_MT_object_context_menu.append(_menu)


def unregister():
    bpy.types.VIEW3D_MT_object_context_menu.remove(_menu)
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)


# Valor inline da edição (029, T016/T018; RN-03) ---------------------------------------------------------------------

MARGEM_MENU = 6.0
COR_VALOR_FUNDO = (0.122, 0.149, 0.188, 1.0)
COR_VALOR_TEXTO = (0.984, 0.988, 0.996, 1.0)


def _retangulo(shader, x0, y0, x1, y1, cor):
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    batch = batch_for_shader(shader, 'TRI_FAN', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _texto(texto, x, y, cor, tamanho=11):
    import blf  # type: ignore

    blf.size(0, tamanho)
    blf.position(0, x, y, 0.0)
    blf.color(0, *cor[:3], 1.0)
    blf.draw(0, texto)


ROTULOS_LADO_INLINE = {'esq': 'esq', 'dir': 'dir', 'baixo': 'baixo', 'cima': 'cima'}


def _rotulo_inline(edicao):
    """O que o valor inline mede (P5 da análise do vídeo do editor, 2026-12-08).

    O número sozinho ("120 mm") não diz a referência — e no MOVER ela mudava sem avisar (a distância até a
    vizinha mais próxima, de um lado ou do outro). O rótulo nomeia a referência: o lado da vizinha no MOVER,
    a espessura no REDIMENSIONAR, a peça original no DUPLICAR.
    """
    modo = str(edicao.get('modo') or '')
    if modo == 'REDIMENSIONAR':
        return 'espessura'
    if modo == 'DUPLICAR':
        return 'da original'
    lado = str(edicao.get('lado_min') or '')
    if lado not in ROTULOS_LADO_INLINE:
        lado = str(edicao.get('lado') or '')
    return ROTULOS_LADO_INLINE.get(lado, 'à vizinha')


def texto_inline(sessao):
    """Texto do campo inline do modo corrente, em mm e com a referência (string vazia sem edição)."""
    edicao = getattr(sessao, 'edicao', None)
    if not edicao:
        return ''
    rotulo = _rotulo_inline(edicao)
    if edicao.get('campo'):
        return f"{rotulo} {edicao['campo']} mm"
    return f"{rotulo} {float(edicao.get('valor', 0.0)):g} mm"


def desenhar_sobreposicoes(region, sessao):
    """Desenha o valor inline da edição sobre o preview (RF-02, RN-03).

    O menu branco de toque longo (4 s) foi removido no bug 043: o menu de contexto da janela é só o preto
    (`BTM_MT_ArmarioV2WindowContext`, botão direito), com todas as opções. Aqui fica só o campo do modo corrente.
    """
    if region is None or sessao is None:
        return
    valor = texto_inline(sessao)
    if not valor:
        return
    try:
        import gpu  # type: ignore
        import blf  # type: ignore
    except ImportError:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    # A caixa cresce com o rótulo (P5): "espessura 15 mm" não cabe nos 82 px do número sozinho.
    blf.size(0, 11)
    largura_caixa = max(82.0, blf.dimensions(0, valor)[0] + 12.0)
    ancora = _ancora_do_valor(sessao, region)
    x0 = min(max(MARGEM_MENU, float(ancora[0])),
             max(MARGEM_MENU, float(region.width) - largura_caixa - 8.0))
    y0 = max(MARGEM_MENU, float(ancora[1]))
    _retangulo(shader, x0, y0, x0 + largura_caixa, y0 + 20.0, COR_VALOR_FUNDO)
    _texto(valor, x0 + 6.0, y0 + 5.0, COR_VALOR_TEXTO)


def _ancora_do_valor(sessao, region):
    """Canto do campo inline: acima da peça em edição (RN-03).

    O campo preso ao ponto do toque ficava no canto da janela quando a edição começava sem menu (teclado ou
    operador): na sessão gráfica de 2026-12-02 o "675 mm" apareceu no rodapé, longe da prateleira. A peça é
    procurada pela origem (bug 043): duas prateleiras têm o mesmo nome e a âncora caía na primeira.
    """
    selecionado = getattr(sessao, 'selecionado', None) or {}
    chave = selecionado.get('origem_uid') or selecionado.get('nome')
    for hit in getattr(sessao, 'hits', ()) or ():
        rect = hit.get('rect')
        if chave and (hit.get('origem_uid') or hit.get('nome')) == chave and rect:
            x0, _y0, _x1, y1 = rect
            if y1 + 24.0 <= float(region.height):
                return x0, y1 + 4.0
            return x0, max(MARGEM_MENU, _y0 - 24.0)
    return 10.0, 10.0
