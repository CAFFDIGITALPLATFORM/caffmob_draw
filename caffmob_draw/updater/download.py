"""Download da atualização em thread, com barra determinada e cancelamento (029, T027; RF-16).

A thread só toca em `urllib` e em arquivo: nenhum `bpy` fora da entrega, que acontece no thread principal por
`bpy.app.timers` (`acompanhar`). O parcial é sempre apagado ao cancelar ou falhar (interface §5).
"""

import os
import threading
import urllib.error
import urllib.request

BLOCO = 256 * 1024


class Download:
    """Um download em andamento: progresso em bytes, erro e cancelamento."""

    def __init__(self, url, destino, tamanho_esperado=0, user_agent='', timeout=10.0):
        self.url = url
        self.destino = destino
        self.tamanho_esperado = int(tamanho_esperado or 0)
        self.user_agent = user_agent
        self.timeout = timeout
        self.recebidos = 0
        self.total = self.tamanho_esperado
        self.erro = ''
        self.concluido = False
        self.cancelado = False
        self._parar = threading.Event()
        self._thread = None
        self._fechar = None

    # Estado --------------------------------------------------------------------------------------------------
    def progresso(self):
        """(recebidos, total): `total == 0` significa barra indeterminada (tamanho ainda desconhecido)."""
        return self.recebidos, self.total

    def percentual(self):
        recebidos, total = self.progresso()
        return min(1.0, recebidos / total) if total else 0.0

    # Controle ------------------------------------------------------------------------------------------------
    def iniciar(self):
        self._thread = threading.Thread(target=self._baixar, name='btm-updater-download', daemon=True)
        self._thread.start()
        return self

    def parar(self):
        """Cancela e apaga o parcial; devolve o caminho do destino (já removido)."""
        self.cancelado = True
        self._parar.set()
        if self._fechar is not None:
            try:
                self._fechar.close()
            except OSError:
                pass
        self._apagar()
        return self.destino

    def _apagar(self):
        try:
            if self.destino and os.path.isfile(self.destino):
                os.remove(self.destino)
        except OSError:
            pass

    # Thread --------------------------------------------------------------------------------------------------
    def _baixar(self):
        pedido = urllib.request.Request(self.url, headers={'User-Agent': self.user_agent or 'Blender/5.2.0'})
        try:
            with urllib.request.urlopen(pedido, timeout=self.timeout) as resposta:
                self._fechar = resposta
                tamanho = resposta.headers.get('Content-Length')
                if tamanho and str(tamanho).isdigit():
                    self.total = int(tamanho)
                elif self.tamanho_esperado:
                    self.total = self.tamanho_esperado
                with open(self.destino, 'wb') as saida:
                    while not self._parar.is_set():
                        bloco = resposta.read(BLOCO)
                        if not bloco:
                            break
                        saida.write(bloco)
                        self.recebidos += len(bloco)
            if self._parar.is_set():
                self.cancelado = True
                return
            if self.tamanho_esperado and self.recebidos != self.tamanho_esperado:
                self.erro = "tamanho divergente: {} bytes recebidos, {} no índice".format(self.recebidos,
                                                                                         self.tamanho_esperado)
                self._apagar()
                return
            self.concluido = True
        except (urllib.error.HTTPError,) as erro:
            self.erro = "download indisponível ({})".format(erro.code)
            self._apagar()
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as erro:
            self.erro = "download interrompido: {}".format(getattr(erro, 'reason', erro))
            self._apagar()

    def aguardar(self, limite=10.0):
        """Espera o fim (usado nos testes e no ensaio headless); devolve True quando terminou."""
        if self._thread is not None:
            self._thread.join(limite)
        return not self._thread or not self._thread.is_alive()


def acompanhar(download, ao_progresso=None, ao_terminar=None, intervalo=0.1):
    """Entrega o estado no thread principal por `bpy.app.timers` (única ponte permitida para `bpy`)."""
    import bpy  # type: ignore

    def _passo():
        if ao_progresso is not None:
            ao_progresso(download)
        if download.cancelado or download.concluido or download.erro:
            if ao_terminar is not None:
                ao_terminar(download)
            return None
        return intervalo

    bpy.app.timers.register(_passo, first_interval=intervalo)
    return download
