"""Partição das subcategorias de armários da Biblioteca (teste 112, parte pura).

Roda sem Blender, de tests/:  python3 -m unittest test_112_biblioteca_subcategorias -v

As 6 subcategorias da Biblioteca são as mesmas 6 abas de armários do catálogo da galeria
(excluída, decisão do Leonardo 2026-12-09): cada um dos 94 modelos do library_models.json
cai em exatamente uma subcategoria, pela regra de `subcategorias.subcategoria_de`.
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _bootstrap  # noqa: E402,F401

from caffmob_draw.library_panel import subcategorias  # noqa: E402


class TestSubcategorias(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dados = json.loads((ROOT / "caffmob_draw" / "data" / "library_models.json").read_text(
            encoding="utf-8"))
        # Os 94 armários são os 5 modelos-base + os 89 presets do JSON (127: +2 curvos).
        cls.modelos = [m for m in dados["models"] + dados["presets"] if not m.get("invisivel")]

    def test_94_modelos(self):
        self.assertEqual(len(self.modelos), 94)

    def test_particao_disjunta_e_completa(self):
        visto = {}
        for modelo in self.modelos:
            aba = subcategorias.subcategoria_de(modelo["id"], modelo.get("cabinet_type", "BASE"))
            self.assertIsNotNone(aba, f"{modelo['id']} sem subcategoria")
            visto.setdefault(modelo["id"], []).append(aba)
        duplicados = {m: abas for m, abas in visto.items() if len(abas) > 1}
        self.assertEqual(duplicados, {})
        self.assertEqual(set(visto), {m["id"] for m in self.modelos})

    def test_contagem_por_subcategoria(self):
        contagem = {aba_id: 0 for aba_id, _rotulo in subcategorias.subcategorias_armarios()}
        for modelo in self.modelos:
            aba = subcategorias.subcategoria_de(modelo["id"], modelo.get("cabinet_type", "BASE"))
            contagem[aba] += 1
        self.assertEqual(contagem, {
            "inferiores": 30, "altos": 23, "ilhas": 7,
            "sup_baixos": 12, "sup_medios": 11, "sup_altos": 11,
        })


if __name__ == "__main__":
    unittest.main()
