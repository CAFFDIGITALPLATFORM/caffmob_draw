"""Cliente AnnaAi (2026-12-11): provedores, formatos e erros — sem rede de verdade.

O transporte é falso (injetado): confere o pedido que sairia para cada
plataforma (OpenAI/compatível, Anthropic, Gemini) e a leitura da resposta,
incluindo pedidos de ferramenta. A chave nunca pode aparecer num erro.
"""

import json
import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.annaai import cliente, provedores


class TransporteFalso:
    def __init__(self, status=200, dados=None):
        self.status = status
        self.dados = dados or {}
        self.chamadas = []

    def __call__(self, url, cabecalhos, corpo, timeout):
        self.chamadas.append({"url": url, "cabecalhos": cabecalhos, "corpo": corpo})
        return self.status, self.dados


FERRAMENTAS = [{"type": "function",
                "function": {"name": "listar_paredes", "description": "Lista as paredes",
                             "parameters": {"type": "object", "properties": {}}}}]
MENSAGENS = [{"role": "system", "content": "Você é a AnnaAi."},
             {"role": "user", "content": "Quais paredes tem?"}]


class ProvedoresTest(unittest.TestCase):
    def test_provedores_principais_existem(self):
        for provedor_id in ("openai", "anthropic", "gemini", "openrouter", "groq", "ollama"):
            self.assertIsNotNone(provedores.provedor(provedor_id), provedor_id)

    def test_ollama_nao_precisa_de_chave(self):
        self.assertFalse(provedores.provedor("ollama")["precisa_chave"])

    def test_separar_modelo_com_barra_no_nome(self):
        self.assertEqual(provedores.separar_modelo("openrouter/openai/gpt-4o-mini"),
                         ("openrouter", "openai/gpt-4o-mini"))
        self.assertEqual(provedores.separar_modelo("gpt-4o-mini"), (None, "gpt-4o-mini"))


class ClienteOpenAITest(unittest.TestCase):
    def test_pedido_e_resposta_com_ferramenta(self):
        transporte = TransporteFalso(dados={
            "model": "gpt-4o-mini",
            "choices": [{"message": {"content": "Vou olhar.", "tool_calls": [
                {"id": "call_1", "type": "function",
                 "function": {"name": "listar_paredes", "arguments": "{}"}}]}}]})
        resposta = cliente.completion("openai/gpt-4o-mini", MENSAGENS,
                                      ferramentas=FERRAMENTAS, chave="sk-teste",
                                      transporte=transporte)
        chamada = transporte.chamadas[0]
        self.assertEqual(chamada["url"], "https://api.openai.com/v1/chat/completions")
        self.assertEqual(chamada["cabecalhos"]["Authorization"], "Bearer sk-teste")
        self.assertEqual(chamada["corpo"]["tools"], FERRAMENTAS)
        self.assertEqual(resposta.texto, "Vou olhar.")
        self.assertEqual(len(resposta.chamadas), 1)
        self.assertEqual(resposta.chamadas[0].nome, "listar_paredes")

    def test_resultado_de_ferramenta_volta_no_formato(self):
        transporte = TransporteFalso(dados={"choices": [{"message": {"content": "Pronto."}}]})
        mensagens = MENSAGENS + [
            {"role": "assistant", "content": "",
             "tool_calls": [{"id": "call_1", "name": "listar_paredes", "arguments": {}}]},
            {"role": "tool", "tool_call_id": "call_1", "name": "listar_paredes",
             "content": '{"paredes": []}'}]
        cliente.completion("groq/llama-3.3-70b-versatile", mensagens, chave="gsk-teste",
                           transporte=transporte)
        enviadas = transporte.chamadas[0]["corpo"]["messages"]
        self.assertEqual(enviadas[-1]["role"], "tool")
        self.assertEqual(enviadas[-1]["tool_call_id"], "call_1")
        self.assertEqual(enviadas[-2]["tool_calls"][0]["function"]["name"], "listar_paredes")
        self.assertEqual(json.loads(enviadas[-2]["tool_calls"][0]["function"]["arguments"]), {})

    def test_ollama_sem_chave(self):
        transporte = TransporteFalso(dados={"choices": [{"message": {"content": "oi"}}]})
        resposta = cliente.completion("ollama/llama3.1", MENSAGENS, transporte=transporte)
        self.assertEqual(resposta.texto, "oi")
        self.assertNotIn("Authorization", transporte.chamadas[0]["cabecalhos"])


class ClienteAnthropicTest(unittest.TestCase):
    def test_pedido_e_resposta(self):
        transporte = TransporteFalso(dados={
            "model": "claude-sonnet-4-5",
            "content": [{"type": "text", "text": "Olhando."},
                        {"type": "tool_use", "id": "toolu_1", "name": "listar_paredes",
                         "input": {}}]})
        resposta = cliente.completion("anthropic/claude-sonnet-4-5", MENSAGENS,
                                      ferramentas=FERRAMENTAS, chave="sk-ant-teste",
                                      transporte=transporte)
        chamada = transporte.chamadas[0]
        self.assertEqual(chamada["url"], "https://api.anthropic.com/v1/messages")
        self.assertEqual(chamada["cabecalhos"]["x-api-key"], "sk-ant-teste")
        self.assertEqual(chamada["corpo"]["system"], "Você é a AnnaAi.")
        self.assertEqual(chamada["corpo"]["tools"][0]["input_schema"]["type"], "object")
        self.assertEqual(resposta.texto, "Olhando.")
        self.assertEqual(resposta.chamadas[0].id, "toolu_1")


class ClienteGeminiTest(unittest.TestCase):
    def test_pedido_e_resposta(self):
        transporte = TransporteFalso(dados={"candidates": [{"content": {"parts": [
            {"text": "Olhando."},
            {"functionCall": {"name": "listar_paredes", "args": {}}}]}}]})
        resposta = cliente.completion("gemini/gemini-2.5-flash", MENSAGENS,
                                      ferramentas=FERRAMENTAS, chave="AIza-teste",
                                      transporte=transporte)
        chamada = transporte.chamadas[0]
        self.assertIn("/models/gemini-2.5-flash:generateContent", chamada["url"])
        self.assertEqual(chamada["cabecalhos"]["x-goog-api-key"], "AIza-teste")
        self.assertEqual(chamada["corpo"]["systemInstruction"]["parts"][0]["text"],
                         "Você é a AnnaAi.")
        self.assertEqual(resposta.chamadas[0].nome, "listar_paredes")


class ErrosTest(unittest.TestCase):
    def test_sem_chave_explica_como_conectar(self):
        with self.assertRaises(cliente.ErroCliente) as ctx:
            cliente.completion("openai/gpt-4o-mini", MENSAGENS, chave="",
                               transporte=TransporteFalso())
        self.assertIn("ainda não está conectada", str(ctx.exception))

    def test_chave_recusada_sem_vazar_a_chave(self):
        transporte = TransporteFalso(status=401, dados={"error": {"message": "bad key sk-segredo"}})
        with self.assertRaises(cliente.ErroCliente) as ctx:
            cliente.completion("openai/gpt-4o-mini", MENSAGENS, chave="sk-segredo",
                               transporte=transporte)
        self.assertIn("recusou a chave", str(ctx.exception))
        self.assertNotIn("sk-segredo", str(ctx.exception))

    def test_modelo_inexistente_e_limite(self):
        for status, trecho in ((404, "não encontrou esse modelo"), (429, "pediu para esperar")):
            with self.assertRaises(cliente.ErroCliente) as ctx:
                cliente.completion("openai/x", MENSAGENS, chave="sk-teste",
                                   transporte=TransporteFalso(status=status))
            self.assertIn(trecho, str(ctx.exception))

    def test_provedor_desconhecido(self):
        with self.assertRaises(cliente.ErroCliente):
            cliente.completion("desconhecido/modelo", MENSAGENS, chave="x",
                               transporte=TransporteFalso())


if __name__ == "__main__":
    unittest.main()
