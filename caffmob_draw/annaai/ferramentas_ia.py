"""As 14 ferramentas MCP como ações da AnnaAi (tool calling). Python puro.

A AnnaAi controla o addon pelas MESMAS ferramentas do servidor MCP
(`mcp_server/ferramentas.py`) — nada de `bpy` solto. Aqui só se converte o
catálogo para o formato de function calling (litellm/OpenAI) e se classifica
cada ferramenta:

- LEITURA (listar_*, ler_material): executa direto, sem perguntar — não muda
  a cena;
- ALTERAÇÃO (criar/inserir/editar/arrastar/inverter/aplicar): só executa
  depois que o usuário confirma na tela da AnnaAi.
"""

from ..mcp_server import ferramentas as _ferramentas_mcp

LEITURA = frozenset({
    "listar_paredes", "listar_aberturas", "listar_materiais", "ler_material",
    "listar_armarios", "listar_modelos_armario",
})


def altera_cena(nome):
    """True quando a ferramenta muda a cena (exige confirmação do usuário)."""
    return nome not in LEITURA


def catalogo():
    """Ferramentas no formato function calling (litellm/OpenAI)."""
    return [{"type": "function",
             "function": {"name": f["nome"], "description": f["descricao"],
                          "parameters": f["esquema"]}}
            for f in _ferramentas_mcp.FERRAMENTAS]


def nomes():
    return [f["nome"] for f in _ferramentas_mcp.FERRAMENTAS]
