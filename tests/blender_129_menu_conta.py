"""Menu persistente + caixa de sessão da conta (129).

Rodar:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_129_menu_conta.py

Prova o modelo/clica sem janela: casca minimizada no canto, maximizar/minimizar persistindo,
abas e campos do objeto, edição numérica, e o chip da conta abrindo a caixa de sessão sem
entrar/sair direto. O desenho GPU e o clique físico só fecham na UI real.
"""

import sys
import traceback
from pathlib import Path
from unittest.mock import patch

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.library_panel import layout_core, ops_click  # noqa: E402
from caffmob_draw.texture_library import auth, ops_account  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402
from caffmob_draw.ui import menu_contexto_overlay as overlay  # noqa: E402

FALHAS = []
LIMITES = (0.0, 1600.0, 0.0, 900.0)


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def centro(retangulo):
    return retangulo[0] + retangulo[2] / 2.0, retangulo[1] + retangulo[3] / 2.0


def elemento(modelo, chave):
    for item in modelo['elementos']:
        if item['chave'] == chave:
            return item
        for subchave, retangulo, _rotulo, _ativo, _ligado in overlay._sub_retangulos(item, modelo['escala']):
            if subchave == chave:
                return {'chave': subchave, 'retangulo': retangulo}
    return None


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    gaveteiro, gerou, _avisos = galeria_v2.inserir(
        ctx, 'gaveteiro_3g', largura=680.0, altura=600.0, profundidade=400.0)
    ctx.view_layer.update()
    ctx.view_layer.objects.active = gaveteiro
    gaveteiro.select_set(True)
    check("gaveteiro gera para o menu", gerou, "")

    menu_mod._gravar_minimizado(ctx, True)
    modelo_min = overlay.modelo(ctx, LIMITES, 1.0)
    check("menu minimizado fica no canto superior direito",
          modelo_min['minimizado'] and modelo_min['painel'][0] + modelo_min['painel'][2] == 1584.0
          and modelo_min['painel'][1] + modelo_min['painel'][3] == 884.0,
          f"{modelo_min['painel']}")
    check("clique fora do menu segue para a cena",
          overlay.clicar(ctx, 20.0, 20.0, LIMITES, 1.0) is False, "")
    check("clique na barra minimizada maximiza",
          overlay.clicar(ctx, *centro(modelo_min['painel']), LIMITES, 1.0)
          and menu_mod._ler_minimizado(ctx) is False, "")

    modelo = overlay.modelo(ctx, LIMITES, 1.0)
    chaves = {item['chave'] for item in modelo['elementos']}
    check("menu aumentado tem abas Estrutura/Textura/Veio",
          {'aba:ESTRUTURA', 'aba:TEXTURA', 'aba:VEIO'} <= chaves, f"{sorted(chaves)}")
    check("menu aumentado mostra campos e ações do armário",
          elemento(modelo, 'campo:armario:largura') is not None
          and elemento(modelo, 'acao:caffmob.menu_contexto_fixar') is not None
          and elemento(modelo, 'acao:caffmob.cabinet_editor') is not None, "")
    check("menu aumentado compartilha o canto do minimizado",
          modelo['painel'][0] + modelo['painel'][2] == modelo_min['painel'][0] + modelo_min['painel'][2]
          and modelo['painel'][1] + modelo['painel'][3] == modelo_min['painel'][1] + modelo_min['painel'][3],
          "")

    largura_antes = gaveteiro.btm_armario.largura
    mais = elemento(modelo, 'campo:armario:largura:mais')
    check("botão + do campo largura soma 10 mm",
          overlay.clicar(ctx, *centro(mais['retangulo']), LIMITES, 1.0)
          and abs(gaveteiro.btm_armario.largura - (largura_antes + 10.0)) < 0.01,
          f"{largura_antes} -> {gaveteiro.btm_armario.largura}")
    check("edição digitada define a largura",
          overlay.definir_campo(ctx, 'campo:armario:largura', 700.0)
          and abs(gaveteiro.btm_armario.largura - 700.0) < 0.01, "")

    aba_textura = elemento(modelo, 'aba:TEXTURA')
    overlay.clicar(ctx, *centro(aba_textura['retangulo']), LIMITES, 1.0)
    modelo_textura = overlay.modelo(ctx, LIMITES, 1.0)
    check("aba Textura tem busca e aplicar",
          elemento(modelo_textura, 'busca-textura') is not None
          and any(item['chave'].startswith('aplicar') for item in modelo_textura['elementos']), "")
    aba_veio = elemento(modelo_textura, 'aba:VEIO')
    overlay.clicar(ctx, *centro(aba_veio['retangulo']), LIMITES, 1.0)
    modelo_veio = overlay.modelo(ctx, LIMITES, 1.0)
    check("aba Veio lista peças e definir veio",
          any(item['tipo'] == 'veio-peca' for item in modelo_veio['elementos'])
          and elemento(modelo_veio, 'veio:VERTICAL') is not None, "")

    minimizar = elemento(modelo_veio, 'minimizar')
    overlay.clicar(ctx, *centro(minimizar['retangulo']), LIMITES, 1.0)
    check("minimizar persiste para a próxima seleção", menu_mod._ler_minimizado(ctx) is True, "")
    menu_mod._gravar_minimizado(ctx, False)

    # Conta: chip abre a caixa; entrar/sair só pelos botões internos.
    estado_biblioteca = ctx.window_manager.btm_library
    estado_biblioteca.mode = 'MAX'
    estado_biblioteca.account_open = False
    info_logado = {"conectado": True, "nome": "Leonardo Lima", "pessoa": "Leonardo Lima",
                   "titular": "CAFF Digital", "desde": "2026-12-11T15:00:00-03:00",
                   "servidor": "https://mobi.caff.digital", "aguardando": False, "codigo": ""}
    with patch.object(auth, 'account_info', return_value=info_logado), \
            patch.object(auth, 'logout') as logout, patch.object(auth, 'start_login') as login:
        ops_click.max_click(ctx, 'ACCOUNT', None, 0.0, 0.0)
        check("clicar no chip abre a caixa sem deslogar",
              estado_biblioteca.account_open is True and not logout.called and not login.called, "")
        ops_click.max_click(ctx, 'ACCOUNT', None, 0.0, 0.0)
        check("clicar no chip de novo fecha a caixa sem deslogar",
              estado_biblioteca.account_open is False and not logout.called, "")

    lay = layout_core.max_layout((0.0, 0.0, 1200.0, 760.0), 1.0,
                                 lambda texto: len(texto) * 7.0,
                                 [('BLOCKS', 'Blocos'), ('TEXTURES', 'Texturas')], 'Leonardo')
    caixa = layout_core.account_box_layout(lay, 1.0, signed_in=True)
    check("caixa logada expõe sair só dentro dela",
          layout_core.hit_account_box(caixa, *centro(caixa.logout)) == 'ACCOUNT_LOGOUT'
          and layout_core.hit_account_box(caixa, *centro(lay.account)) is None, "")
    caixa_fora = layout_core.account_box_layout(lay, 1.0, signed_in=False)
    check("caixa deslogada expõe entrar e não sair",
          caixa_fora.login is not None and caixa_fora.logout is None, "")

    estado_biblioteca.account_open = False
    with patch.object(auth, 'start_login') as login, patch.object(auth, 'logout') as logout:
        resultado = {'FINISHED'} if ops_account.alternar_caixa_sessao(ctx) else {'CANCELLED'}
        check("operador da conta abre a sessão sem entrar/sair direto",
              'FINISHED' in resultado and estado_biblioteca.account_open is True
              and not login.called and not logout.called,
              f"{resultado} aberto={estado_biblioteca.account_open} modo={estado_biblioteca.mode} "
              f"login={login.called} logout={logout.called}")

    print(f"129: {len(FALHAS)} falha(s): {FALHAS}", flush=True)
    if FALHAS:
        raise SystemExit(f"129 FALHOU: {FALHAS}")
    print("129 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
