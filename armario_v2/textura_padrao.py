"""Textura padrão MDF na cena: imagem empacotada e nó no material da chapa (024, T005; RN-01, D-01).

A imagem nasce dos bytes de `mdf_core.gerar` e é **empacotada** (`pack()`), então sobrevive ao salvar e reabrir sem
arquivo externo nem download — a feature continua offline. O `Mapping` usa `1 / TAMANHO_M` porque o UV da chapa já
está em metros (1 unidade de UV = 1 m): a textura cobre 0,6 m × 0,6 m e repete a partir daí.

Dois tons, um conjunto de nós para cada: o **branco** (padrão dos armários, RF-17) e o bege claro do MDF. O nome dos
nós inclui o tom para os dois conviverem no mesmo arquivo sem um sobrescrever o outro.

Só o material da chapa recebe a imagem; vidro e alumínio continuam como estavam (`build.materiais`).
"""

from ..texture_library.uv_core import LAYER_UV
from . import mdf_core

TAMANHO_M = 0.6                 # lado real que a textura cobre na peça
PADRAO = 'BRANCO'               # acabamento padrão dos armários: branco

# Um conjunto de nomes e um tom por acabamento.
TONS = {
    'BRANCO': {'imagem': "CAFFMob MDF branco", 'no': "MDF branco", 'mapeamento': "MDF branco (metros)",
               'uv': "MDF branco (UV)", 'base': mdf_core.BASE_BRANCO},
    'CLARO': {'imagem': "CAFFMob MDF claro", 'no': "MDF claro", 'mapeamento': "MDF claro (metros)",
              'uv': "MDF claro (UV)", 'base': mdf_core.BASE},
}


def tons():
    """Nomes de acabamento que têm textura própria (`BRANCO` e `CLARO`)."""
    return tuple(TONS)


def _ton(acabamento):
    return TONS.get(str(acabamento or PADRAO).upper(), TONS[PADRAO])


def imagem(acabamento=PADRAO):
    """`bpy.data.images` empacotada da textura do acabamento, criada uma vez por arquivo."""
    import bpy  # type: ignore

    dados_do_tom = _ton(acabamento)
    existente = bpy.data.images.get(dados_do_tom['imagem'])
    if existente is not None:
        if existente.packed_file is None:
            existente.pack()
        return existente
    dados = mdf_core.gerar(base=dados_do_tom['base'])
    nova = bpy.data.images.new(dados_do_tom['imagem'], width=mdf_core.TAMANHO, height=mdf_core.TAMANHO, alpha=True)
    nova.pixels.foreach_set([valor / 255.0 for valor in dados])
    nova.pack()
    return nova


def aplicar(material, acabamento=PADRAO):
    """Liga a textura do acabamento ao Base Color do material da chapa, com o mapa em metros."""
    if material is None or not material.use_nodes or material.node_tree is None:
        return material
    dados_do_tom = _ton(acabamento)
    arvore = material.node_tree
    bsdf = next((no for no in arvore.nodes if no.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return material
    textura = arvore.nodes.get(dados_do_tom['no'])
    if textura is None:
        textura = arvore.nodes.new('ShaderNodeTexImage')
        textura.name = dados_do_tom['no']
        textura.label = dados_do_tom['imagem']
    textura.image = imagem(acabamento)
    textura.location = (-460.0, 240.0)
    mapeamento = arvore.nodes.get(dados_do_tom['mapeamento'])
    if mapeamento is None:
        mapeamento = arvore.nodes.new('ShaderNodeMapping')
        mapeamento.name = dados_do_tom['mapeamento']
    mapeamento.inputs['Scale'].default_value = (1.0 / TAMANHO_M, 1.0 / TAMANHO_M, 1.0)
    mapeamento.location = (-650.0, 200.0)
    coordenada = arvore.nodes.get(dados_do_tom['uv'])
    if coordenada is None:
        coordenada = arvore.nodes.new('ShaderNodeUVMap')
        coordenada.name = dados_do_tom['uv']
        coordenada.uv_map = LAYER_UV
    coordenada.location = (-840.0, 200.0)
    arvore.links.new(coordenada.outputs['UV'], mapeamento.inputs['Vector'])
    arvore.links.new(mapeamento.outputs['Vector'], textura.inputs['Vector'])
    arvore.links.new(textura.outputs['Color'], bsdf.inputs['Base Color'])
    return material
