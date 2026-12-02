"""Diálogo Sim/Não e barra do download desenhados sobre a janela (029, T035; RF-15..RF-17, D-13).

Nada de `wm.progress_*`: a barra é desenhada por `canvas2d.draw`, indeterminada enquanto o `Content-Length` não chega
e determinada (com bytes) depois. O download corre numa thread (`download.py`) e o estado aparece no `WindowManager`
(`props.BTM_PG_Updater`); a interface continua respondendo — o modal só trata clique e desenho.
"""

import os
import tempfile
import time

import bpy  # type: ignore

from ..canvas2d import draw as canvas
from ..data.i18n import tr
from . import download as download_mod
from . import index, install, props, restart

LARGURA, ALTURA = 470.0, 156.0
VERDE = (0.35, 1.0, 0.45, 1.0)
VERMELHO = (1.0, 0.42, 0.35, 1.0)

_aberto = []


def caixa(region):
    x = max(12.0, (region.width - LARGURA) / 2.0)
    y = max(12.0, (region.height - ALTURA) / 2.0)
    return x, y, LARGURA, ALTURA


def botoes(region):
    """{acao: (x, y, largura, altura)} dos botões da etapa corrente."""
    x, y, largura, _altura = caixa(region)
    altura = 26.0
    base = y + 12.0
    return {'SIM': (x + largura - 230.0, base, 100.0, altura),
            'NAO': (x + largura - 118.0, base, 100.0, altura),
            'REINICIAR': (x + largura - 230.0, base, 130.0, altura),
            'DEPOIS': (x + largura - 88.0, base, 70.0, altura)}


def desenhar(region, grupo, etapa, versao_atual, versao_remota, baixando=None, agora=None):
    """Desenha o diálogo na região; `etapa` em PERGUNTA, BAIXANDO, PRONTO, ERRO."""
    sh = canvas.begin()
    x, y, largura, altura = caixa(region)
    canvas.rect(sh, (x, y, largura, altura), canvas.COLORS['panel'])
    canvas.outline(sh, (x, y, largura, altura), canvas.COLORS['border'])
    titulo = tr("Atualização do CAFFMob Draw")
    canvas.text(x + 14.0, y + altura - 26.0, titulo)
    canvas.text(x + 14.0, y + altura - 48.0,
                "{} → {}".format(versao_atual or '?', versao_remota or '?'), canvas.COLORS['muted'])
    if etapa == 'PERGUNTA':
        canvas.text(x + 14.0, y + altura - 76.0, tr("Há uma versão mais nova publicada. Instalar agora?"))
    elif etapa == 'BAIXANDO':
        recebidos = int(getattr(grupo, 'bytes_recebidos', 0) or 0)
        total = int(getattr(grupo, 'bytes_total', 0) or 0)
        barra = (x + 14.0, y + 62.0, largura - 28.0, 14.0)
        canvas.rect(sh, barra, canvas.COLORS['pane'])
        if total:
            canvas.rect(sh, (barra[0], barra[1], barra[2] * min(1.0, recebidos / total), barra[3]), VERDE)
            texto = "{} / {} MB".format(round(recebidos / 1048576.0, 1), round(total / 1048576.0, 1))
        else:
            # Indeterminada: um bloco desliza enquanto o tamanho não é conhecido (RF-16).
            fase = ((agora or time.monotonic()) % 1.2) / 1.2
            canvas.rect(sh, (barra[0] + fase * (barra[2] - 60.0), barra[1], 60.0, barra[3]), VERDE)
            texto = tr("Recebendo…")
        canvas.text(x + 14.0, y + 44.0, texto, canvas.COLORS['muted'])
        situacao = tr("Cancelar interrompe e mantém a versão atual")
        canvas.text(x + 14.0, y + 24.0, situacao, canvas.COLORS['muted'])
    elif etapa == 'PRONTO':
        canvas.text(x + 14.0, y + altura - 76.0, tr("Atualização instalada. Reiniciar agora?"))
        canvas.text(x + 14.0, y + 24.0, tr(restart.INSTRUCAO_MANUAL), canvas.COLORS['muted'])
    elif etapa == 'ERRO':
        canvas.text(x + 14.0, y + altura - 76.0, tr("A atualização não foi instalada."), VERMELHO)
        canvas.text(x + 14.0, y + 44.0, (getattr(grupo, 'erro', '') or '')[:90], canvas.COLORS['muted'])

    rects = botoes(region)
    if etapa in ('PERGUNTA', 'BAIXANDO'):
        canvas.button(sh, rects['SIM'] if etapa == 'PERGUNTA' else _desloc(rects['SIM'], 0.0),
                      tr("Sim") if etapa == 'PERGUNTA' else tr("Instalando…"), primary=etapa == 'PERGUNTA')
        canvas.button(sh, rects['NAO'], tr("Não") if etapa == 'PERGUNTA' else tr("Cancelar"))
    elif etapa == 'PRONTO':
        canvas.button(sh, rects['REINICIAR'], tr("Reiniciar agora"), primary=True)
        canvas.button(sh, rects['DEPOIS'], tr("Depois"))
    else:
        canvas.button(sh, rects['DEPOIS'], tr("Fechar"))
    canvas.end()


def _desloc(rect, dx):
    return (rect[0] + dx, rect[1], rect[2], rect[3])


def acao_no_ponto(region, x, y, etapa):
    """Ação cujo botão contém o ponto, ou ''."""
    for acao, (bx, by, bl, ba) in botoes(region).items():
        if bx <= x <= bx + bl and by <= y <= by + ba:
            if etapa in ('PERGUNTA', 'BAIXANDO') and acao in ('SIM', 'NAO'):
                return acao
            if etapa == 'PRONTO' and acao in ('REINICIAR', 'DEPOIS'):
                return acao
            if etapa == 'ERRO' and acao == 'DEPOIS':
                return acao
    return ''


class BTM_OT_UpdaterDialog(bpy.types.Operator):
    """Pergunta, baixa e instala a atualização publicada (RF-15..RF-18)"""

    bl_idname = "caffmob.updater_dialog"
    bl_label = "Atualização do CAFFMob Draw"
    bl_options = {'REGISTER', 'INTERNAL'}

    versao_atual: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    versao_remota: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    _handle = None

    @classmethod
    def poll(cls, context):
        return context.region is not None and _aberto is not None

    def invoke(self, context, event):
        self.etapa = 'PERGUNTA'
        self._download = None
        self._region = context.region
        self._area = context.area
        self._window = context.window
        props.limpar(context)
        self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        context.window_manager.modal_handler_add(self)
        _aberto.append(self)
        self._redesenhar()
        return {'RUNNING_MODAL'}

    # Desenho ----------------------------------------------------------------------------------------------------
    def _draw(self):
        if self.etapa == 'PERGUNTA' and not self.versao_remota:
            return
        desenhar(self._region, props.estado(), self.etapa, self.versao_atual, self.versao_remota,
                 baixando=self._download)

    def _redesenhar(self):
        try:
            if self._area is not None:
                self._area.tag_redraw()
        except ReferenceError:
            pass

    def _fechar(self):
        if self._handle is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            self._handle = None
        if self in _aberto:
            _aberto.remove(self)

    def cancel(self, context):
        if self._download is not None and not self._download.concluido:
            self._download.parar()
        self._fechar()

    # Modal ------------------------------------------------------------------------------------------------------
    def modal(self, context, event):
        if event.type == 'ESC' and event.value == 'PRESS':
            self.cancel(context)
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            self._redesenhar()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            acao = acao_no_ponto(self._region, event.mouse_region_x, event.mouse_region_y, self.etapa)
            if acao:
                return self.executar(context, acao)
        return {'RUNNING_MODAL'}

    def executar(self, context, acao):
        """Ação do diálogo (também chamada pelos testes, sem clique): SIM, NAO, REINICIAR, DEPOIS."""
        grupo = props.estado(context)
        if acao == 'NAO':
            if grupo is not None:
                grupo.dispensada_versao = self.versao_remota
                grupo.status = 'OCIOSO'
            self._fechar()
            return {'CANCELLED'}
        if acao == 'DEPOIS':
            self._fechar()
            return {'FINISHED'}
        if acao == 'SIM':
            self._baixar(context)
            return {'RUNNING_MODAL'}
        if acao == 'REINICIAR':
            ok, motivo = restart.reiniciar()
            if not ok and grupo is not None:
                grupo.erro = motivo
                grupo.status = 'ERRO'
                self.etapa = 'ERRO'
                self._redesenhar()
                return {'RUNNING_MODAL'}
            self._fechar()
            return {'FINISHED'}
        return {'RUNNING_MODAL'}

    # Download e instalação --------------------------------------------------------------------------------------
    def _baixar(self, context):
        grupo = props.estado(context)
        if grupo is None or not grupo.pacote_url:
            return
        destino = os.path.join(tempfile.gettempdir(), 'caffmob_draw-{}.zip'.format(self.versao_remota or 'nova'))
        self._download = download_mod.Download(destino=destino, url=grupo.pacote_url,
                                               tamanho_esperado=grupo.pacote_tamanho,
                                               user_agent=index.user_agent(bpy.app.version_string))
        grupo.baixando = True
        grupo.status = 'BAIXANDO'
        grupo.bytes_recebidos = 0
        grupo.bytes_total = grupo.pacote_tamanho
        self.etapa = 'BAIXANDO'
        self._download.iniciar()
        download_mod.acompanhar(self._download, self._progresso, self._terminou)

    def _progresso(self, baixando):
        grupo = props.estado()
        if grupo is not None:
            grupo.bytes_recebidos, grupo.bytes_total = baixando.progresso()
        self._redesenhar()

    def _terminou(self, baixando):
        grupo = props.estado()
        if grupo is None:
            return
        grupo.baixando = False
        if baixando.erro:
            grupo.erro = baixando.erro
            grupo.status = 'ERRO'
            self.etapa = 'ERRO'
            self._redesenhar()
            return
        if baixando.cancelado:
            grupo.status = 'OCIOSO'
            self._fechar()
            return
        grupo.status = 'INSTALANDO'
        pasta, motivo = install.instalar(baixando.destino, install.destino_extensoes(),
                                         tamanho_esperado=grupo.pacote_tamanho,
                                         hash_esperado=grupo.pacote_hash,
                                         versao_esperada=grupo.versao_remota)
        if not pasta:
            grupo.erro = motivo
            grupo.status = 'ERRO'
            self.etapa = 'ERRO'
        else:
            grupo.status = 'PRONTO'
            self.etapa = 'PRONTO'
        self._redesenhar()


class BTM_OT_UpdaterCheck(bpy.types.Operator):
    """Verificar atualização agora (preferências e menu)"""

    bl_idname = "caffmob.updater_check"
    bl_label = "Verificar atualização"

    def execute(self, context):
        from . import iniciar_verificacao

        if _aberto:
            return {'CANCELLED'}
        pacote = iniciar_verificacao(context, forcar=True)
        if pacote is None:
            self.report({'INFO'}, tr("Sem conexão com o índice de extensões"))
            return {'CANCELLED'}
        if not pacote.disponivel:
            self.report({'INFO'}, pacote.motivo or tr("Já está na versão mais nova"))
            return {'CANCELLED'}
        return abrir(context, pacote)


def abrir(context, pacote):
    """Abre o diálogo da atualização com as duas versões (usado pelo startup e pela verificação manual)."""
    from . import versao_local

    return bpy.ops.caffmob.updater_dialog('INVOKE_DEFAULT', versao_atual=versao_local(),
                                          versao_remota=pacote.versao_remota)


classes = (BTM_OT_UpdaterDialog, BTM_OT_UpdaterCheck)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    global _aberto
    _aberto = []
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
