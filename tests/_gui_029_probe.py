"""Sonda gráfica da janela do armário v2 (029, onda 1): desenho, menu, vistas, zoom/pan e edição.

Roda uma sessão com interface e fecha sozinha:

    blender --factory-startup --python-exit-code 1 --python <este arquivo>

Cada passo força o desenho da área do editor por `redraw_timer`, para que o código de `gpu`/`blf` execute de verdade.
O resultado sai no console com o prefixo `GUI029`.
"""

import sys
import traceback

import bpy  # type: ignore

RAIZ = r'C:/Users/RYZEN/Documents/BlenderToMob'
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import caffmob_draw  # noqa: E402
from caffmob_draw.armario_v2 import build, interacao, ops, vaos  # noqa: E402
from caffmob_draw.armario_v2 import window as win_mod  # noqa: E402
from caffmob_draw.canvas2d import window as canvas_window  # noqa: E402

FALHAS = []
PASSO = [0]


def log(mensagem):
    print('GUI029 ' + mensagem, flush=True)


def falha(nome, erro):
    FALHAS.append(f'{nome}: {erro}')
    print(f'GUI029 FALHA {nome}: {erro}', flush=True)
    traceback.print_exc()


def area3d():
    for janela in bpy.context.window_manager.windows:
        for area in janela.screen.areas:
            if area.type == 'VIEW_3D':
                return janela, area, next((r for r in area.regions if r.type == 'WINDOW'), None)
    return None, None, None


def desenhar(rotulo):
    """Força duas pinturas da área do editor e registra o que o desenho deixou na sessão."""
    sessao = win_mod.sessao()
    if sessao is None:
        falha(rotulo, 'sem sessão')
        return None
    janela, area, regiao = canvas_window.editor_area(bpy.context, sessao)
    if area is None:
        falha(rotulo, 'sem área do editor')
        return None
    with bpy.context.temp_override(window=janela, area=area, region=regiao):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
    log(f'{rotulo}: {area.type} {area.width}x{area.height} vistas={win_mod.vistas_da_sessao(sessao)} '
        f'hits={len(sessao.hits)} rects={[(v, tuple(round(c, 1) for c in r)) for v, r in sessao.vistas_rects]}')
    return sessao


def capturar(nome):
    """Salva um PNG da janela do Blender para conferência visual."""
    sessao = win_mod.sessao()
    janela, area, regiao = canvas_window.editor_area(bpy.context, sessao)
    caminho = f'C:/Users/RYZEN/AppData/Local/Temp/gui029_{nome}.png'
    with bpy.context.temp_override(window=janela, area=area, region=regiao):
        resultado = bpy.ops.screen.screenshot(filepath=caminho)
    log(f'screenshot {nome}={resultado} {caminho}')


def centro(vista='FRONTAL'):
    sessao = win_mod.sessao()
    for nome, rect in getattr(sessao, 'vistas_rects', ()) or ():
        if nome == vista:
            x0, y0, x1, y1 = rect
            return (x0 + x1) / 2.0, (y0 + y1) / 2.0
    return 200.0, 200.0


def passo():
    """Um passo por volta do laço da interface; devolve o intervalo até o próximo."""
    n = PASSO[0]
    PASSO[0] += 1
    try:
        if n == 1:
            janela, area, regiao = area3d()
            with bpy.context.temp_override(window=janela, area=area, region=regiao):
                resultado = bpy.ops.caffmob.armario_v2_window_open('INVOKE_DEFAULT')
            log(f'abrir={resultado} sessão={win_mod.sessao() is not None}')
        elif n == 2:
            desenhar('inicial')
        elif n == 3:
            for vista in ('PLANTA', 'DIREITA', 'ESQUERDA'):
                win_mod.alternar_vista(win_mod.sessao(), vista)
            desenhar('quatro vistas')
            capturar('vistas')
        elif n == 4:
            sessao = win_mod.sessao()
            x, y = centro('PLANTA')
            for _ in range(3):
                win_mod.aplicar_zoom(sessao, x, y, 1)
            win_mod.aplicar_pan(sessao, x, y, x + 40.0, y + 20.0)
            desenhar('zoom e pan')
            log('zoom por vista=' + str({v: round(interacao.zoom_da_vista(sessao, v), 3)
                                         for v in win_mod.vistas_da_sessao(sessao)}))
            log('pan por vista=' + str(interacao.pan_da_vista(sessao, 'PLANTA')))
            capturar('zoom_pan')
        elif n == 5:
            sessao = win_mod.sessao()
            x, y = centro('FRONTAL')
            win_mod.iniciar_toque(sessao, x, y)
            win_mod.abrir_menu(sessao)
            desenhar('menu aberto')
            capturar('menu')
            log('menu=' + str({k: (len(v) if isinstance(v, (list, tuple)) else v) for k, v in sessao.menu.items()}))
            win_mod.fechar_menu(sessao)
        elif n == 6:
            sessao = win_mod.sessao()
            prateleira = next((h for h in sessao.hits if h.get('papel') == 'PRATELEIRA'), None)
            if prateleira is None:
                falha('edição', f'nenhuma prateleira nos hits: {sessao.hits[:3]}')
            else:
                win_mod.definir_selecao(sessao, [prateleira])
                ok, motivo = win_mod.iniciar_edicao(sessao, 'MOVER')
                log(f'mover selecionado={prateleira.get("nome")} ok={ok} motivo={motivo}')
                win_mod.editar_por_delta(sessao, 25.0)
                desenhar('edição em curso')
                capturar('edicao')
                log('edição=' + str({k: sessao.edicao.get(k) for k in ('modo', 'uid', 'valor')}
                                    if sessao.edicao else None))
                antes = ops.divisoes_do_armario(sessao.armario_root.btm_armario)
                ok, avisos = win_mod.encerrar_edicao(sessao, bpy.context, confirmar=True)
                depois = ops.divisoes_do_armario(sessao.armario_root.btm_armario)
                log(f'confirma ok={ok} avisos={avisos} antes={[(d.uid, d.posicao) for d in antes]} '
                    f'depois={[(d.uid, d.posicao) for d in depois]}')
                try:
                    resultado_undo = bpy.ops.ed.undo()
                    log(f'undo={resultado_undo} posição=' +
                        str([(d.uid, d.posicao) for d in ops.divisoes_do_armario(sessao.armario_root.btm_armario)]))
                except Exception as erro:                           # noqa: BLE001
                    falha('undo', erro)
                desenhar('depois do desfazer')
        elif n == 7:
            sessao = win_mod.sessao()
            objeto = next((h for h in sessao.hits if h.get('papel') == 'DIVISORIA'), None)
            if objeto is None:
                falha('menu de ações', f'sem divisória: {sessao.hits[:3]}')
            else:
                win_mod.definir_selecao(sessao, [objeto])
                for nome in ('armario_v2_window_fixar_largura', 'armario_v2_window_rotacionar'):
                    try:
                        resultado = getattr(bpy.ops.caffmob, nome)()
                        log(f'{nome}={resultado}')
                    except Exception as erro:                       # noqa: BLE001
                        falha(nome, erro)
                desenhar('fixar largura e rotacionar')
                log('divisões=' + str([(d.uid, getattr(d, 'papel', ''), round(d.posicao, 2),
                                        round(d.espessura, 2))
                                       for d in ops.divisoes_do_armario(sessao.armario_root.btm_armario)]
                                      if sessao.armario_root is not None else None))
        elif n == 8:
            desenhar('final')
            win_mod.encerrar_sessao()
            log(f'FIM falhas={len(FALHAS)}' + (': ' + '; '.join(FALHAS) if FALHAS else ''))
            bpy.ops.wm.quit_blender()
            return None
    except Exception as erro:                                     # noqa: BLE001
        falha(f'passo {n}', erro)
    return 0.6


def iniciar():
    try:
        caffmob_draw.register()
        log('addon registrado')
        cena = bpy.context.scene
        raiz = build.criar_raiz(cena)
        armario = raiz.btm_armario
        armario.largura, armario.altura, armario.profundidade = 1000.0, 2000.0, 560.0
        armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
        armario.base_inf_ativa = armario.base_sup_ativa = True
        ops.semear_contrato(cena, forcar=True)
        ops.gravar_divisoes(armario, [vaos.Divisao('div-1', vaos.VERTICAL, 's0', 400.0, vaos.MOVEL, 15.0),
                                      vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0.b', 650.0, vaos.MOVEL, 15.0)])
        gerou, avisos = ops.gerar_armario(raiz, bpy.context)
        log(f'armário gerado={gerou} avisos={avisos}')
        # Ponto de retorno do desfazer: sem esta marca o primeiro Ctrl+Z volta para a cena vazia.
        janela, area, regiao = area3d()
        with bpy.context.temp_override(window=janela, area=area, region=regiao):
            bpy.ops.ed.undo_push(message='Armário de teste')
    except Exception as erro:                                     # noqa: BLE001
        falha('montagem', erro)
    bpy.app.timers.register(passo, first_interval=1.5)


iniciar()
