"""Editor inline no 3D (108): o editor de armário no painel da viewport, sem a janela em tela cheia.

Cobre o item 1 da análise de usabilidade (2026-12-08):

- o editor abre como painel da sidebar do 3D View (VIEW_3D/UI), sem trocar a área para Image Editor e sem
  criar janela nova (a sessão é inline, `area_ptr` em 0);
- abrir a partir do armário selecionado abre já no armário certo;
- editar uma dimensão regenera o armário no lugar (tique de sincronização, debounced), com as paredes e os
  vizinhos visíveis (a área continua VIEW_3D e nada some da cena);
- editar uma divisão (mover uma prateleira no spec) também regenera;
- fechar com Cancelar restaura o estado da abertura; Aplicar fixa o ponto de retorno; fechar com OK mantém
  as mudanças; fechar não troca a área nem o layout (não há janela para fechar);
- o construtor (`caffmob.cabinet_editor`) abre o inline, não a janela; a janela continua registrada e acessível;
- a aba Estrutura do L desenha as 4 seções do mockup inline, sem os alternadores que só afetam o preview 2D.
Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_108_editor_inline_3d.py
"""
import sys
import traceback
import types
from dataclasses import replace as substituir
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401
from caffmob_draw import hb_types  # noqa: E402
from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2  # noqa: E402
from caffmob_draw.armario_v2 import inline as inline_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import panel as panel_mod  # noqa: E402
from caffmob_draw.armario_v2 import panel_window as panel_window_mod  # noqa: E402
from caffmob_draw.armario_v2 import window as window_mod  # noqa: E402
from caffmob_draw.ui import layout_probe  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _pecas(raiz):
    return [filho for filho in raiz.children if getattr(filho, 'btm_armario_parte', None) is not None]


def _por_papel(raiz, papel):
    return [item for item in _pecas(raiz) if item.btm_armario_parte.papel == papel]


def _por_nome(raiz, texto):
    return [item for item in _pecas(raiz) if texto in item.name]


def _caixa(obj):
    """(mínimo, máximo) da malha em metros no referencial do armário (o objeto nasce na origem)."""
    xs = [canto[0] for canto in obj.bound_box]
    ys = [canto[1] for canto in obj.bound_box]
    zs = [canto[2] for canto in obj.bound_box]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _largura_gerada(raiz):
    """Largura do armário gerado, medida na lateral direita (x máximo da malha, em metros)."""
    laterais = _por_nome(raiz, "Lateral direita")
    if not laterais:
        return None
    return _caixa(laterais[0])[1][0]


def _contexto_falso(ctx, raiz):
    return types.SimpleNamespace(active_object=raiz, scene=ctx.scene, view_layer=ctx.view_layer,
                                 window_manager=ctx.window_manager)


def _desenhar(raiz, ctx):
    """(operadores, textos) do desenho do painel com o layout de sonda."""
    registro = layout_probe.Recorder()
    panel_mod.draw_painel(layout_probe.Probe(registro), _contexto_falso(ctx, raiz))
    operadores = registro.operators()
    textos = [op.get('text', '') or '' for op in operadores]
    return operadores, textos


def _montar_armario(ctx, largura=600.0, altura=720.0, profundidade=350.0):
    raiz = build.criar_raiz(ctx.scene)
    armario = raiz.btm_armario
    armario.largura = largura
    armario.altura = altura
    armario.profundidade = profundidade
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.fundo_ativo = True
    ops.semear_contrato(ctx.scene)
    gerou, avisos = ops.gerar_armario(raiz, ctx)
    return raiz, gerou, avisos


def main():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # O editor vive na sidebar do 3D View; a janela continua sendo Image Editor (acessível, não o padrão).
    check("painel do armário é VIEW_3D/UI (sidebar do 3D)",
          panel_mod.BTM_PT_ArmarioV2.bl_space_type == 'VIEW_3D'
          and panel_mod.BTM_PT_ArmarioV2.bl_region_type == 'UI',
          f"{panel_mod.BTM_PT_ArmarioV2.bl_space_type}/{panel_mod.BTM_PT_ArmarioV2.bl_region_type}")
    check("painel da janela continua IMAGE_EDITOR (a janela existe, só não é o padrão)",
          panel_window_mod.BTM_PT_ArmarioV2WindowHeader.bl_space_type == 'IMAGE_EDITOR')
    for idname in ("caffmob.armario_v2_inline_abrir", "caffmob.armario_v2_inline_modal",
                   "caffmob.armario_v2_inline_aplicar", "caffmob.armario_v2_inline_ok",
                   "caffmob.armario_v2_inline_cancelar"):
        grupo, nome = idname.split('.', 1)
        check(f"operador {idname} registrado", hasattr(getattr(bpy.ops, grupo), nome), idname)
    check("operador da janela continua registrado",
          hasattr(bpy.ops.caffmob, "armario_v2_window_open"))

    # Contexto 3D: uma parede vizinha que tem de continuar na cena, visível, durante toda a edição.
    parede = hb_types.GeoNodeWall()
    parede.create('Parede')
    parede.set_input('Length', 5.0)
    parede.set_input('Thickness', 0.15)
    parede.set_input('Height', 2.5)
    local_parede = tuple(parede.obj.location)

    # Armário gerado 600 x 720 x 350, com a raiz ativa.
    raiz, gerou, avisos = _montar_armario(ctx)
    check("armário 600x720x350 monta gerado", gerou, '; '.join(avisos))
    check("lateral direita gerada em x 0,300 (largura 600)",
          _largura_gerada(raiz) is not None and abs(_largura_gerada(raiz) - 0.300) < 0.002,
          str(_largura_gerada(raiz)))
    ctx.view_layer.objects.active = raiz
    raiz.select_set(True)

    # Sem abrir, o painel é o lançador: tem "Editar no 3D" e não tem OK/Cancelar do editor.
    _ops, textos = _desenhar(raiz, ctx)
    check("sem abrir, o painel é o lançador (Editar no 3D, sem OK do editor)",
          "Editar no 3D" in textos and "OK" not in textos, str(textos))
    check("sem abrir, não há sessão inline", not window_mod.inline_ativo())

    # Abrir o inline: sessão sem janela, no armário certo, sem criar janela nem trocar a área.
    janelas_antes = len(bpy.context.window_manager.windows)
    resultado = bpy.ops.caffmob.armario_v2_inline_abrir()
    s = window_mod.sessao()
    check("abrir o inline termina", resultado == {'FINISHED'}, str(resultado))
    check("sessão inline ativa", window_mod.inline_ativo() and s is not None and bool(s.inline))
    check("sessão sem janela (area_ptr em 0)", s is not None and s.area_ptr == 0 and s.window_ptr == 0)
    check("sessão no armário certo", s is not None and s.armario_root is raiz)
    check("abrir não cria janela", len(bpy.context.window_manager.windows) == janelas_antes,
          f"{janelas_antes} -> {len(bpy.context.window_manager.windows)}")
    check("instantâneo da abertura guardado", s is not None and bool(s.snapshot))
    check("a parede vizinha continua na cena", parede.obj.name in bpy.data.objects
          and tuple(parede.obj.location) == local_parede)

    # Com o editor aberto, o painel desenha o editor (7 abas + OK/Cancelar), não o lançador.
    _ops, textos = _desenhar(raiz, ctx)
    check("aberto, o painel desenha o editor (OK e Cancelar do inline)",
          any(op['name'] == 'caffmob.armario_v2_inline_ok' for op in _ops)
          and any(op['name'] == 'caffmob.armario_v2_inline_cancelar' for op in _ops), str(textos))
    check("aberto, o painel não oferece mais o lançador",
          "Editar no 3D" not in textos, str(textos))

    # Regeneração ao vivo, dimensão: editar a largura regenera o armário no lugar, debounced.
    armario = raiz.btm_armario
    armario.largura = 900.0
    check("1º tique não gera (debounce: espera estabilizar)",
          inline_mod.sincronizar_inline(s, ctx) is False
          and abs(_largura_gerada(raiz) - 0.300) < 0.002,
          str(_largura_gerada(raiz)))
    check("2º tique regenera (lateral direita em 0,450)",
          inline_mod.sincronizar_inline(s, ctx) is True
          and abs(_largura_gerada(raiz) - 0.450) < 0.002,
          str(_largura_gerada(raiz)))
    check("3º tique sem mudança não gera de novo",
          inline_mod.sincronizar_inline(s, ctx) is False
          and abs(_largura_gerada(raiz) - 0.450) < 0.002,
          str(_largura_gerada(raiz)))
    check("a raiz não se moveu e a parede continua lá",
          tuple(raiz.location) == (0.0, 0.0, 0.0) and parede.obj.name in bpy.data.objects)

    # Regeneração ao vivo, divisão: mover uma prateleira no spec regenera a peça no lugar.
    resultado = bpy.ops.caffmob.armario_v2_inserir_prateleira()
    check("inserir prateleira funciona no inline", resultado == {'FINISHED'}, str(resultado))
    prats = _por_papel(raiz, 'PRATELEIRA')
    check("prateleira gerada na cena", len(prats) == 1, f"prats={len(prats)}")
    z_antes = _caixa(prats[0])[0][2] if prats else None
    divisoes = ops.divisoes_do_armario(armario)
    divisoes = [substituir(divisoes[0], posicao=500.0)] + divisoes[1:]
    ops.gravar_divisoes(armario, divisoes)
    inline_mod.sincronizar_inline(s, ctx)
    inline_mod.sincronizar_inline(s, ctx)
    prats = _por_papel(raiz, 'PRATELEIRA')
    check("mover a prateleira no spec regenera a peça (z muda)",
          len(prats) == 1 and z_antes is not None
          and abs(_caixa(prats[0])[0][2] - z_antes) > 0.05,
          f"z {z_antes} -> {_caixa(prats[0])[0][2] if prats else None}")

    # Cancelar restaura o estado da abertura (largura 600, sem prateleira) e fecha o editor.
    resultado = bpy.ops.caffmob.armario_v2_inline_cancelar()
    check("cancelar termina", resultado == {'FINISHED'}, str(resultado))
    check("cancelar restaura a largura da abertura (600)",
          abs(armario.largura - 600.0) < 1e-9, f"largura={armario.largura}")
    check("cancelar tira a prateleira inserida", len(_por_papel(raiz, 'PRATELEIRA')) == 0)
    check("cancelar volta a lateral para 0,300",
          _largura_gerada(raiz) is not None and abs(_largura_gerada(raiz) - 0.300) < 0.002,
          str(_largura_gerada(raiz)))
    check("cancelar encerra a sessão inline", not window_mod.inline_ativo()
          and window_mod.sessao() is None)

    # OK mantém as mudanças e fecha; Aplicar fixa o ponto de retorno sem fechar.
    resultado = bpy.ops.caffmob.armario_v2_inline_abrir()
    s = window_mod.sessao()
    check("reabrir o inline termina", resultado == {'FINISHED'} and window_mod.inline_ativo(),
          str(resultado))
    armario.largura = 750.0
    inline_mod.sincronizar_inline(s, ctx)
    inline_mod.sincronizar_inline(s, ctx)
    check("largura 750 regenerada", abs(_largura_gerada(raiz) - 0.375) < 0.002,
          str(_largura_gerada(raiz)))
    resultado = bpy.ops.caffmob.armario_v2_inline_aplicar()
    check("aplicar termina e o editor continua aberto",
          resultado == {'FINISHED'} and window_mod.inline_ativo(), str(resultado))
    armario.largura = 850.0
    inline_mod.sincronizar_inline(s, ctx)
    inline_mod.sincronizar_inline(s, ctx)
    check("largura 850 regenerada", abs(_largura_gerada(raiz) - 0.425) < 0.002,
          str(_largura_gerada(raiz)))
    resultado = bpy.ops.caffmob.armario_v2_inline_cancelar()
    check("cancelar depois do Aplicar volta para 750 (o ponto do Aplicar), não 600",
          resultado == {'FINISHED'} and abs(armario.largura - 750.0) < 1e-9
          and abs(_largura_gerada(raiz) - 0.375) < 0.002,
          f"largura={armario.largura} lateral={_largura_gerada(raiz)}")
    resultado = bpy.ops.caffmob.armario_v2_inline_abrir()
    s = window_mod.sessao()
    armario.largura = 800.0
    inline_mod.sincronizar_inline(s, ctx)
    inline_mod.sincronizar_inline(s, ctx)
    resultado = bpy.ops.caffmob.armario_v2_inline_ok()
    check("OK mantém a largura 800 e fecha o editor",
          resultado == {'FINISHED'} and abs(armario.largura - 800.0) < 1e-9
          and abs(_largura_gerada(raiz) - 0.400) < 0.002 and not window_mod.inline_ativo(),
          f"largura={armario.largura} lateral={_largura_gerada(raiz)}")

    # O construtor abre o inline, não a janela (em --background a janela nem pode abrir).
    resultado = bpy.ops.caffmob.cabinet_editor()
    check("o construtor abre o inline", resultado == {'FINISHED'} and window_mod.inline_ativo(),
          str(resultado))
    check("o construtor não abriu janela (sessão sem área)",
          window_mod.sessao() is not None and window_mod.sessao().area_ptr == 0)
    bpy.ops.caffmob.armario_v2_inline_cancelar()

    # A sessão inline não é órfã: descartar sessão morta não a mata.
    bpy.ops.caffmob.armario_v2_inline_abrir()
    check("descartar sessão morta não mata o inline",
          window_mod.descartar_sessao_morta() is False and window_mod.inline_ativo())
    bpy.ops.caffmob.armario_v2_inline_cancelar()

    # A aba Estrutura do L desenha as 4 seções do mockup inline, sem os alternadores do preview 2D.
    ele_l, gerou_l, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    check("L esquerdo monta gerado no v2", ele_l is not None and gerou_l)
    ctx.view_layer.objects.active = ele_l
    ele_l.select_set(True)
    bpy.ops.caffmob.armario_v2_inline_abrir()
    registro = layout_probe.Recorder()
    panel_mod.draw_painel(layout_probe.Probe(registro), _contexto_falso(ctx, ele_l))
    operadores = registro.operators()
    textos_l = [op.get('text', '') or '' for op in operadores]
    check("inline no L tem o botão Encostar no Canto",
          any(op['name'] == 'caffmob.encostar_no_canto' for op in operadores), str(textos_l))
    check("inline no L tem Mostrar Portas (desliga a porta de verdade)",
          any('Mostrar Portas' in (texto or '') for texto in textos_l), str(textos_l))
    check("inline no L NÃO tem Mostrar Cotas (só vale no preview 2D)",
          not any('Mostrar Cotas' in (texto or '') for texto in textos_l), str(textos_l))
    check("inline no L NÃO tem Wireframe/Arestas (só vale no preview 2D)",
          not any('Wireframe' in (texto or '') for texto in textos_l), str(textos_l))
    registro_janela = layout_probe.Recorder()
    panel_window_mod._desenhar_l(layout_probe.Probe(registro_janela), ele_l, ele_l.btm_armario)
    textos_janela = [op.get('text', '') or '' for op in registro_janela.operators()]
    check("a janela continua com Mostrar Cotas e Wireframe/Arestas",
          any('Mostrar Cotas' in (texto or '') for texto in textos_janela)
          and any('Wireframe' in (texto or '') for texto in textos_janela), str(textos_janela))
    bpy.ops.caffmob.armario_v2_inline_cancelar()

    print(('FALHAS: ' + ', '.join(FALHAS)) if FALHAS else 'TODOS OS CHECKS PASSARAM', flush=True)
    if FALHAS:
        print("blender_108_editor_inline_3d: FALHOU", flush=True)
        sys.exit(1)
    print("blender_108_editor_inline_3d: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_108_editor_inline_3d: FALHOU", flush=True)
    sys.exit(1)
