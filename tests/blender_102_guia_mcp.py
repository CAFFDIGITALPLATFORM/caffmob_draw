"""Guia MCP na janela do addon: seção na barra lateral, porta livre e texto copiável.

    blender --background --factory-startup --python tests/blender_102_guia_mcp.py

1. a seção MCP existe na barra lateral (vocabulário, estado `open_mcp` e desenho)
   e os dois operadores estão registrados;
2. `escolher_porta_livre` devolve 9877 quando livre e outra porta válida quando
   9877 está ocupada;
3. o texto copiável traz a porta real, as 14 ferramentas e a regra de trava
   (usar só as ferramentas do MCP quando houver uma; inventar só quando não houver);
4. o servidor liga e desliga pela API que a guia usa, na porta escolhida;
5. o desenho da seção mostra o estado (desligado/ligado), o toggle, a porta e os
   dois botões, com e sem preferências;
6. os operadores copiam as instruções para a área de transferência e gravam a
   porta livre na preferência.
"""

import socket
import sys
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401

import caffmob_draw as addon  # noqa: E402
from caffmob_draw.mcp_server import instrucoes, servidor as mcp  # noqa: E402
from caffmob_draw.mcp_server import ferramentas  # noqa: E402
from caffmob_draw.ui import sidebar_mcp, sidebar_vocab  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class LayoutFalso:
    """Registra o que o desenho pede; caixas e linhas devolvem outro falso igual."""

    def __init__(self, chamadas):
        self.chamadas = chamadas

    def box(self):
        self.chamadas.append(("box",))
        return LayoutFalso(self.chamadas)

    def row(self, align=False):
        self.chamadas.append(("row",))
        return LayoutFalso(self.chamadas)

    def label(self, text="", icon=""):
        self.chamadas.append(("label", text))

    def prop(self, dados, nome, text=""):
        self.chamadas.append(("prop", nome))

    def operator(self, bl_idname, text="", icon=""):
        self.chamadas.append(("operator", bl_idname))


def _contexto_falso(prefs):
    addons = types.SimpleNamespace(get=lambda _nome: types.SimpleNamespace(preferences=prefs))
    return types.SimpleNamespace(preferences=types.SimpleNamespace(addons=addons))


def _prefs_falsas(ativo=False, porta=9877):
    return types.SimpleNamespace(mcp_server_ativo=ativo, mcp_server_porta=porta)


def main():
    env.clean_scene()

    # 1. A guia existe.
    secoes = [chave for chave, _rotulo, _icone in sidebar_vocab.SECTIONS]
    check("seção MCP no vocabulário", "mcp" in secoes, str(secoes))
    check("seção MCP é a última", secoes[-1] == "mcp", str(secoes))
    estado = bpy.context.window_manager.btm_sidebar
    check("estado open_mcp existe", hasattr(estado, "open_mcp"))
    check("operador usar porta livre registrado",
          hasattr(bpy.ops.caffmob_draw, "mcp_usar_porta_livre"))
    check("operador copiar instruções registrado",
          hasattr(bpy.ops.caffmob_draw, "mcp_copiar_instrucoes"))
    rna = addon.BTM_AddonPreferences.bl_rna.properties
    check("o toggle nasce desligado nas preferências", rna["mcp_server_ativo"].default is False)
    check("a porta das preferências nasce em 9877", rna["mcp_server_porta"].default == 9877)

    # 2. Porta livre: 9877 quando livre, outra quando ocupada.
    check("porta livre é 9877 quando livre", instrucoes.escolher_porta_livre(9877) == 9877)
    ocupado = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        ocupado.bind(("127.0.0.1", 9877))
        ocupado.listen(1)
        livre = instrucoes.escolher_porta_livre(9877)
        check("porta livre muda quando 9877 está ocupada",
              1024 <= livre <= 65535 and livre != 9877, str(livre))
    finally:
        ocupado.close()
    try:
        instrucoes.escolher_porta_livre(80)
        check("porta abaixo de 1024 é recusada", False)
    except ValueError:
        check("porta abaixo de 1024 é recusada", True)

    # 3. O texto copiável.
    texto = instrucoes.texto_instrucoes(9877)
    nomes = [f["name"] for f in ferramentas.listar()["tools"]]
    check("o texto lista as 14 ferramentas", len(nomes) == 14, str(len(nomes)))
    faltando = [nome for nome in nomes if nome not in texto]
    check("o texto traz todas as ferramentas pelo nome", not faltando, str(faltando))
    for trecho in ("127.0.0.1:9877", "tools/list", "tools/call", "SOMENTE as ferramentas do MCP",
                   "PODE inventar", "NÃO existir ferramenta"):
        check("o texto traz {!r}".format(trecho), trecho in texto)
    texto_outra = instrucoes.texto_instrucoes(9999)
    check("o texto traz a porta real em uso", "127.0.0.1:9999" in texto_outra)

    # 4. O servidor liga e desliga na porta escolhida.
    porta_teste = instrucoes.escolher_porta_livre(9877)
    check("o servidor nasce desligado", not mcp.esta_ativo())
    mcp.iniciar(porta=porta_teste)
    try:
        check("o servidor liga", mcp.esta_ativo())
        check("a porta ativa é a escolhida", mcp.porta_ativa() == porta_teste, str(mcp.porta_ativa()))
    finally:
        mcp.parar()
    check("o servidor desliga", not mcp.esta_ativo() and mcp.porta_ativa() is None)

    # 5. O desenho da seção, com e sem preferências, desligado e ligado.
    chamadas = []
    sidebar_mcp.draw(LayoutFalso(chamadas), _contexto_falso(_prefs_falsas(False, 9877)))
    rotulos = [c[1] for c in chamadas if c[0] == "label"]
    check("o desenho mostra Desligado", "Desligado" in rotulos, str(rotulos))
    check("o desenho mostra o toggle", ("prop", "mcp_server_ativo") in chamadas, str(chamadas))
    check("o desenho mostra a porta", ("prop", "mcp_server_porta") in chamadas, str(chamadas))
    check("o desenho tem o botão de porta livre",
          ("operator", "caffmob_draw.mcp_usar_porta_livre") in chamadas, str(chamadas))
    check("o desenho tem o botão de copiar",
          ("operator", "caffmob_draw.mcp_copiar_instrucoes") in chamadas, str(chamadas))
    check("o desenho mostra a trava", any("Trava:" in r for r in rotulos), str(rotulos))

    chamadas = []
    sidebar_mcp.draw(LayoutFalso(chamadas), _contexto_falso(None))
    check("o desenho sem preferências avisa", any("indisponíveis" in c[1] for c in chamadas if c[0] == "label"),
          str(chamadas))

    mcp.iniciar(porta=porta_teste)
    try:
        chamadas = []
        sidebar_mcp.draw(LayoutFalso(chamadas), _contexto_falso(_prefs_falsas(True, porta_teste)))
        rotulos = [c[1] for c in chamadas if c[0] == "label"]
        check("o desenho mostra Ligado com a porta",
              any("Ligado em 127.0.0.1:{}".format(porta_teste) in r for r in rotulos), str(rotulos))
    finally:
        mcp.parar()

    # 6. Os operadores (prefs injetadas: na sessão de teste não há entrada em preferences.addons).
    original_prefs = sidebar_mcp._prefs
    original_copiar = sidebar_mcp.copiar_para_area_de_transferencia
    capturado = {}
    try:
        prefs = _prefs_falsas(False, 9877)
        sidebar_mcp._prefs = lambda _context: prefs
        # Sem janela o clipboard não devolve o valor na leitura (sonda 2026-12-08):
        # captura o texto no ponto em que o operador o entrega à área de transferência.
        sidebar_mcp.copiar_para_area_de_transferencia = lambda _c, t: capturado.update(texto=t)
        ocupado = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            ocupado.bind(("127.0.0.1", 9877))
            ocupado.listen(1)
            bpy.ops.caffmob_draw.mcp_usar_porta_livre()
            check("o operador grava outra porta quando 9877 está ocupada",
                  1024 <= prefs.mcp_server_porta <= 65535 and prefs.mcp_server_porta != 9877,
                  str(prefs.mcp_server_porta))
        finally:
            ocupado.close()
        bpy.ops.caffmob_draw.mcp_copiar_instrucoes()
        copiado = capturado.get("texto", "")
        check("o operador copia as instruções", "127.0.0.1:{}".format(prefs.mcp_server_porta) in copiado
              and "SOMENTE as ferramentas do MCP" in copiado, "{} caracteres".format(len(copiado)))
    finally:
        sidebar_mcp._prefs = original_prefs
        sidebar_mcp.copiar_para_area_de_transferencia = original_copiar

    if FAILURES:
        print("blender_102_guia_mcp: FALHOU")
        raise SystemExit(1)
    print("blender_102_guia_mcp: OK")


main()
