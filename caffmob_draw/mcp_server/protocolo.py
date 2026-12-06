"""Protocolo do servidor MCP embutido no CAFFMob Draw — só stdlib, sem `bpy`.

É o mesmo protocolo da skill mcp-blender (v2): mensagem JSON terminada por byte
nulo (`\\0`), enviada por TCP para 127.0.0.1, porta padrão 9877.

Pedido::

    {"type": "execute", "code": "<python>", "strict_json": true}

Resposta de sucesso::

    {"status": "ok", "result": {}, "stdout": "<saída do print>"}

Resposta de erro (o servidor continua de pé)::

    {"status": "error", "error": "<TipoDaExceção>: <mensagem>", "stdout": "<saída parcial>"}

Regras do protocolo:

- o código roda com `bpy` disponível nos globais e pode devolver um valor
  atribuindo a variável `result`; sem `result`, o resultado é `{}`;
- com `strict_json` verdadeiro, um `result` que não serializa em JSON vira erro
  em vez de resposta; sem ele, o resultado vira texto (`repr`);
- segmentos vazios entre dois bytes nulos são ignorados (ruído de keep-alive).
"""

import json

HOST = "127.0.0.1"
PORTA_PADRAO = 9877
PORTA_MINIMA = 1024
PORTA_MAXIMA = 65535
TERMINADOR = b"\x00"


def validar_porta(porta):
    """Devolve a porta como int, ou levanta ValueError (a porta tem que ser 1024–65535)."""
    if isinstance(porta, bool) or not isinstance(porta, int):
        raise ValueError(f"a porta do servidor MCP tem que ser um número inteiro, não {porta!r}")
    if not PORTA_MINIMA <= porta <= PORTA_MAXIMA:
        raise ValueError(f"a porta do servidor MCP tem que estar entre {PORTA_MINIMA} e {PORTA_MAXIMA}")
    return porta


def codificar_mensagem(mensagem):
    """Mensagem JSON (dict) → bytes com o byte nulo no fim."""
    return json.dumps(mensagem, ensure_ascii=False).encode("utf-8") + TERMINADOR


def extrair_mensagens(buffer):
    """Tira as mensagens completas do buffer; devolve (mensagens, resto sem terminar).

    Cada mensagem é o conteúdo entre dois bytes nulos; o que vem depois do último
    byte nulo é um pedaço parcial e volta no resto para a próxima leitura.
    """
    partes = buffer.split(TERMINADOR)
    resto = partes.pop()
    mensagens = [parte for parte in partes if parte]
    return mensagens, resto


def decodificar_mensagem(dados):
    """Bytes de uma mensagem → dict; levanta ValueError se não for JSON ou não for objeto."""
    try:
        mensagem = json.loads(dados.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise ValueError(f"a mensagem não é JSON válido: {erro}") from erro
    if not isinstance(mensagem, dict):
        raise ValueError("a mensagem tem que ser um objeto JSON, não " + type(mensagem).__name__)
    return mensagem


def resposta_ok(resultado, stdout=""):
    """Resposta de sucesso no formato da skill."""
    return {"status": "ok", "result": resultado, "stdout": stdout}


def resposta_erro(mensagem, stdout=""):
    """Resposta de erro no formato da skill (o servidor continua de pé)."""
    return {"status": "error", "error": mensagem, "stdout": stdout}


def serializar_resultado(resultado, strict_json):
    """Devolve o `result` pronto para a resposta; com `strict_json`, um valor que não
    serializa em JSON levanta ValueError; sem ele, o valor vira texto (`repr`)."""
    try:
        json.dumps(resultado, ensure_ascii=False)
    except (TypeError, ValueError):
        if strict_json:
            raise ValueError("o 'result' não é serializável em JSON com strict_json ligado") from None
        return repr(resultado)
    return resultado
