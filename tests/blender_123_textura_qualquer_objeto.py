"""Aplicar textura em qualquer objeto (123, item 5, 2026-12-09 15:54 -03).

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_123_textura_qualquer_objeto.py

Vídeo `.../a7/a71866de34057cd4b788a20e4d1efe6fa4287ca5299c7657f75b7813a97dddb9.mp4`
(~20 s): ao selecionar um objeto sem papéis de acabamento e tentar aplicar textura, o sistema
recusava com "Esta chapa não tem papéis de acabamento, classifique as peças...".

Correção (`customize/finish.py`, `customize/ops_finish.py`, `ui/menu_contexto.py`):
- em vez de recusar, o sistema pergunta "Deseja inserir papéis de acabamento? SIM / NÃO" e,
  com o SIM, cria os papéis na hora (a peça vira aparente, EXTERNAL) e aplica direto do editor;
- INTERNO / EXTERNO / PORTAS só aparecem no objeto com estrutura de papéis (armário, balcão ou
  outro objeto do addon com domínios); nos demais, só "Peça selecionada" — aplicar na peça
  inteira selecionada, sem papéis.
- UV Map por padrão (16:21/16:22): a malha sem layer de UV ganha o UV em metros ao receber a
  textura, e o material nasce em UV + Flat (não em caixa).

O diálogo em si (`invoke_props_dialog`) não abre em `--background`: a pergunta é provada pela
decisão (`precisa_perguntar_papeis`) e pelos dois caminhos do `execute` (com e sem o SIM).
"""

import sys
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.customize import finish, ops_finish  # noqa: E402
from caffmob_draw.object_library import retexture  # noqa: E402
from caffmob_draw.texture_library import pick  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _material(nome):
    mat = bpy.data.materials.new(nome)
    mat.use_nodes = True
    return mat


def main():
    ctx = bpy.context
    env.clean_scene()

    # (a) O plano solto não tem papéis: aplicar precisa perguntar, não recusar. -------------------
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0))
    plano = ctx.view_layer.objects.active
    plano.name = "PlanoSolto"
    check("o dono do plano solto é ele mesmo", finish.owner_of(plano) is plano, "")
    check("o plano solto não tem papéis", finish.has_roles(plano) is False, "")
    check("aplicar no plano solto precisa perguntar",
          ops_finish.precisa_perguntar_papeis(plano) is True, "")
    check("o plano solto não tem estrutura de papéis",
          finish.tem_estrutura_papeis(plano) is False, "")

    # (b) SIM: cria os papéis na hora e aplica direto. ---------------------------------------------
    mat = _material("TexturaTeste")
    resultado = bpy.ops.caffmob.finish_apply('EXEC_DEFAULT', material=mat.name,
                                             domains={'EXTERNAL'}, scope='PART',
                                             object_name=plano.name, inserir_papeis=True)
    check("com o SIM, aplicar no plano solto termina FINISHED", resultado == {'FINISHED'},
          f"{resultado}")
    check("a textura foi aplicada no plano", any(m is mat for m in plano.data.materials),
          f"{list(plano.data.materials)}")
    check("o plano ganhou papéis", finish.has_roles(plano) is True, "")
    check("o papel inserido é EXTERNAL (peça aparente)",
          finish.piece_role(plano) == 'EXTERNAL', f"{finish.piece_role(plano)}")
    check("o conta-gotas vê o domínio Externo no plano",
          pick.dominios_do_objeto(plano) == ('EXTERNAL',), f"{pick.dominios_do_objeto(plano)}")
    check("depois do SIM, aplicar não precisa mais perguntar",
          ops_finish.precisa_perguntar_papeis(plano) is False, "")

    # (c) NÃO (sem o SIM): não aplica e não cria papéis. --------------------------------------------
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(2.0, 0.0, 0.0))
    plano2 = ctx.view_layer.objects.active
    plano2.name = "PlanoSolto2"
    mat2 = _material("TexturaTeste2")
    resultado = bpy.ops.caffmob.finish_apply('EXEC_DEFAULT', material=mat2.name,
                                             domains={'EXTERNAL'}, scope='PART',
                                             object_name=plano2.name)
    check("sem o SIM, aplicar no plano sem papéis é CANCELLED", resultado == {'CANCELLED'},
          f"{resultado}")
    check("sem o SIM, a textura não entra", not any(m is mat2 for m in plano2.data.materials), "")
    check("sem o SIM, o plano continua sem papéis", finish.has_roles(plano2) is False, "")

    # (d) Inserir papéis é idempotente e não mexe no já classificado. ------------------------------
    check("inserir papéis no plano sem papéis cria 1 papel",
          finish.inserir_papeis_unicos(plano2) == 1, "")
    check("inserir de novo não cria nada", finish.inserir_papeis_unicos(plano2) == 0, "")
    check("o plano2 ficou EXTERNAL", plano2.btm_part.finish_role == 'EXTERNAL',
          f"{plano2.btm_part.finish_role}")

    # (e) No armário, INTERNO/EXTERNO/PORTAS aparecem; no objeto qualquer, só Peça selecionada. ----
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950')
    ctx.view_layer.update()
    check("L gera na cena", gerou, "")
    check("o L tem estrutura de papéis", finish.tem_estrutura_papeis(ele) is True, "")
    check("aplicar no L não precisa perguntar", ops_finish.precisa_perguntar_papeis(ele) is False,
          "")
    info = menu_mod.conteudo_menu(ele)
    check("o menu do L abre", info is not None and info['tipo'] == 'L', f"{info}")

    # (f) Malha sem layer de UV ganha o UV em metros ao receber textura (16:21/16:22). -------------
    import bmesh
    from PIL import Image

    listras = Image.new("RGB", (64, 64))
    px = listras.load()
    for y in range(64):
        for x in range(64):
            px[x, y] = (220, 190, 150) if (x // 8) % 2 == 0 else (60, 40, 20)
    listras.save("/tmp/tex123_listras.png")
    malha = bpy.data.meshes.new("CaixaSemUV")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(malha)
    bm.free()
    caixa = bpy.data.objects.new("CaixaSemUV", malha)
    ctx.scene.collection.objects.link(caixa)
    ctx.view_layer.update()
    check("a caixa criada sem UV não tem layer", not malha.uv_layers, "")
    projecao = retexture.projection_for(caixa)
    check("a projeção da caixa sem UV é UV (não caixa)", projecao == 'UV', f"{projecao}")
    check("a caixa ganhou o layer UVMap", 'UVMap' in malha.uv_layers, "")
    mat3 = retexture.image_material("/tmp/tex123_listras.png", 600.0, 600.0,
                                    texture_id="SONDA-123-UV", projection=projecao)
    cor3 = next(lk.from_node for lk in mat3.node_tree.links
                if lk.to_node.type == 'BSDF_PRINCIPLED' and lk.to_socket.name == 'Base Color')
    check("o material da caixa sem UV usa projeção Flat",
          cor3.type == 'TEX_IMAGE' and cor3.projection == 'FLAT', f"{cor3.projection}")
    check("o material da caixa sem UV usa extensão Repeat",
          cor3.type == 'TEX_IMAGE' and cor3.extension == 'REPEAT', f"{cor3.extension}")

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("123 OK", flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        print(f"FALHAS: {FALHAS}", flush=True)
        raise SystemExit(1)
