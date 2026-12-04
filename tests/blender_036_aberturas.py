"""Teste da galeria de cores da abertura e dos padrões de porta e janela (feature 010 + pedido do cliente).

    blender --background --factory-startup --python tests/blender_036_aberturas.py

1. o acabamento padrão da porta e da janela é **branca** (antes vinha madeirado);
2. o material branco existe com o tom certo e o `resolve_finish` mapeia 'branca' -> 'BRANCA';
3. a janela nasce a **900 mm do chão** (antes era 36 polegadas, 914,4 mm) e a porta a 0 mm;
4. o operador da galeria grava o acabamento nas próximas aberturas e nas que estão selecionadas;
5. a caixa da galeria desenha os quatro botões (branca, madeira, alumínio, vidro);
6. as peças da porta e da janela aceitam o acabamento branco sem erro.
"""

import os
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.openings import door_core, finish, materials, props, window_core  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class _Layout:
    """Layout de mentira: anota as chamadas."""

    def __init__(self, registro):
        self.registro = registro
        self.enabled = True

    def _filho(self, nome, *args, **kwargs):
        self.registro.append((nome, args, kwargs))
        return _Layout(self.registro)

    def box(self):
        return self._filho('box')

    def row(self, **kwargs):
        return self._filho('row', **kwargs)

    def column(self, **kwargs):
        return self._filho('column', **kwargs)

    def grid_flow(self, **kwargs):
        return self._filho('grid_flow', **kwargs)

    def label(self, **kwargs):
        self.registro.append(('label', (), kwargs))

    def operator(self, idname, **kwargs):
        registro = self.registro

        class _Botao:
            def __setattr__(self, nome, valor):
                registro.append(('operador.' + nome, (idname,), {'valor': valor}))

        registro.append(('operator', (idname,), kwargs))
        return _Botao()


def script():
    ctx = bpy.context
    env.clean_scene()

    chaves = [chave for chave, _rotulo, _descricao in props.MATERIAL_ITEMS]
    check("branca é o primeiro acabamento da abertura", chaves[0] == 'branca', str(chaves))
    check("o índice do acabamento vem da lista",
          props.material_index('branca') == 0 and props.material_index('madeira') == 1
          and props.material_index('inexistente') == -1)

    branco = materials.get('BRANCA')
    check("material branco existe com o tom de porta branca",
          branco is not None and branco.name == "Porta branca laqueada"
          and min(branco.diffuse_color[:3]) > 0.9, f"{branco.name if branco else '?'} {tuple(round(v, 3) for v in branco.diffuse_color) if branco else ''}")
    check("'branca' resolve para a chave BRANCA",
          materials.resolve_finish_key('branca') == 'BRANCA' and door_core.resolve_finish('branca') == 'BRANCA')

    hb = ctx.scene.home_builder
    check("janela nasce a 900 mm do chão", abs(hb.window_height_from_floor - 0.9) < 1e-6,
          f"{hb.window_height_from_floor * 1000:.1f} mm")
    caixa = bpy.data.objects.new("CaixaDeTeste", None)
    ctx.scene.collection.objects.link(caixa)
    check("abertura nova nasce branca",
          getattr(caixa.btm_opening_real, 'opening_material', None) == 'branca',
          str(getattr(caixa.btm_opening_real, 'opening_material', None)))

    estado = finish.estado_da_biblioteca(ctx)
    check("a biblioteca também nasce com branca",
          estado is not None and estado.opening_material == 'branca',
          getattr(estado, 'opening_material', '?'))
    check("a galeria mostra branca como atual", finish.atual(ctx) == 'branca', finish.atual(ctx))

    resultado = bpy.ops.caffmob.opening_finish(acabamento='madeira')
    check("a galeria grava o acabamento das próximas aberturas",
          resultado == {'FINISHED'} and estado.opening_material == 'madeira', estado.opening_material)
    bpy.ops.caffmob.opening_finish(acabamento='branca')
    check("voltar para branca", finish.atual(ctx) == 'branca')

    registro = []
    finish.draw(_Layout(registro), ctx)
    acoes = [args[0] for nome, args, _kw in registro if nome == 'operator']
    acabamentos = [kw.get('valor') for nome, _args, kw in registro if nome == 'operador.acabamento']
    check("a caixa da galeria desenha os quatro acabamentos",
          acoes.count("caffmob.opening_finish") == 4
          and acabamentos == ['branca', 'madeira', 'aluminio', 'blindex'], str(acabamentos))

    pecas_porta = door_core.door_parts(0.8, 2.1, 0.15, material='branca')
    pecas_janela = window_core.window_parts(1.2, 1.0, 0.15, material='branca')
    check("a porta aceita o acabamento branco", bool(pecas_porta), f"{len(pecas_porta)} peças")
    check("a janela aceita o acabamento branco", bool(pecas_janela), f"{len(pecas_janela)} peças")
    materiais_porta = {peca.material for peca in pecas_porta if getattr(peca, 'material', None)}
    check("o batente da porta branca não é madeira", 'BRANCA' in materiais_porta or 'WOOD' not in materiais_porta,
          str(sorted(materiais_porta)))

    # a folha fica dentro da espessura da parede (BUG-20261204-FORA: ia centrada na face externa)
    espessura_parede = 0.15
    for parte in pecas_porta:
        if not parte.name.startswith('Folha'):
            continue                      # só o corpo da folha; pomo, roseta e dobradiça passam da face de propósito
        centro = parte.center[1]
        meia = parte.size[1] / 2.0
        if abs(centro) + meia > espessura_parede / 2.0 + 1e-6:
            check(f"a folha '{parte.name}' fica dentro da parede", False,
                  f"Y {centro - meia:.3f}..{centro + meia:.3f} (parede ±{espessura_parede / 2:.3f})")
            break
    else:
        check("a folha fica dentro da espessura da parede", True, f"parede de {espessura_parede * 1000:.0f} mm")

    # 7) porta da biblioteca nasce com o tipo gravado (sem isso o sync lê NONE como vão livre e perde a folha)
    antes = {obj.name for obj in bpy.data.objects}
    resultado = bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    raiz = ctx.view_layer.objects.active
    check("porta da biblioteca entra com o tipo DOOR",
          resultado == {'FINISHED'} and raiz is not None and raiz.btm_opening_real.kind == 'DOOR',
          f"{resultado} kind={getattr(getattr(raiz, 'btm_opening_real', None), 'kind', '?')}")
    nomes = {slot.material.name for filho in raiz.children for slot in filho.material_slots if slot.material}
    check("porta da biblioteca sai branca", 'Porta branca laqueada' in nomes, str(sorted(nomes)))

    # o acabamento padrão vale também para a caixa da parede, sem modelo escolhido (BUG-20261204-MATB)
    from caffmob_draw.openings import sync as openings_sync
    check("o sync usa branca como padrão de material", openings_sync.padrao_de_material() == 'branca',
          openings_sync.padrao_de_material())
    # a galeria reconhece a abertura da biblioteca como abertura (para aplicar o acabamento)
    for outro in list(bpy.context.selected_objects):
        outro.select_set(False)
    raiz.select_set(True)
    bpy.context.view_layer.objects.active = raiz
    check("a galeria acha a abertura da biblioteca na seleção",
          raiz in finish.aberturas_da_selecao(bpy.context),
          str([o.name for o in finish.aberturas_da_selecao(bpy.context)]))
    mudadas = finish.aplicar(bpy.context, 'madeira')
    nomes = {slot.material.name for filho in raiz.children for slot in filho.material_slots if slot.material}
    check("aplicar na abertura da biblioteca troca o material",
          mudadas >= 1 and 'Nogueira verniz acetinado' in nomes, f"{mudadas} {sorted(nomes)}")
    finish.aplicar(bpy.context, 'branca')
    for obj in [o for o in bpy.data.objects if o.name not in antes]:
        bpy.data.objects.remove(obj, do_unlink=True)


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_036_aberturas: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
