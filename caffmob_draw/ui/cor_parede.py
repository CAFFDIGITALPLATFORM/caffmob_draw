"""Material padrão da parede (branco/creme) e do piso/teto (frente 2).

A parede nasce sem material (`wall_material` é None e o nó da parede recebe nada): em Sólido ela mostra
o cinza padrão do Blender, e em Textura/Material Preview continua sem cor própria. Aqui a parede ganha
o material gerenciado "CAFFMob Parede" na cor escolhida (`Scene.btm_cor_parede`), aplicado pelos seis
sockets do nó (`customize/adapters/common.py::SURFACE_SOCKETS`) através do `wall_material` da cena — o
mesmo caminho do seletor "Wall Material" do painel. O piso e o teto nascem sem material também e ganham
o "CAFFMob Piso" nos slots da malha (os dois já têm UVMap planar; sem material não há nada para o
`color_type` TEXTURE mostrar). Material próprio do usuário (outro `wall_material`) nunca é substituído,
salvo quando a opção branco/creme muda.
"""

import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore

from . import cor_parede_core as core


def _material(nome, cor_linear):
    """Material gerenciado com a cor; criado uma vez e atualizado quando a opção muda."""
    material = bpy.data.materials.get(nome)
    if material is None:
        material = bpy.data.materials.new(nome)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF') if material.node_tree else None
    if bsdf is not None:
        bsdf.inputs['Base Color'].default_value = (*cor_linear, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.9
    material.diffuse_color = (*cor_linear, 1.0)
    return material


def material_parede(opcao):
    """Material gerenciado da parede na cor da opção (cria ou atualiza no lugar)."""
    return _material(core.NOME_MATERIAL_PAREDE, core.cor_linear(opcao))


def material_piso():
    """Material gerenciado do piso e do teto (cria ou atualiza no lugar)."""
    return _material(core.NOME_MATERIAL_PISO, core.cor_piso_linear())


def aplicar_parede(context, scene=None, forcar=False):
    """Material gerenciado na cor escolhida para todas as paredes.

    Devolve False quando a cena já tem um material de parede próprio (e `forcar` é False) ou quando
    não há paredes; True quando o material gerenciado está aplicado (ou já estava).
    """
    scene = scene or context.scene
    hb = getattr(scene, 'home_builder', None)
    if hb is None or not any(obj.get('IS_WALL_BP') for obj in scene.objects):
        return False
    atual = hb.wall_material
    if atual is not None and atual.name != core.NOME_MATERIAL_PAREDE and not forcar:
        return False
    material = material_parede(scene.btm_cor_parede)
    if atual is not material:
        hb.wall_material = material  # dispara update_wall_material: empurra para as paredes
    return True


def aplicar_piso(obj):
    """Material gerenciado no piso/teto dado (malha sem material). False quando já tem material."""
    if obj is None or obj.type != 'MESH' or obj.data.materials:
        return False
    obj.data.materials.append(material_piso())
    return True


def aplicar_piso_teto(scene):
    """Material gerenciado nos pisos e tetos sem material. Devolve quantos receberam."""
    feitos = 0
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        if not (obj.get('IS_FLOOR_BP') or obj.get('IS_CEILING_BP')):
            continue
        if aplicar_piso(obj):
            feitos += 1
    return feitos


def _update_cor_parede(self, context):
    """Cor da parede trocada no painel: o material gerenciado muda de cor no lugar."""
    aplicar_parede(context, self, forcar=True)


@persistent
def _on_load(_dummy):
    """Abrir o arquivo: parede e piso/teto sem material ganham os gerenciados na cor escolhida."""
    scene = bpy.context.scene
    if scene is None or not hasattr(scene, 'btm_cor_parede'):
        return
    aplicar_parede(bpy.context, scene)
    aplicar_piso_teto(scene)


def register():
    bpy.types.Scene.btm_cor_parede = bpy.props.EnumProperty(
        name="Cor da parede",
        description="Cor do material da parede: branco ou creme pálido do vídeo de referência",
        items=list(core.OPCOES),
        default='BRANCO',
        update=_update_cor_parede,
    )
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    if hasattr(bpy.types.Scene, 'btm_cor_parede'):
        delattr(bpy.types.Scene, 'btm_cor_parede')
