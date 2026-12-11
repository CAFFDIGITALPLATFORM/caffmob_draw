"""Prova visual 129: composição PIL a partir dos retângulos reais do modelo.

O GPU offscreen não inicializa nesta VM; como na PR #104, a composição é desenhada com PIL
usando a mesma geometria/rótulos que o desenho GPU usa. Rodar no Blender:
    blender --background --factory-startup --python tests/render_129_prova.py
Saída: ~/workspace/verificacao-menu-conta-129/*.png
"""

import os
import sys
from pathlib import Path

import bpy
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import layout_core, style  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402
from caffmob_draw.ui import menu_contexto_overlay as overlay  # noqa: E402

SAIDA = Path.home() / "workspace" / "verificacao-menu-conta-129"
FONTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTE_NEGRITO = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fonte(tamanho, negrito=False):
    caminho = FONTE_NEGRITO if negrito and os.path.exists(FONTE_NEGRITO) else FONTE
    return ImageFont.truetype(caminho, tamanho) if os.path.exists(caminho) else ImageFont.load_default()


def cor(rgba):
    alfa = rgba[3] if len(rgba) > 3 else 1.0
    fundo = style.SURFACE[:3]
    return tuple(int((max(0.0, min(1.0, rgba[i])) * alfa + fundo[i] * (1.0 - alfa)) * 255)
                 for i in range(3))


def caixa(draw, retangulo, altura_canvas, fundo, borda=None, raio=8):
    x, y, w, h = retangulo
    topo = altura_canvas - (y + h)
    draw.rounded_rectangle([x, topo, x + w, topo + h], radius=raio, fill=cor(fundo),
                           outline=cor(borda) if borda else None, width=1)
    return x, topo, w, h


def texto(draw, valor, x, y_topo, tamanho=12, tinta=None, negrito=False, max_w=None):
    valor = str(valor or "")
    f = fonte(tamanho, negrito)
    if max_w:
        while valor and draw.textlength(valor, font=f) > max_w:
            valor = valor[:-1]
    draw.text((x, y_topo), valor, font=f, fill=cor(tinta or style.TEXT))


def texto_centro(draw, valor, retangulo, altura_canvas, tamanho=11, tinta=None, negrito=False):
    x, y, w, h = retangulo
    f = fonte(tamanho, negrito)
    largura = draw.textlength(str(valor), font=f)
    topo = altura_canvas - (y + h) + (h - tamanho) / 2.0 - 1
    draw.text((x + max(4, (w - largura) / 2.0), topo), str(valor), font=f,
              fill=cor(tinta or style.TEXT))


def fundo_viewport(largura, altura):
    imagem = Image.new("RGB", (largura, altura), (62, 66, 70))
    draw = ImageDraw.Draw(imagem)
    for x in range(0, largura, 48):
        draw.line([(x, 0), (x, altura)], fill=(72, 76, 80))
    for y in range(0, altura, 48):
        draw.line([(0, y), (largura, y)], fill=(72, 76, 80))
    draw.rectangle([90, altura - 210, 470, altura - 90], fill=(226, 218, 205), outline=(180, 170, 155))
    draw.rectangle([120, altura - 330, 440, altura - 215], fill=(238, 232, 222), outline=(190, 180, 165))
    return imagem, draw


def desenhar_menu(modelo, largura, altura, caminho):
    imagem, draw = fundo_viewport(largura, altura)
    painel = modelo['painel']
    caixa(draw, painel, altura, style.SURFACE, style.BORDER_STRONG, 10)
    cab = modelo['partes']['cabecalho']
    caixa(draw, cab, altura, style.SURFACE_RAISED, style.BORDER, 8)
    logo = (cab[0] + 12, cab[1] + (cab[3] - 24) / 2.0, 24, 24)
    caixa(draw, logo, altura, style.ACCENT, None, 6)
    texto_centro(draw, "M", logo, altura, 13, style.ACCENT_INK, True)
    info = modelo['info']
    subtitulo = "{} · {}".format(info['titulo'], info['objeto'].name) if info else "Selecione um objeto"
    texto(draw, "Menu do objeto", cab[0] + 46, altura - (cab[1] + cab[3]) + 7, 15, style.TEXT, True,
          cab[2] - 96)
    texto(draw, subtitulo, cab[0] + 46, altura - (cab[1] + cab[3]) + 28, 10, style.TEXT_MUTED,
          False, cab[2] - 96)
    if modelo['minimizado']:
        botao = (painel[0] + painel[2] - 42, painel[1] + (painel[3] - 30) / 2.0, 30, 30)
        caixa(draw, botao, altura, style.SURFACE_RAISED, style.BORDER, 5)
        texto_centro(draw, "▢", botao, altura, 13, style.TEXT_MUTED)
        imagem.save(caminho)
        return
    for elemento in modelo['elementos']:
        ret = elemento['retangulo']
        topo = altura - (ret[1] + ret[3])
        if elemento['tipo'] == 'minimizar':
            caixa(draw, ret, altura, style.SURFACE_RAISED, style.BORDER, 5)
            texto_centro(draw, "−", ret, altura, 15, style.TEXT_MUTED)
        elif elemento['tipo'] == 'aba':
            caixa(draw, ret, altura, style.ACCENT_TINT if elemento.get('ativo') else style.SURFACE_RAISED,
                  style.ACCENT if elemento.get('ativo') else style.BORDER, 6)
            texto_centro(draw, elemento['rotulo'], ret, altura, 11, style.TEXT, elemento.get('ativo'))
        elif elemento.get('rodape') or elemento['tipo'] == 'alternar':
            caixa(draw, (ret[0], ret[1] + 3, ret[2], ret[3] - 6), altura, style.SURFACE_RAISED,
                  style.BORDER, 5)
            texto(draw, elemento['rotulo'], ret[0] + 10, topo + 8, 11, style.TEXT, False, ret[2] - 96)
            pill = (ret[0] + ret[2] - 76, ret[1] + (ret[3] - 20) / 2.0, 66, 20)
            caixa(draw, pill, altura, style.ACCENT_TINT if elemento.get('ativo') else style.SURFACE_SUNKEN,
                  None, 10)
            texto_centro(draw, elemento['valor'], pill, altura, 9,
                         style.SUCCESS if elemento.get('ativo') else style.TEXT_MUTED)
        elif elemento['tipo'] == 'secao':
            texto(draw, elemento['rotulo'].upper(), ret[0], topo + 7, 9, style.TEXT_SUBTLE, True)
            draw.line([(ret[0], topo + ret[3] - 3), (ret[0] + ret[2], topo + ret[3] - 3)],
                      fill=cor(style.BORDER))
        elif elemento['tipo'] == 'info':
            caixa(draw, (ret[0], ret[1] + 3, ret[2], ret[3] - 6), altura, style.SURFACE_SUNKEN, None, 5)
            texto(draw, elemento['rotulo'], ret[0] + 10, topo + 8, 11, style.TEXT_MUTED, False, ret[2] - 20)
        elif elemento['tipo'] == 'campo':
            texto(draw, elemento['rotulo'], ret[0] + 2, topo + 9, 11, style.TEXT_MUTED, False, ret[2] * 0.42)
            for _chave, sub, rotulo, _ativo, _ligado in overlay._sub_retangulos(elemento, 1.0):
                caixa(draw, sub, altura, style.SURFACE_RAISED, style.BORDER, 5)
                texto_centro(draw, rotulo, sub, altura, 11, style.TEXT)
        elif elemento['tipo'] in ('botoes', 'veio-peca'):
            if elemento['tipo'] == 'veio-peca':
                texto(draw, elemento['rotulo'], ret[0] + 2, topo + 9, 11, style.TEXT, False, ret[2] - 190)
                texto(draw, elemento['valor'], ret[0] + ret[2] - 176, topo + 9, 11, style.TEXT_MUTED)
            for _chave, sub, rotulo, ativo, _ligado in overlay._sub_retangulos(elemento, 1.0):
                caixa(draw, sub, altura, style.ACCENT_TINT if ativo else style.SURFACE_RAISED,
                      style.ACCENT if ativo else style.BORDER, 5)
                texto_centro(draw, rotulo, sub, altura, 11, style.TEXT)
    imagem.save(caminho)


def desenhar_conta(logado, caminho):
    largura, altura = 980, 680
    imagem = Image.new("RGB", (largura, altura), cor(style.SURFACE))
    draw = ImageDraw.Draw(imagem)
    lay = layout_core.max_layout((24.0, 24.0, 932.0, 632.0), 1.0, lambda t: len(t) * 7.0,
                                 [('BLOCKS', 'Blocos'), ('TEXTURES', 'Texturas')],
                                 'Leonardo Lima' if logado else 'Entrar com a conta CAFF Mob')
    caixa(draw, lay.rect, altura, style.SURFACE, style.BORDER_STRONG, 10)
    caixa(draw, lay.header, altura, style.SURFACE_RAISED, style.BORDER, 8)
    texto(draw, "Biblioteca", lay.title[0], altura - (lay.header[1] + lay.header[3]) + 9, 15,
          style.TEXT, True)
    for chave, ret in lay.tabs:
        texto(draw, 'Blocos' if chave == 'BLOCKS' else 'Texturas', ret[0],
              altura - (ret[1] + ret[3]) + 10, 12, style.TEXT if chave == 'BLOCKS' else style.TEXT_SUBTLE)
    caixa(draw, lay.search, altura, style.SURFACE_SUNKEN, style.BORDER, 5)
    texto(draw, "Buscar acabamento…", lay.search[0] + 12, altura - (lay.search[1] + lay.search[3]) + 5,
          11, style.TEXT_SUBTLE)
    caixa(draw, lay.account, altura, style.SURFACE_SUNKEN, style.BORDER, 10)
    ax, ay, _aw, ah = lay.account
    draw.ellipse([ax + 8, altura - (ay + ah) + 8, ax + 15, altura - (ay + ah) + 15],
                 fill=cor(style.SUCCESS if logado else style.TEXT_SUBTLE))
    texto(draw, 'Leonardo Lima' if logado else 'Entrar com a conta CAFF Mob', ax + 20,
          altura - (ay + ah) + 5, 11, style.TEXT_MUTED, False, lay.account[2] - 24)
    caixa_conta = layout_core.account_box_layout(lay, 1.0, signed_in=logado)
    caixa(draw, caixa_conta.box, altura, style.SURFACE, style.BORDER_STRONG, 10)
    caixa(draw, caixa_conta.close, altura, style.SURFACE_RAISED, style.BORDER, 5)
    texto_centro(draw, '×', caixa_conta.close, altura, 13, style.TEXT_MUTED)
    avatar = caixa_conta.avatar
    draw.ellipse([avatar[0], altura - (avatar[1] + avatar[3]), avatar[0] + avatar[2],
                  altura - avatar[1]], fill=cor(style.ACCENT_TINT), outline=cor(style.BORDER))
    texto_centro(draw, 'LL' if logado else '?', avatar, altura, 13, style.ACCENT, True)
    texto(draw, 'Leonardo Lima' if logado else 'Nenhum usuário', avatar[0] + 56,
          altura - (avatar[1] + avatar[3]) + 2, 15, style.TEXT, True, caixa_conta.box[2] - 120)
    status = caixa_conta.status
    caixa(draw, status, altura, style.ACCENT_TINT if logado else style.SURFACE_SUNKEN, None, 10)
    texto_centro(draw, 'Logado' if logado else 'Deslogado', status, altura, 10,
                 style.SUCCESS if logado else style.TEXT_MUTED, True)
    linhas = [
        ('Usuário', 'Leonardo Lima' if logado else '—'),
        ('Conta', 'CAFF Digital' if logado else '—'),
        ('Sessão desde', '2026-12-11 15:00' if logado else '—'),
    ]
    for (rotulo, valor), ret in zip(linhas, caixa_conta.rows):
        topo = altura - (ret[1] + ret[3])
        texto(draw, rotulo, ret[0], topo + 5, 11, style.TEXT_SUBTLE)
        texto(draw, valor, ret[0] + 112, topo + 5, 11, style.TEXT, False, ret[2] - 112)
        draw.line([(ret[0], topo + ret[3]), (ret[0] + ret[2], topo + ret[3])], fill=cor(style.BORDER))
    botoes = [
        (caixa_conta.login, 'Entrar com a conta CAFF Mob', True),
        (caixa_conta.logout, 'Sair da conta', False),
        (caixa_conta.offline_selected, 'Baixar categoria', False),
        (caixa_conta.offline_all, 'Baixar todas', False),
    ]
    for ret, rotulo, principal in botoes:
        if ret is None:
            continue
        caixa(draw, ret, altura, style.ACCENT if principal else style.SURFACE_RAISED,
              None if principal else style.BORDER, 5)
        texto_centro(draw, rotulo, ret, altura, 11, style.ACCENT_INK if principal else style.TEXT)
    imagem.save(caminho)


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    gaveteiro, _gerou, _avisos = galeria_v2.inserir(
        ctx, 'gaveteiro_3g', largura=680.0, altura=600.0, profundidade=400.0)
    ctx.view_layer.update()
    ctx.view_layer.objects.active = gaveteiro
    gaveteiro.select_set(True)
    SAIDA.mkdir(parents=True, exist_ok=True)
    menu_mod._gravar_minimizado(ctx, True)
    desenhar_menu(overlay.modelo(ctx, (0.0, 900.0, 0.0, 560.0), 1.0), 900, 560,
                  SAIDA / "menu-minimizado.png")
    menu_mod._gravar_minimizado(ctx, False)
    ctx.window_manager.btm_menu_contexto_overlay.aba = 'ESTRUTURA'
    ctx.window_manager.btm_menu_contexto_overlay.rolagem = 0.0
    desenhar_menu(overlay.modelo(ctx, (0.0, 900.0, 0.0, 760.0), 1.0), 900, 760,
                  SAIDA / "menu-maximizado.png")
    desenhar_conta(True, SAIDA / "conta-logado.png")
    desenhar_conta(False, SAIDA / "conta-deslogado.png")
    print("129 prova visual em", SAIDA, flush=True)


if __name__ == "__main__":
    main()
