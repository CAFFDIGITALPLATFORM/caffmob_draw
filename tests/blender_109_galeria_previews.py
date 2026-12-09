"""Previews embutidos da galeria no Blender (backlog 2026-12-08: nada gerado na hora).

    blender --background --factory-startup --python tests/blender_109_galeria_previews.py

1. existe um PNG válido 256×256 com alfa para cada um dos 92 armários do catálogo, em
   `armario_v2/thumbnails/<id>.png` (cobertura de alfa entre 10% e 95%, mais de 15 cores);
2. os previews são pixel-únicos o bastante (76 medidos; os repetidos são modelos cuja geometria
   externa é idêntica no ângulo 3/4 — L 1P/2P pelo modelo do mockup, ilha vista da frente, LED
   (a fita é fina e emissiva: não registra pixels distintos no still 256 px em FLAT, embora o
   nicho gere o LED de verdade — item 4), bifold fechado, pia sem prateleira);
3. a galeria resolve os PNGs sem gerar nada em tempo de execução (`icon_id` devolve o ícone, nada
   entra na fila de render, o cache não ganha arquivos);
4. por amostragem, o preview corresponde ao armário: a torre é alta (bbox alfa mais alta que larga
   por mais de 2×), o L tem pegada maior que o balcão retangular de mesma largura, e o nicho com
   LED tem o LED de verdade no armário gerado;
5. o render não deixa órfãos: renderizar um modelo numa pasta temporária devolve as contagens de
   objetos/coleções/cenas ao ponto de partida.
"""

import hashlib
import os
import sys
import tempfile
from array import array
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2, previews  # noqa: E402
from caffmob_draw.library_panel import thumbs_render  # noqa: E402

FALHAS = []
PASTA = Path(previews.PASTA)
# Piso de pixel-únicos: 74 medidos; as repetições legítimas estão documentadas no cabeçalho.
MIN_UNICOS = 70


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA ") + nome, detalhe, flush=True)
    if not ok:
        FALHAS.append(nome)


def estatisticas(caminho):
    """(largura, altura, cobertura de alfa, cores distintas, hash amostrado) do PNG.

    Amostra 1 pixel a cada 25 (não 101): o render branco de estúdio tem menos tons por pixel que o
    MatCap antigo, e a amostra esparsa subcontava os modelos pequenos (a torre_forno, com 18% de
    cobertura, dava 13 cores em 119 amostras — 35 em 484). O limiar continua > 15 cores.
    """
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        visiveis = 0
        cores = set()
        amostra = bytearray()
        for i in range(0, total, 4 * 25):
            r, g, b, a = pixels[i], pixels[i + 1], pixels[i + 2], pixels[i + 3]
            amostra += bytes((int(r * 255), int(g * 255), int(b * 255), int(a * 255)))
            if a > 0.5:
                visiveis += 1
                cores.add((round(r, 2), round(g, 2), round(b, 2)))
        amostras = total // (4 * 25) + 1
        return (largura, altura, visiveis / max(1, amostras), len(cores),
                hashlib.sha256(bytes(amostra)).hexdigest()[:12])
    finally:
        bpy.data.images.remove(imagem)


def caixa_alfa(caminho):
    """(largura, altura) da caixa dos pixels opacos do PNG (leitura completa)."""
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        x_min, x_max, y_min, y_max = largura, -1, altura, -1
        for indice in range(0, total, 4):
            if pixels[indice + 3] > 0.5:
                pixel = indice // 4
                x, y = pixel % largura, pixel // largura
                x_min = min(x_min, x)
                x_max = max(x_max, x)
                y_min = min(y_min, y)
                y_max = max(y_max, y)
        if x_max < 0:
            return 0, 0
        return x_max - x_min + 1, y_max - y_min + 1
    finally:
        bpy.data.images.remove(imagem)


def luminancia_media(caminho):
    """Luminância média dos pixels opacos do PNG (0..255).

    O branco do acabamento padrão (238,238,235) renderiza ~193 em FLAT; o STUDIO antigo o
    escurecia até ~115 (cinza médio) e o MatCap até ~90. Piso 150 separa o branco do cinza.
    """
    imagem = bpy.data.images.load(caminho, check_existing=False)
    try:
        largura, altura = imagem.size[:]
        total = largura * altura * 4
        pixels = array('f', bytes(4 * total))
        imagem.pixels.foreach_get(pixels)
        soma = 0.0
        visiveis = 0
        for indice in range(0, total, 4):
            if pixels[indice + 3] > 0.5:
                soma += (0.2126 * pixels[indice] + 0.7152 * pixels[indice + 1]
                         + 0.0722 * pixels[indice + 2]) * 255.0
                visiveis += 1
        return soma / max(1, visiveis)
    finally:
        bpy.data.images.remove(imagem)


def contagem():
    return (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.collections),
            len(bpy.data.scenes), len(bpy.data.all_ids))


def main():
    modelos = galeria_v2.modelos('')
    ids = [str(modelo.id) for modelo in modelos]
    check("catálogo tem 92 armários", len(ids) == 92, "{} modelos".format(len(ids)))

    # 1. Um PNG válido para cada armário.
    hashes = set()
    for modelo_id in ids:
        caminho = PASTA / (modelo_id + ".png")
        if not caminho.is_file():
            check("preview embutido de {}".format(modelo_id), False, "PNG ausente")
            continue
        largura, altura, cobertura, cores, amostra = estatisticas(str(caminho))
        hashes.add(amostra)
        check("preview de {} é 256x256 com alfa".format(modelo_id),
              (largura, altura) == (256, 256) and 0.10 < cobertura < 0.95 and cores > 15,
              "{}x{} alfa {:.0%} {} cores".format(largura, altura, cobertura, cores))
    check("previews pixel-únicos (piso {})".format(MIN_UNICOS), len(hashes) >= MIN_UNICOS,
          "{} únicos em {}".format(len(hashes), len(ids)))

    # 2. A galeria resolve os PNGs sem gerar nada em tempo de execução.
    # Em `--background` o preview carrega, mas o `icon_id` fica 0 (só há ícone com janela real):
    # aqui confere o carregamento (pixels e tamanho); o ícone é conferido quando há janela.
    cache_antes = set(os.listdir(thumbs_render.cache_dir()))
    for modelo_id in ids:
        previo = previews.carregar(modelo_id)
        check("galeria carrega o preview de {}".format(modelo_id),
              previo is not None and tuple(previo.image_size) == (256, 256), "")
        if not bpy.app.background:
            check("galeria resolve o ícone de {}".format(modelo_id),
                  previo is not None and previo.icon_id != 0, "")
        check("nada enfileirado para {}".format(modelo_id),
              thumbs_render.enfileirar(modelo_id) is False, "")
    check("cache não ganha arquivos ao carregar a galeria",
          set(os.listdir(thumbs_render.cache_dir())) == cache_antes, "")
    check("nenhum timer de render ligado", thumbs_render._timer is False, "")

    # 3. Por amostragem, o preview corresponde ao armário.
    # Brancos, não cinza: a amostra (L dos dois lados, balcão 3 portas, gaveteiro) tem
    # luminância média acima de 150 — o STUDIO antigo dava ~115 e o MatCap ~90.
    for modelo_id in ('canto_l_dir_950', 'canto_l_esq_950', 'balcao_3p', 'gaveteiro_3g'):
        lum = luminancia_media(str(PASTA / (modelo_id + ".png")))
        check("preview de {} é branco (luminância > 150)".format(modelo_id), lum > 150,
              "luminância {:.0f}".format(lum))
    # L direito e esquerdo diferem pelo azimute (225° vs 135°): o recorte aparece de lados
    # opostos; 1P/2P do mesmo lado continuam idênticos por decisão do mockup (item 2).
    _, _, _, _, hash_dir = estatisticas(str(PASTA / "canto_l_dir_950.png"))
    _, _, _, _, hash_esq = estatisticas(str(PASTA / "canto_l_esq_950.png"))
    check("L direito e esquerdo diferem pelo azimute", hash_dir != hash_esq,
          "dir {} esq {}".format(hash_dir, hash_esq))
    largura_torre, altura_torre = caixa_alfa(str(PASTA / "torre.png"))
    check("torre é alta no preview", altura_torre > 2.0 * max(1, largura_torre),
          "bbox {}x{}".format(largura_torre, altura_torre))
    largura_l, _altura_l = caixa_alfa(str(PASTA / "canto_l_balcao.png"))
    largura_ret, _altura_ret = caixa_alfa(str(PASTA / "balcao_2p.png"))
    check("L tem pegada maior que o balcão retangular",
          largura_l > largura_ret, "L {}px × retangular {}px".format(largura_l, largura_ret))
    antes_inserir = set(bpy.data.all_ids)
    raiz, gerou, _avisos = galeria_v2.inserir(bpy.context, 'nicho_led_600', 'COZ')
    check("nicho com LED gera o armário", raiz is not None and gerou, "")
    if raiz is not None:
        leds = [obj for obj in [raiz] + list(raiz.children_recursive)
                if obj.get('IS_LED_SYSTEM')]
        check("nicho com LED tem o LED de verdade", len(leds) > 0, "{} objetos LED".format(len(leds)))
        # Desfaz o inserido com a mesma régua do render (diferença de blocos): só apagar os objetos
        # deixaria as malhas e os materiais como órfãos na sessão.
        for obj in [raiz] + list(raiz.children_recursive):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.batch_remove(list(set(bpy.data.all_ids) - antes_inserir))

    # 4. O render não deixa órfãos.
    antes = contagem()
    with tempfile.TemporaryDirectory(prefix="caffmob_preview_109_") as tmp:
        caminho = thumbs_render.render_modelo(bpy.context, 'balcao_1p', 'COZ',
                                              saida=os.path.join(tmp, "balcao_1p.png"))
        check("render de isolamento grava o PNG", caminho is not None and os.path.isfile(caminho),
              caminho or "")
    depois = contagem()
    check("render não deixa órfãos", antes == depois, "antes {} depois {}".format(antes, depois))
    check("sem cena temporária restante",
          not any(c.name.startswith('_caffmob_miniatura') for c in bpy.data.scenes), "")
    check("sem coleção temporária restante",
          not any(c.name.startswith('_caffmob_miniatura') for c in bpy.data.collections), "")

    if FALHAS:
        print("blender_109_galeria_previews: FALHOU ({} falhas)".format(len(FALHAS)), flush=True)
        if bpy.app.background:
            raise SystemExit(1)
        os._exit(1)
    print("blender_109_galeria_previews: OK", flush=True)
    if not bpy.app.background:
        os._exit(0)


main()
