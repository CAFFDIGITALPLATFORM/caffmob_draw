"""Verificação 031 no Blender headless: malhas Hettich medidas no pacote (dobradiça + Quadro V6).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_031_malhas_usuario.py

As malhas estão no pacote (`caffmob_draw/assets/ferragens/`, CC BY-ND 4.0): gera um armário v2
com dobradiça reta 110° (Hettich 9071205) e corrediça Quadro V6 450 mm e verifica que os objetos
usam as malhas medidas (2900 tris na dobradiça, 4122/4196 tris na Quadro por lado) e que a posição
delas é a da âncora (caneco a 22,5 mm da borda da folha; Quadro pela face externa + frente + topo).

Com `CAFFMOB_031_USUARIO=1`: copia os 7 OBJs do pacote para a pasta de usuário da extensão
(`ferragens/`) e verifica que a pasta do usuário vence na resolução (origem 'usuario').

O fallback procedural (sem arquivo) é coberto pelos testes puros, com modelos sem malha
(RETA_155, Quadro 300): no Blender, RETA_110 e Quadro 450 sempre resolvem do pacote.
"""

import os
import shutil
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import assets_ferragens, build  # noqa: E402

PACOTE = Path(__file__).resolve().parent.parent / 'caffmob_draw' / 'assets' / 'ferragens'
USUARIO = os.environ.get('CAFFMOB_031_USUARIO', '0') == '1'
ARQUIVOS = ('sensys_8645i_reta_110.obj', 'sensys_8645i_curva_110.obj',
            'sensys_8657i_165_abertura_zero.obj',
            'quadro_v6_oculta_450_esquerda.obj', 'quadro_v6_oculta_450_direita.obj',
            'quadro_v6_oculta_250_esquerda.obj', 'quadro_v6_oculta_250_direita.obj')
MM = 0.001
FALHAS = []


def check(nome, ok, detalhe=""):
    print(("OK    " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def bbox_malha(malha):
    xs = [v.co.x for v in malha.vertices]
    ys = [v.co.y for v in malha.vertices]
    zs = [v.co.z for v in malha.vertices]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def perto(a, b, tolerancia=0.0015):
    return abs(a - b) <= tolerancia


def pecas(root):
    return [filho for filho in root.children if getattr(filho, 'btm_armario_parte', None) is not None]


def por_ferragem(root, codigo):
    return [item for item in pecas(root) if item.btm_armario_parte.ferragem == codigo]


def por_papel(root, nome):
    return [item for item in pecas(root) if item.btm_armario_parte.papel == nome]


def raiz_v2():
    for obj in bpy.data.objects:
        if obj.type != 'EMPTY':
            continue
        if any(colecao.name == build.COLECAO for colecao in obj.users_collection):
            return obj
    return None


def main():
    if USUARIO:
        pasta = bpy.utils.extension_path_user('caffmob_draw', path='ferragens', create=True)
        for nome in ARQUIVOS:
            shutil.copy2(str(PACOTE / nome), os.path.join(pasta, nome))
        print(f"malhas copiadas para {pasta}", flush=True)
        check("dobradiça RETA_110: pasta do usuário vence o pacote",
              assets_ferragens.origem_da_dobradica('RETA', 110, pasta_usuario=pasta)
              == ('usuario', 'Hettich Sensys 8645i 9071205'))
        check("Quadro 450 ESQUERDA: pasta do usuário vence o pacote",
              assets_ferragens.origem_da_corredica_quadro(450, 'ESQUERDA', pasta_usuario=pasta)
              == ('usuario', 'Hettich Quadro V6 72175 (450 mm)'))
    else:
        check("dobradiça RETA_110: resolve do pacote",
              assets_ferragens.origem_da_dobradica('RETA', 110)
              == ('repo', 'Hettich Sensys 8645i 9071205'))
        check("Quadro 450 ESQUERDA: resolve do pacote",
              assets_ferragens.origem_da_corredica_quadro(450, 'ESQUERDA')
              == ('repo', 'Hettich Quadro V6 72175 (450 mm)'))

    env.clean_scene()
    resultado = bpy.ops.caffmob.cabinet_editor()
    root = raiz_v2()
    check("Abrir cria o armário", resultado == {'FINISHED'} and root is not None, str(resultado))
    if root is None:
        return
    resultado = bpy.ops.caffmob.armario_v2_montar_caixa()
    check("Montar Caixa gera a caixa", resultado == {'FINISHED'}, str(resultado))

    armario = root.btm_armario
    armario.porta_ativa = True
    armario.porta_folhas = 1
    armario.porta_dobradica = 'ESQUERDA'
    armario.dobradica_tipo = 'RETA'
    armario.dobradica_angulo = '110'
    armario.corredica = 'OCULTA_QUADRO'
    gaveta = armario.gavetas.add()
    gaveta.vao, gaveta.indice, gaveta.altura, gaveta.modelo = 's0', 0, 700.0, 's_cf_reta'
    gaveta.corredica_3d = True
    resultado = bpy.ops.caffmob.armario_v2_gerar()
    check("Gerar com dobradiça Hettich + Quadro 450", resultado == {'FINISHED'}, str(resultado))
    if resultado != {'FINISHED'}:
        return

    folhas = por_papel(root, 'PORTA')
    check("uma folha de porta", len(folhas) == 1, f"{len(folhas)} folha(s)")
    dobradicas = por_ferragem(root, 'DOBRADICA')
    check("5 dobradiças na folha de 2400 mm", len(dobradicas) == 5, f"{len(dobradicas)} dobradiça(s)")
    quadros = por_ferragem(root, 'CORREDICA_QUADRO')
    check("2 lados da Quadro V6", len(quadros) == 2, f"{len(quadros)} lado(s)")

    if folhas and dobradicas:
        folha_min, folha_max = bbox_malha(folhas[0].data)
        for dobradica in dobradicas:
            malha = dobradica.data
            check(f"dobradiça {dobradica.name}: malha Hettich 2900 tris",
                  len(malha.polygons) == 2900, f"{len(malha.polygons)} polígonos")
            minimo, maximo = bbox_malha(malha)
            check(f"dobradiça {dobradica.name}: variante ESQUERDA (X −21,25..17,49 mm)",
                  perto(minimo[0], -21.25 * MM) and perto(maximo[0], 17.49 * MM),
                  f"X {minimo[0] / MM:.2f}..{maximo[0] / MM:.2f} mm")
            check(f"dobradiça {dobradica.name}: caneco Y −12,8..70,97 mm, Z ±33,57 mm",
                  perto(minimo[1], -12.8 * MM) and perto(maximo[1], 70.97 * MM)
                  and perto(minimo[2], -33.57 * MM) and perto(maximo[2], 33.58 * MM),
                  f"Y {minimo[1] / MM:.2f}..{maximo[1] / MM:.2f}, Z {minimo[2] / MM:.2f}..{maximo[2] / MM:.2f} mm")
            # A origem da malha é o centro do caneco: a posição do objeto é a âncora.
            check(f"dobradiça {dobradica.name}: caneco a 22,5 mm da borda, no verso da folha",
                  perto(dobradica.location.x, folha_min[0] + 22.5 * MM)
                  and perto(dobradica.location.y, folha_max[1])
                  and folha_min[2] <= dobradica.location.z <= folha_max[2],
                  f"loc ({dobradica.location.x / MM:.2f}, {dobradica.location.y / MM:.2f}, "
                  f"{dobradica.location.z / MM:.2f}) mm; folha X {folha_min[0] / MM:.2f}.."
                  f"{folha_max[0] / MM:.2f}, Y {folha_min[1] / MM:.2f}..{folha_max[1] / MM:.2f} mm")

    if len(quadros) == 2:
        laterais = por_papel(root, 'GAV_LATERAL')
        fundos = por_papel(root, 'GAV_FUNDO')
        # A ordem dos filhos não é a da lista: identifica cada lateral pelo nome.
        lat_esq = next((o for o in laterais if 'esquerda' in o.name.lower()), None)
        lat_dir = next((o for o in laterais if 'direita' in o.name.lower()), None)
        if lat_esq is not None and lat_dir is not None and fundos:
            lat_esq_min, _ = bbox_malha(lat_esq.data)
            _, lat_dir_max = bbox_malha(lat_dir.data)
            fundo_min, _ = bbox_malha(fundos[0].data)
            y0_gaveta = lat_esq_min[1]
            for quadro in quadros:
                malha = quadro.data
                esquerda = 'esquerda' in quadro.name.lower()
                esperado_tris = 4122 if esquerda else 4196
                check(f"Quadro {quadro.name}: malha medida {esperado_tris} tris",
                      len(malha.polygons) == esperado_tris, f"{len(malha.polygons)} polígonos")
                minimo, maximo = bbox_malha(malha)
                esperado_x = (-120.5, -85.0) if esquerda else (85.0, 120.5)
                check(f"Quadro {quadro.name}: bbox local do lado ({esperado_x[0]}..{esperado_x[1]} mm)",
                      perto(minimo[0], esperado_x[0] * MM) and perto(maximo[0], esperado_x[1] * MM)
                      and perto(minimo[1], 0.0) and perto(maximo[1], 453.0 * MM)
                      and perto(minimo[2], -22.25 * MM) and perto(maximo[2], 22.25 * MM),
                      f"X {minimo[0] / MM:.2f}..{maximo[0] / MM:.2f}, Y {minimo[1] / MM:.2f}.."
                      f"{maximo[1] / MM:.2f}, Z {minimo[2] / MM:.2f}..{maximo[2] / MM:.2f} mm")
                # A posição do objeto é a âncora menos a âncora local da malha.
                esperado_loc_x = (lat_esq_min[0] + 120.5 * MM) if esquerda else (lat_dir_max[0] - 120.5 * MM)
                check(f"Quadro {quadro.name}: âncora na face externa + frente + topo",
                      perto(quadro.location.x, esperado_loc_x)
                      and perto(quadro.location.y, y0_gaveta)
                      and perto(quadro.location.z, fundo_min[2] - 22.25 * MM),
                      f"loc ({quadro.location.x / MM:.2f}, {quadro.location.y / MM:.2f}, "
                      f"{quadro.location.z / MM:.2f}) mm")
        else:
            check("laterais e fundo da gaveta para conferir a âncora da Quadro", False,
                  f"{len(laterais)} lateral(is), {len(fundos)} fundo(s)")

    print(f"RESULTADO: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(1)


main()
