"""Estado da janela Controle Remoto / AnnaAi (exibição). Python puro, sem `bpy`.

Guarda o que a tela mostra: aba ativa, conversa (bolhas), campo focado,
rolagem e o prompt direto. A conversa com o modelo mora em `agente.Conversa`;
aqui só entra o que vira desenho — os eventos do agente viram bolhas.
"""

import json

ABA_MCP = "mcp"
ABA_ANNAI = "annaai"

SUGESTOES = (
    "Quais armários e paredes tem no projeto?",
    "Quantas portas para um armário de 1800 mm?",
    "Crie uma parede de 3000 mm de comprimento e 2600 mm de altura",
    "Quanto de chapa de MDF vai num balcão de 1200 x 700 x 550 mm?",
)


class EstadoJanela:
    def __init__(self):
        self.aba = ABA_MCP
        self.foco = None                # id do campo com digitação ativa
        self.rolagem = {ABA_MCP: 0.0, ABA_ANNAI: 0.0}
        self.area_ptr = 0
        self.window_ptr = 0
        self.restore_area_type = None
        # Controle Remoto
        self.porta_texto = ""
        self.prompt_texto = ""
        self.prompt_modo = "PYTHON"     # PYTHON | FERRAMENTA
        self.prompt_resultado = ""
        # AnnaAi
        self.pergunta_texto = ""
        self.modelo_texto = ""
        self.chave_texto = ""           # digitado na tela; só vai p/ a preferência ao salvar
        self.bolhas = []                # [{autor, texto}]
        self.pendente = None            # {nome, argumentos} aguardando confirmação
        self.ocupada = False
        self.aviso = ""                 # linha de estado (ex.: "Chave salva.", erro de teste)

    # -- conversa ----------------------------------------------------------------------------------

    def registrar_evento(self, evento):
        """Evento do agente vira bolha/estado da tela."""
        tipo = evento.get("tipo")
        if tipo == "usuario":
            self.bolhas.append({"autor": "usuario", "texto": evento["texto"]})
        elif tipo == "annaai":
            if evento["texto"].strip():
                self.bolhas.append({"autor": "annaai", "texto": evento["texto"]})
        elif tipo == "ferramenta":
            marca = "✓" if evento.get("ok") else "✗"
            self.bolhas.append({
                "autor": "ferramenta",
                "texto": f"{marca} {evento['nome']}({_argumentos_texto(evento.get('argumentos'))})"})
        elif tipo == "confirmacao":
            self.pendente = {"nome": evento["nome"], "argumentos": evento.get("argumentos") or {}}
        elif tipo == "recusada":
            self.pendente = None
            self.bolhas.append({"autor": "sistema",
                                "texto": f"Você recusou: {evento['nome']}."})
        elif tipo == "erro":
            self.bolhas.append({"autor": "erro", "texto": evento["texto"]})
            self.pendente = None
            self.ocupada = False

    def limpar_conversa(self):
        self.bolhas = []
        self.pendente = None
        self.aviso = ""


def _argumentos_texto(argumentos):
    if not argumentos:
        return ""
    try:
        texto = json.dumps(argumentos, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        texto = str(argumentos)
    return texto if len(texto) <= 120 else texto[:117] + "…"
