"""Textura no armário em L (120): o acabamento não via o L + aba TEXTURA no Menu do objeto.

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_120_textura_l.py

Vídeo `.../f6/f6d83268ff371a35759fed529172db41734651bedf4d24071b93debcc910487f.mp4`
(Blender 5.2.0, aéreo em L 650 x 650 x 607.56, A/B 300): aplicar textura dizia sucesso e nada
mudava. Causa, reproduzida na sonda 2026-12-09:

- a raiz do L não é módulo de biblioteca (`classify.module_root` devolve None): `finish.owner_of`
  devolvia a própria peça, `pieces_of(raiz)` era [] e `has_roles(raiz)` era False. O escopo
  Componente só tocava 1 peça (a própria), e o diálogo "Onde deseja aplicar" recusava o armário
  ("Este móvel não tem papéis de acabamento", t≈28-31 do vídeo);
- `finish.piece_role` devolvia EXTERNAL para toda peça do L: o domínio Frentes nunca isolava as
  portas e o Interno nunca casava a prateleira;
- o caminho do acabamento não gravava `btm_armario_parte.material`: a textura voltava ao branco
  na próxima regeneração (o Gerar lê esse campo, D-11).

Correção (`customize/finish.py`): o dono do acabamento é a raiz do L; `pieces_of` devolve as peças
geradas; o papel vem do componente (como no conta-gotas); aplicar grava `parte.material`.
A janela do Menu do objeto ganhou a segunda aba (`ui/menu_contexto.py`): ESTRUTURA (o que mostra
hoje) e TEXTURA (grade do catálogo, busca, escolher, domínios e Aplicar textura).
"""

import shutil
import sys
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2, live as live_mod  # noqa: E402
from caffmob_draw.customize import finish, finish_core as fc  # noqa: E402
from caffmob_draw.object_library import retexture  # noqa: E402
from caffmob_draw.texture_library import catalog as catalog_mod  # noqa: E402
from caffmob_draw.texture_library import downloads as downloads_mod  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402

FALHAS = []
# Textura PBR do pacote (imagem no disco, sem baixar): Concreto aparente.
PBR_ID = 'fb9a2bb1-5a08-510f-9f36-dc0241df0997'
TOL = 0.01


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _pecas(raiz):
    return [o for o in raiz.children_recursive if o.type == 'MESH']


def _com_material(objs, mat):
    return [o for o in objs if o.type == 'MESH' and any(m is mat for m in o.data.materials)]


def _imagem(path, cor=(217, 191, 153), faixa=(170, 135, 90)):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (256, 256), cor)
    ImageDraw.Draw(img).rectangle([0, 0, 256, 40], fill=faixa)
    img.save(path)
    return path


def _material_imagem(path, largura, textura_id, obj):
    return retexture.image_material(path, largura, largura, texture_id=textura_id,
                                    projection=retexture.projection_for(obj))


def main():
    ctx = bpy.context
    env.clean_scene()

    # L do vídeo (650 x 650 x 607.56, A/B 300), com 2 portas e 1 prateleira.
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    ctx.view_layer.update()
    estado = live_mod._estado(ele)
    if estado is not None:
        estado['gerada'] = live_mod.assinatura_spec(ele)
        estado['anterior'] = estado['gerada']
    grupo = ele.caff_l_cabinet
    grupo.largura = 650.0
    grupo.profundidade = 607.56
    grupo.medida_a = 300.0
    grupo.medida_b = 300.0
    grupo.altura = 650.0
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()
    check("L do vídeo gera", gerou)
    pecas = _pecas(ele)
    lateral = next(o for o in pecas if o.name.startswith("Lateral"))
    portas = [o for o in pecas if finish.piece_role(o) == fc.PIECE_FRONT]
    prateleira = next(o for o in pecas if finish.piece_role(o) == fc.PIECE_INTERNAL)

    # (a) O acabamento enxerga o L: dono, peças, papéis. --------------------------------------------
    check("dono do acabamento da peça é a raiz do L",
          finish.owner_of(lateral) is ele, f"{finish.owner_of(lateral)}")
    check("pieces_of(raiz) devolve as 10 peças geradas",
          len(finish.pieces_of(ele)) == 10, f"{len(finish.pieces_of(ele))}")
    check("has_roles(raiz) é True (antes era False e o diálogo recusava o armário)",
          finish.has_roles(ele) is True)
    check("as 2 portas têm papel FRONT", len(portas) == 2, f"{[p.name for p in portas]}")
    check("a prateleira tem papel INTERNAL", prateleira.name == "Prateleira", prateleira.name)
    check("a lateral é frente? não; is_front(porta) é True",
          not finish.is_front(lateral) and finish.is_front(portas[0]))

    # (b) Componente/Externo: 9 das 10 peças (a prateleira fica de fora). ----------------------------
    mat1 = _material_imagem(_imagem("/tmp/tex120_a.png"), 600.0, "SONDA-A", lateral)
    resultado = bpy.ops.caffmob.finish_apply('EXEC_DEFAULT', material=mat1.name,
                                             domains={'EXTERNAL'}, scope='COMPONENT',
                                             object_name=lateral.name)
    com1 = _com_material(pecas, mat1)
    check("finish_apply Componente/Externo termina FINISHED e muda 9 peças (não 1)",
          resultado == {'FINISHED'} and len(com1) == 9, f"{resultado} {len(com1)}")
    check("a prateleira não recebe o Externo", prateleira not in com1)
    check("o slot da lateral é o material da textura",
          lateral.data.materials and lateral.data.materials[0] is mat1)
    check("a escolha fica gravada na peça (parte.material)",
          lateral.btm_armario_parte.material == mat1.name,
          f"{lateral.btm_armario_parte.material!r}")

    # (c) Seleção por componente ligada, só a lateral selecionada: o Componente muda tudo igual. -----
    ctx.scene.btm_component_select = True
    with ctx.temp_override(selected_objects=[lateral], active_object=lateral):
        mat2 = _material_imagem(_imagem("/tmp/tex120_b.png", (150, 120, 90), (90, 70, 50)), 600.0,
                                "SONDA-B", lateral)
        resultado2 = bpy.ops.caffmob.finish_apply('EXEC_DEFAULT', material=mat2.name,
                                                  domains={'EXTERNAL'}, scope='COMPONENT',
                                                  object_name=lateral.name)
    com2 = _com_material(pecas, mat2)
    check("com seleção por componente, Componente/Externo muda as 9 peças (não só a lateral)",
          resultado2 == {'FINISHED'} and len(com2) == 9, f"{resultado2} {len(com2)}")

    # (d) Somente a face (domínio Frentes): só as 2 portas mudam; o resto fica com a textura anterior.
    mat3 = _material_imagem(_imagem("/tmp/tex120_c.png", (90, 140, 90), (50, 90, 50)), 300.0,
                            "SONDA-C", portas[0])
    resultado3 = bpy.ops.caffmob.finish_apply('EXEC_DEFAULT', material=mat3.name,
                                              domains={'FRONTS'}, scope='COMPONENT',
                                              object_name=lateral.name)
    com3 = _com_material(pecas, mat3)
    check("somente Frentes muda só as 2 portas",
          resultado3 == {'FINISHED'} and sorted(o.name for o in com3) == sorted(o.name for o in portas),
          f"{resultado3} {[o.name for o in com3]}")
    check("as laterais continuam com a textura anterior",
          lateral in _com_material(pecas, mat2) and prateleira not in _com_material(pecas, mat2))

    # (e) Rebuild: a textura sobrevive (a escolha está em parte.material). ---------------------------
    ele.caff_l_cabinet.largura = 700.0
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()
    pecas2 = _pecas(ele)
    check("depois do rebuild as 7 peças externas não-portas continuam com a textura",
          len(_com_material(pecas2, mat2)) == 7, f"{len(_com_material(pecas2, mat2))}")
    check("depois do rebuild as 2 portas continuam com a textura das frentes",
          len(_com_material(pecas2, mat3)) == 2, f"{len(_com_material(pecas2, mat3))}")
    # O rebuild remove as peças antigas e cria novas: buscar a lateral de novo (a variável antiga morreu).
    lateral = next(o for o in pecas2 if o.name.startswith("Lateral"))

    # (f) Aba TEXTURA do Menu do objeto. -------------------------------------------------------------
    # (bl_rna.properties não lista as propriedades próprias do operador no 5.2; lê da anotação.)
    anotacao_aba = menu_mod.BTM_OT_MenuContexto.__annotations__.get('aba')
    itens_aba = {item[0] for item in anotacao_aba.keywords['items']} if anotacao_aba is not None else set()
    check("o Menu do objeto tem as abas ESTRUTURA, TEXTURA e VEIO",
          itens_aba == {'ESTRUTURA', 'TEXTURA', 'VEIO'}, f"{itens_aba}")
    achados = menu_mod._texturas('carvalho')
    check("a grade acha o Carvalho Americano na busca 'carvalho'",
          any(e.get('id') == 'arauco/madeiras/trend-carvalho-americano' for e in achados),
          f"{[e.get('id') for e in achados][:5]}")
    check("a grade limita a 24 texturas", len(menu_mod._texturas('')) <= 24, f"{len(menu_mod._texturas(''))}")
    check("a grade vazia sem busca não é vazia", len(menu_mod._texturas('')) > 0)
    # Escolher a textura PBR (imagem já no disco): prepara o rascunho.
    entrada = catalog_mod.item(PBR_ID)
    check("a textura PBR do teste existe no catálogo", entrada is not None)
    shutil.copy(entrada['local_path']['cor'], downloads_mod.cache_path(entrada))
    ctx.window_manager.btm_finish_draft.material = None
    resultado4 = bpy.ops.caffmob.menu_textura_escolher('EXEC_DEFAULT', item_id=PBR_ID)
    rascunho = ctx.window_manager.btm_finish_draft
    check("escolher a textura termina FINISHED e guarda o item",
          resultado4 == {'FINISHED'}
          and ctx.window_manager.btm_menu_textura.item_id == PBR_ID, f"{resultado4}")
    check("escolher a textura prepara o material no rascunho",
          rascunho.material is not None
          and rascunho.material.get(retexture.TEXTURE_ID_PROP) == PBR_ID,
          f"{rascunho.material}")
    # Aplicar pelo rascunho (o botão da aba): Componente/Externo no L inteiro.
    rascunho.domain = {fc.EXTERNAL}
    rascunho.scope = 'COMPONENT'
    with ctx.temp_override(selected_objects=[lateral], active_object=lateral):
        resultado5 = bpy.ops.caffmob.finish_apply_draft('EXEC_DEFAULT')
    check("Aplicar textura pelo rascunho muda as 9 peças externas",
          resultado5 == {'FINISHED'} and len(_com_material(_pecas(ele), rascunho.material)) == 9,
          f"{resultado5}")
    # Atalhos de domínio.
    bpy.ops.caffmob.menu_textura_dominios('EXEC_DEFAULT', modo='FACE')
    check("Somente a face marca só o Externo", set(rascunho.domain) == {fc.EXTERNAL},
          f"{set(rascunho.domain)}")
    bpy.ops.caffmob.menu_textura_dominios('EXEC_DEFAULT', modo='TODA')
    check("Toda a peça marca os quatro domínios",
          set(rascunho.domain) == {fc.INTERNAL, fc.EXTERNAL, fc.FRONTS, fc.EDGE},
          f"{set(rascunho.domain)}")
    # Textura fora do catálogo: recusa sem tocar no rascunho.
    antes = rascunho.material
    resultado6 = bpy.ops.caffmob.menu_textura_escolher('EXEC_DEFAULT', item_id='nao-existe')
    check("escolher textura fora do catálogo é CANCELLED e não troca o rascunho",
          resultado6 == {'CANCELLED'} and rascunho.material is antes, f"{resultado6}")

    print(f"120: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(f"120 FALHOU: {FALHAS}")
    print("120 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
