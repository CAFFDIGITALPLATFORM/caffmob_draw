"""Compatibilidade do CAFFMob Draw com o Blender 5.3 (frente B).

Roda em --background nos dois binários:
    blender-5.2 --background --factory-startup --python-exit-code 1 --python tests/blender_053_compat.py
    blender-5.3 --background --factory-startup --python-exit-code 1 --python tests/blender_053_compat.py

Cobre as APIs que mudaram (ou foram anunciadas como depreciadas) no 5.3 e que o
addon usa — o comportamento tem que ser o mesmo no 5.2 e no 5.3, sem subir o
`blender_version_min` nem usar API só do 5.3:

1. `PropertyGroup.name` (nota do 5.3: o nome padrão virou só-leitura): o addon
   grava o nome em coleções de PropertyGroup sem `StringProperty` própria
   (`Calculator`/`Calculator_Prompt`, em `hb_props.py`) e com ela
   (`HBCatalogItem`, em `catalog/props_catalog.py`); a busca por nome tem que
   continuar funcionando.
2. `Material.use_nodes` / `World.use_nodes` (depreciados no 5.3, remoção
   anunciada para o 6.0): a atribuição continua funcionando nos dois.
3. Inputs de Geometry Nodes pela camada `compat` (`mod.properties.inputs`,
   caminho RNA desde o 5.2): ler, escrever e montar o data path.
4. `Event.mouse_prev_x/y` (`compat.trackpad_delta` / `pinch_delta`): o delta
   do gesto continua vindo do evento.
5. `bpy.data.all_ids`: o uso do addon é só por conjunto (ordem não importa),
   então a mudança de ordem do 5.3 não afeta nada.

Nada aqui precisa de janela nem de GPU: os shaders `from_builtin` usados nos
overlays (`UNIFORM_COLOR`, `POLYLINE_UNIFORM_COLOR`) e as primitivas
`TRI_FAN`/`LINE_LOOP` só existem com o módulo `gpu` inicializado, o que não
acontece em --background nem no 5.2 nem no 5.3 — ficam fora desta prova.
"""

import sys
import types
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import caffmob_draw as addon  # noqa: E402

from caffmob_draw import compat  # noqa: E402
from caffmob_draw.catalog import props_catalog  # noqa: E402

VERSAO = bpy.app.version
print(f"blender_053_compat: Blender {bpy.app.version_string}")
assert VERSAO >= (5, 2, 0), f"versão mínima do addon é 5.2.0, achada {VERSAO}"

addon.register()
addon.load_file_post(None)


def _nome_pg_sem_string_propria():
    """Calculator/Prompt usam o `name` embutido do PropertyGroup (hb_props.py)."""
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    props = obj.home_builder
    calc = props.add_calculator("Calc53", None)
    assert calc.name == "Calc53", calc.name
    prompt = calc.add_calculator_prompt("Prompt53")
    assert prompt.name == "Prompt53", prompt.name
    assert props.calculators["Calc53"].name == "Calc53"
    assert props.calculators["Calc53"].prompts["Prompt53"].name == "Prompt53"
    bpy.data.objects.remove(obj, do_unlink=True)
    print("OK   PropertyGroup.name gravável e buscável por nome")


def _nome_pg_com_string_propria():
    """HBCatalogItem define o próprio `name` (catalog/props_catalog.py)."""
    props_catalog.register()
    props_catalog.sync_catalog(bpy.context.scene)
    itens = bpy.context.scene.hb_catalog.items
    assert len(itens) > 0, "catálogo vazio após o sync"
    assert all(item.name for item in itens), "item de catálogo sem nome"
    print(f"OK   catálogo sincronizado ({len(itens)} itens, todos com nome)")


def _use_nodes():
    """Material/World.use_nodes depreciado no 5.3, mas funcional nos dois."""
    mat = bpy.data.materials.new("Compat53Mat")
    mat.use_nodes = True
    assert mat.node_tree is not None, "material sem node tree após use_nodes=True"
    assert mat.node_tree.nodes.get("Principled BSDF") is not None
    world = bpy.data.worlds.new("Compat53World")
    world.use_nodes = True
    assert world.node_tree is not None, "world sem node tree após use_nodes=True"
    print("OK   Material/World.use_nodes = True com node tree")


def _entradas_geometry_nodes():
    """Leitura/escrita de input de Geometry Nodes pela camada compat."""
    grupo = bpy.data.node_groups.new("Compat53GN", "GeometryNodeTree")
    grupo.interface.new_socket(name="Largura", in_out="INPUT", socket_type="NodeSocketFloat")
    grupo.interface.new_socket(name="Altura", in_out="INPUT", socket_type="NodeSocketFloat")
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    mod = obj.modifiers.new("Compat53", "NODES")
    mod.node_group = grupo
    compat.set_gn_input(mod, "Largura", 1.5)
    assert compat.get_gn_input(mod, "Largura") == 1.5, compat.get_gn_input(mod, "Largura")
    assert compat.try_get_gn_input(mod, "Inexistente", "padrao") == "padrao"
    caminho = compat.gn_input_data_path(mod, "Altura")
    assert "properties.inputs" in caminho, caminho
    assert compat.get_gn_input_by_id(mod, compat.get_input_identifier(grupo, "Altura")) is not None
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.node_groups.remove(grupo)
    print("OK   inputs de Geometry Nodes via compat (ler/escrever/data path)")


def _delta_trackpad():
    """Delta do gesto vem de mouse_prev_x/y (compat.trackpad_delta)."""
    evento = types.SimpleNamespace(mouse_x=100, mouse_y=50, mouse_prev_x=90, mouse_prev_y=45)
    assert compat.trackpad_delta(evento) == (10, 5), compat.trackpad_delta(evento)
    assert compat.pinch_delta(evento) == -15, compat.pinch_delta(evento)
    print("OK   trackpad_delta/pinch_delta a partir de mouse_prev_x/y")


def _all_ids_conjunto():
    """O addon só usa bpy.data.all_ids como conjunto (ordem do 5.3 não importa)."""
    antes = set(bpy.data.all_ids)
    bpy.data.materials.new("Compat53Temp")
    depois = set(bpy.data.all_ids)
    assert len(depois - antes) == 1, "all_ids não refletiu o material novo"
    print("OK   bpy.data.all_ids como conjunto")


_nome_pg_sem_string_propria()
_nome_pg_com_string_propria()
_use_nodes()
_entradas_geometry_nodes()
_delta_trackpad()
_all_ids_conjunto()

addon.unregister()
addon.register()
print("blender_053_compat: OK")
