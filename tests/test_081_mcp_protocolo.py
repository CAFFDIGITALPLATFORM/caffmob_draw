"""Servidor MCP embutido — protocolo (teste puro, sem `bpy`).

Cobre o framing JSON + byte nulo, a validação da porta e os formatos de
resposta do protocolo da skill mcp-blender (v2). Nada de rede aqui: o socket
é testado no Blender (`blender_081_mcp_servidor.py`).
"""

import json
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.mcp_server import protocolo


class ValidarPortaTest(unittest.TestCase):
    def test_padrao_e_9877(self):
        self.assertEqual(protocolo.PORTA_PADRAO, 9877)
        self.assertEqual(protocolo.HOST, "127.0.0.1")

    def test_porta_valida_passa(self):
        self.assertEqual(protocolo.validar_porta(9877), 9877)
        self.assertEqual(protocolo.validar_porta(1024), 1024)
        self.assertEqual(protocolo.validar_porta(65535), 65535)

    def test_porta_fora_da_faixa_recusa(self):
        for porta in (0, 80, 1023, 65536, 100000, -1):
            with self.assertRaises(ValueError, msg=f"porta {porta}"):
                protocolo.validar_porta(porta)

    def test_porta_sem_ser_inteiro_recusa(self):
        for porta in ("9877", 9877.0, None, True, [9877]):
            with self.assertRaises(ValueError, msg=f"porta {porta!r}"):
                protocolo.validar_porta(porta)


class FramingTest(unittest.TestCase):
    def test_codificar_e_decodificar_volta_igual(self):
        mensagem = {"type": "execute", "code": "result = 1 + 1", "strict_json": True}
        dados = protocolo.codificar_mensagem(mensagem)
        self.assertTrue(dados.endswith(b"\x00"))
        mensagens, resto = protocolo.extrair_mensagens(dados)
        self.assertEqual(resto, b"")
        self.assertEqual(protocolo.decodificar_mensagem(mensagens[0]), mensagem)

    def test_texto_com_acento_sobrevive(self):
        mensagem = {"type": "execute", "code": "print('porta da sala')"}
        dados = protocolo.codificar_mensagem(mensagem)
        mensagens, _ = protocolo.extrair_mensagens(dados)
        self.assertEqual(protocolo.decodificar_mensagem(mensagens[0]), mensagem)

    def test_duas_mensagens_num_so_pacote(self):
        dados = protocolo.codificar_mensagem({"type": "execute", "code": "1"})
        dados += protocolo.codificar_mensagem({"type": "execute", "code": "2"})
        mensagens, resto = protocolo.extrair_mensagens(dados)
        self.assertEqual(len(mensagens), 2)
        self.assertEqual(resto, b"")

    def test_pedaco_parcial_espera_o_resto(self):
        dados = protocolo.codificar_mensagem({"type": "execute", "code": "result = 3"})
        mensagens, resto = protocolo.extrair_mensagens(dados[:10])
        self.assertEqual(mensagens, [])
        self.assertEqual(resto, dados[:10])
        mensagens, resto = protocolo.extrair_mensagens(resto + dados[10:])
        self.assertEqual(len(mensagens), 1)
        self.assertEqual(resto, b"")

    def test_segmento_vazio_entre_nulos_e_ignorado(self):
        dados = b"\x00" + protocolo.codificar_mensagem({"type": "execute", "code": "1"})
        mensagens, resto = protocolo.extrair_mensagens(dados)
        self.assertEqual(len(mensagens), 1)
        self.assertEqual(resto, b"")

    def test_json_invalido_recusa(self):
        with self.assertRaises(ValueError):
            protocolo.decodificar_mensagem(b"nao-json")
        with self.assertRaises(ValueError):
            protocolo.decodificar_mensagem(b"[1, 2]")


class RespostaTest(unittest.TestCase):
    def test_resposta_ok_tem_o_formato_da_skill(self):
        resposta = protocolo.resposta_ok({"a": 1}, "saída\n")
        self.assertEqual(resposta, {"status": "ok", "result": {"a": 1}, "stdout": "saída\n"})
        json.dumps(resposta, ensure_ascii=False)

    def test_resposta_erro_tem_o_formato_da_skill(self):
        resposta = protocolo.resposta_erro("ValueError: de propósito", "parcial")
        self.assertEqual(resposta["status"], "error")
        self.assertIn("ValueError", resposta["error"])
        self.assertEqual(resposta["stdout"], "parcial")
        json.dumps(resposta, ensure_ascii=False)

    def test_result_serializavel_passa_no_strict(self):
        self.assertEqual(protocolo.serializar_resultado({"x": [1, 2.5, "a"]}, True), {"x": [1, 2.5, "a"]})

    def test_result_sem_serializar_recusa_no_strict(self):
        with self.assertRaises(ValueError):
            protocolo.serializar_resultado(object(), True)

    def test_result_sem_serializar_vira_texto_sem_strict(self):
        resultado = protocolo.serializar_resultado(object(), False)
        self.assertIsInstance(resultado, str)
        json.dumps({"status": "ok", "result": resultado})


if __name__ == "__main__":
    unittest.main()
