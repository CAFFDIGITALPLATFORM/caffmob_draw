"""Servidor MCP embutido no CAFFMob Draw.

Agentes externos operam o Blender através do próprio addon, pelo protocolo da
skill mcp-blender (v2): TCP em 127.0.0.1, porta padrão 9877, mensagem JSON
terminada por byte nulo, resposta `{"status": "ok", "result": {}, "stdout": ""}`.

Modelo de segurança:

- o servidor só escuta em 127.0.0.1 (localhost) e nunca em 0.0.0.0;
- ele nasce DESLIGADO e só liga pelo toggle "Servidor MCP" nas preferências do
  addon (ou pela API `iniciar()`); `unregister()` do addon sempre o para;
- com ele ligado, qualquer programa no mesmo computador pode executar código
  Python arbitrário dentro do Blender — é o propósito do servidor, não um
  acidente. Ligue só enquanto for usar e desligue depois.

Ferramentas do addon (`mcp_server/ferramentas.py`): o cliente descobre com
`{"type": "tools/list"}` — que devolve o catálogo + as instruções de uso
obrigatório — e chama com `{"type": "tools/call", "name": "...",
"arguments": {...}}`. Para qualquer operação do addon (parede, porta, janela,
armário, material, textura), o cliente USA OBRIGATORIAMENTE essas ferramentas;
o `execute` só vale para Python fora do addon.

Uso pelo cliente (a partir de outro programa)::

    import socket, json
    s = socket.create_connection(("127.0.0.1", 9877))
    s.sendall(json.dumps({"type": "execute", "code": "result = 1 + 1",
                          "strict_json": True}).encode() + b"\\0")
    dados = b""
    while not dados.endswith(b"\\0"):
        dados += s.recv(4096)
    print(json.loads(dados[:-1]))  # {"status": "ok", "result": 2, "stdout": ""}

O módulo é carregado sem efeitos colaterais: importar não abre socket nem
agenda timer — só `iniciar()` liga o servidor.
"""

from .protocolo import HOST, PORTA_PADRAO
from .servidor import conexoes_ativas, esta_ativo, iniciar, parar, porta_ativa, recarregar_addon

__all__ = ["HOST", "PORTA_PADRAO", "conexoes_ativas", "esta_ativo", "iniciar", "parar",
           "porta_ativa", "recarregar_addon"]


def register():
    """Nada a registrar no Blender: o servidor só liga pelo toggle (ou pela preferência salva)."""
    try:
        import bpy
        registro = bpy.context.preferences.addons.get((__package__ or "").rsplit(".", 1)[0])
        if registro is not None and getattr(registro.preferences, "mcp_server_ativo", False):
            iniciar()
    except Exception as erro:  # noqa: BLE001 — o registro do addon nunca pode falhar por causa do MCP
        print("[CAFFMob MCP] não foi possível ligar o servidor salvo:", erro)


def unregister():
    """O unregister do addon sempre para o servidor."""
    parar()
