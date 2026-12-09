"""Correção do L inserido e dos previews (111): A/B re-proporcionais, erro visível, snap e previews claros.

Fix 2026-12-09 (auditoria `~/workspace/auditoria-l-inserido-2026-12-09.md`, master 79369a14, 1.49.0).
Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_111_fix_l_inserido_previews.py

Cobre:
- (a) insert de `canto_l_dir_950` com medidas reduzidas (580×720×650, o caso ao vivo) mantém o L
  visível: o vão morto fica ≥ 150 mm nos dois eixos, o polígono do footprint exclui o vão morto e
  as duas portas do mockup existem; o insert não flutua (piso) mesmo com o cursor no ar;
- (b) editar a largura pelo painel (`caff_l_cabinet`) regenera a caixa real via `tique()` (debounce:
  o primeiro tique registra, o segundo regenera) e o clamp re-proporciona B com aviso;
- (c) quando o Gerar falha, o `tique()` NÃO marca a assinatura como gerada (`tentada`), o erro fica
  em `erro_regeneracao` (o que o painel principal mostra) e uma edição nova retenta depois do conserto;
- (d) previews regenerados são claros (luminância média acima do limiar) e direito/esquerdo
  mostram o mesmo aspecto por desenho (azimute por lado: frente + vão aberto) sem serem o
  mesmo render (a diferença acima de zero prova que o azimute muda por lado);
  `regenerar_previews` escreve no cache e `caminho_leitura` prefere o mais novo;
- (e) 1P = 2P por decisão do mockup (documentado com prova): os dois presets entregam as mesmas
  duas portas — o PNG igual é desenho, não bug (`cantos.py`, confirmado por Leonardo 2026-12-04);
- (f) snap de parede no insert (só com parede eixo-alinhada próxima, nunca para ilha) e L sempre
  pelo caminho v2 mesmo com a preferência `converter_galeria_em_v2` desligada.
- (g) geometria do L (fix 2026-12-09 09:28): a lateral do lado do canto fica ENTRE as bases
  (z inf..altura-sup) e é a face externa da perna (y -A..P-A, por desenho do mockup — a
  prescrição literal "comprimento A" deixaria a face da perna aberta; o sintoma ao vivo era a
  base em prisma espelhada, corrigida em `pontos_l`); a traseira do braço lateral é um painel
  de verdade (espessura 15 mm, comprimento B-espessura), não um plane.
- (h) todo preset em L (18 ids, 1P e 2P, dos dois lados) insere com peças de bbox não
  degenerada e nenhuma raiz fica sem peças (fix 2026-12-09 09:37: o contorno vermelho).
- (i) overlay sem peças geradas não desenha contorno: `tem_pecas_geradas` falso e a mensagem
  de erro não vazia (o Gerar recusado deixa a raiz como rascunho com erro visível, não some).
"""
import os
import sys
import tempfile
import traceback
import types
from array import array
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401
from caffmob_draw.armario_v2 import cantos as cantos_mod  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import live as live_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import overlay as overlay_mod  # noqa: E402
from caffmob_draw.armario_v2 import previews as previews_galeria  # noqa: E402
from caffmob_draw.armario_v2 import spec as spec_mod  # noqa: E402
from caffmob_draw.library_panel import popover as popover_mod  # noqa: E402
from caffmob_draw.library_panel import thumbs_gpu as thumbs_gpu_mod  # noqa: E402
from caffmob_draw.library_panel import thumbs_render  # noqa: E402

FALHAS = []
TOL_CAIXA = 0.01
VAO_MINIMO = float(cantos_mod.VAO_MORTO_MINIMO_VISIVEL_MM)
# Luminância linear média dos pixels visíveis: o branco (238/255 sRGB) fica ~0,85; o MatCap
# cinza da 1.49.0 ficava ~0,25. O limiar deixa folga para a luz de estúdio e a textura do MDF.
LUMINANCIA_MINIMA = 0.45
# Diferença média absoluta entre dois renders que devem diferir (azimute ou acabamento).
DIFERENCA_MINIMA = 0.02


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _caixa_mm(obj):
    """(mínimo, máximo) da malha em milímetros no mundo (precisa de `view_layer.update()` antes)."""
    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    xs = [c.x for c in cantos]
    ys = [c.y for c in cantos]
    zs = [c.z for c in cantos]
    return ((min(xs) * 1000.0, min(ys) * 1000.0, min(zs) * 1000.0),
            (max(xs) * 1000.0, max(ys) * 1000.0, max(zs) * 1000.0))


def _pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def _estruturais(raiz):
    """Peças de chapa do corpo (o rodapé fica fora: ele vive abaixo de z=0 por projeto)."""
    saida = []
    for filho in _pecas(raiz):
        parte = filho.btm_armario_parte
        if parte.papel == 'RODAPE' or (parte.ferragem or 'NENHUMA') != 'NENHUMA':
            continue
        saida.append(filho)
    return saida


def _caixa_geral_mm(raiz):
    """Caixa envolvente das chapas do corpo, em milímetros no mundo."""
    caixas = [_caixa_mm(obj) for obj in _estruturais(raiz)]
    return ((min(c[0][0] for c in caixas), min(c[0][1] for c in caixas), min(c[0][2] for c in caixas)),
            (max(c[1][0] for c in caixas), max(c[1][1] for c in caixas), max(c[1][2] for c in caixas)))


def _portas(raiz):
    return [item for item in _pecas(raiz)
            if item.btm_armario_parte.papel == 'PORTA' and 'Porta' in item.name]


def _tique_duplo(raiz, ctx):
    """Dois passos do debounce: o primeiro registra a assinatura, o segundo regenera."""
    live_mod.tique(raiz, ctx)
    return live_mod.tique(raiz, ctx)


def _dentro(x, y, poligono):
    """True quando o ponto está dentro do polígono (ray casting, bordas contam como fora)."""
    dentro = False
    n = len(poligono)
    for i in range(n):
        x0, y0 = poligono[i]
        x1, y1 = poligono[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xin = (x1 - x0) * (y - y0) / (y1 - y0) + x0
            if x < xin:
                dentro = not dentro
    return dentro


def _pixels(caminho):
    """[(r, g, b, a)] do PNG (float linear), sem deixar a imagem aberta."""
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        total = imagem.size[0] * imagem.size[1] * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        return imagem.size[:], pixels
    finally:
        bpy.data.images.remove(imagem)


def _luminancia_media(caminho):
    """Luminância média dos pixels visíveis (alfa > 0,5) e a fração visível."""
    (largura, altura), pixels = _pixels(caminho)
    soma = 0.0
    visiveis = 0
    total = largura * altura
    for i in range(total):
        r, g, b, a = pixels[4 * i], pixels[4 * i + 1], pixels[4 * i + 2], pixels[4 * i + 3]
        if a > 0.5:
            soma += 0.2126 * r + 0.7152 * g + 0.0722 * b
            visiveis += 1
    return (soma / visiveis if visiveis else 0.0), visiveis / total


def _diferenca_media(caminho_a, caminho_b):
    """Diferença média absoluta por pixel entre dois PNGs do mesmo tamanho."""
    (la, ha), pa = _pixels(caminho_a)
    (lb, hb), pb = _pixels(caminho_b)
    if (la, ha) != (lb, hb):
        return 1.0
    total = la * ha
    soma = 0.0
    for i in range(total * 4):
        soma += abs(pa[i] - pb[i])
    return soma / (total * 4)


def _base_nome(nome):
    """Nome sem o sufixo de duplicata do Blender (.002, .003)."""
    partes = nome.rsplit('.', 1)
    return partes[0] if len(partes) == 2 and partes[1].isdigit() else nome


def _peca_por_nome(raiz, nome_base):
    """Peça filha com o nome base dado, ou None."""
    for item in _pecas(raiz):
        if _base_nome(item.name) == nome_base:
            return item
    return None


def _dentro_tolerancia(valor, esperado, tol=0.5):
    return abs(float(valor) - float(esperado)) <= tol


def main():
    ctx = bpy.context
    destino = Path(tempfile.mkdtemp(prefix='caffmob_111_'))
    print('blender_111: destino dos previews {}'.format(destino), flush=True)

    # (a) Insert com medidas reduzidas — o caso ao vivo (cursor no ar, 580×720×650). --------------
    ctx.scene.cursor.location = (0.5, 1.146, 1.344)
    raiz, gerou, avisos = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ',
                                             largura=580.0, altura=720.0, profundidade=650.0)
    check('insert reduzido gera (580x720x650)', gerou and raiz is not None, f'avisos={avisos}')
    arm = raiz.btm_armario
    check('insert reduzido tem spec válido', spec_mod.validate(ops.spec_do_armario(raiz)) == [],
          f'{spec_mod.validate(ops.spec_do_armario(raiz))}')
    vao_w = float(arm.largura) - float(arm.medida_b_mm)
    vao_p = float(arm.profundidade) - float(arm.medida_a_mm)
    check('vão morto visível nos dois eixos (>= 150 mm)',
          vao_w >= VAO_MINIMO - 1e-9 and vao_p >= VAO_MINIMO - 1e-9,
          f'vão {vao_w:g}x{vao_p:g} mm (A={arm.medida_a_mm:g} B={arm.medida_b_mm:g})')
    poligono = cantos_mod.pontos_l(float(arm.largura), float(arm.profundidade),
                                   float(arm.medida_a_mm), float(arm.medida_b_mm), 'DIR')
    # O vão morto do DIR fica à ESQUERDA (x -B/2; o do ESQ, à direita, +B/2): a perna do DIR
    # é a da direita, então o vão é o retângulo x -W/2..W/2-B, y 0..P-A.
    centro_vao = (-float(arm.medida_b_mm) / 2.0,
                  (float(arm.profundidade) - float(arm.medida_a_mm)) / 2.0)
    check('o centro do vão morto fica fora do footprint em L',
          not _dentro(centro_vao[0], centro_vao[1], poligono),
          f'centro={centro_vao} poligono={poligono}')
    portas = _portas(raiz)
    check('o L inserido tem as duas portas do mockup (uma por braço)',
          len(portas) == 2
          and any('braço da frente' in item.name for item in portas)
          and any('lateral do canto em L' in item.name for item in portas),
          f'portas={[item.name for item in portas]}')
    check('insert BASE não flutua com o cursor no ar (z do piso)',
          abs(float(raiz.location.z)) < 1e-9, f'z={raiz.location.z}')
    check('insert sem parede por perto mantém o Y do cursor',
          abs(float(raiz.location.y) - 1.146) < 1e-6, f'y={raiz.location.y}')

    # (b) Editar a largura pelo painel regenera a caixa real + clamp re-proporciona B. -----------
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    raiz2, gerou2, _avisos2 = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ')
    check('insert padrão gera (950x720x950)', gerou2 and raiz2 is not None, '')
    caixa_antes = _caixa_geral_mm(raiz2)
    largura_antes = caixa_antes[1][0] - caixa_antes[0][0]
    raiz2.caff_l_cabinet.largura = 700.0
    regenerou = _tique_duplo(raiz2, ctx)
    caixa_depois = _caixa_geral_mm(raiz2)
    largura_depois = caixa_depois[1][0] - caixa_depois[0][0]
    check('editar largura pelo painel regenera a caixa real (950 -> 700)',
          regenerou and abs(largura_depois - 700.0) < TOL_CAIXA,
          f'regenerou={regenerou} antes={largura_antes:g} depois={largura_depois:g}')
    raiz2.caff_l_cabinet.largura = 580.0
    _tique_duplo(raiz2, ctx)
    arm2 = raiz2.btm_armario
    check('clamp re-proporciona B ao encolher W (B=430, vão 150 mm)',
          abs(float(arm2.medida_b_mm) - 430.0) < 1e-9
          and abs(float(arm2.largura) - float(arm2.medida_b_mm) - 150.0) < 1e-9,
          f'B={arm2.medida_b_mm:g} aviso={raiz2.caff_l_cabinet.aviso!r}')
    check('clamp avisa no painel o valor ajustado',
          'Medida B' in str(raiz2.caff_l_cabinet.aviso), f'aviso={raiz2.caff_l_cabinet.aviso!r}')

    # (c) Gerar recusado: não marca como gerada, erro visível, edição nova retenta. --------------
    contrato = getattr(ctx.scene, 'btm_armario_contrato', None)
    check('a cena tem contrato de chapas semeado', contrato is not None and contrato.configurado, '')
    estado = live_mod._estado(raiz2)
    gerada_antes = estado.get('gerada')
    contrato.configurado = False
    raiz2.caff_l_cabinet.largura = 600.0
    regenerou = _tique_duplo(raiz2, ctx)
    estado = live_mod._estado(raiz2)
    check('tique com Gerar recusado não regenera', regenerou is False, f'regenerou={regenerou}')
    check('assinatura recusada NÃO é marcada como gerada',
          estado.get('gerada') == gerada_antes and estado.get('tentada') is not None,
          f'gerada={estado.get("gerada")} tentada={estado.get("tentada")}')
    erro = live_mod.erro_regeneracao(raiz2)
    check('erro da regeneração fica disponível para o painel principal',
          bool(erro) and 'contrato' in erro.lower(), f'erro={erro!r}')
    check('painel principal mostra o erro (fonte)',
          'Não consegui gerar' in (Path(__file__).resolve().parents[1] / 'caffmob_draw'
                                  / 'armario_v2' / 'panel.py').read_text(encoding='utf-8'),
          '')
    check('tique não retenta a mesma assinatura recusada (timer não gira em falso)',
          live_mod.tique(raiz2, ctx) is False, '')
    contrato.configurado = True
    raiz2.caff_l_cabinet.largura = 620.0
    regenerou = _tique_duplo(raiz2, ctx)
    check('edição nova após o conserto retenta e regenera',
          regenerou and live_mod.erro_regeneracao(raiz2) == '',
          f'regenerou={regenerou} erro={live_mod.erro_regeneracao(raiz2)!r}')
    caixa_final = _caixa_geral_mm(raiz2)
    check('a caixa final acompanha a última edição (620)',
          abs((caixa_final[1][0] - caixa_final[0][0]) - 620.0) < TOL_CAIXA,
          f'caixa={caixa_final}')

    # (d) Previews claros, DIR/ESQ diferentes por azimute, regenerar_previews no cache. -----------
    png_dir = thumbs_render.render_modelo(ctx, 'canto_l_dir_950', 'COZ',
                                         saida=str(destino / 'canto_l_dir_950.png'))
    png_esq = thumbs_render.render_modelo(ctx, 'canto_l_esq_950', 'COZ',
                                         saida=str(destino / 'canto_l_esq_950.png'))
    check('render do L direito devolve PNG', png_dir is not None and os.path.isfile(png_dir), '')
    check('render do L esquerdo devolve PNG', png_esq is not None and os.path.isfile(png_esq), '')
    if png_dir is not None and png_esq is not None:
        lum_dir, cob_dir = _luminancia_media(png_dir)
        lum_esq, cob_esq = _luminancia_media(png_esq)
        check('preview do L direito é claro (luminância média acima do limiar)',
              lum_dir >= LUMINANCIA_MINIMA, f'luminância={lum_dir:.3f} cobertura={cob_dir:.2f}')
        check('preview do L esquerdo é claro (luminância média acima do limiar)',
              lum_esq >= LUMINANCIA_MINIMA, f'luminância={lum_esq:.3f} cobertura={cob_esq:.2f}')
        diferenca = _diferenca_media(png_dir, png_esq)
        # O azimute é por lado (DIR 225°, ESQ 135°) para os dois mostrarem o mesmo aspecto
        # (frente + vão aberto): os renders ficam quase idênticos entre si (medido 0,0025).
        # Não são idênticos: a diferença acima de zero prova que o azimute muda por lado —
        # modelo espelhado + câmera espelhada dão o mesmo aspecto, e só a câmera espelhada
        # (225° vs 135°) produz isso. O teste antigo media a assimetria de cada render com o
        # próprio espelho (~0,09), mas ela era o sombreamento do STUDIO, não a geometria: em
        # FLAT a assimetria cai para ~0,004 (a silhueta do L visto na diagonal é quase simétrica)
        # e o piso 0,02 não vale mais — por isso o azimute agora se prova pela diferença DIR/ESQ.
        check('L direito e esquerdo mostram o mesmo aspecto (frente + vão aberto)',
              diferenca < 0.05, f'diferença média={diferenca:.4f}')
        check('L direito e esquerdo diferem pelo azimute (não são o mesmo render)',
              diferenca > 0.0005, f'diferença média={diferenca:.4f}')
    renderizados, falhas = thumbs_render.regenerar_previews(['canto_l_dir_950'],
                                                            acabamento='BRANCO')
    check('regenerar_previews devolve o id renderizado sem falhas',
          renderizados == ['canto_l_dir_950'] and falhas == [],
          f'renderizados={renderizados} falhas={falhas}')
    cache_png = thumbs_render.caminho('canto_l_dir_950')
    check('regenerar_previews grava no cache do usuário',
          os.path.isfile(cache_png), f'cache={cache_png}')
    renderizados, falhas = thumbs_render.regenerar_previews(['canto_l_dir_950'],
                                                            acabamento='MADEIRADO')
    check('regenerar_previews aceita acabamento madeirado',
          renderizados == ['canto_l_dir_950'] and falhas == [], f'falhas={falhas}')
    if os.path.isfile(cache_png):
        diferenca = _diferenca_media(str(destino / 'canto_l_dir_950.png'), cache_png)
        check('preview madeirado difere do branco', diferenca >= DIFERENCA_MINIMA,
              f'diferença média={diferenca:.4f}')
    renderizados, falhas = thumbs_render.regenerar_previews(['modelo_que_nao_existe'])
    check('regenerar_previews marca id desconhecido como falha sem travar',
          renderizados == [] and falhas == ['modelo_que_nao_existe'],
          f'renderizados={renderizados} falhas={falhas}')
    renderizados, falhas = thumbs_render.regenerar_previews(['canto_l_dir_950'],
                                                            acabamento='ROXO')
    check('regenerar_previews recusa acabamento desconhecido',
          renderizados == [] and falhas == ['canto_l_dir_950'],
          f'renderizados={renderizados} falhas={falhas}')
    # caminho_leitura: vence o mais novo (cache recém-renderizado vs embutido).
    embutido = previews_galeria.caminho('canto_l_dir_950')
    leitura = previews_galeria.caminho_leitura('canto_l_dir_950')
    check('caminho_leitura prefere o cache mais novo ao embutido',
          leitura == cache_png, f'leitura={leitura} cache={cache_png}')
    if os.path.isfile(embutido):
        mtime_antigo = os.path.getmtime(embutido)
        try:
            os.utime(embutido, (mtime_antigo + 3600.0, mtime_antigo + 3600.0))
            leitura = previews_galeria.caminho_leitura('canto_l_dir_950')
            check('caminho_leitura prefere o embutido quando ele é o mais novo',
                  leitura == embutido, f'leitura={leitura} embutido={embutido}')
        finally:
            os.utime(embutido, (mtime_antigo, mtime_antigo))
    # thumbs_gpu: textura guardada vale para a data do arquivo; arquivo novo invalida.
    estado_gpu = thumbs_gpu_mod._state
    tex_falso = object()
    prova = destino / 'prova.png'
    prova.write_bytes(b'\x89PNG\r\n\x1a\n')
    estado_gpu['tex']['prova'] = tex_falso
    estado_gpu['mtime']['prova'] = os.path.getmtime(prova)
    check('thumbs_gpu devolve a textura guardada quando o arquivo não mudou',
          thumbs_gpu_mod.texture('prova', str(prova)) is tex_falso, '')
    estado_gpu['tex']['prova'] = tex_falso
    estado_gpu['mtime']['prova'] = 1.0
    os.utime(prova, (2000000000.0, 2000000000.0))
    check('thumbs_gpu descarta a textura quando o arquivo muda (re-enfileira)',
          thumbs_gpu_mod.texture('prova', str(prova)) is None
          and 'prova' in estado_gpu['queued'], '')
    thumbs_gpu_mod.free()

    # (e) 1P = 2P por decisão do mockup (prova, não bug). -----------------------------------------
    dados_1p = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('canto_l_dir_950', 'COZ'), 'COZ')
    dados_2p = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('canto_l_2p_dir_950', 'COZ'), 'COZ')
    check('os dois presets do L entregam 2 folhas (mockup: uma porta por braço)',
          dados_1p['folhas'] == 2 and dados_2p['folhas'] == 2,
          f"1p={dados_1p['folhas']} 2p={dados_2p['folhas']}")
    raiz_1p, gerou_1p, _ = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ')
    raiz_2p, gerou_2p, _ = galeria_v2.inserir(ctx, 'canto_l_2p_dir_950', 'COZ')
    # O Blender sufixa nomes duplicados na sessão (.002, .003): compara o nome base.
    def _base(nome):
        partes = nome.rsplit('.', 1)
        return partes[0] if len(partes) == 2 and partes[1].isdigit() else nome
    portas_1p = sorted(_base(item.name) for item in _portas(raiz_1p)) if gerou_1p else []
    portas_2p = sorted(_base(item.name) for item in _portas(raiz_2p)) if gerou_2p else []
    check('1P e 2P geram as mesmas duas portas móveis',
          gerou_1p and gerou_2p and portas_1p == portas_2p and len(portas_1p) == 2,
          f'1p={portas_1p} 2p={portas_2p}')

    # (f) Snap de parede no insert e L sempre pelo v2. --------------------------------------------
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 1.5369, 1.245))
    parede = ctx.active_object
    parede.scale = (1.75, 0.075, 1.245)
    parede['IS_WALL_BP'] = True
    bpy.context.view_layer.update()
    # Face sul da parede em Y=1461,9 mm; cursor a 316 mm dela, dentro do vão em X.
    # O insert padrão tem A=550 mm: o fundo (raiz − A) encosta na face.
    ctx.scene.cursor.location = (0.0, 1.146, 0.0)
    raiz3, gerou3, _ = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ')
    check('insert perto da parede encosta o fundo nela (Y = face + A)',
          gerou3 and abs(float(raiz3.location.y) - (1461.9 + 550.0) / 1000.0) < 1e-6,
          f'y={raiz3.location.y}')
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    raiz4, gerou4, _ = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ')
    check('insert longe da parede (> 600 mm) mantém o Y do cursor',
          gerou4 and abs(float(raiz4.location.y)) < 1e-6, f'y={raiz4.location.y}')
    ctx.scene.cursor.location = (0.0, 1.146, 0.0)
    raiz5, gerou5, _ = galeria_v2.inserir(ctx, 'ilha_2p_800', 'COZ')
    check('ilha perto da parede NÃO encosta nela',
          gerou5 and abs(float(raiz5.location.y) - 1.146) < 1e-6, f'y={raiz5.location.y}')
    bpy.data.objects.remove(parede, do_unlink=True)
    # L sempre pelo v2, mesmo com a preferência desligada.
    from caffmob_draw.armario_v2 import galeria as galeria_mod
    original = galeria_mod.preferencia_ligada
    galeria_mod.preferencia_ligada = lambda: False
    try:
        falso = types.SimpleNamespace(
            line='COZ', width_mm=0.0, height_mm=0.0, depth_mm=0.0,
            report=lambda *args, **kwargs: None)
        modelo_l = types.SimpleNamespace(kind='MODULE', corner_kind='L', id='canto_l_dir_950')
        modelo_reto = types.SimpleNamespace(kind='MODULE', corner_kind='NONE', id='balcao_1p')
        ok_l = popover_mod.BTM_OT_LibraryInsertModel._tentar_v2(falso, ctx, modelo_l)
        check('L usa o caminho v2 mesmo com a preferência desligada', ok_l is True, '')
        check('retangular sem preferência continua fora do v2 (cai no legado)',
              popover_mod.BTM_OT_LibraryInsertModel._tentar_v2(falso, ctx, modelo_reto) is False, '')
    finally:
        galeria_mod.preferencia_ligada = original

    # (g) Geometria do L: lateral do lado do canto entre as bases + traseira painel de verdade.
    # O insert nasce com A=B=550 (braço do preset); a medida é editada pelo painel (o caminho
    # ao vivo do Leonardo: medida_a/medida_b 300) e o tique duplo regenera.
    def _caixa_esperada(raiz, nome_peca, esperado):
        peca = _peca_por_nome(raiz, nome_peca)
        if peca is None:
            return False, f'peça {nome_peca!r} não existe'
        ctx.view_layer.update()
        (mn, mx) = _caixa_mm(peca)
        ok = all(_dentro_tolerancia(mn[i], esperado[0][i]) and _dentro_tolerancia(mx[i], esperado[1][i])
                 for i in range(3))
        return ok, f'{nome_peca}: bbox {mn}..{mx} esperado {esperado}'

    def _l_800_300(ctx, modelo_id):
        ctx.scene.cursor.location = (0.0, 0.0, 0.0)
        raiz, gerou, _ = galeria_v2.inserir(ctx, modelo_id, 'COZ', largura=800.0, altura=700.0,
                                            profundidade=800.0)
        if not gerou or raiz is None:
            return None, f'insert {modelo_id} falhou'
        raiz.caff_l_cabinet.medida_a = 300.0
        raiz.caff_l_cabinet.medida_b = 300.0
        _tique_duplo(raiz, ctx)
        return raiz, ''

    raiz_g, detalhe_g = _l_800_300(ctx, 'canto_l_dir_950')
    check('L 800x800 A=B=300 (DIR) insere e regenera com as medidas do painel',
          raiz_g is not None, detalhe_g)
    if raiz_g is not None:
        # Perna à direita: lateral direita é a face externa da perna (y -A..P-A) entre as
        # bases (z 15..685); lateral esquerda é a do braço da frente (y -A..0); traseira é o
        # painel do fim da perna (x W/2-B..W/2-15, espessura 15 mm em Y, z entre as bases).
        for nome, esperado in (
                ('Lateral direita', ((385.0, -300.0, 15.0), (400.0, 500.0, 685.0))),
                ('Lateral esquerda', ((-400.0, -300.0, 15.0), (-385.0, 0.0, 685.0))),
                ('Traseira do braço lateral', ((100.0, 485.0, 15.0), (385.0, 500.0, 685.0)))):
            ok, detalhe = _caixa_esperada(raiz_g, nome, esperado)
            check(f'L DIR 800: {nome} com bbox certa', ok, detalhe)
        # A traseira é painel de verdade: 15 mm de espessura (Y) e B-15 = 285 mm de comprimento (X).
        traseira = _peca_por_nome(raiz_g, 'Traseira do braço lateral')
        if traseira is not None:
            ctx.view_layer.update()
            (mn, mx) = _caixa_mm(traseira)
            check('traseira do braço lateral tem espessura 15 mm e comprimento B-15 (285 mm)',
                  _dentro_tolerancia(mx[1] - mn[1], 15.0) and _dentro_tolerancia(mx[0] - mn[0], 285.0),
                  f'espessura={mx[1] - mn[1]:g} comprimento={mx[0] - mn[0]:g}')
    raiz_e, detalhe_e = _l_800_300(ctx, 'canto_l_esq_950')
    check('L 800x800 A=B=300 (ESQ) insere e regenera com as medidas do painel',
          raiz_e is not None, detalhe_e)
    if raiz_e is not None:
        for nome, esperado in (
                ('Lateral esquerda', ((-400.0, -300.0, 15.0), (-385.0, 500.0, 685.0))),
                ('Lateral direita', ((385.0, -300.0, 15.0), (400.0, 0.0, 685.0))),
                ('Traseira do braço lateral', ((-385.0, 485.0, 15.0), (-100.0, 500.0, 685.0)))):
            ok, detalhe = _caixa_esperada(raiz_e, nome, esperado)
            check(f'L ESQ 800: {nome} com bbox certa', ok, detalhe)
    # O caso do Leonardo (579,54 x 509,82 x 650, A=B=300): W=579,54, H=509,82, P=650.
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    raiz_c, gerou_c, _ = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ',
                                            largura=579.54, altura=509.82, profundidade=650.0)
    check('L do Leonardo (579,54x509,82x650) insere', gerou_c and raiz_c is not None, '')
    if raiz_c is not None:
        raiz_c.caff_l_cabinet.medida_a = 300.0
        raiz_c.caff_l_cabinet.medida_b = 300.0
        _tique_duplo(raiz_c, ctx)
        for nome, esperado in (
                ('Lateral direita', ((274.77, -300.0, 15.0), (289.77, 350.0, 494.82))),
                ('Lateral esquerda', ((-289.77, -300.0, 15.0), (-274.77, 0.0, 494.82))),
                ('Traseira do braço lateral', ((-10.23, 335.0, 15.0), (274.77, 350.0, 494.82)))):
            ok, detalhe = _caixa_esperada(raiz_c, nome, esperado)
            check(f'L do Leonardo: {nome} com bbox certa', ok, detalhe)

    # (h) Todos os presets em L inserem com peças de bbox não degenerada; nenhum fica sem peças.
    presets_l = ['canto_l_dir_950', 'canto_l_2p_dir_950', 'canto_l_esq_950', 'canto_l_2p_esq_950',
                 'canto_l_balcao', 'canto_l_aereo',
                 'sup_baixo_l_dir_800', 'sup_baixo_l_2p_dir_800', 'sup_baixo_l_esq_800',
                 'sup_baixo_l_2p_esq_800', 'sup_medio_l_dir_800', 'sup_medio_l_2p_dir_800',
                 'sup_medio_l_esq_800', 'sup_medio_l_2p_esq_800', 'sup_alto_l_dir_800',
                 'sup_alto_l_2p_dir_800', 'sup_alto_l_esq_800', 'sup_alto_l_2p_esq_800']
    for modelo_id in presets_l:
        ctx.scene.cursor.location = (0.0, 0.0, 0.0)
        raiz_l, gerou_l, _ = galeria_v2.inserir(ctx, modelo_id, 'COZ')
        if not gerou_l or raiz_l is None:
            check(f'preset L {modelo_id} insere com peças', False, 'não gerou')
            continue
        ctx.view_layer.update()
        pecas_l = _pecas(raiz_l)
        degeneradas = []
        for peca in _estruturais(raiz_l):
            (mn, mx) = _caixa_mm(peca)
            if any(mx[i] - mn[i] <= 1.0 for i in range(3)):
                degeneradas.append(_base_nome(peca.name))
        check(f'preset L {modelo_id} insere com peças de bbox não degenerada',
              spec_mod.validate(ops.spec_do_armario(raiz_l)) == [] and len(pecas_l) >= 10
              and not degeneradas,
              f'peças={len(pecas_l)} degeneradas={degeneradas}')
    # Spec inválido no insert: nenhuma raiz fica na cena (o guarda do contorno vermelho).
    raiz_inv, gerou_inv, probs_inv = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ', largura=100.0)
    check('insert com spec inválido (W=100) não deixa raiz sem peças na cena',
          raiz_inv is None and gerou_inv is False and len(probs_inv) > 0,
          f'raiz={raiz_inv} problemas={probs_inv}')

    # (i) Overlay sem peças geradas: não desenha contorno, mostra o erro. -------------------------
    # O insert semeia o contrato antes de gerar, então o contrato desligado sozinho não recusa
    # o insert: a semeadura é neutralizada aqui para o Gerar recusar de verdade (o caminho que
    # deixava a raiz sem peças ao vivo, só com o contorno vermelho do overlay).
    semear_original = ops.semear_contrato
    ops.semear_contrato = lambda _cena: None
    try:
        contrato.configurado = False
        ctx.scene.cursor.location = (0.0, 0.0, 0.0)
        raiz_sem, gerou_sem, _ = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ')
    finally:
        ops.semear_contrato = semear_original
        contrato.configurado = True
    check('Gerar recusado (contrato) devolve a raiz como rascunho sem peças',
          gerou_sem is False and raiz_sem is not None and _pecas(raiz_sem) == [],
          f'gerou={gerou_sem} peças={len(_pecas(raiz_sem)) if raiz_sem is not None else "?"}')
    if raiz_sem is not None:
        check('overlay não vê peças geradas na raiz recusada',
              overlay_mod.tem_pecas_geradas(raiz_sem) is False, '')
        mensagem = overlay_mod.mensagem_sem_pecas(raiz_sem)
        check('overlay mostra o erro em vez do contorno (mensagem não vazia)',
              bool(mensagem) and ('Sem peças geradas' in mensagem or 'contrato' in mensagem.lower()),
              f'mensagem={mensagem!r}')
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    raiz_ok, gerou_ok, _ = galeria_v2.inserir(ctx, 'canto_l_dir_950', 'COZ')
    check('overlay vê peças geradas no L inserido depois do conserto',
          gerou_ok and raiz_ok is not None and overlay_mod.tem_pecas_geradas(raiz_ok) is True, '')

    print(('FALHAS: ' + ', '.join(FALHAS)) if FALHAS else 'TODOS OS CHECKS PASSARAM', flush=True)
    if FALHAS:
        print('blender_111_fix_l_inserido_previews: FALHOU', flush=True)
        sys.exit(1)
    print('blender_111_fix_l_inserido_previews: OK', flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print('blender_111_fix_l_inserido_previews: FALHOU', flush=True)
    sys.exit(1)
