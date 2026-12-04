"""Ensaio headless das janelas e da aplicação de textura da 029 (T040/T042).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_janelas.py

A abertura real de `screen.area_dupli` e o desenho da prévia/contorno exigem interface; este ensaio cobre o que
pode ser provado sem ela: estado da janela da Biblioteca, fallback, persistência das vistas (T038), `ray_hit` com
polígono (T034), agrupamento por módulo (T044) e o operador Verificar agora (T045). A conferência visual continua
no roteiro do `onboarding.md`.
"""

import sys
from pathlib import Path

import bpy  # type: ignore

RAIZ_PROJETO = str(Path(__file__).resolve().parents[1])
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from caffmob_draw.armario_v2 import props as armario_props  # noqa: E402
from caffmob_draw.armario_v2 import window as armario_window  # noqa: E402
from caffmob_draw.library_panel import ops_drag, props as library_props  # noqa: E402
from caffmob_draw.library_panel import window as library_window  # noqa: E402
from caffmob_draw.selection import component_select  # noqa: E402
from caffmob_draw.updater import ui as updater_ui  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA ') + nome + (f' ({detalhe})' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def main():
    if not hasattr(bpy.types.WindowManager, 'btm_library'):
        library_props.register()
    if not hasattr(bpy.types.WindowManager, 'btm_armario_sessao'):
        armario_props.register()
    try:
        estado = bpy.context.window_manager.btm_library
        estado.mode = 'MAX'
        estado.area_ptr = ""
        check('open_max sem área 3D cai no fallback', library_window.open_max(bpy.context) is False)
        check('o fallback mantém o MAX na viewport', estado.area_ptr == "")
        estado.area_ptr = "123456789"
        estado.mode = 'MAX'
        check('reset_if_dead devolve o MAX para OPEN', library_window.reset_if_dead(bpy.context))
        check('a área morta é esquecida', estado.area_ptr == "" and estado.mode == 'OPEN')
        estado.area_ptr = ""
        library_window.close_max(bpy.context)
        check('close_max limpa os ponteiros', estado.window_ptr == "" and estado.area_ptr == "")

        # 029/D-09: a janela própria do MAX tem de desenhar o painel. btm_library.area_ptr é StringProperty e
        # Area.as_pointer() é int: comparar direto fazia a guarda disparar em toda área e a janela abria só com a
        # vista 3D (bug de 2026-12-04). draws_here é a conferência única usada pelo draw_panel.
        class _Area:
            def __init__(self, ponteiro):
                self._ponteiro = ponteiro

            def as_pointer(self):
                return self._ponteiro

        estado.area_ptr = "123456789"
        estado.mode = 'MAX'
        check('o MAX desenha o painel na janela própria',
              library_window.draws_here(estado, _Area(123456789)) is True)
        check('o MAX não repete o painel na viewport principal',
              library_window.draws_here(estado, _Area(987654321)) is False)
        estado.mode = 'MIN'
        check('em MIN o painel volta para a viewport',
              library_window.draws_here(estado, _Area(987654321)) is True
              and library_window.draws_here(estado, _Area(123456789)) is False)
        estado.area_ptr = ""
        estado.mode = 'MIN'
        check('sem ponteiro o painel desenha na viewport',
              library_window.draws_here(estado, _Area(987654321)) is True)

        # A janela própria do MAX é um Image Editor (revisão 2026-12-04): o painel desenha lá e não vaza para os
        # outros Image Editors do addon (Editor de Paredes, Construtor).
        class _AreaImagem(_Area):
            type = 'IMAGE_EDITOR'

        estado.mode = 'MAX'
        estado.area_ptr = "123456789"
        check('na janela 2D do MAX o painel desenha',
              library_window.draws_here(estado, _AreaImagem(123456789)) is True)
        check('o painel não vaza para outro Image Editor',
              library_window.draws_here(estado, _AreaImagem(987654321)) is False)
        estado.mode = 'MIN'
        check('em MIN o painel fica na viewport, não no Image Editor',
              library_window.draws_here(estado, _AreaImagem(987654321)) is False)
        estado.area_ptr = ""
        estado.mode = 'MIN'

        # 2026-12-04: abrir o construtor não cria um armário vazio ao lado do armário do usuário.
        from caffmob_draw.armario_v2 import build as armario_build
        from caffmob_draw.armario_v2 import ops as armario_ops

        raiz = armario_build.criar_raiz(bpy.context.scene, nome='Armario teste 001')
        bpy.context.view_layer.objects.active = None
        for obj in list(bpy.context.selected_objects):
            obj.select_set(False)
        check('o construtor abre o único armário v2 da cena',
              armario_ops._raiz_para_abrir(bpy.context) == raiz)
        bpy.data.objects.remove(raiz, do_unlink=True)

        # T038: vistas ativas no WindowManager, restauradas numa sessão nova.
        sessao = armario_window.JanelaSessao()
        sessao.vistas_ativas = ('FRONTAL', 'PLANTA')
        armario_window.persistir_estado(sessao)
        grupo = bpy.context.window_manager.btm_armario_sessao
        check('as vistas ativas vão para o WindowManager', grupo.vistas_ativas == 'FRONTAL,PLANTA',
              grupo.vistas_ativas)
        nova = armario_window.JanelaSessao()
        armario_window._restaurar_estado(nova)
        check('as vistas são restauradas na sessão nova', armario_window.vistas_da_sessao(nova) ==
              ('FRONTAL', 'PLANTA'), str(armario_window.vistas_da_sessao(nova)))

        # T034: o ray_hit devolve o polígono; sem região, a recusa é explícita.
        check('ray_hit devolve três valores', len(ops_drag.ray_hit(bpy.context, 0, 0)) == 3)

        # T044: o agrupamento por módulo não arrasta peças de outro módulo.
        hits = [{'nome': 'a', 'vista': 'FRONTAL', 'modulo': 'm1'},
                {'nome': 'b', 'vista': 'FRONTAL', 'modulo': 'm1'},
                {'nome': 'c', 'vista': 'FRONTAL', 'modulo': 'm2'}]
        check('a seleção por componente fica na subárvore do módulo',
              [h['nome'] for h in component_select.expandir_componente(hits, hits[0])] == ['a', 'b'])

        # T045: o operador da verificação manual existe e é o mesmo do diálogo.
        check('o operador Verificar agora existe', hasattr(updater_ui, 'BTM_OT_UpdaterCheck')
              and updater_ui.BTM_OT_UpdaterCheck.bl_idname == 'caffmob.updater_check')
    finally:
        if hasattr(bpy.types.WindowManager, 'btm_armario_sessao'):
            del bpy.types.WindowManager.btm_armario_sessao
        if hasattr(bpy.types.WindowManager, 'btm_library'):
            del bpy.types.WindowManager.btm_library
        for modulo in (armario_props, library_props):
            for cls in reversed(getattr(modulo, 'classes', ())):
                if cls.is_registered:
                    bpy.utils.unregister_class(cls)

    print(f'\n{len(FALHAS)} falha(s)' + (': ' + ', '.join(FALHAS) if FALHAS else ''), flush=True)
    if FALHAS:
        sys.exit(1)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
