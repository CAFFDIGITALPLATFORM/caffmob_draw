"""030, T032: progresso do updater e recusas de instalação, sem `bpy`."""

import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap  # noqa: E402,F401

from caffmob_draw.updater import index, install, progress  # noqa: E402


class ProgressoTest(unittest.TestCase):
    def test_percentual_limita_0_a_100(self):
        self.assertEqual(progress.percentual(50, 200), 25.0)
        self.assertEqual(progress.percentual(500, 200), 100.0)
        self.assertIsNone(progress.percentual(10, 0))
        self.assertEqual(progress.rotulo_percentual(37.4), "37%")
        self.assertEqual(progress.rotulo_percentual(None), "Recebendo…")

    def test_largura_e_indeterminado(self):
        self.assertEqual(progress.largura_preenchida(200, 50), 100.0)
        self.assertEqual(progress.retangulo_barra(10, 20, 200, 14, 25)[2], 50.0)
        x, _, largura, _ = progress.retangulo_indeterminado(10, 20, 200, 14, 0.5)
        self.assertGreaterEqual(x, 10)
        self.assertLessEqual(x + largura, 210)

    def test_instalador_recusa_zip_slip(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as pacote:
            pacote.writestr("../fora.txt", "x")
        self.assertFalse(install.nomes_seguros(["../fora.txt"]))
        self.assertTrue(install.nomes_seguros(["caffmob_draw/__init__.py", "blender_manifest.toml"]))

    def test_versao_maior_nao_atualiza_igual(self):
        self.assertTrue(index.versao_maior("1.40.0", "1.39.0"))
        self.assertFalse(index.versao_maior("1.39.0", "1.39.0"))
        self.assertFalse(index.versao_maior("1.38.0", "1.39.0"))

    def test_fixture_do_indice_cobre_maior_igual_plataforma_e_id(self):
        fixture = json.loads((Path(__file__).parent / "fixtures" / "mobi_index_030.json").read_text(encoding="utf-8"))
        base = fixture["base"]
        cenario = fixture["cenarios"]["maior"]
        item = {**base, **cenario}
        indice = {"version": "v1", "blocklist": [], "data": [item]}
        escolhido, motivo = index.item_do_indice(indice, "linux-x64", "5.2.0", "1.39.0")
        self.assertEqual(escolhido["version"], "1.40.0")
        self.assertEqual(motivo, "")

        igual = {**base, **fixture["cenarios"]["igual"]}
        _, motivo = index.item_do_indice({"version": "v1", "data": [igual]}, "linux-x64", "5.2.0", "1.39.0")
        self.assertIn("mais nova", motivo)

        sem = {**base, **fixture["cenarios"]["sem_plataforma"]}
        _, motivo = index.item_do_indice({"version": "v1", "data": [sem]}, "linux-x64", "5.2.0", "1.39.0")
        self.assertIn("plataforma", motivo)

        outro = {**base, **fixture["cenarios"]["outro_id"]}
        _, motivo = index.item_do_indice({"version": "v1", "data": [outro]}, "linux-x64", "5.2.0", "1.39.0")
        self.assertIn("não está no índice", motivo)

    def test_hash_divergente_e_recusado(self):
        with tempfile.NamedTemporaryFile(delete=False) as arquivo:
            arquivo.write(b"pacote")
            caminho = arquivo.name
        try:
            self.assertIn("sha256", install.conferir_pacote(caminho, hash_esperado="sha256:" + "0" * 64))
        finally:
            Path(caminho).unlink(missing_ok=True)
