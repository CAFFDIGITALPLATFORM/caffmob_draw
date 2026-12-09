"""Menu do objeto na viewport (116, PR 2, Leonardo 2026-12-09 11:01 -03).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_116_menu_contexto.py

- O menu aparece para o armário em L (raiz e peça dele), para qualquer armário v2 reto
  (gaveteiro, balcão, aéreo) e para um componente, com o título e as ações certas (Mover, Fixar,
  Abrir editor / Retexturizar); não aparece para luz/câmera.
- O menu abre sempre no mesmo ponto fixo (canto superior direito) e pode ficar minimizado: o
  estado persiste entre seleções e restaura ao tocar na barra minimizada.
- Editar a largura pelo campo do menu (a mesma prop `caff_l_cabinet.largura` que o menu desenha)
  muda a malha de verdade, pelo caminho ao vivo (dois tiques do debounce).
- Fixar no balcão em L flutuante (os valores do print do Leonardo: cota inferior 2490 mm,
  afastamento 1482,84 mm) gruda no piso e na parede (cota 0, afastamento 0); no aéreo, pendura
  na altura de projeto (1500 mm) e encosta na parede, sem derrubar no piso.
- Fixar no componente flutuante desce a base da caixa até z = 0.
- A abertura automática não abre nada sem janela (`--background`) e não levanta erro; o timer
  devolve None.

O diálogo em si (`invoke_props_dialog`) não abre em `--background` — a abertura e o desenho ao
vivo só se confirmam ao vivo, no Blender do Leonardo.
"""

import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401

from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import live as live_mod  # noqa: E402
from caffmob_draw.ui import menu_contexto as menu_mod  # noqa: E402

FALHAS = []
TOL = 0.01


def check(nome, ok, detalhe=""):
    print(("OK   " if ok else "FALHA") + f" {nome}" + (f" — {detalhe}" if detalhe and not ok else ""),
          flush=True)
    if not ok:
        FALHAS.append(nome)


def _caixa_mm(obj):
    """(mínimo, máximo) da malha em milímetros no mundo (precisa de `view_layer.update()` antes)."""
    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    return ((min(c.x for c in cantos) * 1000.0, min(c.y for c in cantos) * 1000.0,
             min(c.z for c in cantos) * 1000.0),
            (max(c.x for c in cantos) * 1000.0, max(c.y for c in cantos) * 1000.0,
             max(c.z for c in cantos) * 1000.0))


def _pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def _caixa_geral_mm(raiz):
    """Caixa envolvente das peças do corpo, em milímetros no mundo (sem o rodapé, que vive abaixo de z=0)."""
    caixas = [_caixa_mm(obj) for obj in _pecas(raiz)
              if obj.btm_armario_parte.papel != 'RODAPE']
    return ((min(c[0][0] for c in caixas), min(c[0][1] for c in caixas), min(c[0][2] for c in caixas)),
            (max(c[1][0] for c in caixas), max(c[1][1] for c in caixas), max(c[1][2] for c in caixas)))


def _tique_duplo(raiz, ctx):
    """Dois tiques do debounce (registra a assinatura e regenera); devolve o segundo resultado."""
    live_mod.tique(raiz, ctx)
    return live_mod.tique(raiz, ctx)


def _novo_l(ctx, modelo='canto_l_dir_950'):
    """L gerado na cena com as medidas do catálogo; marca a assinatura como gerada (como o 110)."""
    ele, gerou, _avisos = galeria_v2.inserir(ctx, modelo)
    ctx.view_layer.update()
    estado = live_mod._estado(ele)
    if estado is not None:
        estado['gerada'] = live_mod.assinatura_spec(ele)
        estado['anterior'] = estado['gerada']
    return ele, gerou


def _acoes(info):
    return {acao[0]: acao[1] for acao in info['acoes']}


def _ativar(ctx, obj):
    ctx.view_layer.objects.active = obj
    obj.select_set(True)


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)
    # O `_blender_env` já registra o addon inteiro (inclusive este módulo, via `ui/__init__.py`);
    # registrar de novo levanta ValueError — só registra se ainda não estiver (mesmo padrão do 110).
    try:
        menu_mod.register()
        _registrei = True
    except ValueError:
        _registrei = False

    # (a) O menu do L: raiz, peça dele e ações. -----------------------------------------------
    ele, gerou = _novo_l(ctx)
    check("L direito 950 gera na cena", gerou, "")
    grupo = ele.caff_l_cabinet
    check("L tem o grupo caff_l_cabinet", grupo is not None, "")
    info = menu_mod.conteudo_menu(ele)
    check("menu da raiz do L é o painel do L", info is not None and info['tipo'] == 'L'
          and info['titulo'] == "Armário em L", f"{info}")
    acoes = _acoes(info)
    check("menu do L tem Mover, Fixar e Abrir editor",
          acoes.get('MOVER') == 'caffmob.armario_v2_place_choose'
          and acoes.get('FIXAR') == 'caffmob.menu_contexto_fixar'
          and acoes.get('EDITOR') == 'caffmob.cabinet_editor', f"{info['acoes']}")
    check("deve_mostrar(raiz do L)", menu_mod.deve_mostrar(ele), "")
    peca = _pecas(ele)[0]
    info_peca = menu_mod.conteudo_menu(peca)
    check("menu de uma peça do L é o painel do L (sobe para a raiz)",
          info_peca is not None and info_peca['tipo'] == 'L' and info_peca['raiz'] is ele, "")

    # (b) Editar a largura pelo campo do menu muda a malha (caminho ao vivo). ------------------
    (x0, _y0, _z0), (x1, _y1, _z1) = _caixa_geral_mm(ele)
    largura_antes = x1 - x0
    check("caixa geral inicial é 950 x 950", abs(largura_antes - 950.0) < TOL
          and abs((_caixa_geral_mm(ele)[1][1] - _caixa_geral_mm(ele)[0][1]) - 950.0) < TOL,
          f"caixa={_caixa_geral_mm(ele)}")
    grupo.largura = 600.0
    check("largura 950 → 600 pelo campo do menu muda a malha (dois tiques)",
          _tique_duplo(ele, ctx)
          and abs((_caixa_geral_mm(ele)[1][0] - _caixa_geral_mm(ele)[0][0]) - 600.0) < TOL,
          f"caixa={_caixa_geral_mm(ele)}")

    # (c) Fixar no balcão flutuante (os valores do print do Leonardo). -------------------------
    grupo.cota_inferior = 2490.0
    grupo.afastamento_parede = 1482.84
    check("balcão flutuante antes do Fixar (cota 2490, afastamento 1482,84)",
          abs(grupo.cota_inferior - 2490.0) < TOL
          and abs(grupo.afastamento_parede - 1482.84) < TOL, "")
    _ativar(ctx, ele)
    resultado = bpy.ops.caffmob.menu_contexto_fixar()
    check("Fixar executa no balcão em L", 'FINISHED' in resultado, f"{resultado}")
    check("Fixar gruda o balcão no piso e na parede",
          abs(grupo.cota_inferior - 0.0) < TOL and abs(grupo.afastamento_parede - 0.0) < TOL
          and abs(ele.location.z) < 1e-9 and abs(ele.location.y) < 1e-9,
          f"cota={grupo.cota_inferior}, afastamento={grupo.afastamento_parede}, "
          f"location={tuple(ele.location)}")

    # (d) Fixar no aéreo: pendura na altura de projeto, sem derrubar no piso. ------------------
    aereo, gerou_aereo = _novo_l(ctx, 'canto_l_aereo')
    check("aéreo em L gera na cena", gerou_aereo, "")
    grupo_aereo = aereo.caff_l_cabinet
    tipo_aereo = str(getattr(aereo.btm_cabinet, 'cabinet_type', '') or '').upper()
    check("aéreo tem cabinet_type WALL", tipo_aereo == 'WALL', f"tipo={tipo_aereo}")
    grupo_aereo.cota_inferior = 2490.0
    grupo_aereo.afastamento_parede = 1482.84
    _ativar(ctx, aereo)
    resultado = bpy.ops.caffmob.menu_contexto_fixar()
    check("Fixar executa no aéreo", 'FINISHED' in resultado, f"{resultado}")
    check("Fixar pendura o aéreo a 1500 mm e encosta na parede",
          abs(grupo_aereo.cota_inferior - 1500.0) < TOL
          and abs(grupo_aereo.afastamento_parede - 0.0) < TOL,
          f"cota={grupo_aereo.cota_inferior}, afastamento={grupo_aereo.afastamento_parede}")

    # (e) O menu do componente e o Fixar no piso. ----------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(3.0, 0.0, 2.0))
    cubo = ctx.view_layer.objects.active
    _ativar(ctx, cubo)
    info_cubo = menu_mod.conteudo_menu(cubo)
    check("menu do cubo é o das medidas do componente",
          info_cubo is not None and info_cubo['tipo'] == 'COMPONENTE'
          and info_cubo['titulo'] == "Medidas do componente", f"{info_cubo}")
    acoes_cubo = _acoes(info_cubo)
    check("menu do componente tem Mover, Fixar e Retexturizar",
          acoes_cubo.get('MOVER') == 'caffmob.move_over_toggle'
          and acoes_cubo.get('FIXAR') == 'caffmob.menu_contexto_fixar'
          and acoes_cubo.get('RETEXTURIZAR') == 'caffmob.object_retexture_finish',
          f"{info_cubo['acoes']}")
    check("base do cubo flutuante está a 1000 mm do piso",
          abs(_caixa_mm(cubo)[0][2] - 1000.0) < TOL, f"caixa={_caixa_mm(cubo)}")
    resultado = bpy.ops.caffmob.menu_contexto_fixar()
    check("Fixar executa no componente", 'FINISHED' in resultado, f"{resultado}")
    check("Fixar desce o componente até a base tocar o piso",
          abs(_caixa_mm(cubo)[0][2] - 0.0) < TOL, f"caixa={_caixa_mm(cubo)}")

    # (f) Sem menu para luz/câmera; auto-show sem janela não faz nada. --------------------------
    bpy.ops.object.light_add(type='SUN', location=(0.0, 0.0, 3.0))
    sol = ctx.view_layer.objects.active
    check("luz não tem menu", menu_mod.conteudo_menu(sol) is None
          and not menu_mod.deve_mostrar(sol), "")
    bpy.ops.object.camera_add(location=(0.0, 0.0, 3.0))
    camera = ctx.view_layer.objects.active
    check("câmera não tem menu", menu_mod.conteudo_menu(camera) is None, "")
    _ativar(ctx, ele)
    check("auto-show sem janela não abre nada nem levanta erro",
          menu_mod._tique_auto() is None, "")
    menu_mod.on_active_changed()
    check("on_active_changed sem janela não levanta erro", True, "")

    # (g) O operador do menu recusa sem janela; o poll exige objeto com menu. -------------------
    _ativar(ctx, ele)
    check("poll do menu é True no L",
          menu_mod.BTM_OT_MenuContexto.poll(ctx), "")
    _ativar(ctx, camera)
    check("poll do menu é False na câmera",
          not menu_mod.BTM_OT_MenuContexto.poll(ctx), "")
    check("poll do Fixar é False na câmera",
          not menu_mod.BTM_OT_MenuContextoFixar.poll(ctx), "")

    # (h) A janela abre sempre no mesmo ponto fixo, no canto superior direito (item 4, 15:24 -03).
    # A âncora não segue o objeto (o truque da PR #91, que ancorava junto ao objeto, foi retirado a
    # pedido do Leonardo): é função só do tamanho da região. O popup aberto não pode ser
    # reposicionado ao vivo (não há API) — só a abertura e a reabertura usam o ponto fixo.
    ponto = menu_mod._ponto_fixo(1872.0, 1080.0)
    check("o ponto fixo fica no canto superior direito (margem 16)",
          abs(ponto[0] - (1872.0 - 190.0 - 16.0)) < TOL and abs(ponto[1] - (1080.0 - 16.0)) < TOL,
          f"{ponto}")
    check("o ponto fixo não depende do objeto: é o mesmo em qualquer seleção",
          menu_mod._ponto_fixo(1872.0, 1080.0) == ponto, "")
    ponto = menu_mod._ponto_fixo(100.0, 100.0)
    check("região estreita: o ponto fixo não sai da região",
          0.0 <= ponto[0] <= 100.0 and 0.0 <= ponto[1] <= 100.0, f"{ponto}")
    # A ancoragem move o cursor para o ponto fixo (contexto falso com window/region).
    from types import SimpleNamespace

    chamadas = []
    janela = SimpleNamespace(cursor_warp=lambda x, y: chamadas.append((x, y)))
    regiao = SimpleNamespace(width=1872, height=1080, x=0, y=0)
    menu_mod._ancorar_posicao_fixa(SimpleNamespace(window=janela, region=regiao))
    check("a ancoragem move o cursor para o ponto fixo",
          chamadas == [(1666, 1064)], f"{chamadas}")
    check("sem janela a ancoragem não faz nada nem levanta erro",
          menu_mod._ancorar_posicao_fixa(SimpleNamespace(window=None, region=None)) is None, "")
    # Minimizar persiste entre seleções (item 4, 15:50 -03): gravar e ler de volta é o que uma
    # seleção nova faz ao abrir o menu.
    menu_mod._gravar_minimizado(ctx, True)
    check("minimizar grava: uma seleção nova já lê minimizado",
          menu_mod._ler_minimizado(ctx) is True, "")
    menu_mod._gravar_minimizado(ctx, False)
    check("restaurar grava: a seleção nova lê expandido",
          menu_mod._ler_minimizado(ctx) is False, "")
    anotacao_min = menu_mod.BTM_OT_MenuContexto.__annotations__.get('minimizado')
    check("o operador do menu tem a propriedade minimizado", anotacao_min is not None, "")
    anotacao_aba = menu_mod.BTM_OT_MenuContexto.__annotations__.get('aba')
    itens_aba = {item[0] for item in anotacao_aba.keywords['items']} if anotacao_aba is not None else set()
    check("o operador do menu tem as abas ESTRUTURA, TEXTURA e VEIO",
          itens_aba == {'ESTRUTURA', 'TEXTURA', 'VEIO'}, f"{itens_aba}")
    # (i) O menu abre para qualquer armário v2, não só para o L (item 4, 16:02 -03). --------------
    # Gaveteiro 3 gavetas do vídeo (680 x 400 x 600 mm).
    gaveteiro, gerou_gav, _avisos = galeria_v2.inserir(ctx, 'gaveteiro_3g', largura=680.0,
                                                       altura=600.0, profundidade=400.0)
    ctx.view_layer.update()
    check("gaveteiro 3 gavetas gera na cena", gerou_gav, "")
    info_gav = menu_mod.conteudo_menu(gaveteiro)
    check("menu do gaveteiro abre (tipo ARMARIO)",
          info_gav is not None and info_gav['tipo'] == 'ARMARIO' and info_gav['raiz'] is gaveteiro,
          f"{info_gav}")
    check("menu do gaveteiro tem Mover, Fixar e Abrir editor (sem Origem, que é do L)",
          _acoes(info_gav).get('MOVER') == 'caffmob.armario_v2_place_choose'
          and _acoes(info_gav).get('FIXAR') == 'caffmob.menu_contexto_fixar'
          and _acoes(info_gav).get('EDITOR') == 'caffmob.cabinet_editor'
          and 'ORIGEM' not in _acoes(info_gav), f"{info_gav['acoes']}")
    armario_gav = gaveteiro.btm_armario
    check("menu do gaveteiro mostra as medidas dele (680 x 400 x 600)",
          abs(armario_gav.largura - 680.0) < TOL and abs(armario_gav.profundidade - 400.0) < TOL
          and abs(armario_gav.altura - 600.0) < TOL,
          f"{armario_gav.largura} x {armario_gav.profundidade} x {armario_gav.altura}")
    peca_gav = _pecas(gaveteiro)[0]
    info_peca_gav = menu_mod.conteudo_menu(peca_gav)
    check("menu de uma peça do gaveteiro é o do armário",
          info_peca_gav is not None and info_peca_gav['tipo'] == 'ARMARIO'
          and info_peca_gav['raiz'] is gaveteiro, "")
    armario_gav.cota_inferior_mm = 2490.0
    armario_gav.afastamento_mm = 1482.84
    _ativar(ctx, gaveteiro)
    resultado = bpy.ops.caffmob.menu_contexto_fixar()
    check("Fixar executa no gaveteiro", 'FINISHED' in resultado, f"{resultado}")
    check("Fixar gruda o gaveteiro no piso e na parede",
          abs(armario_gav.cota_inferior_mm - 0.0) < TOL
          and abs(armario_gav.afastamento_mm - 0.0) < TOL
          and abs(gaveteiro.location.z) < 1e-9, f"cota={armario_gav.cota_inferior_mm}")
    balcao, gerou_bal, _avisos = galeria_v2.inserir(ctx, 'gabinete_banho')
    ctx.view_layer.update()
    info_bal = menu_mod.conteudo_menu(balcao)
    check("menu do balcão reto abre (tipo ARMARIO)",
          info_bal is not None and info_bal['tipo'] == 'ARMARIO', f"{info_bal}")
    aereo2, gerou_aer, _avisos = galeria_v2.inserir(ctx, 'aereo_2p')
    ctx.view_layer.update()
    info_aer = menu_mod.conteudo_menu(aereo2)
    check("menu do aéreo reto abre (tipo ARMARIO)",
          info_aer is not None and info_aer['tipo'] == 'ARMARIO', f"{info_aer}")
    aereo2.btm_armario.cota_inferior_mm = 2490.0
    _ativar(ctx, aereo2)
    resultado = bpy.ops.caffmob.menu_contexto_fixar()
    check("Fixar no aéreo reto pendura a 1500 mm",
          'FINISHED' in resultado and abs(aereo2.btm_armario.cota_inferior_mm - 1500.0) < TOL,
          f"{resultado} cota={aereo2.btm_armario.cota_inferior_mm}")
    info_l = menu_mod.conteudo_menu(ele)
    check("menu do L continua sendo o de L (sem regressão)",
          info_l is not None and info_l['tipo'] == 'L' and 'ORIGEM' in _acoes(info_l), f"{info_l}")

    # Reabrir ao fim do Mover: o timer do menu é agendado e a guarda de "já mostrado" é limpa.
    menu_mod._ultimo_mostrado = ele.name
    menu_mod.reabrir_apos_mover()
    check("reabrir após o Mover limpa o último mostrado e agenda o timer do menu",
          menu_mod._ultimo_mostrado == "" and bpy.app.timers.is_registered(menu_mod._tique_auto), "")
    # O `_encerrar` do Mover (confirmar) reabre o menu: chama com um substituto, como o 118.
    from types import SimpleNamespace

    from caffmob_draw.armario_v2 import ops_placement as place_mod

    menu_mod._ultimo_mostrado = ele.name
    falso = SimpleNamespace(_root=ele, _cage=None, _ocultos=None, _area=None, _region=None,
                            _rv3d=None, _original=None, report=lambda *a, **k: None)
    falso._limpar = lambda: place_mod.BTM_OT_ArmarioV2PlaceChoose._limpar(falso)
    place_mod.BTM_OT_ArmarioV2PlaceChoose._encerrar(falso, ctx, True)
    check("o fim do Mover (confirmar) agenda a reabertura do menu",
          menu_mod._ultimo_mostrado == "" and bpy.app.timers.is_registered(menu_mod._tique_auto), "")
    menu_mod._ultimo_mostrado = ele.name
    place_mod.BTM_OT_ArmarioV2PlaceChoose._encerrar(falso, ctx, False)
    check("o fim do Mover (cancelar) também agenda a reabertura do menu",
          menu_mod._ultimo_mostrado == "" and bpy.app.timers.is_registered(menu_mod._tique_auto), "")

    menu_mod.unregister() if _registrei else None
    print(f"116: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        raise SystemExit(f"116 FALHOU: {FALHAS}")
    print("116 OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
