"""Motor de conversa da AnnaAi (2026-12-11): leitura direta, alteração com confirmação.

O modelo é falso (roteiro de respostas) e as ferramentas são falsas — o que se
prova aqui é a regra: ferramenta de leitura executa sem perguntar, ferramenta
que altera a cena para e espera o usuário, recusa volta para o modelo, erro de
ferramenta não derruba a conversa e o laço tem trava.
"""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.annaai import agente, cliente, contexto, ferramentas_ia


def resposta(texto="", chamadas=()):
    return cliente.Resposta(texto, [cliente.ChamadaFerramenta(f"id-{nome}", nome, args)
                                    for nome, args in chamadas])


class ModeloFalso:
    def __init__(self, roteiro):
        self.roteiro = list(roteiro)
        self.mensagens_vistas = []

    def __call__(self, mensagens):
        self.mensagens_vistas.append(mensagens)
        return self.roteiro.pop(0)


class ConversaTest(unittest.TestCase):
    def montar(self, roteiro, executar=None):
        self.eventos = []
        self.executadas = []

        def executar_padrao(nome, argumentos):
            self.executadas.append((nome, argumentos))
            return {"ok": True, "ferramenta": nome}

        conversa = agente.Conversa(executar or executar_padrao,
                                   mensagens_sistema=contexto.mensagens_iniciais("resumo"),
                                   ao_evento=self.eventos.append)
        return conversa, ModeloFalso(roteiro)

    def test_pergunta_simples_responde(self):
        conversa, modelo = self.montar([resposta("Tem 2 paredes.")])
        acao, dados = agente.rodar_sincrono(conversa, modelo, "Quantas paredes?")
        self.assertEqual(acao, "fim")
        self.assertEqual(dados, "Tem 2 paredes.")
        self.assertEqual([e["tipo"] for e in self.eventos], ["usuario", "annaai"])

    def test_leitura_executa_direto_e_volta_ao_modelo(self):
        conversa, modelo = self.montar([
            resposta("", [("listar_paredes", {})]),
            resposta("A parede tem 3000 mm.")])
        acao, _dados = agente.rodar_sincrono(conversa, modelo, "Quais paredes?")
        self.assertEqual(acao, "fim")
        self.assertEqual(self.executadas, [("listar_paredes", {})])
        # O resultado da ferramenta foi para o modelo na segunda chamada.
        papeis = [m["role"] for m in modelo.mensagens_vistas[1]]
        self.assertIn("tool", papeis)

    def test_alteracao_espera_confirmacao(self):
        conversa, modelo = self.montar([
            resposta("Vou criar a parede.", [("criar_parede", {"comprimento_mm": 3000})]),
            resposta("Parede criada.")])
        acao, chamada = agente.rodar_sincrono(conversa, modelo, "Crie uma parede de 3000")
        self.assertEqual(acao, "confirmacao")
        self.assertEqual(chamada.nome, "criar_parede")
        self.assertEqual(self.executadas, [])          # nada executou ainda
        acao, dados = conversa.confirmar()
        self.assertEqual(acao, "chamar_modelo")
        self.assertEqual(self.executadas, [("criar_parede", {"comprimento_mm": 3000})])
        acao, dados = conversa.receber_resposta(modelo(dados))
        self.assertEqual((acao, dados), ("fim", "Parede criada."))

    def test_recusa_volta_para_o_modelo_sem_executar(self):
        conversa, modelo = self.montar([
            resposta("", [("inserir_armario", {"modelo": "balcao_2p"})]),
            resposta("Tudo bem, não inseri.")])
        acao, _chamada = agente.rodar_sincrono(conversa, modelo, "Insira um balcão")
        self.assertEqual(acao, "confirmacao")
        acao, dados = conversa.recusar()
        self.assertEqual(acao, "chamar_modelo")
        self.assertEqual(self.executadas, [])
        resultado = [m for m in dados if m["role"] == "tool"][-1]
        self.assertIn("recusou", resultado["content"])

    def test_erro_de_ferramenta_nao_derruba(self):
        def executar_que_falha(nome, argumentos):
            raise ValueError("parede não existe")

        conversa, modelo = self.montar(
            [resposta("", [("listar_aberturas", {})]), resposta("Não achei a parede.")],
            executar=executar_que_falha)
        acao, dados = agente.rodar_sincrono(conversa, modelo, "Aberturas?")
        self.assertEqual((acao, dados), ("fim", "Não achei a parede."))
        ferramenta = [e for e in self.eventos if e["tipo"] == "ferramenta"][0]
        self.assertFalse(ferramenta["ok"])

    def test_trava_de_rodadas(self):
        roteiro = [resposta("", [("listar_paredes", {})]) for _ in range(20)]
        conversa, modelo = self.montar(roteiro)
        acao, dados = agente.rodar_sincrono(conversa, modelo, "Loop?")
        self.assertEqual(acao, "fim")
        self.assertIn("laço", dados)


class FerramentasIATest(unittest.TestCase):
    def test_catalogo_tem_as_14_ferramentas_mcp(self):
        catalogo = ferramentas_ia.catalogo()
        self.assertEqual(len(catalogo), 14)
        for item in catalogo:
            self.assertEqual(item["type"], "function")
            self.assertIn("parameters", item["function"])

    def test_classificacao_leitura_e_alteracao(self):
        for nome in ("listar_paredes", "listar_armarios", "ler_material"):
            self.assertFalse(ferramentas_ia.altera_cena(nome), nome)
        for nome in ("criar_parede", "inserir_armario", "aplicar_material",
                     "arrastar_porta", "editar_parede"):
            self.assertTrue(ferramentas_ia.altera_cena(nome), nome)


class ContextoTest(unittest.TestCase):
    def test_instrucoes_metrico_e_confirmacao(self):
        texto = contexto.INSTRUCOES_SISTEMA
        self.assertIn("milímetros", texto)
        self.assertIn("NBR 6118", texto)
        self.assertIn("confirma", texto)

    def test_resumo_com_erro_de_leitura(self):
        resumo = contexto.resumo_do_projeto({
            "listar_paredes": {"paredes": [{"nome": "Wall", "comprimento_mm": 3000}]},
            "listar_armarios": ValueError("sem armários")})
        self.assertIn("Paredes", resumo)
        self.assertIn("não consegui ler", resumo)


if __name__ == "__main__":
    unittest.main()
