"""Servidor MCP embutido no CAFFMob Draw — thread de rede + fila + execução no thread principal.

Modelo de segurança (leia antes de ligar o toggle):

- o servidor só escuta em 127.0.0.1 (localhost) e nunca em 0.0.0.0: só programas
  rodando no mesmo computador alcançam a porta;
- ele nasce DESLIGADO e só liga pelo toggle "Servidor MCP" nas preferências do
  addon (ou pela API `iniciar()`); desligar fecha o socket e as threads;
- com ele ligado, qualquer programa local pode executar código Python arbitrário
  dentro do Blender — é o comportamento por design da skill mcp-blender, não um
  acidente. Ligue só enquanto for usar e desligue depois.

Arquitetura (`bpy` só roda no thread principal — regra do Blender):

- uma thread daemon aceita conexões e uma thread daemon por cliente lê as
  mensagens (JSON + byte nulo) e as enfileira;
- os pedidos são executados no thread principal por um `bpy.app.timers` que
  drena a fila (`bombear()`); a thread do cliente espera o resultado com
  `TEMPO_ESPERA_SEGUNDOS` e o devolve na mesma conexão;
- sem janela (Blender em segundo plano) o timer não dispara sozinho: o
  `bombear()` é público justamente para o teste headless drenar a fila à mão.

Tipos de mensagem (`_processar_pedido`): `execute` (código Python, como a
skill), `tools/list` (o catálogo de ferramentas do addon + as instruções de
uso obrigatório) e `tools/call` (executa uma ferramenta do catálogo, que chama
o código real do addon — `mcp_server/ferramentas.py`).
"""

import contextlib
import io
import queue
import socket
import threading
import time

from .protocolo import (
    HOST,
    PORTA_PADRAO,
    codificar_mensagem,
    decodificar_mensagem,
    extrair_mensagens,
    resposta_erro,
    resposta_ok,
    serializar_resultado,
    validar_porta,
)

TEMPO_ESPERA_SEGUNDOS = 30.0
INTERVALO_TIQUE_SEGUNDOS = 0.05
TEMPO_FECHAR_SOCKET_SEGUNDOS = 0.2


class _Pedido:
    """Um pedido de execução na fila: a thread do cliente espera o `evento`."""

    def __init__(self, mensagem):
        self.mensagem = mensagem
        self.evento = threading.Event()
        self.resposta = None


def _processar_pedido(mensagem):
    """Despacha o pedido no thread principal: `execute`, `tools/list` ou `tools/call`.

    O `tools/list` devolve o catálogo de ferramentas do addon + as instruções de
    uso obrigatório; o `tools/call` executa uma ferramenta do catálogo (o handler
    chama o código real do addon). Erro de ferramenta vira resposta de erro — o
    servidor nunca cai por causa do pedido.
    """
    tipo = mensagem.get("type")
    if tipo == "execute":
        return _executar_no_principal(mensagem)
    if tipo == "tools/list":
        from . import ferramentas
        try:
            resultado = serializar_resultado(ferramentas.listar(), True)
        except ValueError as erro:
            return resposta_erro(str(erro))
        return resposta_ok(resultado)
    if tipo == "tools/call":
        from . import ferramentas
        try:
            resultado = ferramentas.chamar(mensagem.get("name"), mensagem.get("arguments", {}))
        except ValueError as erro:
            return resposta_erro(str(erro))
        except Exception as erro:  # noqa: BLE001 — erro de ferramenta nunca derruba o servidor
            return resposta_erro(f"{type(erro).__name__}: {erro}")
        try:
            resultado = serializar_resultado(resultado, True)
        except ValueError as erro:
            return resposta_erro(str(erro))
        return resposta_ok(resultado)
    return resposta_erro(f"tipo de mensagem desconhecido: {tipo!r}")


def _executar_no_principal(mensagem):
    """Executa o código do pedido no thread principal e devolve a resposta.

    O código roda com `bpy` nos globais e pode devolver um valor atribuindo a
    `result`. A saída do `print` (e do `stderr`) vai para o campo `stdout` da
    resposta. Qualquer erro vira resposta de erro — o servidor nunca cai por
    causa do código do cliente.
    """
    import bpy

    codigo = mensagem.get("code")
    if not isinstance(codigo, str):
        return resposta_erro("o pedido 'execute' precisa do campo 'code' com o código Python")
    strict = bool(mensagem.get("strict_json", False))
    globais = {"bpy": bpy}
    saida = io.StringIO()
    try:
        compilado = compile(codigo, "<mcp>", "exec")
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            exec(compilado, globais)  # noqa: S102 — execução arbitrária é o propósito do servidor
    except BaseException as erro:  # noqa: BLE001 — o servidor nunca pode cair por causa do cliente
        return resposta_erro(f"{type(erro).__name__}: {erro}", saida.getvalue())
    try:
        resultado = serializar_resultado(globais.get("result", {}), strict)
    except ValueError as erro:
        return resposta_erro(str(erro), saida.getvalue())
    return resposta_ok(resultado, saida.getvalue())


class ServidorMCP:
    """Servidor TCP do protocolo mcp-blender, restrito ao localhost."""

    def __init__(self, porta=PORTA_PADRAO):
        self.porta = validar_porta(porta)
        self._fila = queue.Queue()
        self._parar = threading.Event()
        self._socket = None
        self._thread_aceitar = None
        self._conexoes = set()
        self._trava_conexoes = threading.Lock()
        # Endereço + hora de cada cliente, p/ a janela do Controle Remoto listar
        # as conexões ativas: o socket sozinho não diz quem é o cliente.
        self._conexoes_info = {}
        self._ativo = False
        self._tique = self._tique_timer

    @property
    def esta_ativo(self):
        """True enquanto o socket está aberto e as threads rodando."""
        return self._ativo

    def conexoes_ativas(self):
        """Conexões ativas: [{"endereco": "127.0.0.1:porta", "desde": "HH:MM:SS"}]."""
        with self._trava_conexoes:
            infos = list(self._conexoes_info.values())
        return [{"endereco": f"{ip}:{porta}",
                 "desde": time.strftime("%H:%M:%S", time.localtime(desde))}
                for ip, porta, desde in infos]

    def iniciar(self):
        """Abre o socket em 127.0.0.1, sobe as threads e agenda o timer do principal.

        Levanta OSError (com motivo em português) se a porta já estiver em uso.
        """
        if self._ativo:
            return
        self._parar.clear()
        servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            servidor.bind((HOST, self.porta))
            servidor.listen(5)
        except OSError as erro:
            servidor.close()
            raise OSError(f"não foi possível abrir o servidor MCP na porta {self.porta}: {erro}") from erro
        servidor.settimeout(TEMPO_FECHAR_SOCKET_SEGUNDOS)
        self._socket = servidor
        self._thread_aceitar = threading.Thread(
            target=self._aceitar, name="caffmob-mcp-aceitar", daemon=True)
        self._thread_aceitar.start()
        try:
            import bpy
            bpy.app.timers.register(self._tique, first_interval=INTERVALO_TIQUE_SEGUNDOS)
        except Exception as erro:  # noqa: BLE001 — sem timer, só o bombear() manual drena a fila
            print("[CAFFMob MCP] o timer não foi registrado (o servidor aceita, mas não executa):", erro)
        self._ativo = True

    def parar(self):
        """Fecha o socket, as conexões e as threads; pode ser chamado duas vezes."""
        if not self._ativo and self._socket is None:
            return
        self._parar.set()
        self._ativo = False
        try:
            import bpy
            if bpy.app.timers.is_registered(self._tique):
                bpy.app.timers.unregister(self._tique)
        except Exception:  # noqa: BLE001 — parar nunca pode falhar por causa do timer
            pass
        if self._socket is not None:
            try:
                self._socket.close()
            except OSError:  # noqa: BLE001 — fechar socket já fechado não é erro
                pass
            self._socket = None
        with self._trava_conexoes:
            conexoes = list(self._conexoes)
            self._conexoes_info.clear()
        for conexao in conexoes:
            try:
                conexao.close()
            except OSError:  # noqa: BLE001 — fechar conexão já fechada não é erro
                pass
        if self._thread_aceitar is not None:
            self._thread_aceitar.join(timeout=2.0)
            self._thread_aceitar = None

    def bombear(self):
        """Executa no thread principal todos os pedidos enfileirados; devolve quantos foram.

        É o que o timer chama a cada tique na interface; no teste headless o próprio
        teste chama este método, porque o timer não dispara sem janela.
        """
        feitos = 0
        while True:
            try:
                pedido = self._fila.get_nowait()
            except queue.Empty:
                return feitos
            pedido.resposta = _processar_pedido(pedido.mensagem)
            pedido.evento.set()
            feitos += 1

    def _tique_timer(self):
        """Callback do `bpy.app.timers`: drena a fila e pede o próximo tique; None para."""
        if self._parar.is_set():
            return None
        self.bombear()
        return INTERVALO_TIQUE_SEGUNDOS

    def _aceitar(self):
        """Loop da thread de aceite: cada cliente ganha a sua thread."""
        while not self._parar.is_set():
            try:
                conexao, endereco = self._socket.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with self._trava_conexoes:
                self._conexoes.add(conexao)
                self._conexoes_info[conexao] = (endereco[0], endereco[1], time.time())
            thread = threading.Thread(
                target=self._atender, args=(conexao,), name="caffmob-mcp-cliente", daemon=True)
            thread.start()

    def _atender(self, conexao):
        """Lê mensagens de um cliente, enfileira, espera o resultado e responde."""
        buffer = b""
        try:
            while not self._parar.is_set():
                try:
                    dados = conexao.recv(65536)
                except OSError:
                    return
                if not dados:
                    return
                buffer += dados
                mensagens, buffer = extrair_mensagens(buffer)
                for bruta in mensagens:
                    resposta = self._responder(bruta)
                    if resposta is None:
                        return
                    try:
                        conexao.sendall(codificar_mensagem(resposta))
                    except OSError:
                        return
        finally:
            with self._trava_conexoes:
                self._conexoes.discard(conexao)
                self._conexoes_info.pop(conexao, None)
            try:
                conexao.close()
            except OSError:  # noqa: BLE001 — fechar conexão já fechada não é erro
                pass

    def _responder(self, bruta):
        """Uma mensagem bruta → resposta; None só quando o servidor está parando."""
        try:
            mensagem = decodificar_mensagem(bruta)
        except ValueError as erro:
            return resposta_erro(str(erro))
        if mensagem.get("type") not in ("execute", "tools/list", "tools/call"):
            return resposta_erro(f"tipo de mensagem desconhecido: {mensagem.get('type')!r}")
        pedido = _Pedido(mensagem)
        self._fila.put(pedido)
        if not pedido.evento.wait(timeout=TEMPO_ESPERA_SEGUNDOS):
            return resposta_erro(f"o pedido não foi executado em {TEMPO_ESPERA_SEGUNDOS:.0f} segundos")
        return pedido.resposta


# Instância única do addon -----------------------------------------------------------------

_SERVIDOR = None


def _porta_das_preferencias():
    """Porta salva nas preferências do addon, ou a padrão quando não há preferência lida."""
    try:
        import bpy
        registro = bpy.context.preferences.addons.get((__package__ or "").rsplit(".", 1)[0])
        if registro is not None:
            return int(registro.preferences.mcp_server_porta)
    except Exception:  # noqa: BLE001 — sem preferências, vale a padrão
        pass
    return PORTA_PADRAO


def iniciar(porta=None):
    """Liga o servidor (na porta das preferências quando não informada); devolve o estado.

    Ligar de novo na mesma porta não faz nada; noutra porta, reinicia o servidor.
    """
    global _SERVIDOR  # noqa: PLW0603 — instância única do módulo, por design
    porta = _porta_das_preferencias() if porta is None else validar_porta(porta)
    if _SERVIDOR is not None and _SERVIDOR.esta_ativo:
        if _SERVIDOR.porta == porta:
            return {"status": "ok", "mensagem": f"o servidor MCP já está ligado na porta {porta}"}
        _SERVIDOR.parar()
        _SERVIDOR = None
    servidor = ServidorMCP(porta)
    servidor.iniciar()
    _SERVIDOR = servidor
    return {"status": "ok", "mensagem": f"servidor MCP ligado em 127.0.0.1:{porta}"}


def parar():
    """Desliga o servidor, se estiver ligado; devolve o estado."""
    global _SERVIDOR  # noqa: PLW0603 — instância única do módulo, por design
    if _SERVIDOR is None:
        return {"status": "ok", "mensagem": "o servidor MCP já está desligado"}
    _SERVIDOR.parar()
    _SERVIDOR = None
    return {"status": "ok", "mensagem": "servidor MCP desligado"}


def esta_ativo():
    """True enquanto o servidor está ligado."""
    return _SERVIDOR is not None and _SERVIDOR.esta_ativo


def porta_ativa():
    """Porta em que o servidor está ligado, ou None quando desligado."""
    if not esta_ativo():
        return None
    return _SERVIDOR.porta


def conexoes_ativas():
    """Conexões ativas do servidor ([{"endereco", "desde"}]); [] quando desligado."""
    if not esta_ativo():
        return []
    return _SERVIDOR.conexoes_ativas()


def recarregar_addon():
    """Agenda o recarregamento do addon e devolve na hora (a resposta sai antes do reinício).

    O recarregamento (sys.path + reload + register) roda 0,1 s depois, no timer do
    thread principal — por isso o cliente MCP precisa reconectar em seguida: o
    servidor para no unregister e volta no register, se o toggle continuar ligado.
    """
    try:
        import bpy

        def _recarregar():
            import importlib
            import sys
            from pathlib import Path

            import caffmob_draw

            pai = Path(caffmob_draw.__file__).resolve().parent.parent
            if str(pai) not in sys.path:
                sys.path.insert(0, str(pai))
            try:
                caffmob_draw.unregister()
            except Exception as erro:  # noqa: BLE001 — o recarregamento segue mesmo sem unregister limpo
                print("[CAFFMob MCP] unregister falhou no recarregamento:", erro)
            importlib.reload(caffmob_draw)
            caffmob_draw.register()
            return None

        bpy.app.timers.register(_recarregar, first_interval=0.1)
        return {"status": "ok",
                "mensagem": "recarregamento do addon agendado; reconecte o MCP em seguida"}
    except Exception as erro:  # noqa: BLE001 — agendar nunca pode derrubar quem pediu
        return {"status": "error", "error": f"{type(erro).__name__}: {erro}"}
