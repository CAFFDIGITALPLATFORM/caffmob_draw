"""Parede/abertura sem modificador de Geometry Nodes (125): o OK do Editor de Paredes não trava.

Bug do vídeo de 2026-12-09 17:46 -03 (GEISE): ao clicar OK, o editor mostrava
"Object does not have geometry node modifier" e recusava aplicar. Causa: a porta
'Porta de giro lisa' (filha de Wall.005, IS_ENTRY_DOOR_BP, EMPTY sem modificador,
com btm_opening_w/h e folhas/marco de malha) — `apply_plan` chamava
`GeoNodeCage.set_input('Dim Y', ...)` nela sem checar o modificador.

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_125_parede_sem_modificador.py

Cobre:
- (a) porta estática filha de parede: `read_plan` + `apply_plan` (com edição de medida) não
  levantam, as 4 paredes do retângulo são atualizadas com o comprimento novo e o relatório lista a
  porta em `static_openings` (espessura mantida);
- (b) parede estática na cena (IS_WALL_BP sem modificador, fora do rascunho): o OK não trava nas
  mitras (`calculate_wall_miter_angles` / `_update_chain_miters` pulam a parede);
- (c) `_rehost_opening` na porta estática: usa `btm_opening_w` e desloca a porta no vão, sem o
  modificador (e sem arco 'Door Swing' para inverter);
- (d) teto/piso com a primeira parede do contorno estática: `refresh_floors_and_ceilings` usa o
  pé-direito do projeto, sem levantar.
"""

import sys
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import caffmob_draw as addon  # noqa: E402

addon.register()
addon.load_file_post(None)

from caffmob_draw import hb_types  # noqa: E402
from caffmob_draw.operators import walls as walls_ops  # noqa: E402
from caffmob_draw.walls2d import apply, model, scene_io  # noqa: E402

FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def _malha_filha(nome, pai):
    malha = bpy.data.meshes.new(nome)
    filho = bpy.data.objects.new(nome, malha)
    filho.parent = pai
    bpy.context.scene.collection.objects.link(filho)
    return filho


def _porta_estatica(parede, x=1.0, largura=0.8):
    """Porta como a do GEISE: EMPTY com IS_ENTRY_DOOR_BP, btm_opening_w/h, folhas/marco de malha, sem modificador."""
    porta = bpy.data.objects.new('Porta de giro lisa', None)
    porta['IS_ENTRY_DOOR_BP'] = True
    porta['btm_opening_w'] = largura
    porta['btm_opening_h'] = 2.1
    porta.location = (x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(porta)
    porta.parent = parede
    _malha_filha('Folha 1', porta)
    _malha_filha('Marco', porta)
    return porta


def _parede_estatica(nome, local, comprimento=2.0):
    """Parede IS_WALL_BP sem modificador (modificador aplicado ou perdido), com filho obj_x para o contorno."""
    malha = bpy.data.meshes.new(nome)
    parede = bpy.data.objects.new(nome, malha)
    parede['IS_WALL_BP'] = True
    parede.location = local
    bpy.context.scene.collection.objects.link(parede)
    obj_x = bpy.data.objects.new('obj_x', None)
    obj_x['obj_x'] = True
    obj_x.location = (comprimento, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(obj_x)
    obj_x.parent = parede
    return parede


def _piso_teto(nome):
    malha = bpy.data.meshes.new(nome)
    obj = bpy.data.objects.new(nome, malha)
    obj['IS_FLOOR_BP' if 'Piso' in nome else 'IS_CEILING_BP'] = True
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    ctx = bpy.context
    scene = ctx.scene
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Sala 3,20 x 2,38 m (as medidas do GEISE) com as 4 paredes do construtor.
    relatorio = apply.apply_plan(ctx, model.WallPlan([model.rectangle(3.2, 2.38)]))
    check('(a) sala criada', len(relatorio['created']) == 4, f"criadas={relatorio['created']}")
    paredes = [o for o in scene.objects if o.get('IS_WALL_BP')]
    check('(a) 4 paredes com modificador', len(paredes) == 4
          and all(hb_types.GeoNodeWall(o).has_modifier() for o in paredes))

    # Piso e teto para o refresh do OK.
    _piso_teto('Piso')
    _piso_teto('Teto')

    # Porta estática na primeira parede comprida (3,20 m), como a do GEISE em Wall.005.
    parede_porta = next(o for o in paredes if abs(hb_types.GeoNodeWall(o).get_input('Length') - 3.2) < 1e-4)
    porta = _porta_estatica(parede_porta)
    check('(a) porta sem modificador', not hb_types.GeoNodeCage(porta).has_modifier())

    # (a) Editar a medida do primeiro trecho e aplicar: o OK do GEISE travava aqui.
    plano = scene_io.read_plan(scene)
    check('(a) plano lido', len(plano.chains) == 1 and plano.chains[0].closed)
    alvo = plano.chains[0].segments[0].source
    parede_alvo = bpy.data.objects[alvo]
    plano.chains[0].set_length(0, 3.0, model.INNER)
    try:
        relatorio = apply.apply_plan(ctx, plano)
        erro = None
    except Exception:  # noqa: BLE001 - o teste quer a exceção registrada
        erro = traceback.format_exc()
    check('(a) OK com porta estática não levanta', erro is None, erro or '')
    if erro is None:
        check('(a) 4 paredes atualizadas', len(relatorio['updated']) == 4, f"atualizadas={relatorio['updated']}")
        check('(a) porta em static_openings', relatorio.get('static_openings') == ['Porta de giro lisa'],
              f"static_openings={relatorio.get('static_openings')}")
        check('(a) comprimento novo aplicado',
              abs(hb_types.GeoNodeWall(parede_alvo).get_input('Length') - 3.0) < 1e-4,
              f"parede={alvo} comprimento={hb_types.GeoNodeWall(parede_alvo).get_input('Length')}")
        check('(a) piso e teto refeitos', relatorio.get('floors') == 1 and relatorio.get('ceilings') == 1,
              f"pisos={relatorio.get('floors')} tetos={relatorio.get('ceilings')}")
        check('(a) porta continua filha da parede', porta.parent is parede_porta
              and abs(porta.location.x - 1.0) < 1e-6, f"loc={tuple(porta.location)}")

    # (b) Parede estática solta na cena, fora do rascunho: o OK passa pelas mitras sem travar.
    estatica = _parede_estatica('ParedeEstatica', (10.0, 10.0, 0.0))
    check('(b) parede estática sem modificador', not hb_types.GeoNodeWall(estatica).has_modifier())
    try:
        walls_ops.calculate_wall_miter_angles(estatica)
        walls_ops.update_all_wall_miters()
        plano = scene_io.read_plan(scene)
        relatorio = apply.apply_plan(ctx, plano)
        erro = None
    except Exception:  # noqa: BLE001
        erro = traceback.format_exc()
    check('(b) OK com parede estática não levanta', erro is None, erro or '')
    if erro is None:
        check('(b) parede estática fora do plano', all(s.source != 'ParedeEstatica'
              for ch in plano.chains for s in ch.segments))

    # (c) Rehost da porta estática: usa btm_opening_w, sem modificador.
    x_antes = porta.location.x
    try:
        apply._rehost_opening(porta)  # noqa: SLF001 - função interna, alvo do teste
        erro = None
    except Exception:  # noqa: BLE001
        erro = traceback.format_exc()
    check('(c) _rehost_opening sem modificador não levanta', erro is None, erro or '')
    if erro is None:
        check('(c) porta deslocada pela largura do vão',
              abs(porta.location.x - (x_antes - 0.8)) < 1e-6, f"x={porta.location.x} antes={x_antes}")

    # (d) Primeira parede do contorno estática: teto/piso usam o pé-direito do projeto.
    cadeias = walls_ops.find_wall_chains()
    primeira = next(ch for ch in cadeias if len(ch) >= 3)[0]
    modificador = primeira.modifiers.get(primeira.home_builder.mod_name)
    primeira.modifiers.remove(modificador)
    check('(d) primeira parede do contorno sem modificador',
          not hb_types.GeoNodeWall(primeira).has_modifier(), primeira.name)
    try:
        pisos, tetos = apply.refresh_floors_and_ceilings(ctx)
        erro = None
    except Exception:  # noqa: BLE001
        erro = traceback.format_exc()
    check('(d) refresh de piso/teto sem modificador não levanta', erro is None, erro or '')
    if erro is None:
        check('(d) piso e teto refeitos', (pisos, tetos) == (1, 1), f"({pisos}, {tetos})")

    print(f'TESTE 125 {"OK" if not FALHAS else "FALHOU"}: {len(FALHAS)} falha(s)', flush=True)
    if FALHAS:
        raise SystemExit(1)


main()
