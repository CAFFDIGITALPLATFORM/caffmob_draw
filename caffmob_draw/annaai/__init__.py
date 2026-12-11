"""AnnaAi — cliente de IA do CAFFMob Draw (Leonardo, 2026-12-11).

Além do servidor MCP (agentes externos), o addon ganha um cliente próprio:
o usuário pergunta sobre o projeto, faz login na plataforma ou cola a chave de
API dele, e a AnnaAi controla o addon pelas mesmas 14 ferramentas MCP, com
confirmação antes de alterar a cena. A janela (Controle Remoto + AnnaAi) tem
o design da Biblioteca CAFF MOBI.

- `provedores`: plataformas principais (OpenAI, Anthropic, Gemini, OpenRouter,
  Groq, Ollama local, serviço compatível);
- `cliente`: mesma interface do litellm (`completion(model="provedor/modelo")`)
  com biblioteca padrão; usa o litellm de verdade se ele estiver instalado —
  o estudo de embarque (94 MB/60 rodas) está no docstring de `cliente.py`;
- `contexto`: instruções (marcenaria/estrutura, métrico/ABNT) + resumo do projeto;
- `agente`: máquina de conversa (leitura direta, alteração com confirmação);
- `layout`/`desenho`/`janela`: a tela no design da Biblioteca.
"""

from . import janela


def register():
    janela.register()


def unregister():
    janela.unregister()
