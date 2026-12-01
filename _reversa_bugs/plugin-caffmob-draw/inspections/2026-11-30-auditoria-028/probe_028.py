"""Sonda headless da rodada 028: janela órfã, vazio controlador, menu Converter e assistente.

Roda sem interface: ``blender --background --factory-startup --python-exit-code 1 --python tests/probe``.
"""

import sys
import types
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from caffmob_draw.armario_v2 import window as win  # noqa: E402
from caffmob_draw.selection import component  # noqa: E402

FALHAS = []
PASSES = []


def check(nome, ok, detalhe=None):
    if ok:
        PASSES.append(nome)
        print("OK   " + nome, flush=True)
    else:
        FALHAS.append((nome, detalhe))
        print("FALHA %s :: %r" % (nome, detalhe), flush=True)


# 1. Sessão órfã (janela fechada pelo sistema) ---------------------------------
class Sessao:
    window_ptr = 123
    area_ptr = 456


win._sessao[0] = Sessao()
win._sessao[0].aberto = True
check("janela_existe nao acredita num area_ptr morto", win.janela_existe() is False)
check("descartar_sessao_morta limpa a sessao orfa", win.descartar_sessao_morta() is True and win.sessao() is None)

win.iniciar_sessao()
win.sessao().area_ptr = bpy.context.area.as_pointer() if bpy.context.area else 999999
check("janela_existe aceita area viva", win.janela_existe() is (bpy.context.area is not None))
win.encerrar_sessao()

# 2. Vazio controlador como componente -----------------------------------------
topo = bpy.data.objects.new("Controlador", None)
bpy.context.scene.collection.objects.link(topo)
peca = bpy.data.objects.new("Peca", bpy.data.meshes.new("Peca"))
bpy.context.scene.collection.objects.link(peca)
peca.parent = topo
check("peca sobe para o Empty controlador", component.component_root(peca) is topo)
check("controlador fica nele mesmo", component.component_root(topo) is topo)

# A normalizacao (quem promove a selecao) usa o mesmo componente: a peca vira o controlador, que fica ativo.
from caffmob_draw.selection import component_select  # noqa: E402


class Gerenciador:
    btm_component_exempt = ""
    windows = []


contexto = types.SimpleNamespace(view_layer=bpy.context.view_layer, selected_objects=[peca],
                                window_manager=Gerenciador(), mode='OBJECT')
peca.select_set(True)
bpy.context.view_layer.objects.active = peca
promovidos = component_select.normalize(contexto, bpy.context.scene)
check("normalize promove a peca para o controlador", promovidos == 1, promovidos)
check("controller fica com a selecao", topo.select_get() and not peca.select_get())
check("controller vira o ativo", bpy.context.view_layer.objects.active is topo)
bpy.data.objects.remove(peca, do_unlink=True)
bpy.data.objects.remove(topo, do_unlink=True)

# 3. Menu Converter em: as tres opcoes -----------------------------------------
from caffmob_draw.ui import context_menu  # noqa: E402


class Layout:
    def __init__(self):
        self.ops = []
        self.seps = 0

    def separator(self):
        self.seps += 1

    def operator(self, idname, **kw):
        self.ops.append(idname)




class MenuFalso:
    layout = None


menu = MenuFalso()
lay = Layout()
menu.layout = lay
# Sem interface nao existe area VIEW_3D: o poll dos operadores daria False para todos. Aqui o que se confere e a
# composicao do submenu, com todos os operadores disponiveis.
_disp_original = context_menu._disponivel
context_menu._disponivel = lambda idname: True
try:
    context_menu.BTM_MT_ConvertToMenu.draw(menu, bpy.context)
except Exception as erro:            # pragma: no cover - só diagnóstico
    check("menu Converter em desenha sem excecao", False, erro)
else:
    check("menu Converter em desenha sem excecao", True)
context_menu._disponivel = _disp_original
check("menu oferece o assistente de armario",
      "caffmob.armario_v2_converter_assistente" in lay.ops, lay.ops)
check("menu oferece Chapa MDF", "caffmob.geometry_from_object" in lay.ops, lay.ops)
check("menu oferece o Gaveteiro", "caffmob.convert_to_drawer" in lay.ops, lay.ops)

# 4. Assistente: estado de papeis ----------------------------------------------
from caffmob_draw.armario_v2 import wizard  # noqa: E402

wizard._state[0] = {"passo": 0, "marcadas": [], "marcadas_papeis": set(), "handler": None}
check("assistente comeca na lateral esquerda", wizard.papel_da_vez() == "lateral_esq")
wizard._state[0]["passo"] = 6
check("assistente termina depois do sexto papel", wizard.papel_da_vez() is None)
wizard._state[0] = None

# 5. Medidas por aresta da medicao de malha ------------------------------------
from caffmob_draw.mesh_measure import draw as mdraw  # noqa: E402


class Parte:
    lo = (0.0, 0.0, 0.0)
    hi = (0.6, 0.4, 0.7)


arestas = mdraw._arestas_da_parte(Parte)
check("tres cotas por parte", len(arestas) == 3, len(arestas))
check("cota de largura em mm", abs(arestas[0][2] - 600.0) < 1e-6, arestas[0][2])
check("cota de profundidade em mm", abs(arestas[2][2] - 400.0) < 1e-6, arestas[2][2])

print("\nRESULTADO %d OK, %d FALHA" % (len(PASSES), len(FALHAS)), flush=True)
if FALHAS:
    sys.exit(1)
