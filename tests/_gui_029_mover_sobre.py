"""Sonda gráfica do T030: o diálogo "Mover sobre" numa janela própria, com eventos nela, e os dois fallbacks.

Cenários, todos numa sessão com interface:

1. janela nova: o diálogo nasce numa segunda janela (`IMAGE_EDITOR`), pinta o painel, recebe MOUSEMOVE/Esc e fecha;
2. janela indisponível: `open_window` levanta `RuntimeError` → o diálogo segue sobre a viewport, no `SpaceView3D`;
3. fallback do `open_window`: a área atual é convertida e `restore_area_type` volta preenchido → a viewport é
   devolvida ao tipo original e o diálogo continua nela.

    blender --factory-startup --python-exit-code 1 --python tests/_gui_029_mover_sobre.py
"""

import sys
import traceback

import bpy  # type: ignore

RAIZ = r'C:/Users/RYZEN/Documents/BlenderToMob'
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import caffmob_draw  # noqa: E402
from caffmob_draw.canvas2d import window as canvas_window  # noqa: E402
from caffmob_draw.move_over import ops_dialog  # noqa: E402

FALHAS = []
PASSO = [0]
JANELAS = [set()]
ABRIR_ORIGINAL = [ops_dialog._ABRIR_JANELA]


def log(mensagem):
    print('GUI030 ' + mensagem, flush=True)


def falha(nome, erro):
    FALHAS.append(f'{nome}: {erro}')
    print(f'GUI030 FALHA {nome}: {erro}', flush=True)
    traceback.print_exc()


def checar(condicao, mensagem):
    if condicao:
        log('OK ' + mensagem)
    else:
        falha(mensagem, 'condição falsa')


def area3d():
    for janela in bpy.context.window_manager.windows:
        for area in janela.screen.areas:
            if area.type == 'VIEW_3D':
                return janela, area, next((r for r in area.regions if r.type == 'WINDOW'), None)
    return None, None, None


def janela_do_dialogo():
    return canvas_window.editor_area(bpy.context, ops_dialog._SESSAO)


def evento(tipo, valor, x=0.0, y=0.0):
    return type('Evento', (), {'type': tipo, 'value': valor, 'mouse_region_x': x, 'mouse_region_y': y})()


def sem_janela(context, sessao, mensagem):
    """Simula `screen.area_dupli` recusado (janela única): nenhum objeto da sessão é preenchido."""
    raise RuntimeError(mensagem)


def converte_area(context, sessao, mensagem):
    """Simula o fallback do `open_window`: prepara a área atual e marca `restore_area_type`."""
    regiao = canvas_window.prepare(context.area)
    sessao.restore_area_type = context.area.type
    sessao.window_ptr = context.window.as_pointer()
    sessao.area_ptr = context.area.as_pointer()
    return context.window, context.area, regiao


def invocar_na_viewport():
    janela, area, regiao = area3d()
    with bpy.context.temp_override(window=janela, area=area, region=regiao):
        return bpy.ops.caffmob.move_over_dialog('INVOKE_DEFAULT', a_name='A', b_name='B', skip_front=True)


def cancelar():
    """Esc pelo próprio modal, na área onde ele está (janela própria ou viewport do fallback)."""
    ativo = ops_dialog.dialogo_ativo()
    if ativo is None:
        return None
    janela, area, regiao = janela_do_dialogo()
    if area is None:                       # fallback: sem ponteiros de janela, o diálogo está na viewport
        janela, area, regiao = area3d()
    if area is None:
        return None
    with bpy.context.temp_override(window=janela, area=area, region=regiao):
        return ativo.modal(bpy.context, evento('ESC', 'PRESS'))


def passo():
    n = PASSO[0]
    PASSO[0] += 1
    try:
        if n == 1:
            JANELAS[0] = {w.as_pointer() for w in bpy.context.window_manager.windows}
            log(f'abrir={invocar_na_viewport()} janelas antes={len(JANELAS[0])} '
                f'depois={len(bpy.context.window_manager.windows)}')
        elif n == 2:
            ativo = ops_dialog.dialogo_ativo()
            checar(ativo is not None, 'diálogo vivo depois de abrir')
            janela, area, regiao = janela_do_dialogo()
            checar(area is not None and area.type == 'IMAGE_EDITOR',
                   'diálogo desenha numa janela própria (IMAGE_EDITOR)')
            checar(len(bpy.context.window_manager.windows) == len(JANELAS[0]) + 1, 'uma janela nova foi criada')
            checar(ativo is not None and ativo.janela_propria, 'a instância ativa é a da janela nova')
            with bpy.context.temp_override(window=janela, area=area, region=regiao):
                bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            checar(ativo is not None and ativo._handle is not None, 'handler de desenho registrado e painel pintado')
            caminho = 'C:/Users/RYZEN/AppData/Local/Temp/gui030_mover_sobre.png'
            with bpy.context.temp_override(window=janela, area=area, region=regiao):
                bpy.ops.screen.screenshot(filepath=caminho)
            log('screenshot ' + caminho)
        elif n == 3:
            ativo = ops_dialog.dialogo_ativo()
            janela, area, regiao = janela_do_dialogo()
            if ativo is None or area is None:
                falha('eventos', 'diálogo sumiu antes dos eventos')
            else:
                with bpy.context.temp_override(window=janela, area=area, region=regiao):
                    resultado = ativo.modal(bpy.context, evento('MOUSEMOVE', 'MOVE', 140.0, 90.0))
                checar(resultado == {'RUNNING_MODAL'}, 'MOUSEMOVE consumido pelo modal da janela nova')
                checar(tuple(ativo.mouse) == (140.0, 90.0), 'a posição do mouse vem da região da janela nova')
                checar(cancelar() == {'CANCELLED'}, 'Esc cancela o diálogo')
                checar(ativo._handle is None, 'handler removido ao cancelar')
                checar(ops_dialog.dialogo_ativo() is None, 'nenhum diálogo órfão depois do cancelamento')
        elif n == 4:
            checar(len(bpy.context.window_manager.windows) == len(JANELAS[0]), 'janela própria fechada pelo timer')
            checar(area3d()[1] is not None, 'viewport 3D de volta')
            ops_dialog._ABRIR_JANELA = sem_janela
            log(f'fallback sem janela: abrir={invocar_na_viewport()}')
            ativo = ops_dialog.dialogo_ativo()
            checar(ativo is not None and ativo._superficie == 'VIEW_3D',
                   'sem janela nova, o diálogo roda na viewport (SpaceView3D)')
            checar(ativo is not None and ativo._handle is not None, 'handler registrado na viewport')
            checar(len(bpy.context.window_manager.windows) == len(JANELAS[0]), 'nenhuma janela extra no fallback')
            checar(cancelar() == {'CANCELLED'}, 'Esc cancela o diálogo do fallback')
            checar(ops_dialog.dialogo_ativo() is None, 'fallback sem diálogo órfão')
        elif n == 5:
            ops_dialog._ABRIR_JANELA = converte_area
            log(f'fallback com área convertida: abrir={invocar_na_viewport()}')
            ativo = ops_dialog.dialogo_ativo()
            checar(ativo is not None and ativo._superficie == 'VIEW_3D', 'diálogo segue na viewport')
            checar(area3d()[1] is not None, 'a área convertida voltou a ser VIEW_3D')
            checar(ops_dialog._SESSAO.window_ptr == 0 and ops_dialog._SESSAO.restore_area_type is None,
                   'ponteiros da janela própria zerados depois do fallback')
            checar(cancelar() == {'CANCELLED'}, 'Esc cancela o diálogo do fallback convertido')
            checar(ops_dialog.dialogo_ativo() is None, 'nenhum diálogo órfão depois do fallback convertido')
        elif n == 6:
            ops_dialog._ABRIR_JANELA = ABRIR_ORIGINAL[0]
            checar(len(bpy.context.window_manager.windows) == len(JANELAS[0]), 'uma única janela no fim do ensaio')
            log(f'FIM falhas={len(FALHAS)}' + (': ' + '; '.join(FALHAS) if FALHAS else ''))
            bpy.ops.wm.quit_blender()
            return None
    except Exception as erro:                                     # noqa: BLE001
        falha(f'passo {n}', erro)
    return 0.8


def iniciar():
    try:
        caffmob_draw.register()
        log('addon registrado')
        for nome in ('A', 'B'):
            bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0.0 if nome == 'A' else 1.0, 0.0, 0.25))
            bpy.context.active_object.name = nome
        bpy.context.view_layer.objects.active = bpy.data.objects['B']
    except Exception as erro:                                     # noqa: BLE001
        falha('montagem', erro)
    bpy.app.timers.register(passo, first_interval=1.5)


iniciar()
