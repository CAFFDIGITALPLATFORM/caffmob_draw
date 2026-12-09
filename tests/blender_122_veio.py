"""Veio da textura (122, itens 4 e 6, 2026-12-09 15:24/15:30/15:43 -03).

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_122_veio.py

- O veio padrão por papel já nasce certo: porta e lateral VERTICAL, bases HORIZONTAL — provado
  por render (a porta e a lateral mostram as listras em pé; o topo da base, deitadas).
- O ajuste manual sobrevive a salvar/regenerar (o veio vive nos metadados da peça, não no UV).
- O botão direito em qualquer peça mostra rotacionar veio (aba VEIO do Menu do objeto).
- Redimensionar não inverte o veio (a regra é funcional, não por medidas).
- Duplicar e espelhar copiam o vetor de veio de cada peça.
- Importar textura vertical normaliza para 0° (a detecção por conteúdo vence o palpite por tamanho).
- O plano de corte lê a mesma variável que o 3D (ANGULO_VEIO): o registro da porta tem grain
  VERTICAL quando o veio é vertical e HORIZONTAL quando gira para horizontal.
- UV Map por padrão, peça por peça (16:21/16:22): cada peça nasce com o seu layer `UVMap` e o
  material de textura usa Coordenada de Textura em UV + Textura de Imagem em Flat + Repeat —
  o veio gira junto com o UV, e o relevo segue a mesma projeção da cor.
"""

import math
import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2, live as live_mod, ops as ops_mod  # noqa: E402
from caffmob_draw.cutting import part_sources  # noqa: E402
from caffmob_draw.customize import finish, finish_core as fc  # noqa: E402
from caffmob_draw.object_library import retexture  # noqa: E402
from caffmob_draw.texture_library import grain, grain_detect  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402

FALHAS = []
TOL = 0.01
QUARTER = math.pi / 2.0


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _pecas(raiz):
    return [o for o in raiz.children_recursive if o.type == 'MESH']


def _listras(caminho, direcao):
    """Imagem 256x256 com listras fortes: 'V' varia ao longo de X, 'H' ao longo de Y."""
    from PIL import Image

    img = Image.new("RGB", (256, 256))
    px = img.load()
    for y in range(256):
        for x in range(256):
            v = (x if direcao == 'V' else y) // 16 % 2
            px[x, y] = (220, 190, 150) if v == 0 else (60, 40, 20)
    img.save(caminho)
    return caminho


def _direcao_listras(caminho):
    """Direção das listras num render: o detector de gradientes (o mesmo da importação de textura).

    A média por coluna/linha é fraca aqui: a queda de luz do ponto central infla as duas variâncias
    e o topo da base ficava inconclusivo. O gradiente só vê a frequência das listras.
    """
    from PIL import Image
    import numpy as np

    img = np.asarray(Image.open(caminho).convert('L'), dtype=np.float64)
    h, w = img.shape
    miolo = img[h // 4:3 * h // 4, w // 4:3 * w // 4]
    direcao, confianca = grain_detect.detectar_direcao(miolo)
    return direcao, confianca


def _render_peca(ctx, obj, caminho, eixo_local, cima='Z'):
    """Render da peça sozinha, com a câmera no eixo local da peça (frente ou topo)."""
    for o in bpy.data.objects:
        o.hide_render = True
    obj.hide_render = False
    centro = sum((obj.matrix_world @ Vector(c) for c in obj.bound_box), Vector()) / 8.0
    normal = (obj.matrix_world.to_3x3() @ Vector(eixo_local)).normalized()
    bpy.ops.object.camera_add(location=centro + normal * 1.5)
    cam = ctx.view_layer.objects.active
    cam.rotation_euler = (centro - cam.location).to_track_quat('-Z', cima).to_euler()
    bpy.ops.object.light_add(type='POINT', location=cam.location)
    luz = ctx.view_layer.objects.active
    luz.data.energy = 500.0
    cena = ctx.scene
    cena.camera = cam
    cena.render.engine = 'CYCLES'
    cena.cycles.samples = 16
    cena.render.resolution_x = 320
    cena.render.resolution_y = 320
    cena.render.filepath = caminho
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.objects.remove(luz, do_unlink=True)
    for o in bpy.data.objects:
        o.hide_render = False


def _veio_de(obj):
    parte = getattr(obj, 'btm_armario_parte', None)
    return str(getattr(parte, 'veio', '') or '') if parte is not None else ''


def _rot_z(obj):
    rot = obj.get(grain.ATTR)
    return float(rot[2]) if rot is not None else None


def main():
    ctx = bpy.context
    env.clean_scene()
    bpy.ops.object.light_add(type='SUN', location=(0.0, 0.0, 5.0))
    sol = ctx.view_layer.objects.active
    sol.data.energy = 3.0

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
    portas = [o for o in pecas if finish.piece_role(o) == fc.PIECE_FRONT]
    lateral = next(o for o in pecas if o.name.startswith("Lateral"))
    base = next(o for o in pecas if o.btm_armario_parte.papel == 'BASE_INF')
    porta = portas[0]

    # (a) O padrão por papel já nasce certo (15:30 -03): porta e lateral VERTICAL, base HORIZONTAL.
    check("a porta nasce com veio VERTICAL", _veio_de(porta) == 'VERTICAL', _veio_de(porta))
    check("a lateral nasce com veio VERTICAL", _veio_de(lateral) == 'VERTICAL', _veio_de(lateral))
    check("a base nasce com veio HORIZONTAL", _veio_de(base) == 'HORIZONTAL', _veio_de(base))
    # Textura listrada vertical (quadrada: o palpite por tamanho diria 'H'; o conteúdo diz 'V').
    _listras("/tmp/tex122_listras_v.png", 'V')
    mat = retexture.image_material("/tmp/tex122_listras_v.png", 600.0, 600.0,
                                   texture_id="SONDA-122-V", projection=retexture.projection_for(porta))
    check("a calibração da imagem listrada vertical é 'V' (conteúdo, não tamanho)",
          mat.get(grain.CALIBRATION) == 'V', f"{mat.get(grain.CALIBRATION)}")
    resultado = bpy.ops.caffmob.finish_apply('EXEC_DEFAULT', material=mat.name,
                                             domains={fc.INTERNAL, fc.EXTERNAL, fc.FRONTS, fc.EDGE},
                                             scope='COMPONENT', object_name=ele.name)
    check("aplicar a textura listrada no L termina FINISHED", resultado == {'FINISHED'},
          f"{resultado}")
    check("o giro da porta é 90° em Z", _rot_z(porta) is not None
          and abs(_rot_z(porta) - QUARTER) < 0.05, f"{_rot_z(porta)}")
    check("o giro da lateral é 90° em Z", _rot_z(lateral) is not None
          and abs(_rot_z(lateral) - QUARTER) < 0.05, f"{_rot_z(lateral)}")
    _render_peca(ctx, porta, "/tmp/tex122_porta.png", (0.0, 1.0, 0.0))
    direcao, confianca = _direcao_listras("/tmp/tex122_porta.png")
    check("o render da porta mostra o veio VERTICAL", direcao == 'V',
          f"{direcao} confiança={confianca:.2f}")
    _render_peca(ctx, lateral, "/tmp/tex122_lateral.png", (0.0, 1.0, 0.0))
    direcao, confianca = _direcao_listras("/tmp/tex122_lateral.png")
    check("o render da lateral mostra o veio VERTICAL", direcao == 'V',
          f"{direcao} confiança={confianca:.2f}")
    _render_peca(ctx, base, "/tmp/tex122_base.png", (0.0, 0.0, 1.0), cima='Y')
    direcao, confianca = _direcao_listras("/tmp/tex122_base.png")
    check("o render do topo da base mostra o veio HORIZONTAL", direcao == 'H',
          f"{direcao} confiança={confianca:.2f}")

    # (b) O ajuste manual sobrevive a salvar/regenerar (bug 15:43 -03).
    uid_porta = porta.btm_armario_parte.uid
    resultado = bpy.ops.caffmob.veio_definir('EXEC_DEFAULT', veio='HORIZONTAL',
                                             object_name=porta.name, scope='PECA', confirmar=True)
    check("girar a porta para horizontal termina FINISHED", resultado == {'FINISHED'},
          f"{resultado}")
    grupo.largura = 700.0
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()
    porta2 = next(o for o in _pecas(ele) if o.btm_armario_parte.uid == uid_porta)
    check("depois da regeneração a porta continua HORIZONTAL",
          _veio_de(porta2) == 'HORIZONTAL', _veio_de(porta2))
    check("o giro da porta regenerada é 0° (horizontal, não o padrão vertical)",
          _rot_z(porta2) is not None and abs(_rot_z(porta2)) < 0.05, f"{_rot_z(porta2)}")
    # Volta a porta para o padrão, para as seções seguintes.
    bpy.ops.caffmob.veio_definir('EXEC_DEFAULT', veio='VERTICAL', object_name=porta2.name,
                                 scope='PECA', confirmar=True)
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()

    # (c) O botão direito em qualquer peça mostra rotacionar veio (aba VEIO do Menu do objeto).
    info = menu_mod.conteudo_menu(porta2)
    check("o menu de uma peça do L é o do L (com a aba VEIO)", info is not None
          and info['tipo'] == 'L', f"{info}")
    pecas_veio = menu_mod._pecas_do_veio(info)
    check("a aba VEIO lista as peças do L (a porta está entre elas)",
          porta2 in pecas_veio and len(pecas_veio) == 10, f"{len(pecas_veio)}")
    plano = bpy.data.objects.get("PlanoVeio") or bpy.ops.mesh.primitive_plane_add(size=1.0)
    plano = ctx.view_layer.objects.active
    plano.name = "PlanoVeio"
    plano.btm_armario_parte.papel = 'PORTA'
    info_plano = menu_mod.conteudo_menu(plano)
    check("uma peça solta também abre o menu (tipo PECA)",
          info_plano is not None and info_plano['tipo'] == 'PECA', f"{info_plano}")
    check("a aba VEIO da peça solta controla só ela",
          menu_mod._pecas_do_veio(info_plano) == [plano], "")

    # (d) Redimensionar não inverte o veio (a regra é funcional, não por medidas).
    grupo.largura = 400.0
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()
    porta3 = next(o for o in _pecas(ele) if o.btm_armario_parte.uid == uid_porta)
    check("com 400 mm a porta continua VERTICAL", _veio_de(porta3) == 'VERTICAL', _veio_de(porta3))
    grupo.largura = 1200.0
    live_mod.tique(ele, ctx)
    live_mod.tique(ele, ctx)
    ctx.view_layer.update()
    porta4 = next(o for o in _pecas(ele) if o.btm_armario_parte.uid == uid_porta)
    check("com 1200 mm a porta continua VERTICAL", _veio_de(porta4) == 'VERTICAL', _veio_de(porta4))
    # O número do giro pode mudar (o UV segue o maior lado da peça e o giro se adapta a ele); o
    # que não pode mudar é a direção visual do veio — provada pelo render, não pelo número.
    _render_peca(ctx, porta4, "/tmp/tex122_porta_1200.png", (0.0, 1.0, 0.0))
    direcao, confianca = _direcao_listras("/tmp/tex122_porta_1200.png")
    check("com 1200 mm o render da porta continua VERTICAL", direcao == 'V',
          f"{direcao} confiança={confianca:.2f}")

    # (e) Duplicar e espelhar copiam o vetor de veio.
    # Duplicar: a cópia nasce com o mesmo veio e o mesmo ângulo.
    bpy.ops.object.select_all(action='DESELECT')
    ele.select_set(True)
    for peca in _pecas(ele):
        peca.select_set(True)
    ctx.view_layer.objects.active = ele
    bpy.ops.object.duplicate()
    ctx.view_layer.update()
    copia = next(o for o in ctx.scene.objects
                 if o is not ele and o.get('btm_armario_v2_root') and o.name.startswith(ele.name))
    porta_copia = next(o for o in _pecas(copia) if o.btm_armario_parte.uid == uid_porta)
    check("a cópia duplicada tem a porta com o mesmo veio",
          _veio_de(porta_copia) == _veio_de(porta4), f"{_veio_de(porta_copia)}")
    # A cópia sai da cena: ela tem os mesmos uids e poluiria a leitura dos registros de corte.
    for objeto in list(copia.children_recursive):
        bpy.data.objects.remove(objeto, do_unlink=True)
    bpy.data.objects.remove(copia, do_unlink=True)
    # Espelhar: o ajuste espelho_x no original + Gerar preserva o veio de cada peça.
    armario = ele.btm_armario
    for ajuste in armario.ajustes:
        ajuste.espelho_x = True
    gerou_esp, _avisos = ops_mod.gerar_armario(ele, ctx)
    ctx.view_layer.update()
    porta_esp = next(o for o in _pecas(ele) if o.btm_armario_parte.uid == uid_porta)
    check("o espelho regenera o armário", gerou_esp, "")
    check("depois do espelho a porta continua VERTICAL",
          _veio_de(porta_esp) == 'VERTICAL', _veio_de(porta_esp))

    # (f) Importar textura vertical normaliza para 0° (Seção 2).
    _listras("/tmp/tex122_listras_v2.png", 'V')
    amostra, detectado = grain_detect.normalizar_para_horizontal(
        __import__('numpy').asarray(__import__('PIL.Image', fromlist=['Image']).open(
            "/tmp/tex122_listras_v2.png")))
    check("a normalização detecta 'V' na textura vertical", detectado == 'V', f"{detectado}")
    direcao, _conf = grain_detect.detectar_direcao(amostra)
    check("a textura normalizada lê 'H'", direcao == 'H', f"{direcao}")

    # (g) O plano de corte lê a mesma variável que o 3D (ANGULO_VEIO).
    registros = {r.name: r for r in part_sources.armario_v2_records(ctx.scene)}
    rec = registros.get(porta_esp.name)
    check("o registro de corte da porta existe", rec is not None, "")
    check("o registro de corte da porta tem grain VERTICAL (veio vertical)",
          rec is not None and rec.grain == 'VERTICAL', f"{None if rec is None else rec.grain}")
    bpy.ops.caffmob.veio_definir('EXEC_DEFAULT', veio='HORIZONTAL',
                                 object_name=porta_esp.name, scope='PECA', confirmar=True)
    registros = {r.name: r for r in part_sources.armario_v2_records(ctx.scene)}
    rec = registros.get(porta_esp.name)
    check("girar o veio no 3D muda o grain do corte para HORIZONTAL",
          rec is not None and rec.grain == 'HORIZONTAL', f"{None if rec is None else rec.grain}")

    # (h) UV Map por padrão, peça por peça + Flat (16:21/16:22 -03).
    sem_uv = [o.name for o in _pecas(ele) if not o.data.uv_layers]
    check("todas as peças do L nascem com o seu UV Map", not sem_uv, f"{sem_uv}")
    arvore = mat.node_tree
    bsdf = next(n for n in arvore.nodes if n.type == 'BSDF_PRINCIPLED')
    cor = next(lk.from_node for lk in arvore.links if lk.to_node == bsdf and lk.to_socket.name == 'Base Color')
    check("o nó Textura de Imagem da cor usa projeção Flat",
          cor.type == 'TEX_IMAGE' and cor.projection == 'FLAT', f"{cor.projection}")
    check("o nó Textura de Imagem da cor usa extensão Repeat",
          cor.type == 'TEX_IMAGE' and cor.extension == 'REPEAT', f"{cor.extension}")
    mapeamento = next(n for n in arvore.nodes if n.type == 'MAPPING')
    fonte = mapeamento
    while fonte.type not in ('UVMAP', 'TEX_COORD', 'ATTRIBUTE'):
        entrada = next((lk.from_node for lk in arvore.links if lk.to_node == fonte
                        and lk.to_socket.name == 'Vector'), None)
        if entrada is None:
            break
        fonte = entrada
    check("a coordenada da textura é o UV Map da peça (não o objeto)",
          fonte.type == 'UVMAP' and fonte.uv_map == 'UVMap', f"{fonte.type}")
    # O relevo segue a projeção da cor (e não a caixa fixa de antes).
    from caffmob_draw.texture_library import bump
    ligou = bump.attach(mat, "/tmp/tex122_listras_v.png")
    relevo = arvore.nodes.get(bump.NODE_NAME)
    check("o relevo liga no material", ligou and relevo is not None, "")
    check("o nó de relevo também usa projeção Flat",
          relevo is not None and relevo.projection == 'FLAT',
          f"{None if relevo is None else relevo.projection}")
    # O veio gira junto com o UV: o render da porta em (a) já mostrou as listras em pé — a textura
    # segue o UV da peça, e o Solid (que lê o mesmo UVMap) vê o mesmo que o render.

    if FALHAS:
        print(f"FALHAS: {len(FALHAS)}: {FALHAS}", flush=True)
        raise SystemExit(1)
    print("122 OK", flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        print(f"FALHAS: {FALHAS}", flush=True)
        raise SystemExit(1)
