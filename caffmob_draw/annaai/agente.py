"""Motor de conversa da AnnaAi: pergunta → modelo → ferramentas → resposta.

Máquina de estados pura (sem `bpy`, sem rede): quem chama faz a chamada ao
modelo (na janela, numa thread) e executa as ferramentas (na janela, no
thread principal, pelo catálogo MCP). Aqui só mora a regra:

- ferramenta de LEITURA executa direto e o resultado volta para o modelo;
- ferramenta que ALTERA a cena para e espera a confirmação do usuário
  (`confirmar()` executa, `recusar()` devolve a recusa para o modelo);
- no máximo `max_rodadas` idas ao modelo por pergunta (trava contra laço).

Cada passo devolve uma ação para quem chama:
``("chamar_modelo", mensagens)`` | ``("confirmacao", chamada)`` |
``("fim", texto)``. Os acontecimentos para a tela saem pelo callback
`ao_evento` como dicts ``{"tipo": ..., ...}``.
"""

import json

from . import ferramentas_ia

MAX_RODADAS = 8


class Conversa:
    def __init__(self, executar_ferramenta, mensagens_sistema=None, ao_evento=None,
                 max_rodadas=MAX_RODADAS):
        self._executar = executar_ferramenta
        self._ao_evento = ao_evento or (lambda evento: None)
        self.max_rodadas = max_rodadas
        self.historico = list(mensagens_sistema or [])
        self.pendente = None          # ChamadaFerramenta aguardando confirmação
        self._fila = []               # chamadas restantes da mesma resposta
        self._rodadas = 0
        self.ocupada = False

    # -- entrada do usuário ------------------------------------------------------------------------

    def perguntar(self, texto):
        texto = (texto or "").strip()
        if not texto:
            return ("fim", "")
        self.historico.append({"role": "user", "content": texto})
        self._ao_evento({"tipo": "usuario", "texto": texto})
        self._rodadas = 0
        self.ocupada = True
        return ("chamar_modelo", self.mensagens_para_modelo())

    def confirmar(self):
        """Usuário confirmou a alteração pendente: executa e segue a conversa."""
        chamada, self.pendente = self.pendente, None
        if chamada is None:
            return ("fim", "")
        self._executar_e_registrar(chamada)
        return self._seguir_fila()

    def recusar(self):
        """Usuário recusou: o modelo fica sabendo e responde sem executar."""
        chamada, self.pendente = self.pendente, None
        if chamada is None:
            return ("fim", "")
        self._ao_evento({"tipo": "recusada", "nome": chamada.nome,
                         "argumentos": chamada.argumentos})
        self.historico.append({
            "role": "tool", "tool_call_id": chamada.id, "name": chamada.nome,
            "content": "O usuário recusou executar esta alteração. Não tente de novo "
                       "sem ele pedir; pergunte o que ele prefere."})
        return self._seguir_fila()

    def registrar_erro(self, texto):
        """Falha da chamada ao modelo: vira mensagem da AnnaAi e libera a conversa."""
        self.pendente = None
        self._fila = []
        self.ocupada = False
        self.historico.append({"role": "assistant", "content": texto})
        self._ao_evento({"tipo": "erro", "texto": texto})
        return ("fim", texto)

    # -- resposta do modelo ------------------------------------------------------------------------

    def receber_resposta(self, resposta):
        self._rodadas += 1
        self.historico.append(resposta.para_mensagem())
        if resposta.texto:
            self._ao_evento({"tipo": "annaai", "texto": resposta.texto})
        self._fila = list(resposta.chamadas)
        if not self._fila:
            self.ocupada = False
            return ("fim", resposta.texto)
        if self._rodadas >= self.max_rodadas:
            self._fila = []
            self.ocupada = False
            texto = ("Parei depois de várias ações seguidas para não entrar em laço. "
                     "Me diga o próximo passo.")
            self.historico.append({"role": "assistant", "content": texto})
            self._ao_evento({"tipo": "annaai", "texto": texto})
            return ("fim", texto)
        return self._seguir_fila()

    def mensagens_para_modelo(self):
        return [dict(m) for m in self.historico]

    # -- internos ----------------------------------------------------------------------------------

    def _seguir_fila(self):
        while self._fila:
            chamada = self._fila.pop(0)
            if ferramentas_ia.altera_cena(chamada.nome):
                self.pendente = chamada
                self._ao_evento({"tipo": "confirmacao", "nome": chamada.nome,
                                 "argumentos": chamada.argumentos})
                return ("confirmacao", chamada)
            self._executar_e_registrar(chamada)
        return ("chamar_modelo", self.mensagens_para_modelo())

    def _executar_e_registrar(self, chamada):
        try:
            resultado = self._executar(chamada.nome, chamada.argumentos)
            texto = resultado if isinstance(resultado, str) else json.dumps(
                resultado, ensure_ascii=False, default=str)
            ok = True
        except Exception as erro:  # noqa: BLE001 — erro da ferramenta volta p/ o modelo reagir
            texto = f"erro ao executar {chamada.nome}: {erro}"
            ok = False
        self._ao_evento({"tipo": "ferramenta", "nome": chamada.nome,
                         "argumentos": chamada.argumentos, "ok": ok,
                         "resultado": texto[:2000]})
        self.historico.append({"role": "tool", "tool_call_id": chamada.id,
                               "name": chamada.nome, "content": texto[:8000]})


def rodar_sincrono(conversa, cliente_fn, texto):
    """Driver síncrono (testes e uso sem janela): pergunta e segue até o fim.

    `cliente_fn(mensagens)` devolve a `Resposta` do modelo. Para na
    confirmação pendente e devolve a ação — quem chama decide.
    """
    acao, dados = conversa.perguntar(texto)
    while acao == "chamar_modelo":
        resposta = cliente_fn(dados)
        acao, dados = conversa.receber_resposta(resposta)
    return acao, dados
