"""Cliente de IA da AnnaAi — mesma interface do litellm, sem embutir o litellm.

Estudo de embarque (2026-12-11, prova medida nesta máquina): ``pip download
litellm`` para Python 3.13/linux-x64 trouxe o litellm 1.113.2 (roda de
56.476.964 bytes) mais 59 dependências — 60 rodas, 98.117.790 bytes (~94 MB)
para UMA plataforma, 17 delas compiladas (pydantic-core, tokenizers, tiktoken,
aiohttp, hf-xet...), incluindo boto3/botocore e huggingface-hub, que o addon
nunca usa. O pacote atual tem ~167 MB por plataforma e a pasta ``wheels/``
inteira tem 11 MB: embutir o litellm somaria ~56% ao pacote, com 60 rodas para
manter em 5 plataformas a cada atualização. Não cabe.

O caminho viável, implementado aqui: um cliente com a MESMA interface do
litellm — ``completion(model="provedor/modelo", messages=[...], tools=[...])``
— usando só a biblioteca padrão (``urllib``) para as plataformas principais
(OpenAI, Anthropic, Google Gemini e qualquer serviço compatível com o formato
OpenAI: OpenRouter, Groq, Ollama local...). Se o usuário tiver o litellm
instalado no Python do Blender (``pip install litellm``), a AnnaAi usa o
litellm de verdade como motor — a interface não muda.

Mensagens no formato interno (o mesmo do litellm/OpenAI):
``{"role": "system|user|assistant|tool", "content": str,
   "tool_calls": [{"id", "name", "arguments": dict}],   # só no assistant
   "tool_call_id": str, "name": str}``                  # só no tool

Ferramentas no formato litellm/OpenAI:
``[{"type": "function", "function": {"name", "description", "parameters"}}]``

A chave de API nunca entra em log nem em mensagem de erro: os erros devolvem
texto amigável em português, sem o corpo cru da resposta quando ele pode
ecoar a chave.
"""

import json
import os
import urllib.error
import urllib.request

from . import provedores

TIMEOUT_PADRAO = 120


class ErroCliente(Exception):
    """Erro amigável para mostrar na tela da AnnaAi (nunca contém a chave)."""


class ChamadaFerramenta:
    """Um pedido do modelo para executar uma ferramenta."""

    def __init__(self, chamada_id, nome, argumentos):
        self.id = chamada_id or nome
        self.nome = nome
        self.argumentos = argumentos if isinstance(argumentos, dict) else {}

    def para_mensagem(self):
        return {"id": self.id, "name": self.nome, "arguments": self.argumentos}

    def __repr__(self):
        return f"ChamadaFerramenta({self.nome!r}, {self.argumentos!r})"


class Resposta:
    """Resposta normalizada: texto do assistente + pedidos de ferramenta."""

    def __init__(self, texto="", chamadas=None, modelo=""):
        self.texto = texto or ""
        self.chamadas = list(chamadas or [])
        self.modelo = modelo or ""

    def para_mensagem(self):
        mensagem = {"role": "assistant", "content": self.texto}
        if self.chamadas:
            mensagem["tool_calls"] = [c.para_mensagem() for c in self.chamadas]
        return mensagem


def litellm_disponivel():
    """O litellm está instalado neste Python? (``pip install litellm`` do usuário.)"""
    try:
        import litellm  # noqa: F401
    except Exception:  # noqa: BLE001 — qualquer falha de import = não disponível
        return False
    return True


def _transporte_padrao(url, cabecalhos, corpo, timeout):
    """POST JSON com urllib; devolve (status, dict). Erro de rede vira ErroCliente."""
    pedido = urllib.request.Request(
        url, data=json.dumps(corpo).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", **cabecalhos})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
            return resposta.status, json.loads(resposta.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as erro:
        try:
            dados = json.loads(erro.read().decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            dados = {}
        return erro.code, dados
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise ErroCliente(
            "Não consegui falar com a plataforma de IA (sem rede ou endereço "
            f"inacessível). Confira a internet e tente de novo. ({type(erro).__name__})") from erro


def _erro_http(status, dados, provedor_nome):
    """Status HTTP da plataforma → mensagem amigável, sem ecoar a chave."""
    detalhe = ""
    if isinstance(dados, dict):
        erro = dados.get("error")
        if isinstance(erro, dict):
            detalhe = str(erro.get("message") or "")[:200]
        elif isinstance(erro, str):
            detalhe = erro[:200]
    if status in (401, 403):
        return ErroCliente(
            f"A plataforma {provedor_nome} recusou a chave de API. Confira se a chave "
            "foi colada inteira e se ela ainda está ativa na sua conta.")
    if status == 404:
        return ErroCliente(
            f"A plataforma {provedor_nome} não encontrou esse modelo. Confira o nome "
            "do modelo na tela da AnnaAi (ele precisa existir na sua conta).")
    if status == 429:
        return ErroCliente(
            f"A plataforma {provedor_nome} pediu para esperar (limite de uso ou "
            "crédito). Aguarde um pouco ou confira o saldo da sua conta.")
    if status >= 500:
        return ErroCliente(f"A plataforma {provedor_nome} está com problema agora "
                           f"(erro {status}). Tente de novo em alguns minutos.")
    return ErroCliente(f"A plataforma {provedor_nome} respondeu erro {status}."
                       + (f" {detalhe}" if detalhe else ""))


# Conversões de formato ---------------------------------------------------------------------------------

def _mensagens_openai(mensagens):
    saida = []
    for m in mensagens:
        papel = m.get("role")
        if papel == "tool":
            saida.append({"role": "tool", "tool_call_id": m.get("tool_call_id") or m.get("name") or "",
                          "content": m.get("content") or ""})
        elif papel == "assistant" and m.get("tool_calls"):
            saida.append({
                "role": "assistant", "content": m.get("content") or None,
                "tool_calls": [{"id": c["id"], "type": "function",
                                "function": {"name": c["name"],
                                             "arguments": json.dumps(c.get("arguments") or {})}}
                               for c in m["tool_calls"]]})
        else:
            saida.append({"role": papel, "content": m.get("content") or ""})
    return saida


def _resposta_openai(dados, modelo):
    escolhas = dados.get("choices") or []
    if not escolhas:
        raise ErroCliente("A plataforma respondeu sem nenhuma resposta do modelo.")
    mensagem = escolhas[0].get("message") or {}
    chamadas = []
    for chamada in mensagem.get("tool_calls") or []:
        funcao = chamada.get("function") or {}
        argumentos = funcao.get("arguments") or {}
        if isinstance(argumentos, str):
            try:
                argumentos = json.loads(argumentos or "{}")
            except json.JSONDecodeError:
                argumentos = {}
        chamadas.append(ChamadaFerramenta(chamada.get("id"), funcao.get("name") or "", argumentos))
    return Resposta(mensagem.get("content") or "", chamadas, dados.get("model") or modelo)


def _mensagens_anthropic(mensagens):
    sistema = "\n\n".join(m.get("content") or "" for m in mensagens if m.get("role") == "system")
    saida = []
    for m in mensagens:
        papel = m.get("role")
        if papel == "system":
            continue
        if papel == "tool":
            bloco = {"type": "tool_result", "tool_use_id": m.get("tool_call_id") or "",
                     "content": m.get("content") or ""}
            if saida and saida[-1]["role"] == "user" and isinstance(saida[-1]["content"], list):
                saida[-1]["content"].append(bloco)
            else:
                saida.append({"role": "user", "content": [bloco]})
        elif papel == "assistant" and m.get("tool_calls"):
            blocos = []
            if m.get("content"):
                blocos.append({"type": "text", "text": m["content"]})
            for c in m["tool_calls"]:
                blocos.append({"type": "tool_use", "id": c["id"], "name": c["name"],
                               "input": c.get("arguments") or {}})
            saida.append({"role": "assistant", "content": blocos})
        else:
            saida.append({"role": papel, "content": m.get("content") or ""})
    return sistema, saida


def _ferramentas_anthropic(ferramentas):
    return [{"name": f["function"]["name"], "description": f["function"].get("description") or "",
             "input_schema": f["function"].get("parameters") or {"type": "object", "properties": {}}}
            for f in ferramentas or []]


def _resposta_anthropic(dados, modelo):
    texto, chamadas = [], []
    for bloco in dados.get("content") or []:
        if bloco.get("type") == "text":
            texto.append(bloco.get("text") or "")
        elif bloco.get("type") == "tool_use":
            chamadas.append(ChamadaFerramenta(bloco.get("id"), bloco.get("name") or "",
                                              bloco.get("input") or {}))
    return Resposta("".join(texto), chamadas, dados.get("model") or modelo)


def _mensagens_gemini(mensagens):
    sistema = "\n\n".join(m.get("content") or "" for m in mensagens if m.get("role") == "system")
    saida = []
    for m in mensagens:
        papel = m.get("role")
        if papel == "system":
            continue
        if papel == "tool":
            parte = {"functionResponse": {"name": m.get("name") or "",
                                          "response": {"result": m.get("content") or ""}}}
            if saida and saida[-1]["role"] == "user":
                saida[-1]["parts"].append(parte)
            else:
                saida.append({"role": "user", "parts": [parte]})
        elif papel == "assistant" and m.get("tool_calls"):
            partes = []
            if m.get("content"):
                partes.append({"text": m["content"]})
            for c in m["tool_calls"]:
                partes.append({"functionCall": {"name": c["name"], "args": c.get("arguments") or {}}})
            saida.append({"role": "model", "parts": partes})
        else:
            saida.append({"role": "model" if papel == "assistant" else "user",
                          "parts": [{"text": m.get("content") or ""}]})
    return sistema, saida


def _ferramentas_gemini(ferramentas):
    if not ferramentas:
        return []
    return [{"functionDeclarations": [
        {"name": f["function"]["name"], "description": f["function"].get("description") or "",
         "parameters": f["function"].get("parameters") or {"type": "object", "properties": {}}}
        for f in ferramentas]}]


def _resposta_gemini(dados, modelo):
    candidatos = dados.get("candidates") or []
    if not candidatos:
        raise ErroCliente("A plataforma respondeu sem nenhuma resposta do modelo.")
    texto, chamadas = [], []
    for parte in (candidatos[0].get("content") or {}).get("parts") or []:
        if "text" in parte:
            texto.append(parte.get("text") or "")
        elif "functionCall" in parte:
            chamada = parte["functionCall"] or {}
            chamadas.append(ChamadaFerramenta(chamada.get("name"), chamada.get("name") or "",
                                              chamada.get("args") or {}))
    return Resposta("".join(texto), chamadas, modelo)


# Motor litellm (quando o usuário instalou) --------------------------------------------------------------

def _completion_litellm(modelo_completo, mensagens, ferramentas, chave, base_url, timeout):
    import litellm
    argumentos = {"model": modelo_completo, "messages": _mensagens_openai(mensagens),
                  "timeout": timeout}
    if ferramentas:
        argumentos["tools"] = ferramentas
    if chave:
        argumentos["api_key"] = chave
    if base_url:
        argumentos["api_base"] = base_url
    try:
        dados = litellm.completion(**argumentos)
    except Exception as erro:  # noqa: BLE001 — erro do litellm vira texto amigável, sem a chave
        raise ErroCliente(f"O litellm não conseguiu completar o pedido: "
                          f"{type(erro).__name__}. Confira a chave, o modelo e a rede.") from erro
    mensagem = dados.choices[0].message
    chamadas = []
    for chamada in getattr(mensagem, "tool_calls", None) or []:
        argumentos_chamada = chamada.function.arguments or {}
        if isinstance(argumentos_chamada, str):
            try:
                argumentos_chamada = json.loads(argumentos_chamada or "{}")
            except json.JSONDecodeError:
                argumentos_chamada = {}
        chamadas.append(ChamadaFerramenta(chamada.id, chamada.function.name, argumentos_chamada))
    return Resposta(getattr(mensagem, "content", "") or "", chamadas,
                    getattr(dados, "model", "") or modelo_completo)


# Interface pública (a mesma do litellm) -----------------------------------------------------------------

def completion(modelo, mensagens, ferramentas=None, chave=None, base_url=None,
               timeout=TIMEOUT_PADRAO, transporte=None, usar_litellm=True):
    """Uma rodada de conversa com o modelo. Devolve `Resposta`.

    `modelo` no formato litellm ``provedor/modelo``. `chave` é a chave de API
    do usuário (sem chave, tenta a variável de ambiente do provedor).
    `transporte` é injetável para testes: (url, cabeçalhos, corpo, timeout)
    → (status, dict). Levanta `ErroCliente` com texto amigável.
    """
    provedor_id, nome_modelo = provedores.separar_modelo(modelo)
    info = provedores.provedor(provedor_id)
    if info is None:
        raise ErroCliente(
            f"Provedor desconhecido em {modelo!r}. Use o formato provedor/modelo, "
            f"com provedor em: {', '.join(provedores.ids())}.")
    if not nome_modelo:
        raise ErroCliente("Escolha um modelo na tela da AnnaAi antes de perguntar.")
    chave = (chave or "").strip()
    if not chave and info["variavel_ambiente"]:
        chave = os.environ.get(info["variavel_ambiente"], "").strip()
    if info["precisa_chave"] and not chave:
        raise ErroCliente(
            f"A AnnaAi ainda não está conectada à plataforma {info['nome']}. "
            "Entre na plataforma, crie a sua chave de API e cole no campo da chave "
            "na tela da AnnaAi.")
    endereco = (base_url or info["base_url"] or "").rstrip("/")
    if not endereco:
        raise ErroCliente("Informe o endereço do serviço compatível nas preferências "
                          "da AnnaAi (ex.: http://127.0.0.1:11434/v1).")

    if usar_litellm and transporte is None and litellm_disponivel():
        return _completion_litellm(f"{provedor_id}/{nome_modelo}", mensagens, ferramentas,
                                   chave, base_url, timeout)

    enviar = transporte or _transporte_padrao
    formato = info["formato"]
    if formato == "anthropic":
        sistema, convertidas = _mensagens_anthropic(mensagens)
        corpo = {"model": nome_modelo, "max_tokens": 4096, "messages": convertidas}
        if sistema:
            corpo["system"] = sistema
        if ferramentas:
            corpo["tools"] = _ferramentas_anthropic(ferramentas)
        status, dados = enviar(f"{endereco}/messages",
                               {"x-api-key": chave, "anthropic-version": "2023-06-01"},
                               corpo, timeout)
        if status != 200:
            raise _erro_http(status, dados, info["nome"])
        return _resposta_anthropic(dados, nome_modelo)
    if formato == "gemini":
        sistema, convertidas = _mensagens_gemini(mensagens)
        corpo = {"contents": convertidas}
        if sistema:
            corpo["systemInstruction"] = {"parts": [{"text": sistema}]}
        if ferramentas:
            corpo["tools"] = _ferramentas_gemini(ferramentas)
        status, dados = enviar(f"{endereco}/models/{nome_modelo}:generateContent",
                               {"x-goog-api-key": chave}, corpo, timeout)
        if status != 200:
            raise _erro_http(status, dados, info["nome"])
        return _resposta_gemini(dados, nome_modelo)
    corpo = {"model": nome_modelo, "messages": _mensagens_openai(mensagens)}
    if ferramentas:
        corpo["tools"] = ferramentas
    cabecalhos = {"Authorization": f"Bearer {chave}"} if chave else {}
    status, dados = enviar(f"{endereco}/chat/completions", cabecalhos, corpo, timeout)
    if status != 200:
        raise _erro_http(status, dados, info["nome"])
    return _resposta_openai(dados, nome_modelo)
