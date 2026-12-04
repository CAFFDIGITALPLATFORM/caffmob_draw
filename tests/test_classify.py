"""Testes do classificador de tipo de objeto (T013): `caffmob_draw/selection/classify.py`."""

import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.selection import classify as c


class Obj(dict):
    """Objeto simulado: idprops via dict, `name`, `parent` e `btm_plane` opcional."""

    def __init__(self, name, parent=None, kind=None, **props):
        super().__init__(props)
        self.name = name
        self.parent = parent
        if kind:
            self.btm_plane = type('Plane', (), {'object_kind': kind})()


wall = Obj("Parede", IS_WALL_BP=True)
balcao = Obj("Balcao", wall, IS_FRAMELESS_CABINET_CAGE=True)
vao = Obj("Doors", balcao, IS_FRAMELESS_OPENING_CAGE=True)
porta = Obj("Left Door", vao, IS_DOOR_FRONT=True)
puxador = Obj("Pull", porta)
prateleira = Obj("Shelf", vao)
pivot = Obj("Front Pivot", Obj("Opening", Obj("FF", wall, IS_FACE_FRAME_CABINET_CAGE=True)), hb_part_role='FRONT_PIVOT')
janela = Obj("Janela", wall, IS_WINDOW_BP=True)
vidro = Obj("Vidro", janela)
rapido = Obj("BTM_Cabinet", kind='MODULE')
rapido_porta = Obj("Painel qualquer", rapido, hb_part_role='DOOR', btm_front_hinge='L')     # 067: papel gravado
so_nome = Obj("BTM_Cabinet_Door_L", rapido)                                               # 067: só o sufixo
cota = Obj("Dimension", balcao, IS_2D_ANNOTATION=True)


class ClassifyTest(unittest.TestCase):
    def check(self, obj, kind, root, library):
        info = c.classify(obj)
        self.assertEqual((info.kind, info.root.name, info.library), (kind, root, library))

    def test_precedencia(self):
        self.check(porta, c.FRONT, "Balcao", 'FRAMELESS')
        self.check(puxador, c.FRONT, "Balcao", 'FRAMELESS')         # filho da frente conta como a frente
        self.check(prateleira, c.PART, "Balcao", 'FRAMELESS')
        self.check(balcao, c.MODULE, "Balcao", 'FRAMELESS')         # módulo antes da parede
        self.check(pivot, c.FRONT, "FF", 'FACE_FRAME')
        self.check(wall, c.WALL, "Parede", 'HB')
        self.check(vidro, c.WINDOW, "Janela", 'HB')
        self.check(rapido_porta, c.FRONT, "BTM_Cabinet", 'BTM')
        self.check(so_nome, c.PART, "BTM_Cabinet", 'BTM')        # 067 RF-102: o sufixo do nome não faz frente
        self.check(cota, c.ANNOTATION, "Dimension", 'HB')

    def test_cortador_resolve_para_a_abertura(self):
        """O cortador de parede (`Corte_<uid>`) é a abertura que ele corta (bug da Porta da sala)."""
        janela2 = Obj("Janela 2", wall, IS_WINDOW_BP=True)
        cortador = Obj("Corte_abc", IS_WALL_CUTTER=True, btm_opening='Janela 2')
        objetos = {'Janela 2': janela2, 'Corte_abc': cortador}
        self.assertIs(c.opening_of_cutter(cortador, objetos), janela2)
        self.assertIsNone(c.opening_of_cutter(Obj("Corte_orfao", IS_WALL_CUTTER=True, btm_opening='Sumida'),
                                               objetos))
        self.assertIsNone(c.opening_of_cutter(Obj("Corte_sem_nome", IS_WALL_CUTTER=True), objetos))
        self.assertIsNone(c.opening_of_cutter(Obj("Solto")))
        self.assertIsNone(c.opening_of_cutter(Obj("Corte_eu", IS_WALL_CUTTER=True, btm_opening='Corte_eu'),
                                              objetos))
        # Sem o mapa, a busca usa bpy.data.objects: sem bpy, devolve None sem explodir.
        self.assertIsNone(c.opening_of_cutter(cortador))

    def test_cortador_e_simbolo_classificam_como_a_abertura(self):
        """O cortador e o símbolo da janela classificam como a janela (não como objeto solto / anotação)."""
        import sys
        import types
        janela2 = Obj("Janela 2", wall, IS_WINDOW_BP=True)
        cortador = Obj("Corte_abc", IS_WALL_CUTTER=True, btm_opening='Janela 2')
        simbolo = Obj("Door Swing", janela2, IS_2D_ANNOTATION=True)
        fake_bpy = types.SimpleNamespace(data=types.SimpleNamespace(objects={'Janela 2': janela2}))
        anterior = sys.modules.get('bpy')
        sys.modules['bpy'] = fake_bpy
        try:
            self.check(cortador, c.WINDOW, "Janela 2", 'HB')
            self.check(simbolo, c.WINDOW, "Janela 2", 'HB')
        finally:
            if anterior is None:
                del sys.modules['bpy']
            else:
                sys.modules['bpy'] = anterior
        self.check(cota, c.ANNOTATION, "Dimension", 'HB')      # a cota solta continua sendo anotação

    def test_mover_sobre(self):
        self.assertIs(c.movable_root(puxador), balcao)
        self.assertIsNone(c.movable_root(wall))
        self.assertIs(c.reference_root(wall), wall)
        self.assertIsNone(c.movable_root(janela))
        self.assertIsNone(c.classify(None))
        self.assertEqual(c.classify(Obj("Solto")).kind, c.OTHER)

    def test_objeto_solto_no_mover_sobre(self):
        """BUG-20261022-7KFP: o objeto solto com corpo move a si mesmo e serve de referência; o sem corpo, não."""
        torneira = Obj("Torneira")
        torneira.type = 'MESH'
        self.assertIs(c.movable_root(torneira), torneira)
        self.assertIs(c.reference_root(torneira), torneira)
        self.assertIsNone(c.move_over_denial(torneira))
        camera = Obj("Camera")
        camera.type = 'CAMERA'
        self.assertIsNone(c.movable_root(camera))
        self.assertIsNotNone(c.move_over_denial(camera))
        self.assertIsNotNone(c.move_over_denial(wall))
        self.assertIsNone(c.move_over_denial(puxador))


if __name__ == "__main__":
    unittest.main()
