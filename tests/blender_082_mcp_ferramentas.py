"""Servidor MCP embutido — ferramentas do addon por TCP (teste no Blender).

    blender --background --factory-startup --python tests/blender_082_mcp_ferramentas.py

1. `tools/list` devolve o catálogo + as instruções de uso obrigatório;
2. as ferramentas criam e editam parede, porta e janela pelo código real do addon
   (o vão é cortado, a folha é montada, o corte acompanha o arraste);
3. a porta muda de parede pela transferência do addon e o sentido inverte;
4. materiais: listar, ler e aplicar (parede, porta, malha solta);
5. armários: listar modelos, inserir da galeria, listar; o acabamento do armário
   v2 não usa o finish por domínio (limitação conhecida, com erro claro);
6. ferramenta desconhecida, argumento inválido e objeto inexistente dão erro claro;
7. o toggle e a porta das preferências continuam funcionais (entrega B).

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

PORTA_TESTE = 19879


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


def _bombear_ate(cliente, servidor, segundos=15.0):
    """Drena a fila no thread principal até o cliente terminar (ou o tempo acabar)."""
    fim = time.time() + segundos
    while cliente.is_alive() and time.time() < fim:
        servidor.bombear()
        time.sleep(0.01)
    servidor.bombear()
    cliente.join(timeout=2.0)
    return not cliente.is_alive() and cliente.erro is None


def _chamar(srv, pedido):
    """Um `tools/call` (ou `tools/list`) por TCP; devolve a resposta."""
    cliente = _Cliente(PORTA_TESTE, [pedido])
    cliente.start()
    if not _bombear_ate(cliente, srv):
        raise AssertionError(f"o cliente não completou: {cliente.erro}")
    return cliente.respostas[0]


def _tool(srv, nome, argumentos=None):
    resposta = _chamar(srv, {"type": "tools/call", "name": nome,
                             "arguments": argumentos or {}})
    return resposta


def main():
    import caffmob_draw
    from caffmob_draw.mcp_server.servidor import ServidorMCP

    env.clean_scene()
    srv = ServidorMCP(PORTA_TESTE)
    srv.iniciar()

    # 1. tools/list: catálogo + instruções de uso obrigatório.
    resposta = _chamar(srv, {"type": "tools/list"})
    check("o tools/list devolve status ok", resposta.get("status") == "ok", str(resposta)[:200])
    ferramentas = (resposta.get("result") or {}).get("tools", [])
    nomes = [t["name"] for t in ferramentas]
    check("o catálogo tem as 14 ferramentas", len(ferramentas) == 14, str(nomes))
    for esperado in ("criar_parede", "editar_parede", "listar_paredes", "inserir_porta",
                     "inserir_janela", "arrastar_porta", "inverter_sentido_porta",
                     "listar_aberturas", "listar_materiais", "ler_material",
                     "aplicar_material", "listar_armarios", "listar_modelos_armario",
                     "inserir_armario"):
        check(f"o catálogo tem {esperado}", esperado in nomes)
    instrucoes = (resposta.get("result") or {}).get("instrucoes", "")
    check("as instruções exigem as ferramentas obrigatoriamente",
          "OBRIGATORIAMENTE" in instrucoes and "MUST" in instrucoes)

    # 2. Parede: criar, listar, editar.
    resposta = _tool(srv, "criar_parede",
                     {"comprimento_mm": 5000, "altura_mm": 2600, "espessura_mm": 150})
    check("criar_parede devolve status ok", resposta.get("status") == "ok", str(resposta))
    parede = (resposta.get("result") or {}).get("nome")
    check("a parede nasce com 5000 mm", (resposta.get("result") or {}).get("comprimento_mm") == 5000.0,
          str(resposta.get("result")))
    resposta = _tool(srv, "listar_paredes")
    check("listar_paredes acha 1 parede",
          len((resposta.get("result") or {}).get("paredes", [])) == 1, str(resposta.get("result")))
    resposta = _tool(srv, "editar_parede", {"parede": parede, "comprimento_mm": 6000})
    check("editar_parede muda o comprimento para 6000",
          (resposta.get("result") or {}).get("comprimento_mm") == 6000.0, str(resposta.get("result")))

    # 3. Porta: inserir (vão cortado + folha montada), listar, arrastar, inverter.
    resposta = _tool(srv, "inserir_porta",
                     {"parede": parede, "x_mm": 1500, "acabamento": "madeira"})
    check("inserir_porta devolve status ok", resposta.get("status") == "ok", str(resposta))
    porta = (resposta.get("result") or {}).get("nome")
    check("a porta nasce no x 1500 com montagem",
          (resposta.get("result") or {}).get("x_mm") == 1500.0
          and (resposta.get("result") or {}).get("montagem") is True, str(resposta.get("result")))
    check("a porta nasce com acabamento madeira",
          (resposta.get("result") or {}).get("acabamento") == "madeira", str(resposta.get("result")))
    resposta = _tool(srv, "listar_aberturas")
    check("listar_aberturas acha 1 porta",
          len((resposta.get("result") or {}).get("aberturas", [])) == 1, str(resposta.get("result")))
    resposta = _chamar(srv, {"type": "execute", "code":
                             "result = bool([o for o in bpy.data.objects "
                             "if o.get('btm_opening_part')])", "strict_json": True})
    check("a montagem criou as peças da porta (FRAME + LEAF)",
          resposta.get("result") is True, str(resposta))
    resposta = _tool(srv, "arrastar_porta", {"porta": porta, "x_mm": 2500})
    check("arrastar_porta move para 2500 na mesma parede",
          (resposta.get("result") or {}).get("x_mm") == 2500.0, str(resposta.get("result")))
    resposta = _tool(srv, "inverter_sentido_porta", {"porta": porta})
    check("inverter_sentido_porta vira para DENTRO_DIR",
          (resposta.get("result") or {}).get("direcao") == "DENTRO_DIR", str(resposta.get("result")))

    # 4. Troca de parede pela transferência do addon.
    resposta = _tool(srv, "criar_parede",
                     {"comprimento_mm": 4000, "altura_mm": 2600, "espessura_mm": 150,
                      "posicao": [6.5, 0, 0]})
    parede_b = (resposta.get("result") or {}).get("nome")
    resposta = _tool(srv, "arrastar_porta", {"porta": porta, "x_mm": 2000, "parede": parede_b})
    check("arrastar_porta muda a porta para a parede B",
          resposta.get("status") == "ok"
          and (resposta.get("result") or {}).get("parede") == parede_b, str(resposta))
    check("a porta fica no x 2000 da parede B",
          (resposta.get("result") or {}).get("x_mm") == 2000.0, str(resposta.get("result")))

    # 5. Janela.
    resposta = _tool(srv, "inserir_janela",
                     {"parede": parede, "x_mm": 4000, "largura_mm": 1200,
                      "altura_mm": 1200, "peitoril_mm": 900})
    check("inserir_janela devolve status ok", resposta.get("status") == "ok", str(resposta))
    janela = (resposta.get("result") or {}).get("nome")
    check("a janela nasce com peitoril 900",
          (resposta.get("result") or {}).get("tipo") == "janela"
          and (resposta.get("result") or {}).get("chao_mm") == 900.0, str(resposta.get("result")))
    resposta = _tool(srv, "listar_aberturas")
    check("listar_aberturas acha porta + janela",
          len((resposta.get("result") or {}).get("aberturas", [])) == 2, str(resposta.get("result")))

    # 6. Materiais: listar, aplicar na parede e na porta, ler.
    resposta = _tool(srv, "listar_materiais")
    chaves = [(resposta.get("result") or {}).get("chaves_abertura", [])]
    check("listar_materiais traz as chaves de abertura",
          any(c.get("chave") == "WOOD" for c in chaves[0]), str(resposta.get("result"))[:300])
    resposta = _tool(srv, "aplicar_material", {"objeto": parede, "material": "madeira"})
    check("aplicar_material pinta as 6 superfícies da parede",
          resposta.get("status") == "ok"
          and (resposta.get("result") or {}).get("superficies") == 6, str(resposta))
    resposta = _tool(srv, "ler_material", {"objeto": parede})
    superficies = (resposta.get("result") or {}).get("superficies_parede", {})
    check("ler_material lê a madeira na parede",
          superficies.get("Top Surface") == "Nogueira verniz acetinado", str(superficies))
    resposta = _tool(srv, "aplicar_material", {"objeto": porta, "material": "aluminio"})
    check("aplicar_material troca o acabamento da porta",
          resposta.get("status") == "ok"
          and (resposta.get("result") or {}).get("acabamento") == "aluminio", str(resposta))
    resposta = _tool(srv, "ler_material", {"objeto": porta})
    check("ler_material lê o aluminio na porta",
          (resposta.get("result") or {}).get("acabamento") == "aluminio", str(resposta.get("result")))

    # 7. Malha solta: aplicar material no slot.
    resposta = _chamar(srv, {"type": "execute", "code":
                             "import bpy\n"
                             "bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1))\n"
                             "result = bpy.context.active_object.name", "strict_json": True})
    cubo = resposta.get("result")
    resposta = _tool(srv, "aplicar_material", {"objeto": cubo, "material": "madeira"})
    check("aplicar_material põe a madeira no cubo (acabamento por domínio, malha solta é aparente)",
          resposta.get("status") == "ok"
          and (resposta.get("result") or {}).get("material") == "Nogueira verniz acetinado",
          str(resposta))
    resposta = _tool(srv, "ler_material", {"objeto": cubo})
    check("ler_material lê a madeira no slot do cubo",
          (resposta.get("result") or {}).get("slots") == ["Nogueira verniz acetinado"],
          str(resposta.get("result")))

    # 8. Armários: modelos, inserir, listar; acabamento v2 sem papéis (limitação conhecida).
    resposta = _tool(srv, "listar_modelos_armario", {"linha": "COZ"})
    modelos = (resposta.get("result") or {}).get("modelos", [])
    check("listar_modelos_armario traz o catálogo",
          len(modelos) > 10 and any(m.get("id") == "balcao_1p" for m in modelos),
          f"{len(modelos)} modelos")
    resposta = _tool(srv, "inserir_armario", {"modelo": "balcao_1p"})
    check("inserir_armario insere o balcão 1 porta",
          resposta.get("status") == "ok" and (resposta.get("result") or {}).get("gerou") is True,
          str(resposta))
    armario = (resposta.get("result") or {}).get("armario")
    resposta = _tool(srv, "listar_armarios")
    check("listar_armarios acha 1 armário",
          len((resposta.get("result") or {}).get("armarios", [])) == 1, str(resposta.get("result")))
    resposta = _tool(srv, "aplicar_material", {"objeto": armario, "material": "madeira"})
    check("aplicar_material no armário v2 recusa com motivo claro (sem papéis de acabamento)",
          resposta.get("status") == "error" and "não sei aplicar material" in resposta.get("error", ""),
          str(resposta))

    # 9. Erros claros: ferramenta desconhecida, argumento inválido, objeto inexistente.
    resposta = _tool(srv, "criar_paredezinha", {})
    check("ferramenta desconhecida dá erro claro",
          resposta.get("status") == "error" and "desconhecida" in resposta.get("error", ""),
          str(resposta))
    resposta = _tool(srv, "criar_parede", {"altura_mm": 2600})
    check("argumento obrigatório faltando dá erro claro",
          resposta.get("status") == "error" and "comprimento_mm" in resposta.get("error", ""),
          str(resposta))
    resposta = _tool(srv, "editar_parede", {"parede": "Inexistente", "comprimento_mm": 1000})
    check("objeto inexistente dá erro claro",
          resposta.get("status") == "error" and "Inexistente" in resposta.get("error", ""),
          str(resposta))
    resposta = _tool(srv, "arrastar_porta", {"porta": janela, "x_mm": 1000})
    check("arrastar janela como porta dá erro claro",
          resposta.get("status") == "error" and "janela" in resposta.get("error", ""),
          str(resposta))

    # 10. Entrega B: toggle e porta das preferências continuam funcionais.
    falso = types.SimpleNamespace(mcp_server_ativo=True, mcp_server_porta=PORTA_TESTE + 1)
    caffmob_draw._update_mcp_server(falso, None)
    from caffmob_draw.mcp_server import servidor as mcp
    check("o toggle continua ligando o servidor", mcp.esta_ativo()
          and mcp.porta_ativa() == PORTA_TESTE + 1)
    falso.mcp_server_porta = PORTA_TESTE + 2
    caffmob_draw._update_mcp_server_porta(falso, None)
    check("trocar a porta com o servidor ligado continua reiniciando nele",
          mcp.esta_ativo() and mcp.porta_ativa() == PORTA_TESTE + 2)
    falso.mcp_server_ativo = False
    caffmob_draw._update_mcp_server(falso, None)
    check("o toggle continua desligando o servidor", not mcp.esta_ativo())

    srv.parar()
    check("o servidor desliga", not srv.esta_ativo)


try:
    main()
except Exception:
    traceback.print_exc()
    FAILURES.append("excecao")

print("blender_082_mcp_ferramentas:", "OK" if not FAILURES else f"{len(FAILURES)} FALHAS")
sys.exit(1 if FAILURES else 0)
