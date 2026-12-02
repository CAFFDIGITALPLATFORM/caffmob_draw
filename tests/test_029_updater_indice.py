"""Contrato de `updater/index.py` contra o índice real do MOBI (029, T024).

Fixture: `fixtures/mobi_index_029.json`, resposta 200 do `https://mobi.caff.digital/blender/extensoes/index.json`
gravada em 2026-12-02 (5 itens, 1.39.0, um por plataforma). As variantes `sem_plataforma` e `hash_divergente` saem
dela e cobrem, respectivamente, a plataforma ausente e o pacote trocado.
"""

import json
import unittest
import urllib.error

import _bootstrap  # noqa: F401
from caffmob_draw.updater import index

FIXTURES = __import__('pathlib').Path(__file__).with_name('fixtures')


def ler(nome):
    return (FIXTURES / nome).read_bytes()


class PlataformaTest(unittest.TestCase):
    def test_seis_combinacoes_do_manifesto(self):
        casos = {('win32', 'AMD64'): 'windows-x64', ('win32', 'ARM64'): 'windows-arm64',
                 ('linux', 'x86_64'): 'linux-x64', ('linux', 'aarch64'): 'linux-arm64',
                 ('darwin', 'x86_64'): 'macos-x64', ('darwin', 'arm64'): 'macos-arm64'}
        for (sistema, maquina), esperado in casos.items():
            self.assertEqual(index.plataforma_local(sistema, maquina), esperado, (sistema, maquina))

    def test_sistema_desconhecido_nao_inventa_plataforma(self):
        self.assertEqual(index.plataforma_local('plan9', 'x86_64'), '')

    def test_user_agent_do_blender(self):
        self.assertEqual(index.user_agent('5.2.2', 'win32', 'AMD64'),
                         'Blender/5.2.2 (Windows AMD64; cycle=release)')
        self.assertEqual(index.user_agent('5.2.2', 'linux', 'x86_64'),
                         'Blender/5.2.2 (Linux x86_64; cycle=release)')


class VersaoTest(unittest.TestCase):
    def test_comparacao_semantica(self):
        self.assertTrue(index.versao_maior('1.40.0', '1.39.9'))
        self.assertTrue(index.versao_maior('1.39.1', '1.39.0'))
        self.assertFalse(index.versao_maior('1.39.0', '1.39.0'))
        self.assertFalse(index.versao_maior('1.9.0', '1.39.0'))
        self.assertTrue(index.versao_maior('2.0', '1.99.99'))


class ItemDoIndiceTest(unittest.TestCase):
    def setUp(self):
        self.indice = index.carregar(ler('mobi_index_029.json'))

    def test_indice_real_tem_cinco_plataformas(self):
        itens = index.itens_do_addon(self.indice)
        self.assertEqual(len(itens), 5)
        self.assertEqual({item['version'] for item in itens}, {'1.39.0'})

    def test_versao_igual_nao_oferece_atualizacao(self):
        item, motivo = index.item_do_indice(self.indice, 'windows-x64', '5.2.2', '1.39.0')
        self.assertIsNone(item)
        self.assertIn('mais nova', motivo)

    def test_versao_menor_oferece_o_pacote_da_plataforma(self):
        item, motivo = index.item_do_indice(self.indice, 'windows-x64', '5.2.2', '1.38.0')
        self.assertEqual(motivo, '')
        self.assertEqual(item['version'], '1.39.0')
        self.assertEqual(item['url'],
                         'https://mobi.caff.digital/blender/extensoes/caffmob_draw-1.39.0-windows_x64.zip')
        self.assertEqual(item['archive_size'], 168181810)
        self.assertTrue(item['archive_hash'].startswith('sha256:'))

    def test_plataforma_ausente_explica(self):
        indice = index.carregar(ler('mobi_index_029_sem_plataforma.json'))
        item, motivo = index.item_do_indice(indice, 'windows-x64', '5.2.2', '1.0.0')
        self.assertIsNone(item)
        self.assertIn('windows-x64', motivo)

    def test_blender_antigo_demais_recusa(self):
        item, motivo = index.item_do_indice(self.indice, 'linux-x64', '4.2.0', '1.0.0')
        self.assertIsNone(item)
        self.assertIn('5.2.0', motivo)

    def test_outro_id_e_ignorado(self):
        outro = {'data': [dict(self.indice['data'][0], id='outro_addon')]}
        item, motivo = index.item_do_indice(outro, 'windows-x64', '5.2.2', '1.0.0')
        self.assertIsNone(item)
        self.assertIn('não está no índice', motivo)

    def test_hash_do_indice_e_o_publicado_at(self):
        indice = index.carregar(ler('mobi_index_029_hash_divergente.json'))
        item, _motivo = index.item_do_indice(indice, 'linux-x64', '5.2.2', '1.0.0')
        self.assertEqual(item['archive_hash'], 'sha256:' + '0' * 64)


class CarregarTest(unittest.TestCase):
    def test_json_invalido_recusa(self):
        with self.assertRaises(ValueError):
            index.carregar(b'<html>403</html>')

    def test_indice_sem_data_recusa(self):
        with self.assertRaises(ValueError):
            index.carregar(b'{"version": "v1"}')

    def test_grande_demais_recusa(self):
        with self.assertRaises(ValueError):
            index.carregar(b' ' * (index.MAX_INDICE + 1))


class BuscarTest(unittest.TestCase):
    def test_transporte_injetado_le_o_indice(self):
        indice, motivo = index.buscar(abrir=lambda url, timeout, ua: ler('mobi_index_029.json'))
        self.assertEqual(motivo, '')
        self.assertEqual(len(indice['data']), 5)

    def test_http_403_vira_motivo(self):
        def abrir(url, timeout, ua):
            raise urllib.error.HTTPError(url, 403, 'Forbidden', {}, None)

        indice, motivo = index.buscar(abrir=abrir)
        self.assertIsNone(indice)
        self.assertIn('403', motivo)

    def test_verificacao_contra_indice_falso(self):
        verificacao = index.verificar('1.38.0', '5.2.2', plataforma='windows-x64',
                                      abrir=lambda url, timeout, ua: ler('mobi_index_029.json'))
        self.assertTrue(verificacao.disponivel)
        self.assertEqual(verificacao.versao_remota, '1.39.0')
        self.assertTrue(verificacao.package_url().endswith('windows_x64.zip'))

    def test_verificacao_sem_rede_nao_instala(self):
        def abrir(url, timeout, ua):
            raise urllib.error.URLError('sem rede')

        verificacao = index.verificar('1.38.0', '5.2.2', abrir=abrir)
        self.assertFalse(verificacao.disponivel)
        self.assertIn('indisponível', verificacao.motivo)
        self.assertEqual(json.dumps(verificacao.item), 'null')
