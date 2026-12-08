"""Botão direito na porta: submenu "Portas" com as 4 opções da porta, animado.

    blender --background --factory-startup --python tests/blender_092_menu_portas.py

Antes, a folha do armário v2 tinha o Abrir/Fechar avulso no menu de contexto (sem a entrada "Portas") e a
porta de ambiente da biblioteca não tinha menu nenhum (sem MENU_ID e sem frente resolvida). Agora a porta (giro
ou correr) abre/fecha dentro do submenu "Portas": um único item de alternância, com o rótulo da ação oposta ao
estado (`anim.rotulo`) e a animação do próprio abrir (`caffmob.armario_v2_alternar`, `anim.alternar`) — sem
terceira opção de "animar". A gaveta continua com o item avulso de antes, e a porta sem curso some do menu em
vez de fingir que abriu. Desde 106 o submenu tem as 4 opções da porta (Inverter folha, Abrir/Fechar, Duplicar
porta, Excluir) — ver `blender_106_menu_porta_opcoes.py` para a cobertura completa.

1. Menu registrado; folha de giro fechada traz "Portas" (sem o item avulso) e o submenu traz as 4 opções.
2. "Abrir" anima a folha até o curso (95°) e o rótulo vira "Fechar"; "Fechar" anima de volta a 0° e vira "Abrir".
3. Dobradiça procedural 4-barras (RETA 155°): o toggle usa a especificação 'quatro_barras' e chega ao curso da
   folha (95°; o 155° é o máximo da dobradiça, não o curso).
4. Folha deslizante: "Portas" aparece e o toggle desliza a folha até o curso e de volta.
5. Traseira da ilha dupla-face: "Portas" aparece e a traseira abre espelhada (sinal oposto ao da frente).
6. Frente de gaveta: sem "Portas" (não é porta) e com o item avulso de antes.
7. Porta sem curso (curso_mm = 0): sem "Portas" e sem o item avulso — escondida, não fingida.
"""

import math
import sys
import traceback
import types
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []

MENU_ID = "BTM_MT_ArmarioV2Portas"


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class LayoutFalso:
    """Grava separator/operator/menu como o layout do Blender faria."""

    def __init__(self):
        self.itens = []

    def separator(self):
        self.itens.append(('separator',))

    def operator(self, idname, text=None, icon=None):
        self.itens.append(('operator', idname, text, icon))
        return types.SimpleNamespace()

    def menu(self, idname, text=None, icon=None):
        self.itens.append(('menu', idname, text, icon))
        return types.SimpleNamespace()

    def label(self, text=None, icon=None):
        self.itens.append(('label', text, icon))


def bombear(quadros=20):
    """Chama os quadros dos timers do `anim` (18 quadros de 16 ms por alvo, D-08)."""
    from caffmob_draw.armario_v2 import anim
    for _ in range(quadros):
        for nome in list(anim._handles):
            funcao = anim._handles.get(nome)
            if funcao is not None:
                funcao()
    bpy.context.view_layer.update()


def selecionar(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def montar_armario(largura=1000.0, altura=2400.0, profundidade=510.0, folhas=1, dobradica='ESQUERDA',
                   sentido='FORA', deslizante=False, dupla_face=False, **extras):
    """Armário v2 gerado a partir das props, como o construtor faz; devolve a raiz."""
    from caffmob_draw.armario_v2 import build, ops
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = largura, altura, profundidade
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = not deslizante
    armario.porta_folhas = folhas
    armario.porta_dobradica = dobradica
    armario.porta_sentido = sentido
    armario.deslizante_ativa = deslizante
    armario.deslizante_folhas = 2
    armario.dupla_face = dupla_face
    armario.fundo_ativo = not dupla_face
    for chave, valor in extras.items():
        setattr(armario, chave, valor)
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    env.settle()
    assert gerou, f"o armário não gerou: {avisos}"
    return raiz


def pecas(raiz, papel):
    return [o for o in raiz.children_recursive
            if getattr(getattr(o, 'btm_armario_parte', None), 'papel', '') == papel]


def itens_menu(obj):
    """Itens do `desenhar_menu` com a peça ativa."""
    from caffmob_draw.armario_v2 import menu as menu_v2
    selecionar(obj)
    layout = LayoutFalso()
    menu_v2.desenhar_menu(layout, bpy.context)
    return layout.itens


def itens_submenu(obj):
    """Itens do submenu "Portas" com a peça ativa."""
    from caffmob_draw.armario_v2.menu import BTM_MT_ArmarioV2Portas
    selecionar(obj)
    layout = LayoutFalso()
    BTM_MT_ArmarioV2Portas.draw(types.SimpleNamespace(layout=layout), bpy.context)
    return layout.itens


def tem_menu(itens, rotulo="Portas"):
    return any(i[0] == 'menu' and i[1] == MENU_ID and i[2] == rotulo for i in itens)


def tem_alternar_avulso(itens):
    return any(i[0] == 'operator' and i[1] == 'caffmob.armario_v2_alternar' for i in itens)


def angulo(folha, fechada):
    """Rotação da folha em relação à pose fechada, em graus."""
    bpy.context.view_layer.update()
    return math.degrees((fechada.inverted() @ folha.matrix_world).to_quaternion().angle)


def alternar_e_assentar(alvo):
    """Aperta o toggle e deixa a animação assentar (20 quadros > 18 do `anim`)."""
    res = bpy.ops.caffmob.armario_v2_alternar()
    assert res == {'FINISHED'}, f"o alternar não executou: {res}"
    bombear()
    from caffmob_draw.armario_v2 import anim
    check("alternar: nenhum timer sobrou de pé", not anim._handles and not anim._animacoes,
          f"handles={list(anim._handles)}")


def main():
    from caffmob_draw.armario_v2 import anim, direcao
    print("== 092 menu Portas ==", flush=True)
    check("menu BTM_MT_ArmarioV2Portas registrado", hasattr(bpy.types, MENU_ID))

    # 1-2. Porta de giro fechada: "Portas" no menu, só "Abrir" dentro; abrir anima até o curso.
    raiz = montar_armario()
    folha = pecas(raiz, 'PORTA')[0]
    curso = float(folha.btm_armario_parte.curso_mm)
    fechada = folha.matrix_world.copy()
    itens = itens_menu(folha)
    check("giro fechada: menu traz 'Portas'", tem_menu(itens), str(itens))
    check("giro fechada: sem o alternar avulso", not tem_alternar_avulso(itens), str(itens))
    sub = itens_submenu(folha)
    check("submenu: as 4 opções, 'Abrir' em 2º (106)",
          sub == [('operator', 'caffmob.door_inverter_lado', 'Inverter folha', 'LOOP_BACK'),
                  ('operator', 'caffmob.armario_v2_alternar', 'Abrir', 'TRIA_RIGHT'),
                  ('operator', 'caffmob.armario_v2_duplicar_porta', 'Duplicar porta', 'DUPLICATE'),
                  ('operator', 'caffmob.armario_v2_apagar_peca', 'Excluir', 'X')], str(sub))
    check("rótulo fechada é 'Abrir'", anim.rotulo(folha) == 'Abrir')
    alternar_e_assentar(folha)
    check("abrir: folha chega ao curso", abs(angulo(folha, fechada) - curso) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f}° curso={curso:.0f}°")
    check("abrir: progresso 1", abs(anim.progresso(folha) - 1.0) < 1e-6)
    check("abrir: rótulo vira 'Fechar'", anim.rotulo(folha) == 'Fechar')
    itens = itens_menu(folha)
    check("aberta: 'Portas' com ícone de aberta",
          any(i[0] == 'menu' and i[3] == 'TRIA_DOWN' for i in itens), str(itens))
    check("submenu aberta: as 4 opções, 'Fechar' em 2º",
          itens_submenu(folha) == [('operator', 'caffmob.door_inverter_lado', 'Inverter folha', 'LOOP_BACK'),
                                   ('operator', 'caffmob.armario_v2_alternar', 'Fechar', 'TRIA_DOWN'),
                                   ('operator', 'caffmob.armario_v2_duplicar_porta', 'Duplicar porta', 'DUPLICATE'),
                                   ('operator', 'caffmob.armario_v2_apagar_peca', 'Excluir', 'X')],
          str(itens_submenu(folha)))
    alternar_e_assentar(folha)
    check("fechar: folha volta a 0°", angulo(folha, fechada) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f}°")
    check("fechar: rótulo volta a 'Abrir'", anim.rotulo(folha) == 'Abrir')

    # 3. Dobradiça procedural 4-barras (RETA 155°): o toggle usa a especificação 'quatro_barras'.
    raiz4 = montar_armario(dobradica_tipo='RETA', dobradica_angulo='155')
    folha4 = pecas(raiz4, 'PORTA')[0]
    espec = anim._deslocamento_de(folha4, raiz4)
    check("4-barras: especificação 'quatro_barras'",
          espec is not None and espec[0] == 'quatro_barras', str(None if espec is None else espec[0]))
    check("4-barras: 'Portas' aparece", tem_menu(itens_menu(folha4)))
    fechada4 = folha4.matrix_world.copy()
    curso4 = float(folha4.btm_armario_parte.curso_mm)
    alternar_e_assentar(folha4)
    check("4-barras: abrir chega ao curso", abs(angulo(folha4, fechada4) - curso4) <= 2.0,
          f"ângulo={angulo(folha4, fechada4):.1f}° curso={curso4:.0f}°")
    alternar_e_assentar(folha4)
    check("4-barras: fechar volta a 0°", angulo(folha4, fechada4) <= 2.0,
          f"ângulo={angulo(folha4, fechada4):.1f}°")

    # 4. Folha deslizante: "Portas" aparece e o toggle desliza até o curso e de volta.
    raiz_d = montar_armario(deslizante=True)
    folha_d = pecas(raiz_d, 'FOLHA')[0]
    check("correr: 'Portas' aparece", tem_menu(itens_menu(folha_d)))
    fechada_d = folha_d.matrix_world.copy()
    alternar_e_assentar(folha_d)
    desl = (fechada_d.inverted() @ folha_d.matrix_world).translation.length
    check("correr: abrir desliza a folha", desl > 0.1, f"deslocamento={desl:.3f} m")
    check("correr: progresso 1", abs(anim.progresso(folha_d) - 1.0) < 1e-6)
    alternar_e_assentar(folha_d)
    desl2 = (fechada_d.inverted() @ folha_d.matrix_world).translation.length
    check("correr: fechar volta", desl2 <= 0.002, f"deslocamento={desl2:.4f} m")

    # 5. Traseira da ilha dupla-face: "Portas" aparece e a traseira abre espelhada.
    raiz_i = montar_armario(largura=800.0, altura=2100.0, profundidade=560.0,
                            sentido='FORA', dupla_face=True)
    folhas = direcao.folhas(raiz_i)
    inversa = raiz_i.matrix_world.inverted()
    frente = [f for f in folhas
              if min((inversa @ f.matrix_world @ Vector(c))[1] for c in f.bound_box) * 1000.0 < -0.5]
    traseira = [f for f in folhas
                if min((inversa @ f.matrix_world @ Vector(c))[1] for c in f.bound_box) * 1000.0 >= -0.5]
    check("ilha: frente e traseira existem", bool(frente) and bool(traseira),
          f"frente={len(frente)} traseira={len(traseira)}")
    folha_t = traseira[0]
    folha_f = frente[0]
    espec_f = anim._deslocamento_de(folha_f, raiz_i)
    espec_t = anim._deslocamento_de(folha_t, raiz_i)
    check("ilha: traseira espelha a frente (sinal oposto)",
          espec_f is not None and espec_t is not None and espec_f[2] * espec_t[2] < 0,
          f"frente={None if espec_f is None else round(math.degrees(espec_f[2]), 1)} "
          f"traseira={None if espec_t is None else round(math.degrees(espec_t[2]), 1)}")
    check("ilha: 'Portas' aparece na traseira", tem_menu(itens_menu(folha_t)))
    fechada_t = folha_t.matrix_world.copy()
    alternar_e_assentar(folha_t)
    check("ilha: traseira abre até o curso",
          abs(angulo(folha_t, fechada_t) - float(folha_t.btm_armario_parte.curso_mm)) <= 2.0,
          f"ângulo={angulo(folha_t, fechada_t):.1f}°")

    # 6. Frente de gaveta: sem "Portas" (não é porta) e com o item avulso de antes.
    from caffmob_draw.armario_v2 import build, ops
    raiz_g2 = build.criar_raiz(bpy.context.scene)
    armario = raiz_g2.btm_armario
    armario.largura, armario.altura, armario.profundidade = 1000.0, 2400.0, 510.0
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = False
    gaveta = armario.gavetas.add()
    gaveta.vao, gaveta.indice, gaveta.altura, gaveta.modelo = 's0', 0, 700.0, 's_cf_reta'
    gaveta.corredica_3d = True
    ops.semear_contrato(bpy.context.scene)
    gerou, avisos = ops.gerar_armario(raiz_g2, bpy.context)
    env.settle()
    assert gerou, f"o armário de gaveta não gerou: {avisos}"
    frente_g = pecas(raiz_g2, 'FRENTE_GAVETA')[0]
    itens_g = itens_menu(frente_g)
    check("gaveta: sem 'Portas'", not tem_menu(itens_g), str(itens_g))
    check("gaveta: item avulso de antes continua", tem_alternar_avulso(itens_g), str(itens_g))

    # 7. Porta sem curso: some do menu em vez de fingir que abriu.
    folha_nc = pecas(raiz, 'PORTA')[0]
    folha_nc.btm_armario_parte.curso_mm = 0.0
    itens_nc = itens_menu(folha_nc)
    check("sem curso: sem 'Portas'", not tem_menu(itens_nc), str(itens_nc))
    check("sem curso: sem o alternar avulso", not tem_alternar_avulso(itens_nc), str(itens_nc))

    print("092: %d falha(s)" % len(FAILURES), flush=True)
    if FAILURES:
        print("FALHAS: " + ", ".join(FAILURES), flush=True)
        sys.exit(1)
    print("blender_092_menu_portas: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_092_menu_portas: FALHOU", flush=True)
    sys.exit(1)
