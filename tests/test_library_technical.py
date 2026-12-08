"""Itens técnicos da galeria (categoria "Técnico"): 36 obstáculos, nomes em português e símbolos 2D."""

import re
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from caffmob_draw.library_panel import categories_core as cc
from caffmob_draw.library_panel import models_core, technical_core

ROOT = Path(__file__).resolve().parents[1]
BOX = (0.0, 0.0, 100.0, 100.0)


def _tipos_hb_props():
    """Os 36 tipos de `hb_props_obstacles.py` (lido como texto: o módulo importa `bpy`)."""
    text = (ROOT / "caffmob_draw" / "hb_props_obstacles.py").read_text(encoding='utf-8')
    ids = re.findall(r"\('([A-Z][A-Z0-9_]+)',", text)
    return [i for i in ids if not i.startswith('HEADER_')]


class TechnicalTest(unittest.TestCase):
    def test_categoria_tecnico_depois_de_autorais(self):
        sidebar = [c.name for c in cc.sidebar_categories([])]
        self.assertEqual(sidebar[:5], ["Armários", "Portas", "Janelas", "Armários autorais", "Técnico"])
        tecnico = [c for c in cc.sidebar_categories([]) if c.name == "Técnico"][0]
        self.assertTrue(tecnico.fixed)

    def test_36_itens_em_portugues(self):
        self.assertEqual(len(technical_core.TECHNICAL_ITEMS), 36)
        self.assertEqual(len(set(technical_core.types())), 36)
        self.assertEqual(technical_core.types(), _tipos_hb_props())
        entries = technical_core.entries()
        self.assertEqual(len(entries), 36)
        for (tipo, nome), entry in zip(technical_core.TECHNICAL_ITEMS, entries):
            self.assertEqual(entry["id"], "BLK:TECHNICAL:" + tipo)
            self.assertEqual(entry["kind"], 'TECHNICAL')
            self.assertEqual(entry["obstacle_type"], tipo)
            self.assertEqual(entry["name"], nome)
            self.assertTrue(nome and nome[0].isupper(), nome)
            self.assertEqual(entry["thumb_file"], "")

    def test_nomes_da_tarefa(self):
        nomes = dict(technical_core.TECHNICAL_ITEMS)
        self.assertEqual(nomes['OUTLET_STANDARD'], "Tomada simples")
        self.assertEqual(nomes['SWITCH_SINGLE'], "Interruptor simples")
        self.assertEqual(nomes['VENT_WALL'], "Grelha de parede")
        self.assertEqual(nomes['SMOKE_DETECTOR'], "Detector de fumaça")
        self.assertEqual(nomes['COLUMN'], "Coluna")
        self.assertEqual(nomes['BEAM'], "Viga")

    def test_usuario_nao_cria_tecnico(self):
        categories, warnings = cc.parse('{"categories": [{"name": "Técnico", "line": "COZ"}]}')
        self.assertEqual(categories, [])
        self.assertEqual(len(warnings), 1)

    def test_simbolo_2d_para_cada_tipo(self):
        for tipo in technical_core.types():
            shapes = models_core.technical_thumb_shapes(tipo, BOX)
            total = sum(len(shapes[k]) for k in ("rects", "filled", "circles", "dots", "lines"))
            self.assertGreater(total, 0, tipo)
            for x, y, w, h in shapes["rects"] + shapes["filled"]:
                self.assertGreaterEqual(x, BOX[0] - 1e-6, tipo)
                self.assertGreaterEqual(y, BOX[1] - 1e-6, tipo)
                self.assertLessEqual(x + w, BOX[0] + BOX[2] + 1e-6, tipo)
                self.assertLessEqual(y + h, BOX[1] + BOX[3] + 1e-6, tipo)
            for cx, cy, r in shapes["circles"] + shapes["dots"]:
                self.assertGreaterEqual(cx - r, BOX[0] - 1e-6, tipo)
                self.assertLessEqual(cx + r, BOX[0] + BOX[2] + 1e-6, tipo)
                self.assertGreaterEqual(cy - r, BOX[1] - 1e-6, tipo)
                self.assertLessEqual(cy + r, BOX[1] + BOX[3] + 1e-6, tipo)
            for points in shapes["lines"]:
                for px, py in points:
                    self.assertGreaterEqual(px, BOX[0] - 1e-6, tipo)
                    self.assertLessEqual(px, BOX[0] + BOX[2] + 1e-6, tipo)
                    self.assertGreaterEqual(py, BOX[1] - 1e-6, tipo)
                    self.assertLessEqual(py, BOX[1] + BOX[3] + 1e-6, tipo)

    def test_simbolo_desconhecido_tem_reserva(self):
        shapes = models_core.technical_thumb_shapes("TIPO_QUE_NAO_EXISTE", BOX)
        self.assertGreater(len(shapes["rects"]), 0)


if __name__ == "__main__":
    unittest.main()
