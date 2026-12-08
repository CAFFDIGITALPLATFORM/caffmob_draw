"""Menu de opções da porta no botão direito + clique único para abrir/fechar (106).

    blender --background --factory-startup --python tests/blender_106_menu_porta_opcoes.py

Pedido do Leonardo (2026-12-08 12:36 e 13:24 -03): ao apertar com o botão direito numa porta na viewport aparece
o menu da porta JUNTO com as opções de hoje (não é menu separado); e, com o modo abrir ("Abrir portas e gavetas")
apertado, um toque só com o botão esquerdo em QUALQUER parte da porta abre/fecha — folha, marco, maçaneta e
dobradiça são parte da porta.

Antes, o submenu "Portas" (PR #65) só tinha Abrir/Fechar e só existia na porta do armário v2; a porta de ambiente
da biblioteca ("Porta de giro lisa") não tinha menu nenhum (sem `MENU_ID` e sem frente resolvida) e o clique no
marco dela não abria nada. O inverter já existia no armário (`inverter_chave`, PR #58), mas não na biblioteca.

1. Porta v2: o botão direito traz as 4 opções junto com as de hoje ("Abrir janela do construtor"), sem o
   "Apagar peça" genérico (o "Excluir" do submenu é a mesma ação com o nome certo).
2. Porta v2: inverter troca o lado (ESQUERDA → DIREITA) mantendo a abertura para fora; a porta continua abrindo.
3. Porta v2: Abrir/Fechar anima e o rótulo vira (via `caffmob.armario_v2_alternar`).
4. Porta v2: duplicar cria a segunda porta solta ao lado do armário; a original fica intacta; a cópia sobrevive
   ao Gerar e abre no toque como porta da biblioteca.
5. Porta v2: excluir tira a porta da cena e do orçamento (contagem de PORTA vai a zero).
6. Porta da biblioteca: o botão direito traz "Portas" com as 4 opções; inverter vira a dobradiça (ESQUERDA →
   DIREITA) mantendo a abertura para fora; Abrir/Fechar anima com o rótulo virando.
7. Porta da biblioteca: duplicar cria a segunda porta ao lado; as duas abrem no toque; a cópia nasce solta.
8. Porta da biblioteca hospedada: excluir apaga a porta, devolve o volume da parede e some com o cortador
   (a hospedada também resolve para o menu e o clique — o flag de porta de ambiente não a exclui da biblioteca).
9. Clique único: com o modo abrir ligado, um clique na folha, no marco, na maçaneta e na dobradiça abre a porta;
   o próximo clique na mesma parte fecha (o caminho real do modal, com o raycast falsificado — o mouse físico e
   o raycast de verdade só existem na interface).

Limite honesto: headless não renderiza os pixels e mouse físico não é testável headless — o teste prova o estado
(menu, animação, posição), não a imagem na tela.
"""

import math
import sys
import time
import traceback
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402

FAILURES = []
PULADOS = []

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


def bombear(quadros=22):
    """Chama os quadros dos timers do `anim` e do menu da biblioteca (headless não roda o loop de eventos)."""
    from caffmob_draw.armario_v2 import anim, menu as menu_v2
    for _ in range(quadros):
        for nome in list(anim._handles):
            funcao = anim._handles.get(nome)
            if funcao is not None:
                funcao()
        for chave in list(menu_v2._animacoes_biblioteca):
            funcao = menu_v2._animacoes_biblioteca.get(chave)
            if funcao is not None:
                funcao()
    bpy.context.view_layer.update()


def selecionar(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def montar_armario(largura=1000.0, altura=2400.0, profundidade=510.0, folhas=1, dobradica='ESQUERDA',
                   sentido='FORA'):
    """Armário v2 gerado a partir das props, como o construtor faz; devolve a raiz."""
    from caffmob_draw.armario_v2 import build, ops
    raiz = build.criar_raiz(bpy.context.scene)
    armario = raiz.btm_armario
    armario.largura, armario.altura, armario.profundidade = largura, altura, profundidade
    armario.lateral_esq_ativa = armario.lateral_dir_ativa = True
    armario.base_inf_ativa = armario.base_sup_ativa = True
    armario.porta_ativa = True
    armario.porta_folhas = folhas
    armario.porta_dobradica = dobradica
    armario.porta_sentido = sentido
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


def angulo(folha, fechada):
    """Rotação da folha em relação à pose fechada, em graus."""
    bpy.context.view_layer.update()
    return math.degrees((fechada.inverted() @ folha.matrix_world).to_quaternion().angle)


def montar_biblioteca(nome, tipo, modelo, largura, altura):
    """Raiz solta da porta/janela da biblioteca, como nasce no Cursor 3D; devolve a raiz."""
    from caffmob_draw.openings import build, door_core, window_core
    col = bpy.context.scene.collection
    if tipo == 'WINDOW':
        parts = window_core.window_parts(largura, altura, 0.15, model=modelo, material='branca')
    else:
        lw, lh = door_core.leaf_size(largura, altura, model=modelo)
        parts = door_core.door_parts(lw, lh, 0.15, model=modelo)
    raiz = bpy.data.objects.new(nome, None)
    col.objects.link(raiz)
    raiz.btm_plane.object_kind = 'OPENING'
    raiz.btm_opening_real['opening_model'] = modelo
    raiz['btm_opening_w'] = float(largura)
    raiz['btm_opening_h'] = float(altura)
    raiz.btm_opening_real.kind = tipo
    raiz.btm_opening.opening_type = tipo
    for chave, filho in build.build(parts, col, window=(tipo == 'WINDOW')).items():
        filho.parent = raiz
        filho['caffmob_papel'] = str(chave)
    bpy.context.view_layer.update()
    return raiz


def filho(raiz, nome):
    return next((o for o in raiz.children if o.name.split('.')[0] == nome), None)


def volume(obj):
    avaliado = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    malha = avaliado.to_mesh()
    total = 0.0
    if malha and len(malha.vertices):
        malha.calc_loop_triangles()
        for tri in malha.loop_triangles:
            a, b, c = (malha.vertices[i].co for i in tri.vertices)
            total += a.cross(b).dot(c) / 6.0
        avaliado.to_mesh_clear()
    return round(abs(total), 4)


def parede(comprimento=5.0, espessura=0.15, altura=3.0, rotacao_z=0.0, posicao=(0.0, 0.0, 0.0)):
    from caffmob_draw import hb_types
    parede_obj = hb_types.GeoNodeWall()
    parede_obj.create('Parede')
    parede_obj.set_input('Length', comprimento)
    parede_obj.set_input('Thickness', espessura)
    parede_obj.set_input('Height', altura)
    parede_obj.obj.rotation_euler = (0.0, 0.0, rotacao_z)
    parede_obj.obj.location = posicao
    env.settle()
    return parede_obj.obj


# Operador de inspeção sem janela: `_toggle`/`_step`/`modal` com o relógio falso e o raycast falsificado ---------
class Relogio:
    def __init__(self, ops_inspect):
        self.agora = time.perf_counter()
        self._original = time.perf_counter
        ops_inspect.time.perf_counter = lambda: self.agora

    def restaurar(self, ops_inspect):
        ops_inspect.time.perf_counter = self._original


def _operador_inspecao():
    from caffmob_draw.inspection import ops_inspect
    op = types.SimpleNamespace(_tweens={}, _timer=None, _exit_timer=None, _exit_requested=False)
    cls = ops_inspect.BTM_OT_InspectFronts
    for nome in ('_toggle', '_step', '_current', 'modal'):
        setattr(op, nome, getattr(cls, nome).__get__(op, cls))
    return op, ops_inspect


def passo_tempo(op, relogio, segundos):
    fim = relogio.agora + segundos
    while relogio.agora < fim:
        relogio.agora += 0.016
        op._step(bpy.context)
    bpy.context.view_layer.update()


def clicar(op, relogio, alvo):
    """Um clique do mouse no objeto `alvo` (o raycast devolve ele); devolve o retorno do modal."""
    from caffmob_draw.inspection import ops_inspect
    ops_inspect._raycast = lambda context, event: alvo
    ops_inspect._click_on_widget = lambda context, event: False
    evento = types.SimpleNamespace(type='LEFTMOUSE', value='PRESS',
                                   mouse_region_x=0, mouse_region_y=0)
    retorno = op.modal(bpy.context, evento)
    passo_tempo(op, relogio, 0.45)
    return retorno


# Partes ----------------------------------------------------------------------------------------------------------------
def parte_menu_v2():
    env.clean_scene()
    raiz = montar_armario()
    folha = pecas(raiz, 'PORTA')[0]
    itens = itens_menu(folha)
    check("v2 menu: 'Abrir janela do construtor' junto com o menu da porta",
          any(i[0] == 'operator' and i[1] == 'caffmob.armario_v2_window_open' for i in itens), str(itens))
    check("v2 menu: 'Portas' aparece",
          any(i[0] == 'menu' and i[1] == MENU_ID and i[2] == 'Portas' for i in itens), str(itens))
    check("v2 menu: sem o 'Apagar peça' genérico na porta (o 'Excluir' do submenu cobre)",
          not any(i[0] == 'operator' and i[1] == 'caffmob.armario_v2_apagar_peca' for i in itens),
          str(itens))
    sub = itens_submenu(folha)
    check("v2 submenu: as 4 opções na ordem (inverter, abrir, duplicar, excluir)",
          sub == [('operator', 'caffmob.door_inverter_lado', 'Inverter folha', 'LOOP_BACK'),
                  ('operator', 'caffmob.armario_v2_alternar', 'Abrir', 'TRIA_RIGHT'),
                  ('operator', 'caffmob.armario_v2_duplicar_porta', 'Duplicar porta', 'DUPLICATE'),
                  ('operator', 'caffmob.armario_v2_apagar_peca', 'Excluir', 'X')], str(sub))


def parte_inverter_v2():
    from caffmob_draw.armario_v2 import anim, direcao
    env.clean_scene()
    raiz = montar_armario(dobradica='ESQUERDA', sentido='FORA')
    folha = pecas(raiz, 'PORTA')[0]
    check("v2 inverter: antes é FORA_ESQ", direcao.ler(raiz) == 'FORA_ESQ', str(direcao.ler(raiz)))
    selecionar(folha)
    res = bpy.ops.caffmob.door_inverter_lado()
    check("v2 inverter: o operador executa", res == {'FINISHED'}, str(res))
    check("v2 inverter: depois é FORA_DIR (trocou o lado, manteve para fora)",
          direcao.ler(raiz) == 'FORA_DIR', str(direcao.ler(raiz)))
    folha = pecas(raiz, 'PORTA')[0]     # o inverter regenera: a folha antiga foi recriada
    check("v2 inverter: a folha recriada mantém o curso",
          abs(float(folha.btm_armario_parte.curso_mm) - 95.0) < 1e-6, "")
    fechada = folha.matrix_world.copy()
    selecionar(folha)
    res = bpy.ops.caffmob.armario_v2_alternar()
    check("v2 inverter: a porta invertida abre", res == {'FINISHED'}, str(res))
    bombear()
    check("v2 inverter: a porta invertida chega ao curso",
          abs(angulo(folha, fechada) - float(folha.btm_armario_parte.curso_mm)) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f}")
    check("v2 inverter: o rótulo vira 'Fechar'", anim.rotulo(folha) == 'Fechar', anim.rotulo(folha))
    res = bpy.ops.caffmob.armario_v2_alternar()
    bombear()
    check("v2 inverter: fechar devolve a folha a 0° (e não deixa estado aberto para a próxima parte)",
          angulo(folha, fechada) <= 2.0, f"ângulo={angulo(folha, fechada):.1f}")


def parte_abrir_fechar_v2():
    from caffmob_draw.armario_v2 import anim
    env.clean_scene()
    raiz = montar_armario()
    folha = pecas(raiz, 'PORTA')[0]
    curso = float(folha.btm_armario_parte.curso_mm)
    fechada = folha.matrix_world.copy()
    selecionar(folha)
    res = bpy.ops.caffmob.armario_v2_alternar()
    check("v2 abrir: o operador executa", res == {'FINISHED'}, str(res))
    bombear()
    check("v2 abrir: a folha chega ao curso", abs(angulo(folha, fechada) - curso) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f} curso={curso:.0f}")
    check("v2 abrir: o rótulo vira 'Fechar'", anim.rotulo(folha) == 'Fechar', anim.rotulo(folha))
    res = bpy.ops.caffmob.armario_v2_alternar()
    bombear()
    check("v2 fechar: a folha volta a 0°", angulo(folha, fechada) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f}")
    check("v2 fechar: o rótulo volta a 'Abrir'", anim.rotulo(folha) == 'Abrir', anim.rotulo(folha))


def parte_duplicar_v2():
    from caffmob_draw.armario_v2 import ops
    from caffmob_draw.inspection import fronts
    env.clean_scene()
    raiz = montar_armario()
    folha = pecas(raiz, 'PORTA')[0]
    curso = float(folha.btm_armario_parte.curso_mm)
    selecionar(folha)
    res = bpy.ops.caffmob.armario_v2_duplicar_porta()
    check("v2 duplicar: o operador executa", res == {'FINISHED'}, str(res))
    copia_raiz = bpy.data.objects.get('Porta 1 (cópia)')
    check("v2 duplicar: nasce a raiz solta 'Porta 1 (cópia)'", copia_raiz is not None, "")
    if copia_raiz is None:
        return
    check("v2 duplicar: a cópia é uma abertura da biblioteca (vazio OPENING, DOOR)",
          copia_raiz.btm_plane.object_kind == 'OPENING' and copia_raiz.btm_opening_real.kind == 'DOOR',
          f"{copia_raiz.btm_plane.object_kind}/{copia_raiz.btm_opening_real.kind}")
    check("v2 duplicar: a cópia fica ao lado do armário",
          copia_raiz.location.x > 0.5, f"x={copia_raiz.location.x:.2f}")
    copia_folha = next((o for o in copia_raiz.children if o.name.split('.')[0] == 'Folha 1'), None)
    check("v2 duplicar: a folha cópia é 'Folha 1', filha da raiz solta",
          copia_folha is not None and copia_folha.parent is copia_raiz, "")
    check("v2 duplicar: a folha cópia nasce sem curso do armário (não é peça v2)",
          copia_folha is not None and float(copia_folha.btm_armario_parte.curso_mm) == 0.0, "")
    check("v2 duplicar: a original fica intacta (curso e lugar)",
          pecas(raiz, 'PORTA')[0] is folha and float(folha.btm_armario_parte.curso_mm) == curso, "")
    check("v2 duplicar: a cópia não divide o uid da abertura com a original",
          copia_raiz.btm_opening_real.uid != raiz.btm_opening_real.uid, "")
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check("v2 duplicar: o Gerar aceita e a cópia sobrevive a ele",
          gerou and copia_raiz.name in bpy.data.objects and copia_folha.name in bpy.data.objects,
          f"gerou={gerou} avisos={avisos}")
    check("v2 duplicar: a original continua no armário depois do Gerar (1 porta, curso 95°)",
          len(pecas(raiz, 'PORTA')) == 1
          and abs(float(pecas(raiz, 'PORTA')[0].btm_armario_parte.curso_mm) - 95.0) < 1e-6,
          f"n={len(pecas(raiz, 'PORTA'))}")
    frente = fronts.front_for_object(copia_folha, bpy.context.scene)
    check("v2 duplicar: a cópia abre no toque como porta da biblioteca",
          frente is not None and frente.kind == fronts.DOOR, str(frente.kind if frente else None))


def parte_excluir_v2():
    from caffmob_draw.armario_v2 import preview as preview_mod
    env.clean_scene()
    raiz = montar_armario()
    folha = pecas(raiz, 'PORTA')[0]
    _spec, lista = preview_mod.estado_da_raiz(raiz)
    check("v2 excluir: antes há 1 porta no orçamento",
          sum(1 for p in lista if p['papel'] == 'PORTA') == 1, "")
    selecionar(folha)
    res = bpy.ops.caffmob.armario_v2_apagar_peca()
    check("v2 excluir: o operador executa", res == {'FINISHED'}, str(res))
    check("v2 excluir: a porta some da cena", not pecas(raiz, 'PORTA'), "")
    _spec, lista = preview_mod.estado_da_raiz(raiz)
    check("v2 excluir: a porta some do orçamento",
          sum(1 for p in lista if p['papel'] == 'PORTA') == 0, "")


def parte_menu_biblioteca():
    from caffmob_draw.inspection import fronts
    env.clean_scene()
    raiz = montar_biblioteca('Porta de giro lisa', 'DOOR', 'porta_giro_lisa', 0.8, 2.1)
    folha = filho(raiz, 'Folha 1')
    itens = itens_menu(folha)
    check("bib menu: 'Portas' aparece no botão direito da porta da biblioteca",
          any(i[0] == 'menu' and i[1] == MENU_ID and i[2] == 'Portas' for i in itens), str(itens))
    check("bib menu: sem 'Abrir janela do construtor' (não é peça de armário)",
          not any(i[0] == 'operator' and i[1] == 'caffmob.armario_v2_window_open' for i in itens),
          str(itens))
    sub = itens_submenu(folha)
    check("bib submenu: as 4 opções na ordem (inverter, abrir, duplicar, excluir)",
          sub == [('operator', 'caffmob.door_inverter_lado', 'Inverter folha', 'LOOP_BACK'),
                  ('operator', 'caffmob.porta_biblioteca_alternar', 'Abrir', 'TRIA_RIGHT'),
                  ('operator', 'caffmob.porta_biblioteca_duplicar', 'Duplicar porta', 'DUPLICATE'),
                  ('operator', 'caffmob.porta_biblioteca_excluir', 'Excluir', 'X')], str(sub))
    # Inverter: a dobradiça vira de lado e a abertura continua para fora.
    frente = fronts.front_for_object(folha, bpy.context.scene)
    check("bib inverter: a folha converte antes do inverter", frente is not None, "")
    agg = folha.btm_aggregate
    check("bib inverter: antes a dobradiça é ESQUERDA e abre para fora",
          agg.hinge == 'LEFT' and agg.swing_sign == 'OUT', f"{agg.hinge}/{agg.swing_sign}")
    selecionar(folha)
    res = bpy.ops.caffmob.door_inverter_lado()
    check("bib inverter: o operador executa", res == {'FINISHED'}, str(res))
    check("bib inverter: depois a dobradiça é DIREITA e continua para fora",
          agg.hinge == 'RIGHT' and agg.swing_sign == 'OUT', f"{agg.hinge}/{agg.swing_sign}")
    fechada = folha.matrix_world.copy()
    res = bpy.ops.caffmob.porta_biblioteca_alternar()
    check("bib abrir: o operador executa", res == {'FINISHED'}, str(res))
    bombear()
    check("bib abrir: a folha invertida abre 90°", abs(angulo(folha, fechada) - 90.0) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f}")
    check("bib abrir: o rótulo vira 'Fechar'",
          itens_submenu(folha)[1] == ('operator', 'caffmob.porta_biblioteca_alternar',
                                      'Fechar', 'TRIA_DOWN'), str(itens_submenu(folha)))
    res = bpy.ops.caffmob.porta_biblioteca_alternar()
    bombear()
    check("bib fechar: a folha volta a 0°", angulo(folha, fechada) <= 2.0,
          f"ângulo={angulo(folha, fechada):.1f}")


def parte_duplicar_biblioteca():
    from caffmob_draw.inspection import fronts
    env.clean_scene()
    raiz = montar_biblioteca('Porta de giro lisa', 'DOOR', 'porta_giro_lisa', 0.8, 2.1)
    folha = filho(raiz, 'Folha 1')
    selecionar(folha)
    res = bpy.ops.caffmob.porta_biblioteca_duplicar()
    check("bib duplicar: o operador executa", res == {'FINISHED'}, str(res))
    aberturas = [o for o in bpy.context.scene.objects
                 if getattr(getattr(o, 'btm_plane', None), 'object_kind', '') == 'OPENING']
    check("bib duplicar: há 2 aberturas na cena", len(aberturas) == 2,
          f"{[o.name for o in aberturas]}")
    copia_raiz = next((o for o in aberturas if o is not raiz), None)
    check("bib duplicar: a cópia fica ao lado da original",
          copia_raiz is not None and copia_raiz.location.x > raiz.location.x + 0.5,
          f"x={copia_raiz.location.x:.2f}" if copia_raiz else "")
    check("bib duplicar: a cópia nasce solta (sem parede hospedeira nem marca de ambiente)",
          copia_raiz is not None and copia_raiz.btm_opening_real.host_wall is None
          and not copia_raiz.get('IS_ENTRY_DOOR_BP'), "")
    check("bib duplicar: a cópia não divide o uid com a original",
          copia_raiz is not None and copia_raiz.btm_opening_real.uid != raiz.btm_opening_real.uid, "")
    copia_folha = next((o for o in copia_raiz.children if o.name.split('.')[0] == 'Folha 1'), None)
    check("bib duplicar: a folha cópia existe", copia_folha is not None, "")
    for nome, alvo in (("original", folha), ("cópia", copia_folha)):
        frente = fronts.front_for_object(alvo, bpy.context.scene)
        check(f"bib duplicar: a {nome} abre no toque",
              frente is not None and frente.kind == fronts.DOOR,
              str(frente.kind if frente else None))


def parte_excluir_biblioteca():
    env.clean_scene()
    cena = bpy.context.scene
    cena.unit_settings.length_unit = 'MILLIMETERS'
    parede_a = parede(rotacao_z=1.5707963)
    antes = volume(parede_a)
    cena.cursor.location = (0.0, 2.5, 0.0)
    res = bpy.ops.caffmob.library_insert_model(model_id='porta_giro_lisa', line='COZ')
    check("bib excluir: a porta da biblioteca insere", res == {'FINISHED'}, str(res))
    raiz = bpy.context.view_layer.objects.active
    env.settle()
    check("bib excluir: a porta é hospedada na parede", raiz.parent is parede_a, str(raiz.parent))
    check("bib excluir: o vão abre o furo na parede", volume(parede_a) < antes - 0.1,
          f"{antes} -> {volume(parede_a)}")
    from caffmob_draw.inspection import fronts
    folha_hospedada = next((o for o in raiz.children if o.name.split('.')[0] == 'Folha 1'), None)
    frente_hospedada = fronts.front_for_object(folha_hospedada, bpy.context.scene)
    check("bib excluir: a porta hospedada também resolve (menu e clique chegam nela)",
          frente_hospedada is not None and frente_hospedada.kind == fronts.DOOR,
          str(frente_hospedada.kind if frente_hospedada else None))
    check("bib excluir: a porta hospedada ganha o menu 'Portas'",
          any(i[0] == 'menu' and i[1] == MENU_ID for i in itens_menu(folha_hospedada)), "")
    selecionar(raiz)
    nome_raiz = raiz.name               # a referência morre com a remoção: guardar o nome antes
    res = bpy.ops.caffmob.porta_biblioteca_excluir()
    check("bib excluir: o operador executa", res == {'FINISHED'}, str(res))
    check("bib excluir: a porta some da cena", nome_raiz not in bpy.data.objects, "")
    check("bib excluir: o cortador some da cena",
          not [o for o in bpy.context.scene.objects if o.get('IS_WALL_CUTTER')], "")
    check("bib excluir: a parede não tem mais modificador boolean",
          not [m for m in parede_a.modifiers if m.type == 'BOOLEAN'], "")
    check("bib excluir: a parede volta ao volume de antes", abs(volume(parede_a) - antes) < 0.01,
          f"{volume(parede_a)} vs {antes}")


def parte_clique_qualquer_parte():
    """Um clique em qualquer parte da porta abre; o próximo fecha (o caminho real do modal)."""
    op, ops_inspect = _operador_inspecao()
    relogio = Relogio(ops_inspect)
    _raycast_antes = ops_inspect._raycast
    _widget_antes = ops_inspect._click_on_widget
    try:
        # Porta da biblioteca: folha, marco e maçaneta.
        env.clean_scene()
        raiz = montar_biblioteca('Porta de giro lisa', 'DOOR', 'porta_giro_lisa', 0.8, 2.1)
        folha = filho(raiz, 'Folha 1')
        marco = filho(raiz, 'Marco')
        macaneta = filho(raiz, 'Ferragens da folha 1')
        check("clique: a maçaneta existe na porta da biblioteca", macaneta is not None, "")
        for nome, alvo in (("folha", folha), ("marco", marco), ("maçaneta", macaneta)):
            if alvo is None:
                continue
            fechada = folha.matrix_world.copy()
            retorno = clicar(op, relogio, alvo)
            check(f"clique bib {nome}: o modal aceita o clique",
                  retorno == {'RUNNING_MODAL'}, str(retorno))
            check(f"clique bib {nome}: um clique abre a porta",
                  abs(angulo(folha, fechada) - 90.0) <= 2.0,
                  f"ângulo={angulo(folha, fechada):.1f}")
            retorno = clicar(op, relogio, alvo)
            check(f"clique bib {nome}: o próximo clique fecha",
                  angulo(folha, fechada) <= 2.0, f"ângulo={angulo(folha, fechada):.1f}")
        # Porta do armário v2: folha e dobradiça.
        env.clean_scene()
        raiz_v2 = montar_armario()
        folha_v2 = pecas(raiz_v2, 'PORTA')[0]
        dobradica = next((o for o in raiz_v2.children_recursive if 'Dobradica' in o.name
                          or 'Dobradiça' in o.name), None)
        check("clique: a dobradiça existe no armário v2", dobradica is not None, "")
        for nome, alvo in (("folha", folha_v2), ("dobradiça", dobradica)):
            if alvo is None:
                continue
            fechada = folha_v2.matrix_world.copy()
            retorno = clicar(op, relogio, alvo)
            check(f"clique v2 {nome}: o modal aceita o clique",
                  retorno == {'RUNNING_MODAL'}, str(retorno))
            check(f"clique v2 {nome}: um clique abre a porta",
                  abs(angulo(folha_v2, fechada) - 95.0) <= 2.0,
                  f"ângulo={angulo(folha_v2, fechada):.1f}")
            retorno = clicar(op, relogio, alvo)
            check(f"clique v2 {nome}: o próximo clique fecha",
                  angulo(folha_v2, fechada) <= 2.0, f"ângulo={angulo(folha_v2, fechada):.1f}")
        # O marco da porta de 2 folhas abre as duas juntas.
        env.clean_scene()
        raiz2 = montar_biblioteca('Porta de correr 2 folhas', 'DOOR', 'porta_correr_2f', 1.6, 2.1)
        folha1 = filho(raiz2, 'Folha 1')
        folha2 = filho(raiz2, 'Folha 2')
        marco2 = filho(raiz2, 'Marco')
        fechada1 = folha1.matrix_world.copy()
        fechada2 = folha2.matrix_world.copy()
        retorno = clicar(op, relogio, marco2)
        check("clique marco 2 folhas: o modal aceita o clique", retorno == {'RUNNING_MODAL'}, str(retorno))
        transl1 = (fechada1.inverted() @ folha1.matrix_world).translation.length
        transl2 = (fechada2.inverted() @ folha2.matrix_world).translation.length
        check("clique marco 2 folhas: um clique abre as duas folhas",
              transl1 > 0.05 and transl2 > 0.05, f"{transl1:.3f}/{transl2:.3f}")
    finally:
        ops_inspect._raycast = _raycast_antes
        ops_inspect._click_on_widget = _widget_antes
        relogio.restaurar(ops_inspect)


try:
    parte_menu_v2()
    parte_inverter_v2()
    parte_abrir_fechar_v2()
    parte_duplicar_v2()
    parte_excluir_v2()
    parte_menu_biblioteca()
    parte_duplicar_biblioteca()
    parte_excluir_biblioteca()
    parte_clique_qualquer_parte()
except Exception:
    traceback.print_exc()
    FAILURES.append('excecao')

print(f"106: {len(FAILURES)} falha(s)" + (f" (pulados: {', '.join(PULADOS)})" if PULADOS else ""), flush=True)
if FAILURES:
    print("FALHAS: " + ", ".join(FAILURES), flush=True)
    sys.exit(1)
print("blender_106_menu_porta_opcoes: OK", flush=True)
