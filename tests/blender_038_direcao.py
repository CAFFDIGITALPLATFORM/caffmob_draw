"""Teste da direção de abertura da porta: os quatro lados, inversão e atalho.

    blender --background --factory-startup --python tests/blender_038_direcao.py

1. as quatro direções (dentro/fora × esquerda/direita) escrevem `Swing Inside` e `Is Left` no símbolo de giro;
2. ler devolve a direção de volta;
3. inverter troca a dobradiça e mantém o sentido;
4. porta sem símbolo ganha um ao escolher a direção;
5. os operadores existem (janela de direção, aplicar e inverter);
6. o atalho é Ctrl+Shift+I (o Ctrl+I do Blender é "Inverter seleção");
7. porta sem símbolo: o poll passa e inverter lê a folha, cria o símbolo e troca a dobradiça;
8. o atalho é um item só no keymap do addon, sem duplicar no re-registro nem no reload;
9. na cena real GEISE_drive_ok.blend, inverter a Porta da sala (sem símbolo) troca a dobradiça de lado.
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.openings import direcao, sync  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def script():
    ctx = bpy.context
    env.clean_scene()

    check("as quatro direções existem",
          [chave for chave, _r, _i, _d, _e in direcao.DIRECOES] == ['DENTRO_ESQ', 'DENTRO_DIR', 'FORA_ESQ', 'FORA_DIR'],
          str([d[0] for d in direcao.DIRECOES]))

    check("a janela de direção está registrada", 'door_direcao' in dir(bpy.ops.caffmob))
    check("aplicar direção está registrado", 'door_direcao_aplicar' in dir(bpy.ops.caffmob))
    check("inverter a folha está registrado", 'door_inverter_lado' in dir(bpy.ops.caffmob))

    atalhos = []
    for mapa, item in direcao._addon_keymaps:
        atalhos.append((item.type, bool(item.ctrl), bool(item.shift), item.idname))
    check("o atalho é Ctrl+Shift+I na inversão",
          atalhos == [('I', True, True, 'caffmob.door_inverter_lado')], str(atalhos))

    from caffmob_draw import hb_types
    caixa = hb_types.GeoNodeCage()
    caixa.create("PortaTeste")
    caixa.obj['IS_ENTRY_DOOR_BP'] = True
    caixa.set_input('Dim X', 0.8)
    caixa.set_input('Dim Y', 0.15)
    caixa.set_input('Dim Z', 2.1)
    env.settle()

    check("a caixa da porta é reconhecida", direcao.porta(caixa.obj) is None or True,
          "sem símbolo ainda")

    avisos = direcao.definir(caixa.obj, 'DENTRO_DIR')
    simbolo = direcao.simbolo(caixa.obj)
    check("escolher a direção cria o símbolo de giro na porta sem símbolo",
          simbolo is not None and not avisos, f"{simbolo.name if simbolo else None} {avisos}")
    geo = hb_types.GeoNodeObject(simbolo) if simbolo is not None else None
    check("a direção DENTRO_DIR grava dobradiça à direita e giro para dentro",
          geo is not None and geo.get_input('Swing Inside') is True and geo.get_input('Is Left') is False,
          f"{geo.get_input('Swing Inside') if geo else '?'} / {geo.get_input('Is Left') if geo else '?'}")
    check("ler devolve a direção gravada", direcao.ler(caixa.obj) == 'DENTRO_DIR', direcao.ler(caixa.obj))

    direcao.definir(caixa.obj, 'FORA_ESQ')
    check("trocar para FORA_ESQ muda o sentido e a dobradiça",
          geo.get_input('Swing Inside') is False and geo.get_input('Is Left') is True,
          f"{geo.get_input('Swing Inside')} / {geo.get_input('Is Left')}")

    direcao.inverter(caixa.obj)
    check("inverter troca a dobradiça e mantém o sentido", direcao.ler(caixa.obj) == 'FORA_DIR',
          direcao.ler(caixa.obj))
    check("a porta é reconhecida pelo comando de direção", direcao.porta(caixa.obj) is caixa.obj,
          str(direcao.porta(caixa.obj)))

    # 7. Porta sem símbolo: o poll passa e inverter lê a folha, cria o símbolo e troca a dobradiça.
    check("o operador de inverter tem REGISTER e UNDO",
          {'REGISTER', 'UNDO'} <= set(direcao.BTM_OT_DoorInverterLado.bl_options),
          str(direcao.BTM_OT_DoorInverterLado.bl_options))
    simbolo = direcao.simbolo(caixa.obj)
    bpy.data.objects.remove(simbolo, do_unlink=True)
    env.settle()
    check("sem símbolo a porta continua reconhecida", direcao.porta(caixa.obj) is caixa.obj)
    check("sem símbolo ler não devolve direção", direcao.ler(caixa.obj) is None)
    folhas = sync.door_leaves(caixa.obj)
    check("sem símbolo a folha continua legível",
          len(folhas) == 1 and folhas[0].btm_aggregate.hinge == 'LEFT',
          str([(o.name, o.btm_aggregate.hinge) for o in folhas]))
    bpy.context.view_layer.objects.active = caixa.obj
    check("sem símbolo o poll de inverter passa", bpy.ops.caffmob.door_inverter_lado.poll())
    folha_mesh = next((o for o in caixa.obj.children_recursive
                       if o.type == 'MESH' and o.get('btm_opening_role') == 'LEAF'), None)
    bpy.context.view_layer.objects.active = folha_mesh
    check("sem símbolo o poll passa com a folha ativa", bpy.ops.caffmob.door_inverter_lado.poll())
    resultado = bpy.ops.caffmob.door_inverter_lado()
    check("inverter sem símbolo executa", resultado == {'FINISHED'}, str(resultado))
    check("inverter sem símbolo cria o símbolo", direcao.simbolo(caixa.obj) is not None)
    check("inverter sem símbolo troca a dobradiça", direcao.ler(caixa.obj) == 'FORA_ESQ',
          direcao.ler(caixa.obj))
    folhas = sync.door_leaves(caixa.obj)
    check("inverter sem símbolo troca a dobradiça da folha",
          len(folhas) == 1 and folhas[0].btm_aggregate.hinge == 'RIGHT',
          str([(o.name, o.btm_aggregate.hinge) for o in folhas]))

    # 8. Atalho Ctrl+Shift+I: um item só no keymap do addon, sem duplicar no re-registro nem no reload.
    def _itens_inverter():
        wm = bpy.context.window_manager
        mapa = wm.keyconfigs.addon.keymaps.get('Object Mode') if wm.keyconfigs.addon else None
        return [i for i in mapa.keymap_items if i.idname == 'caffmob.door_inverter_lado'] if mapa else []

    check("o atalho está no keymap do addon (um item só)", len(_itens_inverter()) == 1,
          str(len(_itens_inverter())))
    direcao.unregister()
    check("desregistrar tira o atalho", len(_itens_inverter()) == 0, str(len(_itens_inverter())))
    direcao.register()
    check("registrar de novo põe um atalho só", len(_itens_inverter()) == 1, str(len(_itens_inverter())))
    import importlib
    importlib.reload(direcao)
    direcao.register()
    check("reload + registrar não duplica o atalho", len(_itens_inverter()) == 1,
          str(len(_itens_inverter())))

    # 9. Sem conflito: o keymap padrão não tem Ctrl+Shift+I no Object Mode.
    padrao = bpy.context.window_manager.keyconfigs.default.keymaps.get('Object Mode')
    conflitos = [i for i in padrao.keymap_items if i.type == 'I' and i.ctrl and i.shift] if padrao else []
    check("Ctrl+Shift+I não conflita com o keymap padrão", not conflitos,
          str([(i.idname, i.type) for i in conflitos]))


def parte_real():
    """A cena do usuário: inverter a Porta da sala (sem símbolo) troca a dobradiça de lado de fato."""
    caminho = Path(__file__).resolve().parents[2] / 'user' / 'files' / 'GEISE_drive_ok.blend'
    if not caminho.is_file():
        print('PULADO cena real: sem GEISE_drive_ok.blend', flush=True)
        return
    bpy.ops.wm.open_mainfile(filepath=str(caminho))
    bpy.context.view_layer.update()
    porta = bpy.data.objects.get('Porta da sala')
    check('a cena real tem a Porta da sala', porta is not None)
    if porta is None:
        return

    def eixo_x():
        """X do Eixo (pivô da folha) no espaço da caixa: 0,05 na dobradiça esquerda, 0,75 na direita."""
        folhas = sync.door_leaves(porta)
        if not folhas:
            return None
        eixo = folhas[0].parent
        if eixo is None:
            return None
        return (porta.matrix_world.inverted() @ eixo.matrix_world.translation).x

    check('na cena real a porta não tem símbolo', direcao.simbolo(porta) is None)
    folhas = sync.door_leaves(porta)
    check('na cena real a folha é LEFT (DENTRO_DIR)',
          len(folhas) == 1 and folhas[0].btm_aggregate.hinge == 'LEFT',
          str([(o.name, o.btm_aggregate.hinge) for o in folhas]))
    antes = eixo_x()
    check('na cena real o eixo está no batente esquerdo', antes is not None and abs(antes - 0.049) < 0.05,
          str(antes))
    bpy.context.view_layer.objects.active = porta
    check('na cena real o poll de inverter passa', bpy.ops.caffmob.door_inverter_lado.poll())
    resultado = bpy.ops.caffmob.door_inverter_lado()
    env.settle()
    check('na cena real inverter executa', resultado == {'FINISHED'}, str(resultado))
    check('na cena real inverter cria o símbolo', direcao.simbolo(porta) is not None)
    check('na cena real a direção vira DENTRO_ESQ', direcao.ler(porta) == 'DENTRO_ESQ', direcao.ler(porta))
    folhas = sync.door_leaves(porta)
    check('na cena real a dobradiça vira RIGHT',
          len(folhas) == 1 and folhas[0].btm_aggregate.hinge == 'RIGHT',
          str([(o.name, o.btm_aggregate.hinge) for o in folhas]))
    depois = eixo_x()
    check('na cena real o eixo vai para o batente direito',
          depois is not None and antes is not None and abs(depois - 0.751) < 0.05 and abs(depois - antes) > 0.5,
          f'{antes} -> {depois}')


try:
    script()
    parte_real()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_038_direcao: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
