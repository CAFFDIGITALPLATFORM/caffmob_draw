"""Viewport branco/escuro e cor da parede (frente 2, §7 da análise do vídeo Promob).

Run: blender --background --factory-startup --python-exit-code 1 --python tests/blender_103_viewport_branco_escuro_parede.py

Cobre: fundo branco com Linhas ligado e desligado; opção escuro volta ao fundo padrão do Blender e persiste na
preferência; parede com cor própria em Sólido e Textura (branco e creme); material próprio do usuário respeitado;
piso e teto com material gerenciado; textura exibida em Sólido (modo Textura) e em Material Preview quando ligada
(texturas pendentes do MOBI retomadas ao entrar em Textura); as linhas de fundo e de cor nos painéis desenham sem erro.

Limite honesto: headless não renderiza os pixels — o teste prova o estado de shading e a largura, não a imagem na tela.
"""

import sys
import traceback
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import caffmob_draw as addon  # noqa: E402
from caffmob_draw.mobi import materiais_v2  # noqa: E402
from caffmob_draw.overlays import arestas  # noqa: E402
from caffmob_draw.ui import cor_parede, cor_parede_core, layout_probe, sidebar_build, sidebar_proxy  # noqa: E402
from caffmob_draw.ui import view3d_sidebar, view_mode, view_mode_core  # noqa: E402
from caffmob_draw.walls2d import apply, model  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def spaces():
    return [s for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D'
            for s in a.spaces if s.type == 'VIEW_3D']


def fundo(space):
    return space.shading.background_type, tuple(round(v, 6) for v in space.shading.background_color)


def cor(material):
    bsdf = material.node_tree.nodes.get('Principled BSDF') if material.node_tree else None
    base = tuple(round(v, 4) for v in bsdf.inputs['Base Color'].default_value[:3]) if bsdf is not None else None
    return tuple(round(v, 4) for v in material.diffuse_color[:3]), base


def materiais_avaliados(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    return [m.name for m in obj.evaluated_get(deps).data.materials if m is not None]


def main():
    scene = bpy.context.scene
    ctx = bpy.context

    # 1. Matriz pura de `core.settings`: fundo × Linhas × modo.
    for fundo_opcao, linhas in (('CLARO', False), ('CLARO', True), ('ESCURO', False), ('ESCURO', True)):
        valores = view_mode_core.settings('SOLID', linhas, 'MATERIAL', 'THEME', (0.05, 0.05, 0.05), fundo=fundo_opcao)
        if fundo_opcao == 'CLARO':
            check(f"fundo CLARO com Linhas {'ligado' if linhas else 'desligado'} é branco",
                  valores['background_type'] == 'VIEWPORT' and valores['background_color'] == (1.0, 1.0, 1.0),
                  str(valores))
        else:
            check(f"fundo ESCURO com Linhas {'ligado' if linhas else 'desligado'} volta ao anterior",
                  valores['background_type'] == 'THEME' and valores['background_color'] == (0.05, 0.05, 0.05),
                  str(valores))
        check(f"fundo {fundo_opcao} com Linhas {'ligado' if linhas else 'desligado'}: arestas seguem o Linhas",
              valores['edges'] is linhas and not valores['show_wireframes'], str(valores))
    valores = view_mode_core.settings('TEXTURE', False, 'MATERIAL', fundo='CLARO')
    check("modo Textura com fundo claro: cor TEXTURE e fundo branco",
          valores['color_type'] == 'TEXTURE' and valores['background_type'] == 'VIEWPORT', str(valores))

    # 2. Cores puras da parede: branco é branco; creme é quente (azul abaixo do vermelho e do verde).
    check("cor linear do BRANCO é (1, 1, 1)", cor_parede_core.cor_linear('BRANCO') == (1.0, 1.0, 1.0),
          str(cor_parede_core.cor_linear('BRANCO')))
    r, g, b = cor_parede_core.cor_linear('CREME')
    check("cor linear do CREME é mais quente que branco-azulado (azul abaixo do vermelho e do verde)",
          0.7 < b < r < 0.95 and 0.7 < b < g < 0.95, f"({r:.3f}, {g:.3f}, {b:.3f})")
    check("sRGB 1,0 vira linear 1,0 e 0,0 vira 0,0",
          cor_parede_core.srgb_para_linear(1.0) == 1.0 and cor_parede_core.srgb_para_linear(0.0) == 0.0)

    # 3. Preferência: padrão CLARO declarado; sem preferência instalada o fundo é CLARO.
    padrao = addon.BTM_AddonPreferences.__annotations__['fundo_viewport'].keywords['default']
    check("preferência de fundo nasce CLARO", padrao == 'CLARO', str(padrao))
    check("sem preferência instalada o fundo é CLARO", view_mode._fundo_viewport(ctx) == 'CLARO')

    # 4. Fundo claro/escuro nas vistas de verdade.
    check("há vista 3D", bool(spaces()))
    for space in spaces():
        space.shading.background_type = 'THEME'
        space.shading.background_color = (0.05, 0.05, 0.05)
    scene.btm_view_lines = False
    view_mode.apply(ctx)
    check("fundo claro com Linhas desligado é branco em todas as vistas",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()), str([fundo(s) for s in spaces()]))
    scene.btm_view_lines = True
    check("fundo claro com Linhas ligado continua branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()))
    check("fundo claro com Linhas ligado registra as arestas", arestas._handler is not None)
    scene.btm_view_lines = False
    check("desligar Linhas com fundo claro mantém o branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()))
    fundo_real = view_mode._fundo_viewport
    try:
        view_mode._fundo_viewport = lambda _c: 'ESCURO'
        scene.btm_view_lines = True
        check("fundo escuro volta ao fundo padrão do Blender (THEME)",
              all(fundo(s) == ('THEME', (0.05, 0.05, 0.05)) for s in spaces()),
              str([fundo(s) for s in spaces()]))
        check("fundo escuro com Linhas ligado mantém as arestas", arestas._handler is not None)
        scene.btm_view_lines = False
        check("fundo escuro sem Linhas continua escuro",
              all(fundo(s) == ('THEME', (0.05, 0.05, 0.05)) for s in spaces()))
    finally:
        view_mode._fundo_viewport = fundo_real
    view_mode.apply(ctx)
    check("de volta ao claro, o fundo fica branco",
          all(fundo(s) == ('VIEWPORT', (1.0, 1.0, 1.0)) for s in spaces()))

    # 5. Parede com cor própria: branca por padrão, creme como alternativa, material do usuário respeitado.
    env.clean_scene()
    apply.apply_plan(ctx, model.WallPlan([model.rectangle(3.6, 2.4)]))
    paredes = [o for o in scene.objects if o.get('IS_WALL_BP')]
    check("o plano cria paredes", bool(paredes), str(len(paredes)))
    hb = scene.home_builder
    gerenciado = hb.wall_material
    check("a parede ganha o material gerenciado", gerenciado is not None
          and gerenciado.name == cor_parede_core.NOME_MATERIAL_PAREDE,
          None if gerenciado is None else gerenciado.name)
    difusa, base = cor(gerenciado)
    check("o material gerenciado nasce branco", difusa == (1.0, 1.0, 1.0) and base == (1.0, 1.0, 1.0),
          f"difusa={difusa} base={base}")
    check("a parede avaliada mostra o material gerenciado",
          all(materiais_avaliados(o) == [cor_parede_core.NOME_MATERIAL_PAREDE] for o in paredes),
          str([materiais_avaliados(o) for o in paredes]))
    scene.btm_cor_parede = 'CREME'
    difusa, base = cor(hb.wall_material)
    r, g, b = difusa
    check("trocar para CREME atualiza a cor mantendo o material",
          hb.wall_material is gerenciado and 0.7 < b < r < 0.95, f"difusa={difusa}")
    check("a parede avaliada continua com o material gerenciado em CREME",
          all(materiais_avaliados(o) == [cor_parede_core.NOME_MATERIAL_PAREDE] for o in paredes))
    scene.btm_view_mode = 'TEXTURE'
    check("em Textura a vista mostra TEXTURE e a parede mantém o material gerenciado",
          all(s.shading.color_type == 'TEXTURE' for s in spaces())
          and all(materiais_avaliados(o) == [cor_parede_core.NOME_MATERIAL_PAREDE] for o in paredes))
    scene.btm_view_mode = 'SOLID'
    scene.btm_cor_parede = 'BRANCO'
    check("de volta ao BRANCO a cor é branca de novo", cor(hb.wall_material)[0] == (1.0, 1.0, 1.0),
          str(cor(hb.wall_material)[0]))
    proprio = bpy.data.materials.new("Parede do usuário")
    hb.wall_material = proprio
    check("material próprio do usuário é respeitado (aplicar sem forçar não troca)",
          cor_parede.aplicar_parede(ctx, scene) is False and hb.wall_material is proprio)
    check("forçar na troca do enum devolve o gerenciado",
          cor_parede.aplicar_parede(ctx, scene, forcar=True) is True
          and hb.wall_material.name == cor_parede_core.NOME_MATERIAL_PAREDE)

    # 6. Piso e teto com material gerenciado.
    resultado = bpy.ops.caffmob.floor_builder()
    check("o operador de piso cria o piso", 'FINISHED' in resultado, str(resultado))
    piso = next((o for o in scene.objects if o.btm_plane.object_kind == 'FLOOR'), None)
    check("o piso criado tem o material gerenciado",
          piso is not None and [m.name for m in piso.data.materials] == [cor_parede_core.NOME_MATERIAL_PISO],
          None if piso is None else str([m.name for m in piso.data.materials]))
    for nome, marca in (("PisoAntigo", 'IS_FLOOR_BP'), ("TetoAntigo", 'IS_CEILING_BP')):
        malha = bpy.data.meshes.new(nome)
        antigo = bpy.data.objects.new(nome, malha)
        antigo[marca] = True
        scene.collection.objects.link(antigo)
    feitos = cor_parede.aplicar_piso_teto(scene)
    check("a varredura dá material a piso e teto antigos sem material", feitos == 2, str(feitos))
    check("piso e teto antigos têm o material gerenciado",
          all([m.name for m in o.data.materials] == [cor_parede_core.NOME_MATERIAL_PISO]
              for o in scene.objects if o.name in ("PisoAntigo", "TetoAntigo")))

    # 7. Textura exibida quando ligada.
    imagem = bpy.data.images.new("TexturaTeste", 4, 4)
    mat_textura = bpy.data.materials.new("ComTextura")
    mat_textura.use_nodes = True
    bsdf = mat_textura.node_tree.nodes.get('Principled BSDF')
    tex = mat_textura.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = imagem
    mat_textura.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    malha = bpy.data.meshes.new("PlacaTextura")
    placa = bpy.data.objects.new("PlacaTextura", malha)
    placa.data.materials.append(mat_textura)
    scene.collection.objects.link(placa)
    chamadas = []
    real_baixar = materiais_v2.baixar_pendentes
    try:
        materiais_v2.baixar_pendentes = lambda colecao: chamadas.append(colecao)
        scene.btm_view_mode = 'TEXTURE'
        check("entrar em Textura retoma as texturas pendentes do MOBI",
              len(chamadas) == 1 and chamadas[0] is scene.collection, str(len(chamadas)))
        check("em Textura a vista fica em Sólido com color_type TEXTURE (a textura aparece)",
              all(s.shading.type == 'SOLID' and s.shading.color_type == 'TEXTURE' for s in spaces()))
        check("o material com textura segue na placa",
              [m.name for m in placa.data.materials] == ["ComTextura"])
        for space in spaces():
            space.shading.type = 'MATERIAL'
        scene.btm_view_lines = True
        check("Material Preview não é derrubado pelo modo de vista",
              all(s.shading.type == 'MATERIAL' for s in spaces()))
        scene.btm_view_lines = False
        antes = len(chamadas)
        scene.btm_view_mode = 'SOLID'
        check("voltar a Sólido não retoma as texturas de novo", len(chamadas) == antes,
              f"antes={antes} depois={len(chamadas)}")
        check("voltar a Sólido devolve o color_type anterior",
              all(s.shading.color_type == 'MATERIAL' for s in spaces()),
              str([s.shading.color_type for s in spaces()]))
    finally:
        materiais_v2.baixar_pendentes = real_baixar

    # 8. As linhas novas dos painéis desenham sem erro.
    probe = layout_probe.Probe()
    sidebar_build.draw_view_mode(probe, ctx)
    check("a barra lateral desenha o modo de vista", True)
    prefs_real = sidebar_build._prefs
    try:
        sidebar_build._prefs = lambda _c: types.SimpleNamespace(fundo_viewport='CLARO')
        probe = layout_probe.Probe()
        sidebar_build.draw_view_mode(probe, ctx)
        check("a linha de fundo claro/escuro aparece na barra lateral",
              any(r['kind'] == 'prop' and r['name'] == 'fundo_viewport' for r in probe.recorder.records),
              str([r['name'] for r in probe.recorder.records if r['kind'] == 'prop']))
    finally:
        sidebar_build._prefs = prefs_real
    probe = layout_probe.Probe()
    desenhou = sidebar_proxy.draw_panel(view3d_sidebar.HOME_BUILDER_PT_room_layout_walls, probe, ctx)
    check("o painel de paredes desenha com a linha de cor",
          desenhou and any(r['kind'] == 'prop' and r['name'] == 'btm_cor_parede' for r in probe.recorder.records),
          str([r['name'] for r in probe.recorder.records if r['kind'] == 'prop']))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(f"blender_103_viewport_branco_escuro_parede: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}",
          flush=True)
    sys.exit(1 if FAILURES else 0)
