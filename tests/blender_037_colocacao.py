"""Teste do fluxo de colocação da abertura: diálogo antes do OK, dois cliques e portal/vão.

    blender --background --factory-startup --python tests/blender_037_colocacao.py

1. o diálogo abre preenchido com o padrão da cena: porta 800 x 2100 no piso, janela com 900 mm do chão;
2. as medidas digitadas entram nas medidas que o modal usa (e `-1`/`0` mantêm o padrão, para quem chama sem diálogo);
3. os operadores existem e os quatro de abertura estão registrados (porta, dupla, janela, portal e vão);
4. o vão é o operador sem esquadria (`ONLY_HOLE`) e o portal é o vão livre com marco;
5. o modal tem o passo de dois cliques (fixar e aplicar) e o Enter aplica depois de fixado;
6. o cabeçalho diz o passo em que está.
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.operators import doors_windows  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def script():
    ctx = bpy.context
    env.clean_scene()
    props = ctx.scene.home_builder

    # 1) diálogo aberto com o padrão de cada tipo
    porta = doors_windows.medidas_iniciais(props, 'door_single_width', 'door_height', None)
    janela = doors_windows.medidas_iniciais(props, 'window_width', 'window_height', 'window_height_from_floor')
    check("a porta abre no diálogo com largura, altura e 0 mm do chão",
          porta[0] > 0 and porta[1] > 0 and porta[2] == 0.0, f"{porta}")
    check("a janela abre com 900 mm do chão", abs(janela[2] - 900.0) < 1e-6, f"{janela}")

    # 2) as medidas digitadas entram (e o que não foi digitado mantém o padrão)
    antes = props.door_single_width
    mudou = doors_windows.aplicar_medidas(props, 'door_single_width', 'door_height', None, 900.0, 2150.0, -1.0)
    check("largura e altura digitadas entram nas medidas da cena",
          abs(props.door_single_width - 0.9) < 1e-6 and abs(props.door_height - 2.15) < 1e-6, str(mudou))
    doors_windows.aplicar_medidas(props, 'door_single_width', 'door_height', None, 0.0, 0.0, -1.0)
    check("sem valor digitado o padrão fica como estava", abs(props.door_single_width - 0.9) < 1e-6,
          f"{props.door_single_width}")
    doors_windows.aplicar_medidas(props, 'window_width', 'window_height', 'window_height_from_floor',
                                  1200.0, 1000.0, 1050.0)
    check("a altura do chão da janela é editável",
          abs(props.window_height_from_floor - 1.05) < 1e-6, f"{props.window_height_from_floor}")
    props.door_single_width = antes

    # 3) operadores registrados
    registrados = dir(bpy.ops.caffmob_doors_windows)
    check("porta, dupla, portal e vão estão registrados",
          all(nome in registrados for nome in ('place_door', 'place_double_door', 'place_open_door',
                                               'place_hole', 'place_window')), str(registrados[:6]))

    # 4) vão sem esquadria e portal com marco
    check("o vão é o operador sem esquadria",
          getattr(doors_windows.home_builder_doors_windows_OT_place_hole, 'ONLY_HOLE', False) is True)
    check("o portal é o vão livre com marco",
          not getattr(doors_windows.home_builder_doors_windows_OT_place_open_door, 'ONLY_HOLE', False))

    # 5) dois cliques no modal
    base = doors_windows._PlaceWallObjectBase
    fonte = base.modal.__code__.co_names
    check("o modal fixa a posição no primeiro clique", 'position_locked' in fonte, str(fonte[:8]))
    check("o Enter aplica depois de fixado", 'confirm_placement' in fonte)

    # 6) o cabeçalho fala o passo
    header = doors_windows._PlaceWallObjectBase.update_header.__code__.co_consts
    textos = [item for item in header if isinstance(item, str)]
    check("o cabeçalho diz fixar/aplicar",
          any('fixar' in texto.lower() for texto in textos) and any('aplicar' in texto.lower() for texto in textos),
          str(textos[:6]))

    # 7) overlay do preview: furo, cotas clicáveis e botão Inserir
    from types import SimpleNamespace
    metodos = [nome for nome in ('_iniciar_overlay', '_parar_overlay', '_desenhar_overlay', '_pontos_do_vao',
                                 '_zona_no_ponto') if hasattr(doors_windows._PlaceWallObjectBase, nome)]
    check("o overlay do preview existe", len(metodos) == 5, str(metodos))

    falso = SimpleNamespace(_zonas={'COTA_ESQ': (0, 0, 40, 20), 'COTA_DIR': (100, 0, 140, 20),
                                    'INSERIR': (200, 0, 260, 20)})
    zona = doors_windows._PlaceWallObjectBase._zona_no_ponto
    check("o clique acha a cota da esquerda", zona(falso, 10, 10) == 'COTA_ESQ', str(zona(falso, 10, 10)))
    check("o clique acha a cota da direita", zona(falso, 120, 10) == 'COTA_DIR')
    check("o clique acha o botão Inserir", zona(falso, 220, 10) == 'INSERIR')
    check("clique fora das zonas não pega nada", zona(falso, 500, 500) is None)

    nomes_modal = doors_windows._PlaceWallObjectBase.modal.__code__.co_names
    check("o modal consulta as zonas antes de fixar/aplicar",
          '_zona_no_ponto' in nomes_modal and 'confirm_placement' in nomes_modal, str(nomes_modal[:10]))
    constantes_modal = doors_windows._PlaceWallObjectBase.modal.__code__.co_consts

    def _textos(constantes):
        for item in constantes:
            if isinstance(item, str):
                yield item
            elif isinstance(item, (frozenset, tuple, set)):
                for sub in item:
                    if isinstance(sub, str):
                        yield sub

    textos_modal = set(_textos(constantes_modal))
    check("o modal trata cota e Inserir",
          {'INSERIR', 'COTA_ESQ', 'COTA_DIR'} <= textos_modal, str(sorted(textos_modal)[:8]))

    check("o furo e as cotas são desligados ao aplicar",
          '_parar_overlay' in doors_windows._PlaceWallObjectBase.confirm_placement.__code__.co_names)
    check("o furo e as cotas são desligados ao cancelar",
          '_parar_overlay' in doors_windows._PlaceWallObjectBase.modal.__code__.co_names)
    check("o overlay liga junto com o modal",
          '_iniciar_overlay' in doors_windows._PlaceWallObjectBase.execute.__code__.co_names)

    # 8) furos órfãos: booleano pendurado e cortador sem abertura (BUG-20261204-ORFAO)
    from caffmob_draw.openings import ops as openings_ops
    env.clean_scene()
    cena = ctx.scene
    malha_parede = bpy.data.meshes.new("ParedeOrfaMesh")
    parede = bpy.data.objects.new("ParedeOrfa", malha_parede)
    cena.collection.objects.link(parede)
    parede['IS_WALL_BP'] = True
    parede.modifiers.new(name="Cut - pendurado", type='BOOLEAN').operation = 'DIFFERENCE'

    cortador = bpy.data.objects.new("CortadorOrfao", bpy.data.meshes.new("CortadorOrfaoMesh"))
    cena.collection.objects.link(cortador)
    cortador['IS_WALL_CUTTER'] = True
    cortador.parent = parede
    mod = parede.modifiers.new(name="Cut - cortador", type='BOOLEAN')
    mod.object = cortador

    achados = openings_ops.cortadores_orfaos(cena)
    check("o booleano sem objeto é achado", len(achados['pendurados']) == 1, str(achados['pendurados']))
    check("o cortador sem porta é achado", len(achados['sem_abertura']) == 1, str(achados['sem_abertura']))

    porta = bpy.data.objects.new("PortaDaParede", None)
    cena.collection.objects.link(porta)
    porta['IS_ENTRY_DOOR_BP'] = True
    porta.parent = parede
    achados = openings_ops.cortadores_orfaos(cena)
    check("com a porta na parede o cortador deixa de ser órfão", not achados['sem_abertura'],
          str(achados['sem_abertura']))
    bpy.data.objects.remove(porta, do_unlink=True)

    resultado = bpy.ops.caffmob.openings_cleanup()
    sobrou = openings_ops.cortadores_orfaos(cena)
    check("a limpeza tira o pendurado e preserva o cortador por padrão",
          resultado == {'FINISHED'} and not sobrou['pendurados'] and len(sobrou['sem_abertura']) == 1,
          f"{resultado} {sobrou}")

    resultado = bpy.ops.caffmob.openings_cleanup(cortadores=True)
    sobrou = openings_ops.cortadores_orfaos(cena)
    check("com a opção marcada o cortador sem porta também sai",
          resultado == {'FINISHED'} and not sobrou['pendurados'] and not sobrou['sem_abertura'], str(sobrou))
    check("a parede fica sem booleano nenhum",
          [m.type for m in parede.modifiers] == [], str([m.type for m in parede.modifiers]))

    # 9) a caixa do corte atravessa a parede inteira (BUG-20261204-ATOLADA: cortava só metade da espessura)
    from caffmob_draw import stable_id
    malha_vao = bpy.data.meshes.new("VaoTesteMesh")
    malha_vao.from_pydata([(0, 0, 0), (0.8, 0, 0), (0.8, 0.15, 0), (0, 0.15, 0),
                           (0, 0, 2.1), (0.8, 0, 2.1), (0.8, 0.15, 2.1), (0, 0.15, 2.1)], [],
                          [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    vao = bpy.data.objects.new("VaoTeste", malha_vao)
    cena.collection.objects.link(vao)
    uid = stable_id.ensure_uid(vao.btm_opening_real)
    caixa_corte = doors_windows._caixa_de_corte(vao, uid)
    ys = [vertice.co.y for vertice in caixa_corte.data.vertices]
    zs = [vertice.co.z for vertice in caixa_corte.data.vertices]
    check("o corte passa dos dois lados da espessura da parede",
          min(ys) <= -0.15 + 1e-6 and max(ys) >= 0.15 - 1e-6, f"Y {min(ys):.3f}..{max(ys):.3f}")
    check("o corte entra abaixo do piso e vai até a altura do vão",
          min(zs) < 0.0 and abs(max(zs) - 2.1) < 1e-6, f"Z {min(zs):.3f}..{max(zs):.3f}")
    check("a caixa do corte é de malha e fica em arame",
          caixa_corte.type == 'MESH' and caixa_corte.display_type == 'WIRE' and caixa_corte.parent is None,
          f"{caixa_corte.type} {caixa_corte.display_type} pai={caixa_corte.parent}")


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_037_colocacao: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
