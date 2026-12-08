"""Instruções copiáveis da guia MCP e escolha de porta livre — sem `bpy`.

O texto que a guia MCP mostra e copia é montado aqui, a partir do catálogo
real das ferramentas (`ferramentas.listar()`): se uma ferramenta entrar ou
sair do servidor, o texto acompanha sozinho.

A parte central é a REGRA DE TRAVA (decisão do Leonardo, 2026-12-08): o
armário era só um exemplo — a regra vale para qualquer tarefa. Sempre que
existir uma ferramenta do MCP para o que precisa ser feito, o agente DEVE
usar somente as ferramentas do MCP, sem burlar por fora com Python direto no
Blender; só quando NÃO existir ferramenta para aquilo o agente PODE inventar.
"""

import socket

from .ferramentas import listar
from .protocolo import HOST, PORTA_MAXIMA, PORTA_MINIMA, PORTA_PADRAO, validar_porta

TRAVA_PT = (
    "REGRA DE TRAVA — leia antes de qualquer ação:\n"
    "1. Sempre que existir uma ferramenta do MCP para o que você precisa fazer, use SOMENTE "
    "as ferramentas do MCP. Nunca recrie a operação com bpy direto nem com `execute`, e não "
    "burle as ferramentas por nenhum outro caminho. Só as ferramentas passam pelo código real "
    "do addon — medidas, regras, ferragens e plano de corte — e o resultado fica no mesmo "
    "padrão de quem construiu pelo editor.\n"
    "2. Se NÃO existir ferramenta do MCP para o que você precisa, aí você PODE inventar "
    "(usar `execute` ou outros meios). Nesse caso, diga o que você inventou e por quê, e "
    "prefira o caminho mais próximo do padrão do addon.\n"
    "3. Leia o esquema de cada ferramenta antes de chamar: argumentos fora da faixa, com tipo "
    "errado ou com objeto inexistente são recusados com erro."
)

TRAVA_EN = (
    "LOCK RULE — read before any action:\n"
    "1. Whenever an MCP tool exists for what you need to do, use ONLY the MCP tools. Never "
    "reimplement the operation with raw bpy or `execute`, and never bypass the tools through "
    "any other path. Only the tools go through the real addon code, so the result matches "
    "what the editor would build.\n"
    "2. If NO MCP tool exists for what you need, then you MAY invent one (use `execute` or "
    "other means). In that case, say what you invented and why."
)


def _porta_ocupada(porta):
    """True quando algo já escuta em 127.0.0.1:porta (o bind falha)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((HOST, porta))
        return False
    except OSError:
        return True
    finally:
        sock.close()


def escolher_porta_livre(preferida=PORTA_PADRAO):
    """Uma porta livre: a preferida quando livre, senão uma porta livre do sistema.

    A preferida é 9877 (o padrão da skill mcp-blender). A porta devolvida está
    sempre entre 1024 e 65535. Entre a escolha e o início do servidor a porta
    pode ser ocupada por outro programa — nesse caso o servidor recusa com erro
    e o usuário escolhe outra.
    """
    preferida = validar_porta(preferida)
    if not _porta_ocupada(preferida):
        return preferida
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((HOST, 0))
        porta = sock.getsockname()[1]
    finally:
        sock.close()
    if not PORTA_MINIMA <= porta <= PORTA_MAXIMA:
        raise OSError("o sistema não devolveu uma porta livre entre 1024 e 65535")
    return porta


def texto_instrucoes(porta):
    """O texto completo da guia MCP para a porta informada (com as 14 ferramentas)."""
    porta = validar_porta(porta)
    ferramentas = listar()["tools"]
    linhas = [
        "CAFFMob Draw — instruções para o agente (servidor MCP embutido)",
        "",
        "Conexão: TCP em 127.0.0.1:{} (só localhost; nada fora deste computador alcança).".format(porta),
        "Protocolo: mensagem JSON terminada por byte nulo (\\0). Tipos de mensagem:",
        '  {"type": "tools/list"} — devolve o catálogo de ferramentas + as regras de uso.',
        '  {"type": "tools/call", "name": "<ferramenta>", "arguments": {...}} — executa uma ferramenta.',
        '  {"type": "execute", "code": "<python>"} — só para Python fora do addon (ver a trava abaixo).',
        'Exemplo: {"type": "tools/call", "name": "listar_paredes", "arguments": {}}',
        "",
        TRAVA_PT,
        "",
        TRAVA_EN,
        "",
        "Ferramentas ({}):".format(len(ferramentas)),
    ]
    for ferramenta in ferramentas:
        linhas.append("- {} — {}".format(ferramenta["name"], ferramenta["description"]))
    linhas += [
        "",
        "Medidas: comprimentos em milímetros; posições em metros no espaço da cena; o x_mm da "
        "porta/janela é a distância do início da parede até a borda esquerda da abertura.",
        "Segurança: o servidor só escuta em 127.0.0.1. Ligue só enquanto for usar e desligue depois.",
    ]
    return "\n".join(linhas)
