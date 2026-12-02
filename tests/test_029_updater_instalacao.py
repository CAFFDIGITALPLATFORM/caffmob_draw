"""Contrato de `updater/install.py` e `updater/download.py` (029, T025).

Zips de teste montados no diretório temporário: não há binário de fixture para o pacote de 168 MB.
"""

import os
import tempfile
import unittest
import zipfile

import _bootstrap  # noqa: F401
from caffmob_draw.updater import download, install

MANIFESTO = 'schema_version = "1.0.0"\nid = "{}"\nversion = "{}"\nname = "Teste"\n'


def montar_zip(caminho, ident='caffmob_draw', versao='1.40.0', com_manifesto=True):
    with zipfile.ZipFile(caminho, 'w') as pacote:
        if com_manifesto:
            pacote.writestr('blender_manifest.toml', MANIFESTO.format(ident, versao))
        pacote.writestr('__init__.py', '')
    return caminho


class ConferirPacoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = montar_zip(os.path.join(self.tmp.name, 'pacote.zip'))

    def tearDown(self):
        self.tmp.cleanup()

    def test_pacote_integro_passa(self):
        self.assertEqual(install.conferir_pacote(self.caminho, install.tamanho(self.caminho),
                                                 install.sha256(self.caminho)), '')

    def test_tamanho_divergente_recusa(self):
        motivo = install.conferir_pacote(self.caminho, install.tamanho(self.caminho) + 1)
        self.assertIn('tamanho divergente', motivo)

    def test_hash_divergente_recusa(self):
        motivo = install.conferir_pacote(self.caminho, 0, 'sha256:' + '0' * 64)
        self.assertIn('sha256 divergente', motivo)


class InstalarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = self.tmp.name
        self.destino = os.path.join(self.raiz, 'extensoes')
        self.anterior = os.path.join(self.destino, 'caffmob_draw')
        os.makedirs(self.anterior)

    def tearDown(self):
        self.tmp.cleanup()

    def _pacote(self, nome='novo.zip', **campos):
        return montar_zip(os.path.join(self.raiz, nome), **campos)

    def test_instala_conferido_e_guarda_a_anterior(self):
        pacote = self._pacote()
        pasta, motivo = install.instalar(pacote, self.destino, hash_esperado=install.sha256(pacote),
                                         tamanho_esperado=install.tamanho(pacote), versao_esperada='1.40.0')
        self.assertEqual(motivo, '')
        self.assertTrue(os.path.isfile(os.path.join(pasta, 'blender_manifest.toml')))
        self.assertTrue(os.path.isdir(os.path.join(self.destino, '.backup', 'caffmob_draw-anterior')))
        self.assertFalse(os.path.exists(pacote), 'o pacote baixado é descartado depois de instalar')

    def test_hash_divergente_nao_escreve_nada(self):
        pacote = self._pacote('ruim.zip')
        pasta, motivo = install.instalar(pacote, self.destino, hash_esperado='sha256:' + '0' * 64)
        self.assertEqual(pasta, '')
        self.assertIn('sha256 divergente', motivo)
        self.assertEqual(os.listdir(self.anterior), [])
        self.assertFalse(os.path.exists(pacote))

    def test_pacote_de_outro_addon_recusa(self):
        pacote = self._pacote('outro.zip', ident='outro_addon')
        pasta, motivo = install.instalar(pacote, self.destino, hash_esperado=install.sha256(pacote))
        self.assertEqual(pasta, '')
        self.assertIn('outro add-on', motivo)
        self.assertEqual(os.listdir(self.anterior), [])

    def test_zip_sem_manifesto_na_raiz_recusa(self):
        pacote = self._pacote('sem.zip', com_manifesto=False)
        pasta, motivo = install.instalar(pacote, self.destino, hash_esperado=install.sha256(pacote))
        self.assertEqual(pasta, '')
        self.assertIn('blender_manifest.toml', motivo)

    def test_versao_diferente_da_publicada_recusa(self):
        pacote = self._pacote('velho.zip', versao='1.38.0')
        pasta, motivo = install.instalar(pacote, self.destino, hash_esperado=install.sha256(pacote),
                                         versao_esperada='1.40.0')
        self.assertEqual(pasta, '')
        self.assertIn('diferente da publicada', motivo)


class DownloadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_baixa_arquivo_e_informa_o_total(self):
        origem = montar_zip(os.path.join(self.tmp.name, 'origem.zip'))
        destino = os.path.join(self.tmp.name, 'baixado.zip')
        baixando = download.Download('file:///' + origem.replace('\\', '/'), destino)
        baixando.iniciar()
        self.assertTrue(baixando.aguardar(5.0))
        self.assertEqual(baixando.erro, '')
        self.assertEqual(baixando.recebidos, os.path.getsize(origem))
        self.assertEqual(baixando.percentual(), 1.0)

    def test_tamanho_divergente_apaga_o_parcial(self):
        origem = montar_zip(os.path.join(self.tmp.name, 'origem2.zip'))
        destino = os.path.join(self.tmp.name, 'parcial.zip')
        baixando = download.Download('file:///' + origem.replace('\\', '/'), destino,
                                     tamanho_esperado=os.path.getsize(origem) + 10)
        baixando.iniciar()
        self.assertTrue(baixando.aguardar(5.0))
        self.assertIn('tamanho divergente', baixando.erro)
        self.assertFalse(os.path.exists(destino))

    def test_cancelar_interrompe_e_apaga(self):
        origem = montar_zip(os.path.join(self.tmp.name, 'origem3.zip'))
        destino = os.path.join(self.tmp.name, 'cancelado.zip')
        baixando = download.Download('file:///' + origem.replace('\\', '/'), destino)
        baixando.iniciar()
        baixando.aguardar(5.0)
        baixando.parar()
        self.assertTrue(baixando.cancelado)
        self.assertFalse(os.path.exists(destino))
