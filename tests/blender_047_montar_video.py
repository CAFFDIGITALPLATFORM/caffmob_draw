"""Monta o vídeo da simulação 047 a partir dos frames (roda com o python3 do sistema, não no Blender).

    python3 tests/blender_047_montar_video.py

Lê `_reversa_forward/simulação-editor/frames/frames.json`, legenda cada frame com PIL (faixa com o número, o passo
e a descrição), monta `simulacao-editor.mp4` com ffmpeg (0,5 fps: 2 s por passo) e escreve `index.html` com a
sequência passo a passo. Os PNGs, o MP4 e o HTML ficam fora do git (não commitar): só o roteiro e este script são
versionados.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / '_reversa_forward' / 'simulação-editor'
PASTA_FRAMES = PASTA / 'frames'
PASTA_LEGENDADOS = PASTA_FRAMES / 'legendados'
VIDEO = PASTA / 'simulacao-editor.mp4'
HTML = PASTA / 'index.html'

COR_FAIXA = (31, 42, 42)        # ink CAFF #1F2A2A
COR_TEXTO = (255, 248, 241)     # cream CAFF #FFF8F1
COR_FUNDO = (236, 238, 242)
ALTURA_FAIXA = 52


def _fonte(tamanho):
    from PIL import ImageFont

    for caminho in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        try:
            return ImageFont.truetype(caminho, tamanho)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def legendar(manifesto):
    """PNGs com a faixa de legenda em `frames/legendados/`; devolve quantos foram feitos."""
    from PIL import Image, ImageDraw

    PASTA_LEGENDADOS.mkdir(parents=True, exist_ok=True)
    fonte = _fonte(20)
    feitos = 0
    for item in manifesto:
        origem = PASTA_FRAMES / item['arquivo']
        destino = PASTA_LEGENDADOS / item['arquivo']
        if not origem.exists():
            print(f"sem frame: {origem}", flush=True)
            continue
        imagem = Image.open(origem).convert('RGB')
        legenda = f"{item['n']:02d} — {item['descricao']}"
        if len(legenda) > 95:
            legenda = legenda[:92] + '…'
        saida = Image.new('RGB', (imagem.width, imagem.height + ALTURA_FAIXA), COR_FUNDO)
        saida.paste(imagem, (0, 0))
        desenho = ImageDraw.Draw(saida)
        desenho.rectangle([0, imagem.height, imagem.width, imagem.height + ALTURA_FAIXA], fill=COR_FAIXA)
        desenho.text((12, imagem.height + 14), legenda, font=fonte, fill=COR_TEXTO)
        saida.save(destino)
        feitos += 1
    return feitos


def montar_video():
    """MP4 com ffmpeg a partir dos frames legendados; None sem ffmpeg."""
    ffmpeg = shutil.which('ffmpeg')
    if ffmpeg is None:
        return None
    if VIDEO.exists():
        VIDEO.unlink()
    comando = [ffmpeg, '-y', '-framerate', '0.5', '-pattern_type', 'glob', '-i',
               str(PASTA_LEGENDADOS / '*.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
               '-movflags', '+faststart', str(VIDEO)]
    resultado = subprocess.run(comando, capture_output=True, text=True)
    if resultado.returncode != 0:
        print(resultado.stderr[-2000:], flush=True)
        return None
    return VIDEO


def escrever_html(manifesto, video):
    """Página simples com a sequência passo a passo (usa os frames legendados)."""
    figuras = []
    for item in manifesto:
        figuras.append(
            f'<figure><img src="frames/legendados/{item["arquivo"]}" alt="{item["descricao"]}">'
            f'<figcaption><b>{item["n"]:02d} — {item["passo"]}</b> — {item["descricao"]}</figcaption></figure>')
    video_html = ('<p><a href="simulacao-editor.mp4">Vídeo da simulação (MP4, 2 s por passo)</a></p>'
                  if video is not None else
                  '<p>Sem ffmpeg nesta máquina: o vídeo não foi montado — a sequência de imagens abaixo é o registro.</p>')
    html = ('<!DOCTYPE html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
            '<title>Simulação do editor de armário — CAFFMob Draw (047)</title>\n'
            '<style>body{font-family:sans-serif;background:#eceef2;color:#1f2a2a;max-width:760px;margin:0 auto;'
            'padding:24px}figure{background:#fff;border:1px solid #d8dce3;margin:0 0 24px;padding:12px}'
            'img{width:100%}figcaption{margin-top:8px;font-size:15px}a{color:#d35400}</style>\n</head>\n<body>\n'
            '<h1>Simulação do editor de armário — CAFFMob Draw (047)</h1>\n'
            '<p>Ensaio headless que alimenta o modal do editor com eventos sintéticos (clique, arraste, teclas, '
            'timer) e renderiza a cena 3D a cada passo. Roteiro: '
            '<code>tests/blender_047_editor_usuario_simulado.py</code>.</p>\n' + video_html + '\n'
            + '\n'.join(figuras) + '\n</body>\n</html>\n')
    HTML.write_text(html, encoding='utf-8')
    return HTML


def main():
    manifesto_path = PASTA_FRAMES / 'frames.json'
    if not manifesto_path.exists():
        print(f'sem manifesto: rode o teste 047 antes ({manifesto_path})', flush=True)
        return 1
    manifesto = json.loads(manifesto_path.read_text(encoding='utf-8'))
    feitos = legendar(manifesto)
    print(f'{feitos} frames legendados em {PASTA_LEGENDADOS}', flush=True)
    video = montar_video()
    if video is not None:
        print(f'vídeo: {video}', flush=True)
    else:
        print('sem ffmpeg: vídeo não montado', flush=True)
    print(f'página: {escrever_html(manifesto, video)}', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
