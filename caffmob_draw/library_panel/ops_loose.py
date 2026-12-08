"""Inserir peça solta da Biblioteca (galeria, categoria "Peças Soltas").

O operador resolve o item em `loose_core` e despacha por grupo:
- tampos, componentes, pernas de mesa e prateleira simples: `galeria_v2.inserir_peca_avulsa` (a peça solta de
  sempre, sem BOM de chapas);
- prateleira com LED: a mesma tábua + o sistema LED do nicho (perfil, difusor e Area Light sem sombra);
- portas de armário: folhas de verdade (`aggregates/leaf.make_leaf`), que abrem no toque pelo modo "Abrir
  Portas e Gavetas" — e entram no plano de corte como porta (`btm_armario_parte`, papel PORTA), como as
  portas do armário v2.
"""

import types

import bpy  # type: ignore
from mathutils import Matrix  # type: ignore

from ..data.i18n import tr
from . import loose_core

PORTA_ALTURA_MM = 700.0
PORTA_ESPESSURA_MM = 18.0
PORTA_ANGULO_MAX_GRAUS = 90.0          # a porta de giro única abre 90° no toque
PORTA_FOLGA_CENTRAL_MM = 6.0           # folga entre as folhas da dupla/deslizante (3 mm de cada lado)
LED_TEMPERATURA_K = 3000
LED_INTENSIDADE_PCT = 100.0


def _selecionar(context, objetos):
    """Deixa só `objetos` selecionados, com o primeiro ativo."""
    for obj in list(context.view_layer.objects.selected):
        if obj is not None:
            obj.select_set(False)
    for objeto in objetos:
        objeto.select_set(True)
    if objetos:
        context.view_layer.objects.active = objetos[0]


def _manter_mundo(objeto, pai):
    """Torna `objeto` filho de `pai` sem sair do lugar."""
    mundo = objeto.matrix_world.copy()
    objeto.parent = pai
    objeto.matrix_parent_inverse = Matrix.Identity(4)
    objeto.matrix_world = mundo


def _inserir_prateleira_led(context, item):
    """Prateleira com LED: a tábua da prateleira simples + perfil, difusor e Area Light sob ela.

    O LED é o do nicho (`armario_v2/led`): a fita fica 30 mm da borda frontal, a alma da canaleta encosta na
    face inferior da tábua e a luz fica 2 mm abaixo do difusor, sem sombra — 1 Area Light por fita.
    """
    from ..armario_v2 import galeria_v2, led as led_mod, nicho as nicho_mod

    largura, _altura, profundidade = (float(v) for v in item['size_mm'])
    cursor = context.scene.cursor.location
    criados = galeria_v2.inserir_peca_avulsa(context, 'prateleira')
    if not criados:
        return []
    tabua = criados[0]
    raiz = bpy.data.objects.new(item['name'], None)
    context.scene.collection.objects.link(raiz)
    raiz.location = cursor.copy()
    _manter_mundo(tabua, raiz)
    # A tábua nasce em X centrado, Y de -profundidade (frente) a 0 (trás), Z de 0 a 18 mm: a fita corre em X,
    # 30 mm da borda frontal, com a alma encostada na face inferior (z = 0) e a boca para baixo.
    comprimento_m = largura * 0.001
    matriz = Matrix.Translation((0.0, (-profundidade + nicho_mod.CANALETA_DISTANCIA_FRENTE_MM) * 0.001, -0.008))
    colecao = bpy.data.collections.new(led_mod.nome_colecao(raiz))
    destino = (raiz.users_collection or (context.scene.collection,))[0]
    destino.children.link(colecao)
    colecao.hide_viewport = False
    colecao.hide_select = True
    perfil = bpy.data.objects.new(
        "Perfil LED 1", led_mod._malha_de_pydata(
            "Perfil LED 1", led_mod._transformar(led_mod._perfil_u(comprimento_m)[0], matriz),
            led_mod._perfil_u(comprimento_m)[1]))
    colecao.objects.link(perfil)
    perfil.parent = raiz
    perfil.matrix_parent_inverse = led_mod._identidade()
    perfil.data.materials.append(led_mod.material_perfil())
    perfil.hide_select = True
    perfil['IS_LED_SYSTEM'] = True
    vertices_d, faces_d = led_mod._caixa_centrada(comprimento_m, nicho_mod.DIFUSOR_LARGURA_MM * 0.001, 0.001)
    difusor = bpy.data.objects.new(
        "Difusor LED 1", led_mod._malha_de_pydata(
            "Difusor LED 1", led_mod._transformar(vertices_d, matriz), faces_d))
    colecao.objects.link(difusor)
    difusor.parent = raiz
    difusor.matrix_parent_inverse = led_mod._identidade()
    difusor.data.materials.append(led_mod.material_difusor(LED_TEMPERATURA_K, LED_INTENSIDADE_PCT))
    difusor.hide_select = True
    difusor['IS_LED_SYSTEM'] = True
    spec = types.SimpleNamespace(led_intensidade=LED_INTENSIDADE_PCT, led_temperatura=LED_TEMPERATURA_K)
    luz = led_mod._criar_luz("Luz LED 1", colecao, raiz, matriz, comprimento_m, spec)
    _selecionar(context, [raiz])
    return [raiz, tabua, perfil, difusor, luz]


def _estampar_porta(folha, raiz, indice, caixa):
    """Grava `btm_armario_parte` na folha: papel PORTA, medidas de corte da caixa — é o que o adaptador
    ARMARIO_V2 do plano de corte lê. Sem o carimbo, a porta solta não entra no orçamento."""
    from ..armario_v2 import build as build_mod

    comprimento, largura = build_mod.medidas_de_corte({'box': caixa})
    parte = folha.btm_armario_parte
    parte.papel = 'PORTA'
    parte.componente = 'POR'
    parte.comprimento_mm = float(comprimento)
    parte.largura_mm = float(largura)
    parte.espessura_mm = PORTA_ESPESSURA_MM
    parte.material = 'CHAPA'
    parte.veio = 'NONE'
    parte.fita_l1 = parte.fita_l2 = parte.fita_w1 = parte.fita_w2 = True
    parte.uid = f"{raiz.name}/PORTA/{indice}"
    parte.origem = ''
    parte.movel = True
    parte.eixo = 'Y'
    parte.ferragem = 'NENHUMA'


def _inserir_porta_armario(context, item):
    """Porta de armário solta: raiz vazia no cursor + folhas de verdade com puxador.

    A folha nasce como malha-caixa (largura × 18 mm × 700 mm) e vira folha (`leaf.make_leaf`) na inserção —
    não no primeiro toque: o modo "Abrir Portas e Gavetas" já a encontra como frente. Giro única gira na
    dobradiça à esquerda; a dupla são duas folhas (esquerda/direita); a deslizante são duas folhas que
    deslizam no trilho, com o curso de `door_core.door_travel`.
    """
    from ..aggregates import leaf as leaf_mod
    from ..armario_v2 import build as build_mod
    from ..openings import door_core

    largura, altura, _prof = (float(v) for v in item['size_mm'])
    cursor = context.scene.cursor.location
    raiz = bpy.data.objects.new(item['name'], None)
    context.scene.collection.objects.link(raiz)
    raiz.location = cursor.copy()
    material = build_mod.materiais(None)['CHAPA']
    deslizante = item['loose_id'] == 'porta_armario_deslizante'
    dupla = item['loose_id'] in ('porta_armario_giro_dupla', 'porta_armario_deslizante')
    if dupla:
        vaos = [(-largura / 2.0, -PORTA_FOLGA_CENTRAL_MM / 2.0),
                (PORTA_FOLGA_CENTRAL_MM / 2.0, largura / 2.0)]
    else:
        vaos = [(-largura / 2.0, largura / 2.0)]
    curso = door_core.door_travel(largura * 0.001, model='porta_correr_2f') if deslizante else 0.0
    criados = [raiz]
    for indice, (x0, x1) in enumerate(vaos):
        nome = f"{item['name']} — Folha {indice + 1}" if dupla else f"{item['name']} — Folha"
        caixa = ((x0, -PORTA_ESPESSURA_MM / 2.0, 0.0), (x1, PORTA_ESPESSURA_MM / 2.0, altura))
        folha = bpy.data.objects.new(nome, build_mod._malha(nome, caixa))
        context.scene.collection.objects.link(folha)
        folha.parent = raiz
        folha.matrix_parent_inverse = Matrix.Identity(4)
        folha.data.materials.append(material)
        _estampar_porta(folha, raiz, indice, caixa)
        # Puxador: barra vertical na face frontal, junto à borda de abertura da folha.
        borda = x1 if (not dupla or indice == 0) else x0
        centro_x = borda - 40.0 if (not dupla or indice == 0) else borda + 40.0
        caixa_puxador = ((centro_x - 6.0, -PORTA_ESPESSURA_MM / 2.0 - 22.0, altura / 2.0 - 60.0),
                         (centro_x + 6.0, -PORTA_ESPESSURA_MM / 2.0 - 10.0, altura / 2.0 + 60.0))
        puxador = bpy.data.objects.new(f"{nome} — Puxador",
                                       build_mod._malha(f"{nome} — Puxador", caixa_puxador))
        context.scene.collection.objects.link(puxador)
        puxador.parent = folha
        puxador.matrix_parent_inverse = Matrix.Identity(4)
        puxador.data.materials.append(build_mod._material("Puxador porta solta", (0.72, 0.73, 0.75, 1.0),
                                                          roughness=0.3, metallic=1.0))
        if deslizante:
            leaf_mod.make_leaf(folha, raiz, 'SLIDE',
                               slide_dir='POS_X' if indice % 2 == 0 else 'NEG_X', travel=curso)
        else:
            leaf_mod.make_leaf(folha, raiz, 'SWING', hinge='LEFT' if indice % 2 == 0 else 'RIGHT',
                               swing_sign='OUT', max_angle=PORTA_ANGULO_MAX_GRAUS)
        folha.btm_aggregate.leaf_index = indice
        criados.extend([folha, puxador])
    _selecionar(context, [raiz])
    return criados


def inserir_peca_solta(context, item):
    """Insere a peça solta `item` (entrada de `loose_core`); devolve [objetos] ou []."""
    from ..armario_v2 import galeria_v2

    grupo = item['group']
    if grupo == 'portas_armario':
        return _inserir_porta_armario(context, item)
    if item.get('led'):
        return _inserir_prateleira_led(context, item)
    return galeria_v2.inserir_peca_avulsa(context, item['loose_id'])


class BTM_OT_LibraryInsertLoose(bpy.types.Operator):
    """Insere uma peça solta da galeria (tampo, perna de mesa, prateleira, porta de armário, componente)"""
    bl_idname = "caffmob.library_insert_loose"
    bl_label = "Inserir peça solta"
    bl_options = {'REGISTER', 'UNDO'}

    peca_id: bpy.props.StringProperty()  # type: ignore

    def execute(self, context):
        item = loose_core.por_id(self.peca_id)
        if item is None:
            self.report({'ERROR'}, tr("Peça solta não encontrada: {}").format(self.peca_id))
            return {'CANCELLED'}
        criados = inserir_peca_solta(context, item)
        if not criados:
            self.report({'ERROR'}, tr("Não foi possível inserir a peça solta"))
            return {'CANCELLED'}
        return {'FINISHED'}


classes = (BTM_OT_LibraryInsertLoose,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
