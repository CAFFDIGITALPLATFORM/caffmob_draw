"""Layout da janela Controle Remoto / AnnaAi (2026-12-11): centro ocupado, nada cortado.

Prova o conserto do bug do print (centro vazio, painel na direita, texto
cortado): em várias larguras, os cartões ocupam o centro da janela, toda linha
de texto cabe na largura do elemento, os botões estão dentro da janela e o
clique acerta o elemento certo. Medição de texto falsa e determinística.
"""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.annaai import layout, provedores


def medir(texto, tamanho):
    return len(texto) * tamanho * 0.52


def dados_mcp():
    return {
        "ligado": True, "endereco": "127.0.0.1:56892", "porta_texto": "56892",
        "conexoes": ["127.0.0.1:51000 (desde 15:40:00)"],
        "ferramentas": [(f"ferramenta_{i}", "Descrição longa o bastante para quebrar "
                          "em mais de uma linha dentro do cartão estreito")
                        for i in range(14)],
        "modo_prompt": "PYTHON", "prompt_texto": "", "resultado": "status: ok\n{}",
        "prefs_ok": True, "foco": None,
    }


def dados_annaai(tem_chave=False, bolhas=None, pendente=None):
    return {
        "provedores": [(p["id"], p["nome"]) for p in provedores.PROVEDORES],
        "provedor_ativo": "openai", "provedor_nome": "OpenAI (ChatGPT)",
        "modelo_texto": "gpt-4o-mini", "modelo_padrao": "gpt-4o-mini",
        "precisa_chave": True, "tem_chave": tem_chave, "chave_texto": "",
        "chave_mascarada": "••••1234" if tem_chave else "",
        "tem_pagina_chave": True, "conectado": tem_chave,
        "estado_texto": "Conectado." if tem_chave else "Sem chave ainda.",
        "aviso": "", "bolhas": bolhas or [], "pendente": pendente,
        "ocupada": False, "pergunta_texto": "",
        "sugestoes": ["Quais armários tem?", "Quantas portas para 1800 mm?"],
        "foco": None,
    }


def montar(aba, largura=1280, altura=800, annaai=None):
    dados = {"aba": aba, "foco": None, "rolagem": 0.0,
             "mcp": dados_mcp(), "annaai": annaai or dados_annaai()}
    return layout.montar(largura, altura, 1.0, dados, medir)


class LayoutMCPTest(unittest.TestCase):
    def test_centro_ocupado_por_cartoes(self):
        elementos, _rolagem = montar("mcp")
        cartoes = [e for e in elementos if e["tipo"] == "cartao"]
        self.assertGreaterEqual(len(cartoes), 5)
        # O miolo da janela está ocupado por cartões (não é o vazio do bug):
        # amostragem em grade da área central, maioria dentro de algum cartão.
        dentro = total = 0
        for gx in range(200, 1080, 40):
            for gy in range(80, 720, 40):
                total += 1
                if any(c["x"] <= gx <= c["x"] + c["w"] and c["y"] <= gy <= c["y"] + c["h"]
                       for c in cartoes):
                    dentro += 1
        self.assertGreaterEqual(dentro / total, 0.6,
                                f"centro da janela vazio ({dentro}/{total})")

    def test_nada_fora_da_janela_na_horizontal(self):
        for largura in (700, 900, 1280, 1600):
            elementos, _rolagem = montar("mcp", largura=largura)
            for elemento in elementos:
                self.assertGreaterEqual(elemento["x"], 0, elemento["id"])
                self.assertLessEqual(elemento["x"] + elemento["w"], largura + 0.5,
                                     elemento["id"])

    def test_texto_cabe_na_largura(self):
        elementos, _rolagem = montar("mcp", largura=900)
        for elemento in elementos:
            if elemento["tipo"] != "texto":
                continue
            for linha in elemento["linhas"]:
                self.assertLessEqual(medir(linha, elemento["tamanho"]),
                                     elemento["w"] + 0.5,
                                     f"{elemento['id']}: {linha!r}")

    def test_clique_acerta_o_botao(self):
        elementos, _rolagem = montar("mcp")
        botao = next(e for e in elementos if e["id"] == "mcp-toggle")
        achado = layout.elemento_em(elementos, botao["x"] + botao["w"] / 2,
                                    botao["y"] + botao["h"] / 2)
        self.assertEqual(achado["id"], "mcp-toggle")

    def test_rolagem_quando_nao_cabe(self):
        _elementos, rolagem_max = montar("mcp", altura=500)
        self.assertGreater(rolagem_max, 0)


class LayoutAnnaAiTest(unittest.TestCase):
    def test_sem_chave_mostra_como_conectar(self):
        elementos, _rolagem = montar("annaai")
        titulos = [e["id"] for e in elementos if e["tipo"] == "cartao"]
        self.assertIn("cartao:Como conectar", titulos)
        ids = [e["id"] for e in elementos]
        self.assertIn("annaai-entrar", ids)
        self.assertIn("campo-chave", ids)
        self.assertIn("campo-pergunta", ids)
        self.assertIn("annaai-enviar", ids)

    def test_com_chave_nao_mostra_como_conectar(self):
        elementos, _rolagem = montar("annaai", annaai=dados_annaai(tem_chave=True))
        titulos = [e["id"] for e in elementos if e["tipo"] == "cartao"]
        self.assertNotIn("cartao:Como conectar", titulos)

    def test_conversa_e_confirmacao(self):
        bolhas = [{"autor": "usuario", "texto": "Crie uma parede de 3000 mm"},
                  {"autor": "annaai", "texto": "Vou criar a parede de 3000 mm."},
                  {"autor": "ferramenta", "texto": "✓ listar_paredes({})"}]
        pendente = {"nome": "criar_parede", "argumentos_texto": '{"comprimento_mm": 3000}'}
        elementos, _rolagem = montar(
            "annaai", annaai=dados_annaai(tem_chave=True, bolhas=bolhas, pendente=pendente))
        ids = [e["id"] for e in elementos]
        self.assertIn("annaai-confirmar", ids)
        self.assertIn("annaai-recusar", ids)
        self.assertTrue(any(e["tipo"] == "bolha" for e in elementos))

    def test_entrada_fixa_em_baixo(self):
        elementos, _rolagem = montar("annaai", altura=700)
        campo = next(e for e in elementos if e["id"] == "campo-pergunta")
        self.assertTrue(campo["fixo"])
        self.assertLess(campo["y"], 60)          # colado embaixo, sem rolar


if __name__ == "__main__":
    unittest.main()
