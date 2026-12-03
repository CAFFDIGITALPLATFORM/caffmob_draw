"""Testes puros da tela inicial, formulário de bug e premium local (030, T012–T017)."""

import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap  # noqa: E402,F401

from caffmob_draw.onboarding import bug_client, bug_form, state, ui  # noqa: E402
from caffmob_draw.premium import policy, store  # noqa: E402


class _Resposta:
    def __init__(self, dados):
        self._dados = json.dumps(dados).encode("utf-8")

    def read(self):
        return self._dados

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class _Prefs:
    premium_ativo = False
    chave_premium = ""
    premium_validado_em = ""


class _Addon:
    preferences = _Prefs()


class _Preferencias:
    addons = {"caffmob_draw": _Addon()}


class _Contexto:
    preferences = _Preferencias()


class TestEstadoInicial(unittest.TestCase):
    def test_zero_e_gratuito_e_87_tem_rotulo(self):
        self.assertEqual(state.plano_gratuito()["nome"], "Gratuito")
        self.assertIn("presente", state.plano_gratuito()["descricao"])
        self.assertEqual(state.rotulo_valor(0), "Gratuito")
        self.assertEqual(state.rotulo_valor(87), "R$ 87,00")

    def test_itens_gratuitos_e_premium(self):
        livre = ui.montar_itens(state.montar_estado(premium=False))
        ids = [item.id for item in livre]
        self.assertIn("contribuir", ids)
        self.assertIn("bug", ids)
        self.assertIn("gratuito", ids)
        self.assertIn("continuar", ids)
        self.assertEqual(ui.emblema(state.montar_estado(premium=False)), "")

        premium = ui.montar_itens(state.montar_estado(premium=True, chave="CAFFDRAW-abc"))
        ids = [item.id for item in premium]
        self.assertIn("premium", ids)
        self.assertNotIn("gratuito", ids)
        self.assertEqual(ui.emblema(state.montar_estado(premium=True)), "Premium")

    def test_urls_respeitam_base(self):
        self.assertEqual(state.url_contribuicao("https://mobi.caff.digital/"), "https://mobi.caff.digital/draw#contribuir")
        self.assertEqual(state.url_bug("https://mobi.caff.digital/"), "https://mobi.caff.digital/draw#relatar-bug")


class TestBug(unittest.TestCase):
    def test_campos_obrigatorios(self):
        erros = bug_form.validar(bug_form.CamposBug())
        self.assertEqual(len(erros), 5)
        campos = bug_form.CamposBug("Título", "Descrição", "Passos", "1.0.0", "Windows 11")
        self.assertEqual(bug_form.validar(campos), [])

    def test_payload_e_sucesso(self):
        campos = bug_form.CamposBug("Título", "Descrição", "Passos", "1.0.0", "Linux")
        self.assertEqual(bug_form.para_payload(campos)["title"], "Título")
        self.assertIn("BUG-1", bug_form.mensagem_sucesso("BUG-1"))

    def test_envio_devolve_protocolo(self):
        campos = bug_form.CamposBug("Título", "Descrição", "Passos", "1.0.0", "Linux")
        resultado = bug_client.enviar_bug(
            "https://mobi.caff.digital",
            campos,
            opener=lambda *_args, **_kwargs: _Resposta({"protocol": "BUG-123"}),
        )
        self.assertTrue(resultado.ok)
        self.assertEqual(resultado.protocolo, "BUG-123")

    def test_envio_sem_protocolo_falha(self):
        campos = bug_form.CamposBug("Título", "Descrição", "Passos", "1.0.0", "Linux")
        resultado = bug_client.enviar_bug(
            "https://mobi.caff.digital",
            campos,
            opener=lambda *_args, **_kwargs: _Resposta({}),
        )
        self.assertFalse(resultado.ok)
        self.assertIn("protocolo", resultado.erro)


class TestPremium(unittest.TestCase):
    def test_mascara_nao_revela_chave(self):
        chave = "CAFFDRAW-abcdefghijklmnopqrstuvwxyz"
        mascara = store.mascarar_chave(chave)
        self.assertNotEqual(mascara, chave)
        self.assertIn("…", mascara)

    def test_validacao_remota_aprova(self):
        resultado = store.validar_remoto(
            "https://mobi.caff.digital",
            "CAFFDRAW-x",
            opener=lambda *_args, **_kwargs: _Resposta({"valid": True, "premium": True, "status": "active"}),
        )
        self.assertTrue(resultado.valido)
        self.assertEqual(resultado.status, "active")

    def test_validacao_remota_recusa(self):
        resultado = store.validar_remoto(
            "https://mobi.caff.digital",
            "CAFFDRAW-x",
            opener=lambda *_args, **_kwargs: _Resposta({"valid": False, "premium": False, "status": "revoked"}),
        )
        self.assertFalse(resultado.valido)
        self.assertEqual(resultado.status, "revoked")

    def test_salvar_e_limpar_preferencias(self):
        contexto = _Contexto()
        self.assertTrue(store.salvar(contexto, "CAFFDRAW-x", True, "2026-12-03T00:00:00"))
        self.assertTrue(store.carregar(contexto).ativo)
        self.assertTrue(store.limpar(contexto))
        self.assertFalse(store.carregar(contexto).ativo)

    def test_politica_mantem_botao_e_emblema(self):
        livre = store.EstadoPremium()
        premium = store.EstadoPremium(ativo=True, chave="CAFFDRAW-x")
        self.assertTrue(policy.deve_mostrar_aviso(livre))
        self.assertFalse(policy.deve_mostrar_aviso(premium))
        self.assertTrue(policy.pode_contribuir(premium))
        self.assertEqual(policy.rotulo_estado(premium), "Premium")
