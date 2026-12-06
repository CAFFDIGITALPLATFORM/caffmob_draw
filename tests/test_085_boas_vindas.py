"""Boas-vindas por versão: decisão pura e extração da seção do CHANGELOG (sem `bpy`)."""

import unittest

import _bootstrap  # noqa: F401

from caffmob_draw.onboarding import state

CHANGELOG = """# Changelog do CAFFMob Draw

## 1.46.0 — 2026-12-06

### Novidades

- Servidor MCP com ferramentas do addon.
- Arraste de porta grudado na parede.

## 1.45.0 — 2026-12-06

### Arraste e MCP

- Arraste de porta.
"""


class PrecisaMostrarTest(unittest.TestCase):
    def test_primeira_instalacao(self):
        self.assertTrue(state.precisa_mostrar_boas_vindas("1.46.0", ""))

    def test_mesma_versao_nao_mostra(self):
        self.assertFalse(state.precisa_mostrar_boas_vindas("1.46.0", "1.46.0"))

    def test_versao_nova_mostra(self):
        self.assertTrue(state.precisa_mostrar_boas_vindas("1.46.0", "1.45.0"))

    def test_sem_versao_atual_nao_mostra(self):
        self.assertFalse(state.precisa_mostrar_boas_vindas("", ""))


class ExtrairSecaoTest(unittest.TestCase):
    def test_secao_encontrada(self):
        linhas = state.extrair_secao_changelog("1.46.0", CHANGELOG)
        self.assertIn("- Servidor MCP com ferramentas do addon.", linhas)
        self.assertNotIn("- Arraste de porta.", linhas)

    def test_versao_ausente(self):
        self.assertEqual(state.extrair_secao_changelog("9.9.9", CHANGELOG), [])

    def test_subtitulo_preservado(self):
        linhas = state.extrair_secao_changelog("1.46.0", CHANGELOG)
        self.assertIn("### Novidades", linhas)


class NovidadesTest(unittest.TestCase):
    def test_versao_corrente_tem_novidades(self):
        linhas = state.novidades_da_versao(state.NOVIDADES_VERSAO)
        self.assertGreaterEqual(len(linhas), 1)
        self.assertTrue(all(linha.strip() for linha in linhas))

    def test_outra_versao_vazia(self):
        self.assertEqual(state.novidades_da_versao("0.0.0"), [])
