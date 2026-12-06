"""Hot-reload da árvore inteira (puro, sem `bpy`): duas passadas, sem abortar.

A ordem alfabética faz o importador (`a.py`) recarregar antes da dependência
(`z.py`): sem a segunda passada, `a.VALOR` continuaria com o valor velho.
"""

import os
import shutil
import sys
import tempfile
import unittest

import _bootstrap  # noqa: F401

from caffmob_draw import recarregar


class RecarregarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="recarregar_teste_")
        self.pacote = "pacote_teste_recarregar"
        os.mkdir(os.path.join(self.tmp, self.pacote))
        open(os.path.join(self.tmp, self.pacote, "__init__.py"), "w").close()
        self._escrever("z.py", "VALOR = 1\n")
        self._escrever("a.py", "from pacote_teste_recarregar.z import VALOR\n")
        self._escrever("c.py", "VALOR = 1\n")
        sys.path.insert(0, self.tmp)
        import pacote_teste_recarregar.a  # noqa: F401
        import pacote_teste_recarregar.c  # noqa: F401
        import pacote_teste_recarregar.z  # noqa: F401

    def _escrever(self, nome, texto):
        with open(os.path.join(self.tmp, self.pacote, nome), "w", encoding="utf-8") as arq:
            arq.write(texto)
        shutil.rmtree(os.path.join(self.tmp, self.pacote, "__pycache__"), ignore_errors=True)

    def tearDown(self):
        for nome in [n for n in list(sys.modules) if n.startswith("pacote_teste_recarregar")]:
            del sys.modules[nome]
        sys.path.remove(self.tmp)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_duas_passadas_resolvem_o_from(self):
        self._escrever("z.py", "VALOR = 2\n")
        recarregados, falhas = recarregar.recarregar_submodulos("pacote_teste_recarregar")
        self.assertEqual(falhas, {})
        self.assertEqual(sys.modules["pacote_teste_recarregar.a"].VALOR, 2)

    def test_falha_num_modulo_nao_aborta_o_resto(self):
        self._escrever("c.py", "raise RuntimeError('quebra de propósito')\n")
        recarregados, falhas = recarregar.recarregar_submodulos("pacote_teste_recarregar")
        self.assertIn("pacote_teste_recarregar.c", falhas)
        self.assertIn("pacote_teste_recarregar.a", recarregados)
        self.assertIn("pacote_teste_recarregar.z", recarregados)

    def test_so_toca_o_pacote(self):
        antes = set(sys.modules)
        recarregar.recarregar_submodulos("pacote_teste_recarregar")
        self.assertEqual(set(sys.modules) - antes, set())
