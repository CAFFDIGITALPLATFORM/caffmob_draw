"""Ensaios puros do submenu "Converter em" e do assistente de conversão (029).

Duas coisas quebraram o fluxo na sessão real e que só um teste sem Blender pega barato:

1. o submenu perguntava o `poll` dos operadores enquanto era desenhado, e dentro do popup do menu de contexto não há
   área (`context.area is None`) — o item "Armário" sumia e o usuário só via "Gaveteiro";
2. o `poll` do assistente exigia área `VIEW_3D`, o mesmo defeito por outro ângulo.

Aqui o `bpy` e os módulos pesados entram como dublês, então o desenho do menu e a máquina de passos do assistente
rodam sem Blender: é o teste da listagem, não da pintura na tela.
"""

import importlib
import sys
import types
import unittest

import _bootstrap  # noqa: F401  (registra caffmob_draw e os subpacotes vazios)


def _dublar(nome, **atributos):
    modulo = types.ModuleType(nome)
    for chave, valor in atributos.items():
        setattr(modulo, chave, valor)
    sys.modules[nome] = modulo
    return modulo


# Nomes que este ensaio substitui no `sys.modules` só enquanto importa os módulos sob teste. Sem a devolução, os
# dublês vazavam para o resto da suíte (imports de `i18n`, `selection` e `canvas2d` quebravam em OTHERs testes).
_DUBLADOS = ('bpy', 'bpy_extras', 'caffmob_draw.data.i18n', 'caffmob_draw.ui.sidebar_vocab',
             'caffmob_draw.selection.classify', 'caffmob_draw.selection', 'caffmob_draw.canvas2d.draw',
             'caffmob_draw.canvas2d', 'caffmob_draw.hb_gpu_draw', 'caffmob_draw.armario_v2.ponte')


class _Operador:
    @classmethod
    def poll(cls, context):
        return True

    @classmethod
    def poll_message_set(cls, mensagem):          # o dublê do `bpy.types.Operator` aceita e descarta a mensagem
        return None


class _Menu:
    layout = None


_tipos = types.SimpleNamespace(Operator=_Operador, Menu=_Menu)
_bootstrap._stub('caffmob_draw.armario_v2', _bootstrap.PACKAGE / 'armario_v2')

_ANTERIORES = {nome: sys.modules.get(nome) for nome in _DUBLADOS}
_bpy = _dublar('bpy', types=_tipos)
_bpy.props = types.SimpleNamespace()
_dublar('bpy_extras', view3d_utils=types.SimpleNamespace())
_dublar('caffmob_draw.data.i18n', tr=lambda texto, *args, **kwargs: texto)
_dublar('caffmob_draw.ui.sidebar_vocab', draw_action=lambda *args, **kwargs: None)
_dublar('caffmob_draw.selection.classify', MODULE='MODULE', FRONT='FRONT')
_dublar('caffmob_draw.selection', classify=sys.modules['caffmob_draw.selection.classify'])
_dublar('caffmob_draw.canvas2d.draw', begin=lambda: None, rect=lambda *a: None, outline=lambda *a: None,
        text=lambda *a: None, COLORS={'panel': 0, 'border': 0, 'text': 0, 'muted': 0})
_dublar('caffmob_draw.canvas2d', draw=sys.modules['caffmob_draw.canvas2d.draw'])
_dublar('caffmob_draw.hb_gpu_draw', get_visible_window_bounds=lambda area: (0, 800, 0, 600))
_dublar('caffmob_draw.armario_v2.ponte', PROP_PAPEL='btm_papel_conversao')

CONTEXTO_MENU = importlib.import_module('caffmob_draw.ui.context_menu')
WIZARD = importlib.import_module('caffmob_draw.armario_v2.wizard')

# Devolve o `sys.modules`: os módulos sob teste já guardaram os dublês nos próprios nomes, então seguem funcionando.
for _nome, _modulo in _ANTERIORES.items():
    if _modulo is None:
        sys.modules.pop(_nome, None)
    else:
        sys.modules[_nome] = _modulo

OPERADORES = ('CAFFMOB_OT_convert_to_drawer', 'CAFFMOB_OT_armario_v2_converter_assistente',
              'CAFFMOB_OT_geometry_from_object', 'CAFFMOB_OT_armario_v2_gerar_do_modulo')


class LayoutDeMentira:
    """Guarda o que o desenho do menu pediu, no lugar do `UILayout` do Blender."""

    def __init__(self):
        self.itens = []

    def operator(self, idname, **kwargs):
        self.itens.append((idname, kwargs.get('text', '')))

    def separator(self):
        self.itens.append(('---', ''))

    def menu(self, idname, **kwargs):                # pragma: no cover - o submenu não abre outro menu
        self.itens.append((idname, kwargs.get('text', '')))


def _desenhar_menu():
    layout = LayoutDeMentira()
    menu = CONTEXTO_MENU.BTM_MT_ConvertToMenu.__new__(CONTEXTO_MENU.BTM_MT_ConvertToMenu)
    menu.layout = layout
    # Mesmo contexto do popup do botão direito: sem área, sem região, sem espaço.
    CONTEXTO_MENU.BTM_MT_ConvertToMenu.draw(menu, types.SimpleNamespace(area=None, region=None, space_data=None))
    return layout.itens


class ListagemDoSubmenu(unittest.TestCase):
    def setUp(self):
        for nome in OPERADORES:
            setattr(_tipos, nome, object())

    def tearDown(self):
        for nome in OPERADORES:
            if hasattr(_tipos, nome):
                delattr(_tipos, nome)

    def test_lista_as_tres_conversoes_sem_area_de_contexto(self):
        ids = [idname for idname, _texto in _desenhar_menu() if idname != '---']
        self.assertEqual(ids[:3], ['caffmob.convert_to_drawer', 'caffmob.armario_v2_converter_assistente',
                                   'caffmob.geometry_from_object'])

    def test_rotulos_do_submenu(self):
        rotulos = [texto for _idname, texto in _desenhar_menu()]
        self.assertIn('Gaveteiro', rotulos)
        self.assertIn('Armário (passo a passo)', rotulos)
        self.assertIn('Chapa MDF', rotulos)

    def test_conversao_nao_registrada_nao_aparece(self):
        delattr(_tipos, 'CAFFMOB_OT_geometry_from_object')
        ids = [idname for idname, _texto in _desenhar_menu() if idname != '---']
        self.assertNotIn('caffmob.geometry_from_object', ids)
        self.assertIn('caffmob.armario_v2_converter_assistente', ids)


class AssistenteDeConversao(unittest.TestCase):
    def setUp(self):
        WIZARD._state[0] = None

    def tearDown(self):
        WIZARD._state[0] = None

    def test_poll_aceita_contexto_de_popup_sem_area(self):
        self.assertTrue(WIZARD.BTM_OT_ArmarioV2ConverterAssistente.poll(types.SimpleNamespace(mode='OBJECT',
                                                                                            area=None)))
        self.assertFalse(WIZARD.BTM_OT_ArmarioV2ConverterAssistente.poll(types.SimpleNamespace(mode='EDIT_MESH',
                                                                                             area=None)))

    def test_area_de_vista_encontrada_pela_tela(self):
        vista = types.SimpleNamespace(type='VIEW_3D')
        outra = types.SimpleNamespace(type='OUTLINER')
        janela = types.SimpleNamespace(screen=types.SimpleNamespace(areas=[outra, vista]))
        contexto = types.SimpleNamespace(area=None, window=janela)
        self.assertIs(WIZARD._area_de_vista(contexto), vista)

    def test_area_de_vista_prefere_a_do_evento(self):
        propria = types.SimpleNamespace(type='VIEW_3D')
        janela = types.SimpleNamespace(screen=types.SimpleNamespace(areas=[types.SimpleNamespace(type='VIEW_3D')]))
        contexto = types.SimpleNamespace(area=propria, window=janela)
        self.assertIs(WIZARD._area_de_vista(contexto), propria)

    def test_papeis_na_ordem_do_assistente(self):
        WIZARD._state[0] = {'passo': 0, 'marcadas': [], 'marcadas_papeis': set()}
        vistos = []
        for passo in range(len(WIZARD.PAPEIS)):
            WIZARD._state[0]['passo'] = passo
            vistos.append(WIZARD.papel_da_vez())
        self.assertEqual(vistos, ['lateral_esq', 'lateral_dir', 'base_inf', 'base_sup', 'fundo', 'porta'])
        WIZARD._state[0]['passo'] = len(WIZARD.PAPEIS)
        self.assertIsNone(WIZARD.papel_da_vez())

    def test_marcadas_reflete_estado(self):
        self.assertEqual(WIZARD.marcadas(), [])
        WIZARD._state[0] = {'passo': 1, 'marcadas': ['Lateral esquerda'], 'marcadas_papeis': {'lateral_esq'}}
        self.assertEqual(WIZARD.marcadas(), ['Lateral esquerda'])

    def test_enter_sem_peca_marcada_nao_converte(self):
        operador = WIZARD.BTM_OT_ArmarioV2ConverterAssistente()
        relatos = []
        operador.report = lambda tipo, texto: relatos.append((tipo, texto))
        WIZARD._state[0] = {'passo': 0, 'marcadas': [], 'marcadas_papeis': set()}
        resultado = operador._converter(types.SimpleNamespace(area=None))
        self.assertEqual(resultado, {'RUNNING_MODAL'})
        self.assertTrue(relatos and relatos[0][0] == {'WARNING'})
        self.assertIsNotNone(WIZARD._state[0])


if __name__ == '__main__':
    unittest.main()
