"""Servidor MCP embutido: sobe headless, executa por TCP e desliga.

    blender --background --factory-startup --python tests/blender_081_mcp_servidor.py

1. o servidor nasce desligado (opt-in) e a porta padrão é 9877;
2. liga na porta de teste (19877, para não bater com um 9877 real) e só escuta em 127.0.0.1;
3. o cliente TCP executa código (cria um cubo, devolve o nome em `result`) e lê a resposta;
4. código com erro vira resposta de erro e o servidor continua de pé;
5. tipo desconhecido vira erro; duas mensagens num pacote dão duas respostas;
6. o toggle das preferências liga/desliga (pela função de update, com `self` falso);
7. desligar fecha a porta (a conexão é recusada).

Sem janela o timer não dispara: o teste drena a fila à mão com `bombear()`.
"""

import socket
import sys
import threading
import time
import traceback
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []

PORTA_TESTE = 19877


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class _Cliente(threading.Thread):
    """Cliente TCP do teste: manda os pedidos e guarda as respostas."""

    def __init__(self, porta, pedidos, em_lote=False):
        super().__init__(daemon=True)
        self.porta = porta
        self.pedidos = pedidos
        self.em_lote = em_lote
        self.respostas = []
        self.erro = None

    def run(self):
        from caffmob_draw.mcp_server import protocolo

        try:
            sock = socket.create_connection(("127.0.0.1", self.porta), timeout=5)
            buffer = b""
            if self.em_lote:
                for pedido in self.pedidos:
                    sock.sendall(protocolo.codificar_mensagem(pedido))
            for pedido in self.pedidos:
                if not self.em_lote:
                    sock.sendall(protocolo.codificar_mensagem(pedido))
                while b"\x00" not in buffer:
                    dados = sock.recv(4096)
                    if not dados:
                        raise ConnectionError("o servidor fechou a conexão")
                    buffer += dados
                brutas, buffer = protocolo.extrair_mensagens(buffer)
                self.respostas.append(protocolo.decodificar_mensagem(brutas[0]))
            sock.close()
        except Exception as erro:  # noqa: BLE001 — o erro do cliente vira FALHA com nome
            self.erro = erro


def _bombear_ate(cliente, servidor, segundos=10.0):
    """Drena a fila no thread principal até o cliente terminar (ou o tempo acabar)."""
    fim = time.time() + segundos
    while cliente.is_alive() and time.time() < fim:
        servidor.bombear()
        time.sleep(0.01)
    servidor.bombear()
    cliente.join(timeout=2.0)
    return not cliente.is_alive() and cliente.erro is None


def main():
    import caffmob_draw
    from caffmob_draw.mcp_server import protocolo
    from caffmob_draw.mcp_server import servidor as mcp
    from caffmob_draw.mcp_server.servidor import ServidorMCP

    env.clean_scene()

    # 1. Nasce desligado (opt-in) e a porta padrão é 9877.
    check("o servidor nasce desligado", not mcp.esta_ativo())
    check("a porta padrão é 9877", protocolo.PORTA_PADRAO == 9877)
    rna = caffmob_draw.BTM_AddonPreferences.bl_rna.properties
    check("o toggle nasce desligado nas preferências",
          rna["mcp_server_ativo"].default is False)
    check("a porta das preferências nasce em 9877",
          rna["mcp_server_porta"].default == 9877)

    # 2. Liga na porta de teste e só escuta em localhost.
    srv = ServidorMCP(PORTA_TESTE)
    srv.iniciar()
    check("o servidor liga", srv.esta_ativo)
    check("o socket só escuta em 127.0.0.1",
          srv._socket.getsockname() == ("127.0.0.1", PORTA_TESTE),
          str(srv._socket.getsockname()))

    # 3. Executa código por TCP e devolve o `result`.
    cliente = _Cliente(PORTA_TESTE, [{"type": "execute", "code":
                                      "import bpy\n"
                                      "bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))\n"
                                      "result = bpy.context.active_object.name\n"
                                      "print('cubo criado')",
                                      "strict_json": True}])
    cliente.start()
    check("o cliente completa a ida e volta", _bombear_ate(cliente, srv), str(cliente.erro))
    check("o execute devolve status ok e o nome do cubo",
          cliente.respostas and cliente.respostas[0].get("status") == "ok"
          and cliente.respostas[0].get("result") == "Cube",
          str(cliente.respostas))
    check("a saída do print vem no stdout",
          cliente.respostas and "cubo criado" in cliente.respostas[0].get("stdout", ""),
          str(cliente.respostas))
    check("o cubo existe na cena", "Cube" in bpy.data.objects)

    # 4. Código com erro vira resposta de erro e o servidor continua de pé.
    cliente = _Cliente(PORTA_TESTE, [{"type": "execute", "code": "raise ValueError('de propósito')",
                                      "strict_json": True},
                                     {"type": "execute", "code": "result = 40 + 2",
                                      "strict_json": True}])
    cliente.start()
    check("o erro completa a ida e volta", _bombear_ate(cliente, srv), str(cliente.erro))
    check("o erro vira resposta de erro com o tipo e a mensagem",
          len(cliente.respostas) == 2
          and cliente.respostas[0].get("status") == "error"
          and "ValueError" in cliente.respostas[0].get("error", "")
          and "de propósito" in cliente.respostas[0].get("error", ""),
          str(cliente.respostas))
    check("o servidor continua de pé depois do erro",
          len(cliente.respostas) == 2 and cliente.respostas[1].get("result") == 42,
          str(cliente.respostas))

    # 5. Tipo desconhecido vira erro; duas mensagens num pacote dão duas respostas.
    cliente = _Cliente(PORTA_TESTE, [{"type": "ping"}])
    cliente.start()
    check("o tipo desconhecido completa a ida e volta", _bombear_ate(cliente, srv),
          str(cliente.erro))
    check("o tipo desconhecido vira resposta de erro",
          cliente.respostas and cliente.respostas[0].get("status") == "error",
          str(cliente.respostas))
    cliente = _Cliente(PORTA_TESTE, [{"type": "execute", "code": "result = 1"},
                                     {"type": "execute", "code": "result = 2"}],
                       em_lote=True)
    cliente.start()
    check("o lote completa a ida e volta", _bombear_ate(cliente, srv), str(cliente.erro))
    check("duas mensagens num pacote dão duas respostas",
          [r.get("result") for r in cliente.respostas] == [1, 2],
          str(cliente.respostas))
    srv.parar()
    check("o servidor desliga", not srv.esta_ativo)

    # 6. A API de instância única liga/desliga e o toggle a usa.
    estado = mcp.iniciar(porta=PORTA_TESTE + 1)
    check("a API liga o servidor", estado.get("status") == "ok" and mcp.esta_ativo(),
          str(estado))
    check("a API informa a porta ativa", mcp.porta_ativa() == PORTA_TESTE + 1)
    estado = mcp.iniciar(porta=PORTA_TESTE + 1)
    check("ligar de novo na mesma porta não faz nada", "já está ligado" in estado.get("mensagem", ""),
          str(estado))
    estado = mcp.parar()
    check("a API desliga o servidor", estado.get("status") == "ok" and not mcp.esta_ativo(),
          str(estado))

    falso = types.SimpleNamespace(mcp_server_ativo=True, mcp_server_porta=PORTA_TESTE + 2)
    caffmob_draw._update_mcp_server(falso, None)
    check("o toggle liga o servidor", mcp.esta_ativo()
          and mcp.porta_ativa() == PORTA_TESTE + 2)
    falso.mcp_server_porta = PORTA_TESTE + 3
    caffmob_draw._update_mcp_server_porta(falso, None)
    check("trocar a porta com o servidor ligado reinicia nele",
          mcp.esta_ativo() and mcp.porta_ativa() == PORTA_TESTE + 3)
    falso.mcp_server_ativo = False
    caffmob_draw._update_mcp_server(falso, None)
    check("o toggle desliga o servidor", not mcp.esta_ativo())

    # 7. Desligado, a porta recusa a conexão.
    try:
        socket.create_connection(("127.0.0.1", PORTA_TESTE), timeout=2)
        check("a porta fechada recusa a conexão", False, "conectou com o servidor desligado")
    except (ConnectionRefusedError, OSError):
        check("a porta fechada recusa a conexão", True)

    # Helper de recarregamento: agenda sem derrubar quem pediu (o timer não dispara sem janela).
    estado = mcp.recarregar_addon()
    check("o recarregamento agenda e devolve na hora",
          estado.get("status") == "ok" and "agendado" in estado.get("mensagem", ""),
          str(estado))


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append("excecao")

print("blender_081_mcp_servidor:", "OK" if not FAILURES else f"{len(FAILURES)} FALHAS")
sys.exit(1 if FAILURES else 0)
