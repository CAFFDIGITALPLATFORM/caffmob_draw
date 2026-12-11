"""Provedores de IA da AnnaAi (Leonardo, 2026-12-11). Python puro, sem `bpy`.

A AnnaAi fala com as plataformas principais pelo mesmo formato de nome do
litellm — ``provedor/modelo`` (ex.: ``openai/gpt-4o-mini``,
``anthropic/claude-sonnet-4-5``, ``ollama/llama3.1``). Cada provedor sabe:

- o endereço da API e o formato de conversa (``openai`` = chat completions
  compatível, ``anthropic`` = Messages, ``gemini`` = generateContent);
- se precisa de chave de API (o Ollama roda no computador do usuário, sem
  chave e sem login);
- a página onde o usuário faz login na plataforma e cria a chave dele
  (``pagina_chave``) — as plataformas não oferecem login OAuth que entregue
  chave de API para um programa de desktop, então o caminho honesto é:
  entrar na plataforma pelo navegador, criar a chave e colar na AnnaAi;
- o nome da variável de ambiente da chave (quem já usa litellm/CLI costuma
  ter a chave no ambiente; a preferência do addon tem prioridade).
"""

PROVEDORES = (
    {
        "id": "openai",
        "nome": "OpenAI (ChatGPT)",
        "formato": "openai",
        "base_url": "https://api.openai.com/v1",
        "modelo_padrao": "gpt-4o-mini",
        "precisa_chave": True,
        "variavel_ambiente": "OPENAI_API_KEY",
        "pagina_chave": "https://platform.openai.com/api-keys",
        "campo_preferencia": "annaai_chave_openai",
    },
    {
        "id": "anthropic",
        "nome": "Anthropic (Claude)",
        "formato": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "modelo_padrao": "claude-sonnet-4-5",
        "precisa_chave": True,
        "variavel_ambiente": "ANTHROPIC_API_KEY",
        "pagina_chave": "https://console.anthropic.com/settings/keys",
        "campo_preferencia": "annaai_chave_anthropic",
    },
    {
        "id": "gemini",
        "nome": "Google (Gemini)",
        "formato": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "modelo_padrao": "gemini-2.5-flash",
        "precisa_chave": True,
        "variavel_ambiente": "GEMINI_API_KEY",
        "pagina_chave": "https://aistudio.google.com/apikey",
        "campo_preferencia": "annaai_chave_gemini",
    },
    {
        "id": "openrouter",
        "nome": "OpenRouter (vários modelos)",
        "formato": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "modelo_padrao": "openai/gpt-4o-mini",
        "precisa_chave": True,
        "variavel_ambiente": "OPENROUTER_API_KEY",
        "pagina_chave": "https://openrouter.ai/keys",
        "campo_preferencia": "annaai_chave_openrouter",
    },
    {
        "id": "groq",
        "nome": "Groq",
        "formato": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "modelo_padrao": "llama-3.3-70b-versatile",
        "precisa_chave": True,
        "variavel_ambiente": "GROQ_API_KEY",
        "pagina_chave": "https://console.groq.com/keys",
        "campo_preferencia": "annaai_chave_groq",
    },
    {
        "id": "ollama",
        "nome": "Ollama (no seu computador)",
        "formato": "openai",
        "base_url": "http://127.0.0.1:11434/v1",
        "modelo_padrao": "llama3.1",
        "precisa_chave": False,
        "variavel_ambiente": "",
        "pagina_chave": "https://ollama.com/download",
        "campo_preferencia": "",
    },
    {
        "id": "compativel",
        "nome": "Outro serviço compatível (endereço próprio)",
        "formato": "openai",
        "base_url": "",
        "modelo_padrao": "",
        "precisa_chave": False,
        "variavel_ambiente": "",
        "pagina_chave": "",
        "campo_preferencia": "annaai_chave_compativel",
    },
)

_POR_ID = {p["id"]: p for p in PROVEDORES}


def provedor(provedor_id):
    """O provedor pelo id, ou None."""
    return _POR_ID.get((provedor_id or "").strip().lower())


def ids():
    return [p["id"] for p in PROVEDORES]


def separar_modelo(modelo_completo):
    """``provedor/modelo`` → (provedor, modelo). Sem barra: (None, texto).

    O modelo pode ter barra no nome (OpenRouter: ``openrouter/openai/gpt-4o-mini``
    → provedor ``openrouter``, modelo ``openai/gpt-4o-mini``) — só a primeira
    barra separa.
    """
    texto = (modelo_completo or "").strip()
    if "/" not in texto:
        return None, texto
    cabeca, resto = texto.split("/", 1)
    if provedor(cabeca) is None:
        return None, texto
    return cabeca.strip().lower(), resto.strip()
