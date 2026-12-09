"""Operadores da janela própria do construtor de armário v2 (feature 023, T002/T008; RN-02, RN-05, RN-18).

- `caffmob.armario_v2_window_open` abre a **nova janela** (via `window.open_editor`, que usa
  `canvas2d.window.open_window`), inicia a sessão, guarda o instantâneo (ponto de retorno do Cancelar) e lança o
  modal **dentro da janela nova** — o mesmo desenho do Editor de Paredes.
- `caffmob.armario_v2_window_modal` recebe os eventos: timer (fila, foco da aba), clique (seleciona a peça), ESC
  (descarta e avisa) e a morte da área (fecha pelo sistema, também avisando quando havia alteração).
- `caffmob.armario_v2_window_aplicar` grava um passo de desfazer sem fechar.
- `caffmob.armario_v2_window_cancelar` restaura o instantâneo e fecha.
- `caffmob.armario_v2_window_ok` grava um passo de desfazer e fecha.
- `caffmob.armario_v2_window_toggle` liga/desliga Cotas e Mostrar Portas no preview.

OK e Aplicar recusam quando `validar` acusa GEO-001/GEO-002 (RF-03), com o código no aviso.
"""

import json

import bpy  # type: ignore
from bpy_extras.io_utils import ExportHelper  # type: ignore

from ..data.i18n import tr
from . import anim
from . import build
from . import interacao
from . import ops as ops_v2
from . import parity_core
from . import validar
from . import vaos as vaos_mod
from . import window as win_mod

TIMER_STEP = 0.1


def _raiz_da_cena(context):
    """Armário v2 da seleção ou o primeiro da coleção do construtor."""
    raiz = build.raiz_de(getattr(context, 'active_object', None))
    if raiz is not None:
        return raiz
    colecao = bpy.data.collections.get(build.COLECAO)
    if colecao is None:
        return None
    for candidato in colecao.objects:
        if build.e_raiz(candidato):
            return candidato
    return None


class _WindowOperator:
    """Base dos operadores da janela: exigem a sessão ativa."""

    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def _sessao(cls):
        return win_mod.sessao()

    @classmethod
    def poll(cls, context):
        if win_mod.sessao() is None:
            cls.poll_message_set("Janela do construtor não está aberta")
            return False
        return True

    def _avisar(self, avisos):
        for aviso in avisos:
            self.report({'WARNING'}, aviso)

    def _recusar_geometria(self, raiz):
        """True quando há GEO-001/GEO-002; reporta o primeiro código e não deixa confirmar (RF-03)."""
        erros = validar.violacoes_da_raiz(raiz)
        if not erros:
            return False
        primeiro = erros[0]
        self.report({'ERROR'}, f"{primeiro['codigo']}: {primeiro['nome']} {primeiro['detalhe']}")
        return True


class BTM_OT_ArmarioV2WindowOpen(bpy.types.Operator):
    """Abre a janela própria do construtor de armário v2"""
    bl_idname = "caffmob.armario_v2_window_open"
    bl_label = "Abrir Janela do Construtor"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if bpy.app.background:
            return False
        if win_mod.janela_existe(context):
            cls.poll_message_set("Já existe uma janela do construtor aberta")
            return False
        return context.window is not None

    def execute(self, context):
        # Sessão órfã (janela fechada pelo sistema, sem evento para o modal) não pode bloquear a abertura para sempre.
        win_mod.descartar_sessao_morta(context)
        # O inline e a janela dividem a sessão: abrir a janela encerra o inline (a janela assume com um
        # instantâneo novo do estado atual; nada se perde) e o modal do inline para sozinho no tique seguinte.
        if win_mod.inline_ativo():
            win_mod.encerrar_sessao()
        root = build.raiz_de(getattr(context, 'active_object', None))
        if root is None:
            root = _raiz_da_cena(context)
        if root is None:
            root = build.criar_raiz(context.scene)
        # A janela trabalha no armário da sessão: os operadores do painel (Montar Caixa, inserções, Gerar) usam a
        # seleção ativa, então o armário fica ativo enquanto a janela estiver aberta.
        if getattr(context, 'view_layer', None) is not None:
            context.view_layer.objects.active = root
        root.select_set(True)
        ops_v2.semear_contrato(context.scene)

        s = win_mod.JanelaSessao()
        s.armario_root = root
        s.snapshot = ops_v2.snapshot_de(root)
        s.aberto = True
        win_mod.iniciar_sessao(s)

        try:
            win, area, region = win_mod.open_editor(context, s)
        except RuntimeError as erro:
            self.report({'ERROR'}, str(erro))
            win_mod.encerrar_sessao()
            return {'CANCELLED'}

        with context.temp_override(window=win, area=area, region=region):
            bpy.ops.caffmob.armario_v2_window_modal('INVOKE_DEFAULT')
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowAba(bpy.types.Operator):
    """Troca a aba ativa da janela do construtor (e grava a escolha na cena)"""
    bl_idname = "caffmob.armario_v2_window_aba"
    bl_label = "Aba do construtor"
    bl_options = {'REGISTER'}

    alvo: bpy.props.EnumProperty(
        name="Aba",
        items=[('ESTRUTURA', "Estrutura", ""), ('DIVISOES', "Divisões", ""), ('GAVETAS', "Gavetas", ""),
               ('INTERNOS', "Internos", ""), ('PORTAS', "Portas", ""),
               ('DESLIZANTES', "Deslizantes", ""), ('FUNDOS', "Fundos", "")],
        default='ESTRUTURA')  # type: ignore

    def execute(self, context):
        if not win_mod.definir_aba(context, win_mod.sessao(), self.alvo):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowSelecionar(bpy.types.Operator):
    """Seleciona uma peça pelo nome (o clique do modal usa o mesmo núcleo)"""
    bl_idname = "caffmob.armario_v2_window_selecionar"
    bl_label = "Selecionar peça"
    bl_options = {'REGISTER'}

    nome: bpy.props.StringProperty(name="Peça")  # type: ignore
    vista: bpy.props.EnumProperty(name="Vista", items=[('FRONTAL', "Frontal", ""),
                                                        ('LATERAL', "Corte lateral", "")],
                                  default='FRONTAL')  # type: ignore
    acumular: bpy.props.BoolProperty(name="Acumular", default=False)  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        if s is None or not self.nome:
            return {'CANCELLED'}
        item = {'nome': self.nome, 'vista': self.vista}
        atuais = s.selecionados if self.acumular else []
        if any((i.get('nome'), i.get('vista')) == (self.nome, self.vista) for i in atuais):
            atuais = [i for i in atuais if (i.get('nome'), i.get('vista')) != (self.nome, self.vista)]
        else:
            atuais = list(atuais) + [item]
        win_mod.definir_selecao(s, atuais)
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowLote(bpy.types.Operator):
    """Aplica mover / espelhar / apagar a todas as peças selecionadas, num passo de desfazer"""
    bl_idname = "caffmob.armario_v2_window_lote"
    bl_label = "Ação em lote"
    bl_options = {'REGISTER', 'UNDO'}

    acao: bpy.props.EnumProperty(
        name="Ação",
        items=[('MOVER_ESQ', "Mover para a esquerda", ""), ('MOVER_DIR', "Mover para a direita", ""),
               ('MOVER_CIMA', "Mover para cima", ""), ('MOVER_BAIXO', "Mover para baixo", ""),
               ('ESPELHAR', "Espelhar no eixo X", ""), ('APAGAR', "Apagar peças", "")],
        default='MOVER_DIR')  # type: ignore
    delta: bpy.props.FloatProperty(name="Passo (mm)", default=win_mod.DELTA_LOTE, min=0.1, max=1000.0)  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        try:
            quantas = win_mod.aplicar_lote(root, s, self.acao, self.delta)
        except ValueError as erro:
            self.report({'WARNING'}, str(erro))
            return {'CANCELLED'}
        bpy.ops.ed.undo_push(message="Armário: edição em lote")
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        self.report({'INFO'}, tr("{} peça(s): {}").format(quantas, self.acao.lower()))
        return {'FINISHED'}


PEDIDOS = {
    'MONTAR_CAIXA': 'caffmob.armario_v2_montar_caixa',
    'LIMPAR': 'caffmob.armario_v2_limpar',
    'DIVISORIA': 'caffmob.armario_v2_inserir_divisoria',
    'PRATELEIRA': 'caffmob.armario_v2_inserir_prateleira',
    'BLOCO_GAVETAS': 'caffmob.armario_v2_criar_bloco_gavetas',
    'GAVETA': 'caffmob.armario_v2_inserir_gaveta',
    'INTERNO': 'caffmob.armario_v2_inserir_interno',
    'PLANO_CORTE': 'caffmob.opcut_generate',
}


class BTM_OT_ArmarioV2WindowPedido(bpy.types.Operator):
    """Enfileira um pedido do painel; quem escreve na cena é o modal (RN-02)"""
    bl_idname = "caffmob.armario_v2_window_pedido"
    bl_label = "Pedido do construtor"
    bl_options = {'REGISTER'}

    acao: bpy.props.EnumProperty(
        name="Pedido",
        items=[('MONTAR_CAIXA', "Montar Caixa", ""), ('LIMPAR', "Limpar", ""),
               ('DIVISORIA', "Inserir divisória", ""), ('PRATELEIRA', "Inserir prateleira", ""),
               ('BLOCO_GAVETAS', "Criar bloco de gavetas", ""), ('GAVETA', "Inserir gaveta", ""),
               ('INTERNO', "Inserir interno", ""),
               ('PLANO_CORTE', "Gerar plano de corte", "")],
        default='MONTAR_CAIXA')  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        win_mod.enfileirar(s, (PEDIDOS[self.acao], {}))
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowModal(bpy.types.Operator):
    """Interação da janela: timer do toque longo, seleção, menu de 4 s, edição pelo núcleo, ESC e fechamento"""
    bl_idname = "caffmob.armario_v2_window_modal"
    bl_label = "Construtor de Armários"
    bl_options = {'REGISTER', 'INTERNAL'}

    _timer = None
    _tab_pronta = False
    _drag = None
    _pan = None

    TECLAS_NUMERICAS = {'ZERO': '0', 'ONE': '1', 'TWO': '2', 'THREE': '3', 'FOUR': '4', 'FIVE': '5',
                        'SIX': '6', 'SEVEN': '7', 'EIGHT': '8', 'NINE': '9', 'PERIOD': '.',
                        'NUMPAD_0': '0', 'NUMPAD_1': '1', 'NUMPAD_2': '2', 'NUMPAD_3': '3', 'NUMPAD_4': '4',
                        'NUMPAD_5': '5', 'NUMPAD_6': '6', 'NUMPAD_7': '7', 'NUMPAD_8': '8', 'NUMPAD_9': '9',
                        'NUMPAD_PERIOD': '.'}

    def invoke(self, context, event):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        # Estado por execução: atributo de classe sobrevive à janela anterior e deixava o foco da aba "pronto" antes
        # da nova janela existir (028, item 2). A edição também é reiniciada aqui (data-delta §3).
        self._tab_pronta = False
        self._drag = None
        self._pan = None
        s.edicao = None
        self._timer = context.window_manager.event_timer_add(TIMER_STEP, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context, keep):
        if self._timer is not None:
            try:
                context.window_manager.event_timer_remove(self._timer)
            except RuntimeError:
                pass
            self._timer = None
        s = win_mod.sessao()
        if s is not None:
            s.edicao = None
            win_mod.gravar_memoria(context.scene, s)
        if not keep and s is not None:
            if s.suja:
                self.report({'WARNING'}, "Editor fechado: alterações descartadas")
            if s.armario_root is not None and s.snapshot:
                try:
                    ops_v2.aplicar_snapshot(s.armario_root, s.snapshot)
                    if s.armario_root.btm_armario.gerado:
                        # O Cancelar do painel refaz as peças depois de restaurar o instantâneo; o ESC fazia
                        # só a metade: o spec voltava, mas a cena ficava com a peça arrastada/apagada até o
                        # próximo Gerar — e reabrir o editor adotava o movimento descartado como edição externa
                        # (047). Regenerar aqui fecha o descarte de verdade.
                        gerou, avisos = ops_v2.gerar_armario(s.armario_root, context)
                        self._avisar(avisos)
                        if not gerou:
                            self.report({'WARNING'}, "Não foi possível refazer o armário ao descartar")
                    else:
                        build.limpar(s.armario_root)
                except ValueError:
                    pass
                win_mod.ressincronizar_porta(s, s.armario_root)
        win_mod.close_window(s)
        win_mod.encerrar_sessao()

    def _avisar(self, avisos):
        for aviso in avisos:
            self.report({'WARNING'}, aviso)

    def _delta_do_arraste(self, s, event):
        """Delta em mm desde o início da pressão, no eixo da peça em edição."""
        ed = getattr(s, 'edicao', None)
        if not ed or self._drag is None:
            return 0.0
        dx_px = float(event.mouse_x - self._drag['x'])
        dy_px = float(event.mouse_y - self._drag['y'])
        alvo = next((d for d in ed['base'] if d.uid == ed['uid']), None)
        vertical = True if alvo is None else alvo.eixo == 'VERTICAL'
        # Na frontal a divisória anda em X e a prateleira em Z; nos cortes e na planta o avanço é o X do desenho.
        if self._drag.get('vista') in ('DIREITA', 'ESQUERDA', 'PLANTA'):
            return dx_px / max(1e-6, s.escala_lateral)
        escala = max(1e-6, s.escala_frontal)
        return dx_px / escala if vertical else dy_px / escala

    def modal(self, context, event):
        s = win_mod.sessao()
        if s is None or not win_mod.janela_ativa(context, s):
            self._end(context, keep=False)
            return {'CANCELLED'}

        if event.type == 'TIMER':
            if not self._tab_pronta:
                self._tab_pronta = win_mod.focar_categoria(context, s)
            for aviso in win_mod.processar_fila(s):
                self.report({'WARNING'}, aviso)
            # Sincronização ao vivo (046): o handler de depsgraph levantou a bandeira quando a cena mudou fora
            # do editor, e a cada tique (0,1 s) a assinatura é conferida mesmo sem bandeira — a edição de
            # propriedade sem callback não marca o depsgraph, então só o check por tique a vê. Escrever aqui
            # (timer do modal) é seguro; escrever dentro do handler não seria.
            win_mod.sincronizar(s)
            return {'PASS_THROUGH'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            x, y = win_mod._coordenada_do_mouse(event)
            campo = win_mod.cota_no_ponto(s, x, y)
            if campo:
                # Regua clicavel (mockup): a cota de largura/altura abre a medida no eixo dela.
                bpy.ops.caffmob.armario_v2_window_medida('INVOKE_DEFAULT', eixo=campo)
                return {'RUNNING_MODAL'}
            escolhido = win_mod.selecionar_no_ponto(context, s, event.mouse_x, event.mouse_y,
                                                    acumular=bool(event.shift or event.ctrl),
                                                    componente=False if event.alt else None)
            if s.edicao is not None:
                ok, avisos = win_mod.encerrar_edicao(s, context, confirmar=True)
                self._avisar(avisos)
                self._drag = None
                return {'RUNNING_MODAL'}
            alvos = win_mod.objetos_da_selecao(s.armario_root, s) if escolhido is not None else []
            if alvos:
                obj = alvos[-1]
                self._drag = {'obj': obj, 'x': event.mouse_x, 'y': event.mouse_y,
                              'loc': obj.location.copy(), 'vista': (escolhido or {}).get('vista', 'FRONTAL'),
                              'dx': 0.0, 'dy': 0.0, 'dz': 0.0, 'moved': False}
            return {'PASS_THROUGH'}

        # Números digitados vão para o campo inline do modo corrente (RN-03, RN-08, RN-10).
        if event.value == 'PRESS' and s.edicao is not None:
            if event.type in self.TECLAS_NUMERICAS:
                win_mod.digitar_valor(s, self.TECLAS_NUMERICAS[event.type])
                return {'RUNNING_MODAL'}
            if event.type == 'BACK_SPACE':
                win_mod.apagar_digito(s)
                return {'RUNNING_MODAL'}
            if event.type in ('RET', 'NUMPAD_ENTER'):
                campo = (s.edicao or {}).get('campo')
                if campo:
                    win_mod.editar_por_valor(s, float(campo))
                    s.edicao['campo'] = ''
                ok, avisos = win_mod.encerrar_edicao(s, context, confirmar=True)
                self._avisar(avisos)
                self._drag = None
                return {'RUNNING_MODAL'}

        # RF-PY-01: roda do mouse dá zoom só na vista sob o ponteiro, sem mexer nas medidas.
        if event.type in ('WHEELUPMOUSE', 'WHEELDOWNMOUSE'):
            x, y = win_mod._coordenada_do_mouse(event)
            win_mod.aplicar_zoom(s, x, y, 1 if event.type == 'WHEELUPMOUSE' else -1)
            return {'RUNNING_MODAL'}

        # RF-PY-02: botão central arrasta a cena da vista, sem mover peça nenhuma.
        if event.type == 'MIDDLEMOUSE' and event.value == 'PRESS':
            self._pan = win_mod._coordenada_do_mouse(event)
            return {'RUNNING_MODAL'}

        if event.type == 'MIDDLEMOUSE' and event.value == 'RELEASE' and self._pan is not None:
            self._pan = None
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE' and self._pan is not None:
            x, y = win_mod._coordenada_do_mouse(event)
            win_mod.aplicar_pan(s, self._pan[0], self._pan[1], x, y)
            self._pan = (x, y)
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE' and s.edicao is not None and self._drag is None:
            # A edição começou por operador/menu (sem o toque longo que armava o arraste): o primeiro movimento
            # ancora o arraste aqui (bug 043: sem isso, Mover/Redimensionar/Duplicar do menu preto não arrastavam
            # — o clique seguinte só confirmava a edição sem deslocar nada).
            x, y = win_mod._coordenada_do_mouse(event)
            self._drag = {'obj': None, 'x': event.mouse_x, 'y': event.mouse_y,
                          'vista': win_mod.vista_do_ponteiro(s, x, y), 'dx': 0.0, 'dy': 0.0, 'dz': 0.0,
                          'moved': True}

        if event.type == 'MOUSEMOVE' and s.edicao is not None and self._drag is not None:
            win_mod.editar_por_delta(s, self._delta_do_arraste(s, event))
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE' and self._drag is not None:
            drag = self._drag
            obj = drag['obj']
            if obj is None or obj.name not in bpy.data.objects:
                self._drag = None
                return {'PASS_THROUGH'}
            dx_px = event.mouse_x - drag['x']
            dy_px = event.mouse_y - drag['y']
            if not drag['moved'] and abs(dx_px) + abs(dy_px) < win_mod.ARRASTE_MIN_PX:
                return {'PASS_THROUGH'}
            drag['moved'] = True
            lateral = drag['vista'] == 'LATERAL'
            escala = max(1e-6, s.escala_lateral if lateral else s.escala_frontal)
            dx_mm = dx_px / escala
            dz_mm = dy_px / escala
            if lateral:
                drag['dy'] = dx_mm
                obj.location.y = drag['loc'].y + dx_mm * 0.001
            else:
                drag['dx'] = dx_mm
                obj.location.x = drag['loc'].x + dx_mm * 0.001
            drag['dz'] = dz_mm
            obj.location.z = drag['loc'].z + dz_mm * 0.001
            return {'PASS_THROUGH'}

        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if s.edicao is not None:
                ok, avisos = win_mod.encerrar_edicao(s, context, confirmar=True)
                self._avisar(avisos)
                self._drag = None
                return {'RUNNING_MODAL'}
            if self._drag is not None:
                drag = self._drag
                self._drag = None
                if drag['moved']:
                    win_mod.registrar_movimento(s.armario_root, drag['obj'], drag['dx'], drag['dz'], drag['dy'])
                    s.suja = True
                    bpy.ops.ed.undo_push(message="Armário: arrastar peça")
                    win_mod._redesenhar()
            return {'PASS_THROUGH'}

        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
            # Um menu só: o do addon, sempre (bug 043: o menu branco de toque longo foi removido; o preto abaixo
            # reúne todas as opções). O conteúdo decide pelo que está sob o cursor: peça escolhida ou lugar vazio
            # (inserir prateleira/divisória).
            win_mod.selecionar_no_ponto(context, s, event.mouse_x, event.mouse_y, acumular=False)
            bpy.ops.wm.call_menu(name=BTM_MT_ArmarioV2WindowContext.bl_idname)
            return {'RUNNING_MODAL'}

        if event.type == 'N' and event.value == 'PRESS':
            bpy.ops.caffmob.armario_v2_window_painel()
            return {'RUNNING_MODAL'}

        if event.type == 'ESC' and event.value == 'PRESS':
            if s.edicao is not None:
                win_mod.encerrar_edicao(s, context, confirmar=False)
                return {'RUNNING_MODAL'}
            self._end(context, keep=False)
            return {'CANCELLED'}

        return {'PASS_THROUGH'}


class BTM_OT_ArmarioV2WindowLimparAjustes(_WindowOperator, bpy.types.Operator):
    """Esquece os ajustes manuais do lote e refaz as peças a partir do spec (T020)"""
    bl_idname = "caffmob.armario_v2_window_limpar_ajustes"
    bl_label = "Limpar ajustes manuais"

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        quantos = len(root.btm_armario.ajustes)
        if not quantos:
            self.report({'INFO'}, "Nenhum ajuste manual para limpar")
            return {'CANCELLED'}
        while len(root.btm_armario.ajustes):
            root.btm_armario.ajustes.remove(0)
        s.selecionados = []
        s.selecionado = None
        s.suja = True
        if root.btm_armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                return {'CANCELLED'}
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        self.report({'INFO'}, tr("{} ajuste(s) manual(is) removido(s)").format(quantos))
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowToggle(bpy.types.Operator):
    """Liga/desliga Cotas no preview, a porta do armário (091: OFF desativa de verdade) ou o modo Arestas"""
    bl_idname = "caffmob.armario_v2_window_toggle"
    bl_label = "Alternar Exibição"
    bl_options = {'REGISTER'}

    alvo: bpy.props.EnumProperty(
        name="Alvo",
        items=[('COTAS', "Cotas", "Mostra as cotas das vistas"),
               ('PORTAS', "Portas", "Liga/desliga a porta do armário"),
               ('WIREFRAME', "Wireframe/Arestas", "Só os contornos das peças, sem preenchimento")],
        default='COTAS')  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        if self.alvo == 'COTAS':
            s.mostrar_cotas = not s.mostrar_cotas
        elif self.alvo == 'WIREFRAME':
            s.wireframe = not bool(getattr(s, 'wireframe', False))
        else:
            # Sem porta no spec não há o que ligar/desligar (bug 043): o botão fica desabilitado no
            # painel e o operador recusa, para o "On" nunca mais mentir sobre uma porta que não existe.
            root = s.armario_root
            if root is None or not win_mod.portas_do_armario(root.btm_armario):
                self.report({'INFO'}, 'O armário não tem porta para ligar ou desligar')
                return {'CANCELLED'}
            # OFF desativa a porta de verdade (091): o Gerar seguinte tira a porta da cena e do
            # orçamento, sem apagar o projeto dela; ON traz de volta a mesma porta.
            armario = root.btm_armario
            porta_ativa_antes = bool(armario.porta_ativa)
            deslizante_antes = bool(armario.deslizante_ativa)
            tipo_antes = str(getattr(armario, 'porta_off_tipo', 'NENHUMA'))
            ligada = win_mod.alternar_porta(root)
            s.mostrar_portas = ligada
            s.suja = True
            gerou, avisos = ops_v2.gerar_armario(root, context)
            for aviso in avisos:
                self.report({'WARNING'}, aviso)
            if not gerou:
                # O Gerar recusou: desfaz o toggle para o botão não mentir sobre a porta.
                armario.porta_ativa = porta_ativa_antes
                armario.deslizante_ativa = deslizante_antes
                armario.porta_off_tipo = tipo_antes
                s.mostrar_portas = not ligada
                return {'CANCELLED'}
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_EncostarNoCanto(bpy.types.Operator):
    """Encosta o armário no canto da parede (X = 0, afastamento = 0), mantendo a altura (mockup do editor em L)"""
    bl_idname = "caffmob.encostar_no_canto"
    bl_label = "Encostar no Canto (0, 0)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            root = context.active_object
        if root is None:
            return {'CANCELLED'}
        # O canto é o da parede que hospeda o armário: a location da raiz está no referencial dela
        # (X ao longo da parede, Y o afastamento, Z a altura). Sem parede, não há canto para encostar.
        from ..move_over import ops_move_on_wall as move_mod

        if move_mod._parede_do_objeto(root) is None:
            self.report({'WARNING'}, 'O armário não está numa parede — encoste-o primeiro')
            return {'CANCELLED'}
        from . import posicao as posicao_mod

        # `posicao_encostada` devolve os dois eixos horizontais (X ao longo da parede direita e o
        # afastamento, que é o Z ao longo da parede esquerda no mockup); a altura não muda.
        x_encostado, y_encostado = posicao_mod.posicao_encostada()
        root.location = (x_encostado, y_encostado, root.location.z)
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowVista(_WindowOperator, bpy.types.Operator):
    """Liga/desliga as vistas do preview: SPLIT/FRONTAL/LATERAL e planta, corte direito e esquerdo (RN-13)"""
    bl_idname = "caffmob.armario_v2_window_vista"
    bl_label = "Vista do preview"

    vista: bpy.props.EnumProperty(
        name="Vista",
        items=[('SPLIT', "Dividida", "Frontal e corte direito"), ('FRONTAL', "Frontal", "Só a elevação"),
               ('LATERAL', "Lateral", "Frontal e corte direito"),
               ('PLANTA', "Planta baixa", "Liga ou desliga a planta"),
               ('DIREITA', "Corte direito", "Liga ou desliga o corte direito"),
               ('ESQUERDA', "Corte esquerdo", "Liga ou desliga o corte esquerdo")],
        default='SPLIT')  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        if self.vista in ('SPLIT', 'FRONTAL', 'LATERAL'):
            s.vista = parity_core.vista_valida(self.vista)
            win_mod.definir_atalho_de_vista(s, s.vista)
        else:
            win_mod.alternar_vista(s, self.vista)
        _redesenhar()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowTema(_WindowOperator, bpy.types.Operator):
    """Alterna o tema do preview entre Light e Dark (o chrome nativo segue o tema do Blender)"""
    bl_idname = "caffmob.armario_v2_window_tema"
    bl_label = "Tema do preview"

    tema: bpy.props.EnumProperty(
        name="Tema", items=[('LIGHT', "Light", ""), ('DARK', "Dark", "")], default='LIGHT')  # type: ignore
    alternar: bpy.props.BoolProperty(name="Alternar", default=True)  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        s.tema = parity_core.alternar_tema(s.tema) if self.alternar else parity_core.tema_valido(self.tema)
        win_mod.preview_mod.aplicar_tema(s.tema)
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowApenasLaterais(_WindowOperator, bpy.types.Operator):
    """Liga só as duas laterais (e desliga base/fundo), opcionalmente gerando o armário"""
    bl_idname = "caffmob.armario_v2_window_apenas_laterais"
    bl_label = "Apenas Laterais"

    criar: bpy.props.BoolProperty(name="Criar caixa só com laterais", default=False)  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        if not self.criar:
            s.apenas_laterais = not s.apenas_laterais
            _janela, area, _region = win_mod._area_da_sessao()
            if area is not None:
                area.tag_redraw()
            return {'FINISHED'}
        s.apenas_laterais = True
        if self.criar:
            armario.lateral_esq_ativa = True
            armario.lateral_dir_ativa = True
            armario.base_inf_ativa = False
            armario.base_sup_ativa = False
            armario.fundo_ativo = False
            s.suja = True
            if armario.gerado:
                gerou, avisos = ops_v2.gerar_armario(root, context)
                self._avisar(avisos)
                if not gerou:
                    return {'CANCELLED'}
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowAbrirTudo(_WindowOperator, bpy.types.Operator):
    """Abre todas as peças animáveis; se já estão abertas, fecha todas"""
    bl_idname = "caffmob.armario_v2_window_abrir_tudo"
    bl_label = "Abrir/Fechar tudo"

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        alvos = [obj for obj in root.children if anim.animavel(obj)]
        if not alvos:
            self.report({'INFO'}, tr("Nenhuma peça animável"))
            return {'CANCELLED'}
        alvo = not all(anim.estado(obj) for obj in alvos)
        for obj in alvos:
            if anim.estado(obj) != alvo:
                anim.alternar(obj)
        s.suja = True
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowPainel(_WindowOperator, bpy.types.Operator):
    """Mostra/oculta o painel lateral da janela (restaurável pela tecla N)"""
    bl_idname = "caffmob.armario_v2_window_painel"
    bl_label = "Painel lateral"

    def execute(self, context):
        area = context.area
        space = area.spaces.active if area is not None else None
        if space is None or not hasattr(space, 'show_region_ui'):
            return {'CANCELLED'}
        space.show_region_ui = not space.show_region_ui
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowGirar(_WindowOperator, bpy.types.Operator):
    """Troca a divisoria por prateleira (e vice-versa) pela peca escolhida no preview"""
    bl_idname = "caffmob.armario_v2_window_girar"
    bl_label = "Girar (divisória <-> prateleira)"

    @classmethod
    def poll(cls, context):
        s = win_mod.sessao()
        return s is not None and bool(win_mod.uid_selecionado(s))

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        anteriores = win_mod._divisoes_do_armario(root)
        divisoes, nova, motivo = vaos_mod.girar(anteriores, win_mod.uid_selecionado(s), win_mod.spec_da_sessao(s))
        if nova is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        win_mod._gravar_divisoes(root, divisoes)
        s.suja = True
        if root.btm_armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            for aviso in avisos:
                self.report({'WARNING'}, aviso)
            if not gerou:
                win_mod._gravar_divisoes(root, anteriores)
                return {'CANCELLED'}
        win_mod._redesenhar()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowMedida(_WindowOperator, bpy.types.Operator):
    """Popover de medida: altera largura/altura/profundidade/A/B do armário e regenera"""
    bl_idname = "caffmob.armario_v2_window_medida"
    bl_label = "Medida do armário"

    medida: bpy.props.FloatProperty(name="Medida (mm)", default=600.0, min=1.0, max=10000.0)  # type: ignore
    eixo: bpy.props.EnumProperty(
        name="Eixo", items=[('LARGURA', "Largura", ""), ('ALTURA', "Altura", ""),
                            ('PROFUNDIDADE', "Profundidade", ""), ('MEDIDA_A', "Medida A", ""),
                            ('MEDIDA_B', "Medida B", "")], default='LARGURA')  # type: ignore

    def invoke(self, context, event):
        # Pré-preenche com o valor atual do armário (o campo abria em 600,00 num armário de
        # 400 mm — dar OK sem digitar mudava a largura sem o usuário pedir).
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is not None:
            campo = {'LARGURA': 'largura', 'ALTURA': 'altura', 'PROFUNDIDADE': 'profundidade',
                     'MEDIDA_A': 'medida_a_mm', 'MEDIDA_B': 'medida_b_mm'}.get(self.eixo)
            if campo is not None:
                self.medida = float(getattr(root.btm_armario, campo))
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        self.layout.prop(self, 'eixo')
        self.layout.prop(self, 'medida')

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        campo = {'LARGURA': 'largura', 'ALTURA': 'altura', 'PROFUNDIDADE': 'profundidade',
                 'MEDIDA_A': 'medida_a_mm', 'MEDIDA_B': 'medida_b_mm'}[self.eixo]
        setattr(armario, campo, float(self.medida))
        s.suja = True
        if armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                return {'CANCELLED'}
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowDuplicar(_WindowOperator, bpy.types.Operator):
    """Duplica a(s) peça(s) selecionada(s) e grava a duplicata para sobreviver ao Gerar.

    Divisória/prateleira duplica na estrutura (bug 043/005): a cópia é uma divisão nova num vão livre, movível na
    hora — a cópia de objeto na cena não cabe numa prateleira de largura cheia e empilhava as cópias no mesmo
    lugar. Outras peças seguem a cópia de objeto de antes.
    """
    bl_idname = "caffmob.armario_v2_window_duplicar"
    bl_label = "Duplicar peça"

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        uid = win_mod.uid_selecionado(s)
        if uid:
            ok, motivo = win_mod.iniciar_edicao(s, 'DUPLICAR', uid)
            if not ok:
                if motivo:
                    self.report({'WARNING'}, motivo)
                return {'CANCELLED'}
            return {'FINISHED'}
        alvos = win_mod.objetos_da_selecao(root, s)
        if not alvos:
            self.report({'WARNING'}, "Nenhuma peça selecionada")
            return {'CANCELLED'}
        feitas, recusadas = 0, []
        divisoes = win_mod._divisoes_do_armario(root)
        for obj in alvos:
            # Divisão sem uid na seleção (ex.: escolhida na viewport): duplica na estrutura, como o
            # núcleo — a cópia de objeto + `ajuste.duplicada` fazia o Gerar recriar a cópia e o sync
            # adotá-la como divisão nova a cada ciclo (bug 091: +1 divisão por Gerar+sync).
            origem = getattr(getattr(obj, 'btm_armario_parte', None), 'origem', '') or ''
            if origem and any(d.uid == origem for d in divisoes):
                novas, copia, motivo = vaos_mod.duplicar(divisoes, origem,
                                                         win_mod.spec_da_sessao(s), distancia=0.0)
                if copia is None:
                    recusadas.append(obj.name)
                    continue
                win_mod._gravar_divisoes(root, novas)
                divisoes = novas
                feitas += 1
                continue
            deslocamento = win_mod.deslocamento_da_copia(root, obj)
            if deslocamento is None:
                recusadas.append(obj.name)          # BUG-20261204-CHOC: sem lugar ao lado, não duplica sobre a peça
                continue
            copia = obj.copy()
            copia.data = obj.data.copy()
            obj.users_collection[0].objects.link(copia)
            copia.parent = root
            copia.name = obj.name + " (cópia)"
            copia.location.x += deslocamento
            win_mod.registrar_duplicata(root, obj)
            feitas += 1
        if recusadas:
            self.report({'WARNING'}, "Sem lugar para duplicar: {}".format(", ".join(recusadas[:4])))
        if not feitas:
            return {'CANCELLED'}
        s.suja = True
        bpy.ops.ed.undo_push(message="Armário: duplicar peça")
        _janela, area, _region = win_mod._area_da_sessao()
        if area is not None:
            area.tag_redraw()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowExportJson(_WindowOperator, ExportHelper, bpy.types.Operator):
    """Exporta spec, peças e cutlist do armário para JSON"""
    bl_idname = "caffmob.armario_v2_window_export_json"
    bl_label = "Exportar armário em JSON"
    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={'HIDDEN'})  # type: ignore
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')  # type: ignore
    esquema: bpy.props.EnumProperty(
        name="Esquema", items=[('V2', "caff_mob_armario_v2", "Estado completo do editor"),
                                ('V1', "caffmob.armario.v1", "Spec e cutlist")], default='V2')  # type: ignore

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = "armario.json"
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None or not self.filepath:
            return {'CANCELLED'}
        spec, itens = validar.pecas_da_raiz(root)
        if spec is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        if self.esquema == 'V2':
            dados = parity_core.payload_v2(spec, ops_v2.divisoes_do_armario(armario),
                                           ops_v2.gavetas_do_armario(armario), ops_v2.internos_do_armario(armario))
        else:
            dados = parity_core.payload(spec, itens)
        with open(self.filepath, 'w', encoding='utf-8') as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, indent=2)
        self.report({'INFO'}, tr("Armário exportado: {}").format(self.filepath))
        return {'FINISHED'}


class BTM_MT_ArmarioV2WindowContext(bpy.types.Menu):
    """Menu de contexto da janela 023 (botão direito sobre a peça).

    Menu único do editor (bug 043): o menu branco de toque longo (4 s) foi removido e as opções dele — Mover,
    Rotacionar, Redimensionar, Fixar largura — vieram para cá, junto com Adicionar prateleira/gaveta no vão ativo.
    """
    bl_idname = "BTM_MT_ArmarioV2WindowContext"
    bl_label = "Peça do armário"

    def draw(self, context):
        layout = self.layout
        sessao = win_mod.sessao()
        peca = (getattr(sessao, 'selecionado', None) or {}) if sessao is not None else {}
        papel = str(peca.get('papel') or '')
        uid = win_mod.uid_selecionado(sessao) if sessao is not None else ''
        if not peca.get('nome'):
            # Clique no vazio, dentro do armario: o menu e o do LUGAR (inserir).
            layout.operator("caffmob.armario_v2_inserir_prateleira", text="Adicionar prateleira",
                            icon='MESH_PLANE')
            layout.operator("caffmob.armario_v2_inserir_divisoria", text="Adicionar divisória",
                            icon='MESH_CUBE')
            layout.operator("caffmob.armario_v2_inserir_matriz", text="Adicionar matriz", icon='MESH_GRID')
            layout.operator("caffmob.armario_v2_inserir_gaveta", text="Adicionar gaveta",
                            icon='MOD_ARRAY')
            return
        # Peca escolhida: o menu e o DA PECA. Prateleira e divisoria levam o giro (spec 3.1).
        layout.label(text=tr("Peça: {}").format(peca.get('nome')))
        layout.separator()
        if papel not in ('DIVISORIA', 'PRATELEIRA') or not uid:
            # P7: o menu reflete o tipo da peça — a peça da carcaça (porta, lateral, base, fundo: no L,
            # a porta lateral do canto e as bases em prisma) não leva as ações de divisória (Girar, Mover,
            # Rotacionar, Redimensionar, Fixar largura), que operam sobre `vaos.Divisao` e ficariam
            # desabilitadas nela, nem a medida do armário e os "Adicionar" do painel. Só Duplicar,
            # Espelhar e Apagar valem para qualquer peça. A divisória/prateleira continua com o menu
            # inteiro, na mesma ordem (pinado pelos testes 029/043).
            layout.operator("caffmob.armario_v2_window_duplicar", text="Duplicar", icon="DUPLICATE")
            layout.separator()
            layout.operator("caffmob.armario_v2_window_lote", text="Espelhar",
                            icon="MOD_MIRROR").acao = 'ESPELHAR'
            layout.operator("caffmob.armario_v2_window_lote", text="Apagar", icon="TRASH").acao = 'APAGAR'
            return
        layout.operator("caffmob.armario_v2_window_girar", text="Girar (divisória <-> prateleira)",
                        icon='LOOP_BACK')
        layout.separator()
        layout.operator("caffmob.armario_v2_window_duplicar", text="Duplicar", icon="DUPLICATE")
        layout.operator("caffmob.armario_v2_window_medida", text="Medida do armário", icon="DRIVER_DISTANCE")
        layout.operator("caffmob.armario_v2_window_mover", text="Mover", icon="VIEW_PAN")
        layout.operator("caffmob.armario_v2_window_rotacionar", text="Rotacionar", icon="FILE_REFRESH")
        layout.operator("caffmob.armario_v2_window_redimensionar", text="Redimensionar",
                        icon="FULLSCREEN_ENTER")
        layout.operator("caffmob.armario_v2_window_fixar_largura", text="Fixar largura",
                        icon="ARROW_LEFTRIGHT")
        layout.separator()
        layout.operator("caffmob.armario_v2_window_lote", text="Espelhar", icon="MOD_MIRROR").acao = 'ESPELHAR'
        layout.operator("caffmob.armario_v2_window_lote", text="Apagar", icon="TRASH").acao = 'APAGAR'
        layout.separator()
        layout.operator("caffmob.armario_v2_inserir_prateleira", text="Adicionar prateleira",
                        icon='MESH_PLANE')
        layout.operator("caffmob.armario_v2_inserir_gaveta", text="Adicionar gaveta",
                        icon='MOD_ARRAY')


def _estrutura_da_selecao(s):
    """(raiz, item do armário, `vaos.Divisao`) da divisória/prateleira escolhida no preview.

    A seleção do preview é por nome de objeto; a estrutura do armário é indexada por `uid`, então o caminho é
    objeto -> `btm_armario_parte.uid` -> item de `armario.divisoes` (RF-PY-04/RF-PY-06: a mesma identidade estável).
    """
    if s is None or s.armario_root is None:
        return None, None, None
    uid = win_mod.uid_selecionado(s)
    if not uid:
        return None, None, None
    armario = s.armario_root.btm_armario
    item = next((i for i in armario.divisoes if i.uid == uid), None)
    alvo = next((d for d in ops_v2.divisoes_do_armario(armario) if d.uid == uid), None)
    return s.armario_root, item, alvo


def _redesenhar():
    _janela, area, _region = win_mod._area_da_sessao()
    if area is not None:
        area.tag_redraw()


class BTM_OT_ArmarioV2WindowZoom(_WindowOperator, bpy.types.Operator):
    """Zoom e pan do preview: mais, menos e voltar ao encaixe (RF-PY-01..03)"""
    bl_idname = "caffmob.armario_v2_window_zoom"
    bl_label = "Zoom da vista"

    acao: bpy.props.EnumProperty(
        name="Ação", items=[('MAIS', "Aproximar", ""), ('MENOS', "Afastar", ""),
                            ('RESET', "Voltar ao encaixe", "")], default='MAIS')  # type: ignore

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        passos = 1 if self.acao == 'MAIS' else -1
        for campo in ('zoom_frontal', 'zoom_lateral'):
            setattr(s, campo, 1.0 if self.acao == 'RESET' else interacao.zoom_atual(getattr(s, campo), passos))
        if self.acao == 'RESET':
            s.pan_frontal = (0.0, 0.0)
            s.pan_lateral = (0.0, 0.0)
        _redesenhar()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowCota(_WindowOperator, bpy.types.Operator):
    """Cota até a peça vizinha (esquerda/direita da divisória, abaixo/acima da prateleira)

    O campo é o flutuante do Blender (`invoke_props_dialog`), não uma janela auxiliar (RNF-PY-01); o commit respeita
    as vizinhas e a margem de segurança de `interacao.MARGEM` mm.
    """
    bl_idname = "caffmob.armario_v2_window_cota"
    bl_label = "Cota até o vizinho"

    lado: bpy.props.EnumProperty(
        name="Lado", items=[('esq', "Esquerda", ""), ('dir', "Direita", ""),
                            ('baixo', "Abaixo", ""), ('cima', "Acima", "")], default='esq')  # type: ignore
    distancia: bpy.props.FloatProperty(name="Distância (mm)", default=100.0, min=0.0, max=6000.0,  # type: ignore
                                       subtype='DISTANCE', unit='LENGTH')

    def _distancias(self):
        """Distâncias atuais da peça escolhida, ou {} sem seleção de estrutura."""
        s = win_mod.sessao()
        root, item, alvo = _estrutura_da_selecao(s)
        if alvo is None:
            return {}
        spec = ops_v2.spec_do_armario(root)
        return interacao.distancias_adjacentes(ops_v2.divisoes_do_armario(root.btm_armario), spec, alvo.uid)

    def invoke(self, context, event):
        distancias = self._distancias()
        if not distancias:
            self.report({'WARNING'}, "Selecione uma divisória ou prateleira no preview")
            return {'CANCELLED'}
        if self.lado not in distancias:
            self.lado = next(iter(distancias))
        self.distancia = float(distancias.get(self.lado, self.distancia))
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        col = self.layout.column(align=True)
        col.prop(self, 'lado')
        col.prop(self, 'distancia')
        self.layout.label(text=tr("Mínimo de {} mm de cada lado").format(f"{interacao.MARGEM:g}"))

    def execute(self, context):
        s = win_mod.sessao()
        root, item, alvo = _estrutura_da_selecao(s)
        if root is None or item is None or alvo is None:
            self.report({'WARNING'}, "Selecione uma divisória ou prateleira no preview")
            return {'CANCELLED'}
        spec = ops_v2.spec_do_armario(root)
        divisoes = ops_v2.divisoes_do_armario(root.btm_armario)
        try:
            _novas, movida = interacao.posicao_com_distancia(divisoes, spec, alvo.uid, self.lado, self.distancia)
        except ValueError as erro:
            self.report({'ERROR'}, str(erro))
            return {'CANCELLED'}
        item.posicao = movida.posicao
        s.suja = True
        bpy.ops.ed.undo_push(message="Armário: cota até o vizinho")
        if root.btm_armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                return {'CANCELLED'}
        _redesenhar()
        self.report({'INFO'}, tr("Cota aplicada: {} mm").format(f"{movida.posicao:g}"))
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowRemover(_WindowOperator, bpy.types.Operator):
    """Remove a divisória/prateleira selecionada pelo ID, sem tocar nas outras (RF-PY-06)"""
    bl_idname = "caffmob.armario_v2_window_remover"
    bl_label = "Remover peça da estrutura"

    def execute(self, context):
        s = win_mod.sessao()
        root, item, alvo = _estrutura_da_selecao(s)
        if root is None or item is None:
            self.report({'WARNING'}, "Nenhuma divisória ou prateleira selecionada")
            return {'CANCELLED'}
        armario = root.btm_armario
        for indice, candidato in enumerate(armario.divisoes):
            if candidato.uid == item.uid:
                armario.divisoes.remove(indice)
                break
        s.selecionados = []
        s.selecionado = None
        s.suja = True
        bpy.ops.ed.undo_push(message="Armário: remover peça da estrutura")
        if armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                return {'CANCELLED'}
        _redesenhar()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowMover(_WindowOperator, bpy.types.Operator):
    """Começa a mover a peça escolhida no preview: arraste ou digite a distância (RN-05, bug 043)"""
    bl_idname = "caffmob.armario_v2_window_mover"
    bl_label = "Mover peça"

    @classmethod
    def poll(cls, context):
        s = win_mod.sessao()
        return s is not None and bool(win_mod.uid_selecionado(s))

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        ok, motivo = win_mod.iniciar_edicao(s, 'MOVER')
        if not ok:
            if motivo:
                self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowRedimensionar(_WindowOperator, bpy.types.Operator):
    """Começa a redimensionar a peça escolhida no preview: arraste ou digite a espessura (RN-08, bug 043)"""
    bl_idname = "caffmob.armario_v2_window_redimensionar"
    bl_label = "Redimensionar peça"

    @classmethod
    def poll(cls, context):
        s = win_mod.sessao()
        return s is not None and bool(win_mod.uid_selecionado(s))

    def execute(self, context):
        s = win_mod.sessao()
        if s is None:
            return {'CANCELLED'}
        ok, motivo = win_mod.iniciar_edicao(s, 'REDIMENSIONAR')
        if not ok:
            if motivo:
                self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowRotacionar(_WindowOperator, bpy.types.Operator):
    """Gira a peça 90°, trocando o papel entre prateleira e divisória (RN-07)"""
    bl_idname = "caffmob.armario_v2_window_rotacionar"
    bl_label = "Rotacionar peça"

    def execute(self, context):
        s = win_mod.sessao()
        root, item, alvo = _estrutura_da_selecao(s)
        if root is None or item is None or alvo is None:
            self.report({'WARNING'}, tr("Selecione uma divisória ou prateleira no preview"))
            return {'CANCELLED'}
        anteriores = ops_v2.divisoes_do_armario(root.btm_armario)
        novas, girada, motivo = vaos_mod.trocar_eixo(anteriores, ops_v2.spec_do_armario(root), item.uid)
        if girada is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        ops_v2.gravar_divisoes(root.btm_armario, novas)
        s.suja = True
        bpy.ops.ed.undo_push(message="Armário: rotacionar peça")
        if root.btm_armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                ops_v2.gravar_divisoes(root.btm_armario, anteriores)
                return {'CANCELLED'}
        _redesenhar()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowFixarLargura(_WindowOperator, bpy.types.Operator):
    """Fecha a folga até a lateral ou a peça vizinha, sem mudar a espessura da divisória (RN-09)"""
    bl_idname = "caffmob.armario_v2_window_fixar_largura"
    bl_label = "Fixar largura"

    def execute(self, context):
        s = win_mod.sessao()
        root, item, alvo = _estrutura_da_selecao(s)
        if root is None or item is None or alvo is None:
            self.report({'WARNING'}, tr("Selecione uma divisória ou prateleira no preview"))
            return {'CANCELLED'}
        anteriores = ops_v2.divisoes_do_armario(root.btm_armario)
        novas, fixada, motivo = vaos_mod.fixar_largura(anteriores, ops_v2.spec_do_armario(root), item.uid)
        if fixada is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        try:
            ops_v2.gravar_divisoes(root.btm_armario, novas)
        except ValueError as erro:
            # A prateleira esticada para fechar a folga não cabe na faixa aceita (6–25 mm, decisão 11): recusa limpa
            # em vez de quebrar no `setattr` do enum (bug 043). Nada foi gravado nem gerado.
            self.report({'WARNING'}, str(erro))
            return {'CANCELLED'}
        s.suja = True
        bpy.ops.ed.undo_push(message="Armário: fixar largura")
        if root.btm_armario.gerado:
            gerou, avisos = ops_v2.gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                ops_v2.gravar_divisoes(root.btm_armario, anteriores)
                return {'CANCELLED'}
        _redesenhar()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowSincronizar(_WindowOperator, bpy.types.Operator):
    """Relê o armário da cena agora: posição, peças duplicadas fora e medidas ajustadas fora (046)"""
    bl_idname = "caffmob.armario_v2_window_sincronizar"
    bl_label = "Sincronizar com a cena"

    def execute(self, context):
        s = win_mod.sessao()
        mudou, info = win_mod.sincronizar(s, forcar=True)
        if info.get('adiado'):
            self.report({'INFO'}, "Edição em andamento: a sincronização fica para quando ela terminar")
            return {'FINISHED'}
        recusadas = sorted(getattr(s, 'duplicatas_descartadas', ()) or ())
        if not mudou:
            if recusadas:
                # A recusa continua valendo mesmo sem mudança nova: a cópia ainda está na cena, marcada no
                # preview, e o Gerar seguinte a apaga — o aviso não pode sumir até ela sair dali.
                self.report({'WARNING'}, tr(
                    "{} cópia(s) sem espaço no vão serão descartadas no Gerar: {}. "
                    "Mova a cópia para onde cabe ou apague-a.").format(len(recusadas), ", ".join(recusadas)))
            else:
                self.report({'INFO'}, "Editor já sincronizado com a cena")
            return {'FINISHED'}
        partes = []
        if info.get('posicoes_adotadas'):
            partes.append(tr("{} posição(ões) adotada(s)").format(info['posicoes_adotadas']))
        if info.get('duplicatas_adotadas'):
            partes.append(tr("{} duplicata(s) adotada(s)").format(info['duplicatas_adotadas']))
        if info.get('remocoes_adotadas'):
            partes.append(tr("{} remoção(ões) adotada(s)").format(info['remocoes_adotadas']))
        if info.get('remocoes_restauradas'):
            partes.append(tr("{} peça(s) restaurada(s)").format(info['remocoes_restauradas']))
        if info.get('selecao_podada'):
            partes.append(tr("{} peça(s) podada(s) da seleção").format(info['selecao_podada']))
        detalhe = "; ".join(partes) if partes else tr("seções: {}").format(", ".join(info.get('secoes', ())))
        if info.get('duplicatas_descartadas'):
            nomes = ", ".join(info.get('duplicatas_descartadas_nomes', ()))
            self.report({'WARNING'}, tr(
                "Editor sincronizado: {}. {} cópia(s) sem espaço no vão serão descartadas no Gerar: {}. "
                "Mova a cópia para onde cabe ou apague-a.").format(
                detalhe, info['duplicatas_descartadas'], nomes))
            return {'FINISHED'}
        self.report({'INFO'}, tr("Editor sincronizado: {}").format(detalhe))
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowAplicar(_WindowOperator, bpy.types.Operator):
    """Grava um passo de desfazer e fixa o estado atual como ponto de retorno, sem fechar"""
    bl_idname = "caffmob.armario_v2_window_aplicar"
    bl_label = "Aplicar"

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        if self._recusar_geometria(root):
            return {'CANCELLED'}
        bpy.ops.ed.undo_push(message="Armário: Aplicar")
        root.btm_armario.snapshot = ops_v2.snapshot_de(root)
        s.snapshot = root.btm_armario.snapshot
        s.suja = False
        win_mod.gravar_memoria(context.scene, s)
        self.report({'INFO'}, "Estado aplicado: este vira o ponto de retorno do Cancelar")
        # Feature 025: a janela do construtor também pergunta onde adicionar; o popup abre na Vista 3D principal,
        # porque a janela 023 é um Image Editor e não tem o plano do piso para o mouse.
        try:
            from . import ops_placement
            ops_placement.abrir_prompt(context)
        except Exception as erro:
            self.report({'WARNING'}, tr("Não foi possível abrir o posicionamento: {}").format(erro))
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowCancelar(_WindowOperator, bpy.types.Operator):
    """Restaura o estado da abertura e fecha a janela"""
    bl_idname = "caffmob.armario_v2_window_cancelar"
    bl_label = "Cancelar"

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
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
            self._avisar(avisos)
            if not gerou:
                return {'CANCELLED'}
        else:
            build.limpar(root)
        win_mod.ressincronizar_porta(s, root)
        s.suja = False
        self.report({'INFO'}, "Alterações descartadas: armário voltou ao estado da abertura")
        win_mod.close_window(s)
        win_mod.encerrar_sessao()
        return {'FINISHED'}


class BTM_OT_ArmarioV2WindowOK(_WindowOperator, bpy.types.Operator):
    """Confirma: grava um passo de desfazer e fecha a janela"""
    bl_idname = "caffmob.armario_v2_window_ok"
    bl_label = "OK"

    def execute(self, context):
        s = win_mod.sessao()
        root = s.armario_root if s is not None else None
        if root is None:
            return {'CANCELLED'}
        if self._recusar_geometria(root):
            return {'CANCELLED'}
        bpy.ops.ed.undo_push(message="Armário: OK")
        root.btm_armario.snapshot = ops_v2.snapshot_de(root)
        root.btm_armario.gerado = True
        s.suja = False
        win_mod.gravar_memoria(context.scene, s)
        self.report({'INFO'}, "Armário atualizado")
        win_mod.close_window(s)
        win_mod.encerrar_sessao()
        return {'FINISHED'}


classes = (
    BTM_OT_ArmarioV2WindowOpen,
    BTM_OT_ArmarioV2WindowModal,
    BTM_OT_ArmarioV2WindowAba,
    BTM_OT_ArmarioV2WindowSelecionar,
    BTM_OT_ArmarioV2WindowLote,
    BTM_OT_ArmarioV2WindowLimparAjustes,
    BTM_OT_ArmarioV2WindowPedido,
    BTM_OT_ArmarioV2WindowToggle,
    BTM_OT_EncostarNoCanto,
    BTM_OT_ArmarioV2WindowVista,
    BTM_OT_ArmarioV2WindowTema,
    BTM_OT_ArmarioV2WindowApenasLaterais,
    BTM_OT_ArmarioV2WindowAbrirTudo,
    BTM_OT_ArmarioV2WindowPainel,
    BTM_OT_ArmarioV2WindowMedida,
    BTM_OT_ArmarioV2WindowZoom,
    BTM_OT_ArmarioV2WindowCota,
    BTM_OT_ArmarioV2WindowRemover,
    BTM_OT_ArmarioV2WindowMover,
    BTM_OT_ArmarioV2WindowRedimensionar,
    BTM_OT_ArmarioV2WindowRotacionar,
    BTM_OT_ArmarioV2WindowFixarLargura,
    BTM_OT_ArmarioV2WindowDuplicar,
    BTM_OT_ArmarioV2WindowGirar,
    BTM_OT_ArmarioV2WindowExportJson,
    BTM_MT_ArmarioV2WindowContext,
    BTM_OT_ArmarioV2WindowAplicar,
    BTM_OT_ArmarioV2WindowCancelar,
    BTM_OT_ArmarioV2WindowOK,
    BTM_OT_ArmarioV2WindowSincronizar,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
