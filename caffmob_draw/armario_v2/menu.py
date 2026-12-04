"""Menu de contexto das peças do armário v2 (feature 017, T024; RN-10, RN-11, RN-22, D-06, RF-25).

Um gancho só em `VIEW3D_MT_object_context_menu`, por `_append`/`_remove` como o resto do pacote, com os itens filtrados
pelo armário da seleção: o objeto ativo sobe a hierarquia até quem tem `btm_armario` e, sem armário, o menu não desenha
nada.

- **Abrir/Fechar** na gaveta, na folha deslizante e na porta, com o rótulo da ação oposta ao estado (`anim.rotulo`,
  RN-10). O operador é o de `anim`, então o menu só decide o texto e o ícone.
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
        aberto = anim.estado(peca)
        layout.separator()
        layout.operator("caffmob.armario_v2_alternar", text=anim.rotulo(peca),
                        icon='TRIA_DOWN' if aberto else 'TRIA_RIGHT')
    if divisao_da_peca(raiz, peca)[0] is not None:
        layout.separator()
        layout.operator("caffmob.armario_v2_duplicar", text=tr("Duplicar"), icon='DUPLICATE')
        layout.operator("caffmob.armario_v2_excluir", text=tr("Excluir"), icon='X')
        layout.operator("caffmob.armario_v2_girar", text=tr("Girar (divisória <-> prateleira)"),
                        icon='LOOP_BACK')


def _menu(self, context):
    desenhar_menu(self.layout, context)


classes = (BTM_OT_ArmarioV2Duplicar, BTM_OT_ArmarioV2Excluir, BTM_OT_ArmarioV2Girar,
           BTM_OT_ArmarioV2ApagarPeca)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_MT_object_context_menu.append(_menu)


def unregister():
    bpy.types.VIEW3D_MT_object_context_menu.remove(_menu)
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)


# Menu de toque longo da janela (029, T016/T017) --------------------------------------------------------------------

LARGURA_MENU = 210.0
ALTURA_ITEM = 24.0
MARGEM_MENU = 6.0
# (ação, rótulo, ícone) na ordem de desenho do menu de 4 s (RN-04).
ITENS_LONGO = (
    ('DUPLICAR', 'Duplicar', 'DUPLICATE'),
    ('MEDIDA', 'Medida do armário', 'DRIVER_DISTANCE'),
    ('MOVER', 'Mover', 'VIEW_PAN'),
    ('ROTACIONAR', 'Rotacionar', 'FILE_REFRESH'),
    ('REDIMENSIONAR', 'Redimensionar', 'FULLSCREEN_ENTER'),
    ('FIXAR_LARGURA', 'Fixar largura', 'ARROW_LEFTRIGHT'),
)

COR_MENU_FUNDO = (0.984, 0.988, 0.996, 1.0)
COR_MENU_BORDA = (0.58, 0.64, 0.72, 1.0)
COR_MENU_TEXTO = (0.12, 0.15, 0.19, 1.0)
COR_MENU_DESATIVADO = (0.62, 0.65, 0.70, 1.0)
COR_MENU_DESTAQUE = (0.145, 0.388, 0.922, 1.0)
COR_VALOR_FUNDO = (0.122, 0.149, 0.188, 1.0)
COR_VALOR_TEXTO = (0.984, 0.988, 0.996, 1.0)


def layout_longo(ancora, largura_area, altura_area, itens=ITENS_LONGO, largura=LARGURA_MENU,
                 altura_item=ALTURA_ITEM):
    """[(ação, (x0, y0, x1, y1))] do menu ancorado no ponto do toque, em pixels da região (RN-04).

    O menu abre para a direita e para baixo do ponto; perto da borda ele é empurrado para dentro da área e, sem
    espaço embaixo, abre para cima. A ordem da lista é a ordem de leitura na tela.
    """
    x = float(ancora[0]) if ancora else 0.0
    y = float(ancora[1]) if ancora else 0.0
    total = altura_item * len(itens)
    x0 = min(max(MARGEM_MENU, x), max(MARGEM_MENU, float(largura_area) - largura - MARGEM_MENU))
    topo = max(y, min(total + MARGEM_MENU, float(altura_area) - MARGEM_MENU))
    linhas = []
    for indice, (acao, _rotulo, _icone) in enumerate(itens):
        y1 = topo - indice * altura_item
        y0 = y1 - altura_item
        linhas.append((acao, (x0, y0, x0 + largura, y1)))
    return linhas


def acao_no_ponto(rects, x, y, disponiveis=None):
    """Ação do item do menu sob (x, y), ou '' quando o ponto não está em nenhum item habilitado."""
    for acao, (x0, y0, x1, y1) in rects or ():
        if x0 <= x <= x1 and y0 <= y <= y1:
            if disponiveis is not None and acao not in disponiveis:
                return ''
            return acao
    return ''


def _retangulo(shader, x0, y0, x1, y1, cor):
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    batch = batch_for_shader(shader, 'TRI_FAN', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _contorno(shader, x0, y0, x1, y1, cor):
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _texto(texto, x, y, cor, tamanho=11):
    import blf  # type: ignore

    blf.size(0, tamanho)
    blf.position(0, x, y, 0.0)
    blf.color(0, *cor[:3], 1.0)
    blf.draw(0, texto)


def texto_inline(sessao):
    """Texto do campo inline do modo corrente, em mm (string vazia sem edição)."""
    edicao = getattr(sessao, 'edicao', None)
    if not edicao:
        return ''
    if edicao.get('campo'):
        return f"{edicao['campo']} mm"
    return f"{float(edicao.get('valor', 0.0)):g} mm"


def desenhar_sobreposicoes(region, sessao):
    """Desenha o menu de toque longo e o valor inline sobre o preview (RF-02, RN-03)."""
    if region is None or sessao is None:
        return
    menu = getattr(sessao, 'menu', None) or {}
    edicao = getattr(sessao, 'edicao', None)
    if not menu.get('aberto') and not edicao:
        return
    try:
        import gpu  # type: ignore
    except ImportError:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    if menu.get('aberto'):
        disponiveis = menu.get('disponiveis')
        for acao, (x0, y0, x1, y1) in menu.get('rects') or ():
            habilitado = disponiveis is None or acao in disponiveis
            _retangulo(shader, x0, y0, x1, y1, COR_MENU_FUNDO)
            _contorno(shader, x0, y0, x1, y1, COR_MENU_BORDA)
            rotulo = next((r for a, r, _i in ITENS_LONGO if a == acao), acao)
            _texto(tr(rotulo), x0 + 8.0, y0 + 7.0, COR_MENU_TEXTO if habilitado else COR_MENU_DESATIVADO)
    valor = texto_inline(sessao)
    if valor:
        ancora = _ancora_do_valor(sessao, region)
        x0 = min(max(MARGEM_MENU, float(ancora[0])), max(MARGEM_MENU, float(region.width) - 90.0))
        y0 = max(MARGEM_MENU, float(ancora[1]))
        _retangulo(shader, x0, y0, x0 + 82.0, y0 + 20.0, COR_VALOR_FUNDO)
        _texto(valor, x0 + 6.0, y0 + 5.0, COR_VALOR_TEXTO)


def _ancora_do_valor(sessao, region):
    """Canto do campo inline: acima da peça em edição e, sem ela, no ponto do toque que abriu o menu (RN-03).

    O campo preso ao ponto do toque ficava no canto da janela quando a edição começava sem menu (teclado ou
    operador): na sessão gráfica de 2026-12-02 o "675 mm" apareceu no rodapé, longe da prateleira.
    """
    nome = (getattr(sessao, 'selecionado', None) or {}).get('nome')
    for hit in getattr(sessao, 'hits', ()) or ():
        rect = hit.get('rect')
        if nome and hit.get('nome') == nome and rect:
            x0, _y0, _x1, y1 = rect
            if y1 + 24.0 <= float(region.height):
                return x0, y1 + 4.0
            return x0, max(MARGEM_MENU, _y0 - 24.0)
    ancora = (getattr(sessao, 'menu', None) or {}).get('ancora') or (2.0, 2.0)
    return float(ancora[0]) + 8.0, float(ancora[1]) + 8.0
