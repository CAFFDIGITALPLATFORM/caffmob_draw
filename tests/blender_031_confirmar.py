"""Teste do painel da janela do construtor: OK/Aplicar/Cancelar no topo e no rodapé.

    blender --background --factory-startup --python tests/blender_031_confirmar.py

O rodapé do painel ficava no fim da barra lateral e o usuário tinha de rolar para confirmar. O cabeçalho passou a
desenhar os três comandos numa linha (`_confirmar(..., compacto=True)`) e o rodapé continua com a versão em coluna.
Aqui o painel é desenhado contra um layout de mentira que anota cada chamada, sem abrir interface:

1. o armário da cena é encontrado pelo painel (`_armario`);
2. o cabeçalho desenha OK, Aplicar e Cancelar e eles ficam **acima** do empty state;
3. o rodapé continua desenhando os mesmos três, na ordem do mockup (Aplicar, OK, Cancelar);
4. com a cena limpa o painel não desenha nada e não estoura.
"""

import os
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import panel_window  # noqa: E402

FAILURES = []
ACOES = ('caffmob.armario_v2_window_ok', 'caffmob.armario_v2_window_aplicar',
         'caffmob.armario_v2_window_cancelar')


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class _Op:
    """Retorno de `layout.operator(...)`: aceita as propriedades do operador (`.alvo = ...`)."""


class _Layout:
    """Layout de mentira: anota cada chamada e devolve um filho, como o layout do Blender."""

    def __init__(self, registro):
        self.registro = registro
        self.scale_y = 1.0
        self.enabled = True
        self.alert = False

    def _filho(self, nome, *args, **kwargs):
        self.registro.append((nome, args, kwargs))
        return _Layout(self.registro)

    def row(self, **kwargs):
        return self._filho('row', **kwargs)

    def column(self, **kwargs):
        return self._filho('column', **kwargs)

    def box(self):
        return self._filho('box')

    def grid_flow(self, **kwargs):
        return self._filho('grid_flow', **kwargs)

    def separator(self, **kwargs):
        return self._filho('separator', **kwargs)

    def label(self, **kwargs):
        self.registro.append(('label', (), kwargs))

    def prop(self, obj, nome, **kwargs):
        self.registro.append(('prop', (nome,), kwargs))

    def operator(self, idname, **kwargs):
        self.registro.append(('operator', (idname,), kwargs))
        return _Op()


def operadores(registro):
    return [args[0] for nome, args, _kw in registro if nome == 'operator']


def desenhar(classe):
    registro = []
    classe.draw(SimpleNamespace(layout=_Layout(registro)), bpy.context)
    return registro


def script():
    env.clean_scene()
    bpy.ops.caffmob.cabinet_editor()
    check("painel acha o armário da cena", panel_window._armario(bpy.context) is not None)

    topo = operadores(desenhar(panel_window.BTM_PT_ArmarioV2WindowHeader))
    check("topo desenha OK, Aplicar e Cancelar", all(acao in topo for acao in ACOES),
          str([acao.split('.')[-1] for acao in topo]))
    if 'caffmob.armario_v2_window_pedido' in topo:
        check("confirmação fica acima do empty state",
              max(topo.index(acao) for acao in ACOES) < topo.index('caffmob.armario_v2_window_pedido'),
              str(topo.index('caffmob.armario_v2_window_pedido')))
    check("topo mantém as abas e a exportação do cabeçalho",
          'caffmob.armario_v2_window_aba' in topo and 'caffmob.armario_v2_window_export_json' in topo)

    rodape = operadores(desenhar(panel_window.BTM_PT_ArmarioV2WindowFooter))
    check("rodapé continua com os três comandos", all(acao in rodape for acao in ACOES),
          str([acao.split('.')[-1] for acao in rodape]))
    ordem = [acao for acao in rodape if acao in ACOES]
    esperado = ['caffmob.armario_v2_window_aplicar', 'caffmob.armario_v2_window_ok',
                'caffmob.armario_v2_window_cancelar']        # ordem do mockup no rodapé
    check("rodapé mantém a ordem Aplicar, OK, Cancelar",
          ordem == esperado, str([acao.split('.')[-1] for acao in ordem]))

    env.clean_scene()
    check("sem armário o cabeçalho não desenha botão nenhum",
          not operadores(desenhar(panel_window.BTM_PT_ArmarioV2WindowHeader)))
    check("sem armário o rodapé não desenha botão nenhum",
          not operadores(desenhar(panel_window.BTM_PT_ArmarioV2WindowFooter)))

    # Galeria nativa dentro da janela: insere pelo motor novo, com o seletor de linha.
    registro = desenhar(panel_window.BTM_PT_ArmarioV2WindowGaleria)
    galeria_ops = [nome for nome in operadores(registro) if nome == 'caffmob.armario_v2_galeria_inserir']
    campos = [args[0] for nome, args, _kw in registro if nome == 'prop']
    check("janela do construtor tem a galeria de módulos", len(galeria_ops) >= 5,
          f"{len(galeria_ops)} modelo(s)")
    check("galeria da janela tem o seletor de linha", 'btm_galeria_linha' in campos, str(campos))

    # Medidas do componente na janela (componente que não é armário).
    malha = bpy.data.meshes.new('Componente')
    malha.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    componente = bpy.data.objects.new('Componente', malha)
    bpy.context.scene.collection.objects.link(componente)
    componente.select_set(True)
    bpy.context.view_layer.objects.active = componente
    registro = desenhar(panel_window.BTM_PT_ArmarioV2WindowMedidas)
    campos = [args[0] for nome, args, _kw in registro if nome == 'prop']
    check("janela do construtor mostra as medidas do componente",
          {'largura', 'altura', 'profundidade'} <= set(campos), str(campos))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_031_confirmar: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
