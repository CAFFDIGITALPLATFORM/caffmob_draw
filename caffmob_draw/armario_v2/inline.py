"""Editor inline do armário v2 na viewport 3D (item 1 da análise de usabilidade de 2026-12-08).

O editor de armário vivia numa janela própria (Image Editor em tela cheia, `window.open_editor`): para ajustar uma
medida era preciso sair do 3D, abrir a janela, aplicar e voltar para conferir — sem ver as paredes nem os vizinhos.
Aqui o editor é o painel da sidebar do 3D View (`panel.draw_painel`): as mesmas 7 abas, a mesma sessão
(`window.JanelaSessao`, com `inline=True` e `area_ptr` em 0), e a regeneração ao vivo — o modal deste módulo confere
o spec a cada 0,1 s e refaz o armário na cena quando ele mudou e estabilizou, sem trocar a área nem o layout da tela.

A janela continua existindo (o preview 2D com seleção de peças por clique, arraste e edição numérica não tem
equivalente inline) e continua acessível pelo cabeçalho do painel e pelo menu — só deixa de ser o caminho padrão:
o construtor (`ops.BTM_OT_ArmarioV2Abrir`) abre o inline, e abrir a janela encerra o inline (a janela assume com
um instantâneo novo do estado atual; nada se perde).

O modal só observa: fora do TIMER ele devolve PASS_THROUGH em tudo (não consome clique, tecla nem ESC — fechar é
pelos botões OK/Cancelar do painel). Sem janela (`--background`) o operador de abertura monta a sessão e o
instantâneo, mas não inicia o modal: o tique é chamado direto por quem precisa dele (os testes).
"""

import bpy  # type: ignore

from . import build
from . import ops as ops_v2
from . import validar as validar_mod
from . import window as win_mod

TIMER_PASSO = 0.1       # o mesmo tique da janela (0,1 s)
_SECOES_SPEC = ('spec', 'divisoes', 'gavetas', 'internos')


def assinatura_spec(root):
    """Impressão digital só do spec (medidas, divisões, gavetas, internos): o que regenera o armário."""
    assinatura = win_mod.assinatura_do_estado(root)
    return tuple(assinatura.get(secao, '') for secao in _SECOES_SPEC)


def abrir_inline(context, raiz):
    """Abre o editor inline no armário: sessão com instantâneo, sincronização ligada, sem janela.

    Não toca em área, janela ou layout da tela. Devolve a sessão.
    """
    s = win_mod.JanelaSessao()
    s.armario_root = raiz
    s.snapshot = ops_v2.snapshot_de(raiz)
    # Os dois instantâneos começam iguais: o da sessão (OK/Cancelar do inline) e o do armário (o Aplicar do
    # inline atualiza os dois juntos; sem isso, o Aplicar mudaria só o do armário e o Cancelar voltaria
    # para o estado da abertura, não para o do Aplicar).
    raiz.btm_armario.snapshot = s.snapshot
    s.aberto = True
    s.inline = True
    win_mod.iniciar_sessao(s)
    win_mod.ativar_sincronizacao()
    win_mod.sincronizar(s, forcar=True)
    s._inline_gerada = assinatura_spec(raiz)
    s._inline_anterior = s._inline_gerada
    return s


def fechar_inline(context, s):
    """Encerra a sessão inline; não toca em área, janela ou layout da tela.

    O modal do inline para sozinho no tique seguinte (a sessão não é mais a ativa).
    """
    if s is not None and win_mod.sessao() is s:
        win_mod.encerrar_sessao()


def sincronizar_inline(s, context):
    """Um tique do editor inline: sincroniza (adota edições externas) e regenera quando o spec mudou.

    Devolve True quando regenerou a cena. A regeneração é debounced: só gera quando a assinatura do spec está
    igual à do tique anterior (o usuário parou de arrastar/digitar) e diferente da última geração — arrastar um
    slider não gera a cada tique. O armário não gerado não regenera sozinho (Montar Caixa/Gerar, como antes).
    """
    if s is None or not getattr(s, 'inline', False):
        return False
    win_mod.sincronizar(s)
    root = s.armario_root
    if root is None or not root.btm_armario.gerado:
        return False
    atual = assinatura_spec(root)
    anterior = getattr(s, '_inline_anterior', None)
    gerada = getattr(s, '_inline_gerada', None)
    s._inline_anterior = atual
    if atual == gerada or atual != anterior:
        return False
    gerou, _avisos = ops_v2.gerar_armario(root, context)
    if gerou:
        s._inline_gerada = assinatura_spec(root)
    return gerou


def _raiz_da_cena(context):
    """Primeiro armário v2 da coleção do construtor, ou None."""
    colecao = bpy.data.collections.get(build.COLECAO)
    if colecao is None:
        return None
    for candidato in colecao.objects:
        if build.e_raiz(candidato):
            return candidato
    return None


class BTM_OT_ArmarioV2InlineAbrir(bpy.types.Operator):
    """Abre o editor do armário no painel da viewport 3D (inline, sem janela em tela cheia)"""
    bl_idname = "caffmob.armario_v2_inline_abrir"
    bl_label = "Editar no 3D"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if win_mod.janela_existe(context):
            cls.poll_message_set("Feche a janela do construtor primeiro")
            return False
        return True

    def execute(self, context):
        if win_mod.janela_existe(context):
            self.report({'INFO'}, "A janela do construtor já está aberta")
            return {'CANCELLED'}
        root = build.raiz_de(getattr(context, 'active_object', None))
        if root is None:
            root = _raiz_da_cena(context)
        if root is None:
            root = build.criar_raiz(context.scene)
        if win_mod.inline_ativo():
            s = win_mod.sessao()
            if s is not None and s.armario_root is root:
                self.report({'INFO'}, "O editor inline já está aberto neste armário")
                return {'FINISHED'}
            # Troca de armário: a sessão atual termina sem descartar nada (o estado fica como está e a
            # sessão nova toma o instantâneo dele); o modal antigo para sozinho no tique seguinte.
            win_mod.encerrar_sessao()
        if getattr(context, 'view_layer', None) is not None:
            context.view_layer.objects.active = root
        root.select_set(True)
        ops_v2.semear_contrato(context.scene)
        abrir_inline(context, root)
        # O modal só existe com interface de verdade: em `--background` o Blender 5.2 mantém uma janela fantasma
        # (`bpy.context.window` não é None e `windows == 1`), mas um modal não roda nela — o invoke falha com
        # "Invalid operator call". Sem interface, a sessão fica montada e o tique é chamado por quem testa.
        if context.window is not None and not bpy.app.background:
            bpy.ops.caffmob.armario_v2_inline_modal('INVOKE_DEFAULT')
        return {'FINISHED'}


class BTM_OT_ArmarioV2InlineModal(bpy.types.Operator):
    """Tique do editor inline: sincroniza e regenera ao vivo; fora do TIMER, só observa."""
    bl_idname = "caffmob.armario_v2_inline_modal"
    bl_label = "Editor Inline do Armário"
    bl_options = {'REGISTER', 'INTERNAL'}

    _timer = None
    _sessao = None

    def invoke(self, context, event):
        s = win_mod.sessao()
        if s is None or not getattr(s, 'inline', False):
            return {'CANCELLED'}
        if context.window is None or bpy.app.background:
            # Sem interface de verdade (em `--background` há uma janela fantasma, mas sem loop de eventos).
            return {'CANCELLED'}
        self._sessao = s
        self._timer = context.window_manager.event_timer_add(TIMER_PASSO, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        if self._timer is not None:
            try:
                context.window_manager.event_timer_remove(self._timer)
            except RuntimeError:
                pass
            self._timer = None
        self._sessao = None

    def modal(self, context, event):
        s = win_mod.sessao()
        if s is None or s is not self._sessao or not getattr(s, 'inline', False):
            self._end(context)
            return {'CANCELLED'}
        if s.armario_root is None:
            # O armário sumiu da cena: fecha o editor sem descartar nada (não há o que restaurar).
            self._end(context)
            fechar_inline(context, s)
            return {'CANCELLED'}
        if event.type == 'TIMER':
            sincronizar_inline(s, context)
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class BTM_OT_ArmarioV2InlineAplicar(bpy.types.Operator):
    """Grava um passo de desfazer e fixa o estado atual como ponto de retorno, sem fechar o editor.

    Sem o prompt de posicionamento do Aplicar da janela: o armário já está na cena sendo editado inline.
    """
    bl_idname = "caffmob.armario_v2_inline_aplicar"
    bl_label = "Aplicar"
    bl_options = {'REGISTER'}

    def execute(self, context):
        s = win_mod.sessao()
        if s is None or not getattr(s, 'inline', False):
            return {'CANCELLED'}
        root = s.armario_root
        if root is None:
            return {'CANCELLED'}
        bpy.ops.ed.undo_push(message="Armário: Aplicar")
        root.btm_armario.snapshot = ops_v2.snapshot_de(root)
        s.snapshot = root.btm_armario.snapshot
        s.suja = False
        self.report({'INFO'}, "Estado aplicado: este vira o ponto de retorno do Cancelar")
        return {'FINISHED'}


class BTM_OT_ArmarioV2InlineOK(bpy.types.Operator):
    """Confirma: fixa o estado atual como ponto de retorno e fecha o editor inline"""
    bl_idname = "caffmob.armario_v2_inline_ok"
    bl_label = "OK"
    bl_options = {'REGISTER'}

    def execute(self, context):
        s = win_mod.sessao()
        if s is None or not getattr(s, 'inline', False):
            return {'CANCELLED'}
        root = s.armario_root
        if root is None:
            return {'CANCELLED'}
        erros = validar_mod.violacoes_da_raiz(root)
        if erros:
            for erro in erros[:3]:
                self.report({'ERROR'}, f"{erro['codigo']}: {erro['nome']} {erro['detalhe']}")
            return {'CANCELLED'}
        bpy.ops.ed.undo_push(message="Armário: OK")
        root.btm_armario.snapshot = ops_v2.snapshot_de(root)
        s.snapshot = root.btm_armario.snapshot
        s.suja = False
        self.report({'INFO'}, "Armário atualizado")
        fechar_inline(context, s)
        return {'FINISHED'}


class BTM_OT_ArmarioV2InlineCancelar(bpy.types.Operator):
    """Restaura o estado da abertura e fecha o editor inline"""
    bl_idname = "caffmob.armario_v2_inline_cancelar"
    bl_label = "Cancelar"
    bl_options = {'REGISTER'}

    def execute(self, context):
        s = win_mod.sessao()
        if s is None or not getattr(s, 'inline', False):
            return {'CANCELLED'}
        root = s.armario_root
        if root is None or not s.snapshot:
            self.report({'WARNING'}, "Sem estado guardado: nada para cancelar")
            return {'CANCELLED'}
        try:
            ops_v2.aplicar_snapshot(root, s.snapshot)
        except ValueError as erro:
            self.report({'WARNING'}, str(erro))
            return {'CANCELLED'}
        if root.btm_armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            for aviso in avisos:
                self.report({'WARNING'}, aviso)
            if not gerou:
                return {'CANCELLED'}
        else:
            build.limpar(root)
        win_mod.ressincronizar_porta(s, root)
        s.suja = False
        self.report({'INFO'}, "Alterações descartadas: armário voltou ao estado da abertura")
        fechar_inline(context, s)
        return {'FINISHED'}


classes = (
    BTM_OT_ArmarioV2InlineAbrir,
    BTM_OT_ArmarioV2InlineModal,
    BTM_OT_ArmarioV2InlineAplicar,
    BTM_OT_ArmarioV2InlineOK,
    BTM_OT_ArmarioV2InlineCancelar,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    # Encerrar a sessão faz o modal parar sozinho no tique seguinte (regra da casa: todo modal tem saída no
    # unregister; o modal inline só observa e não segura área nem janela).
    win_mod.encerrar_sessao()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
