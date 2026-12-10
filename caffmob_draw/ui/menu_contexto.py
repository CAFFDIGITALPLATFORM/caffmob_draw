"""Menu do objeto na viewport (Leonardo, 2026-12-09 11:01 -03, PR 2).

Ao clicar num objeto na viewport 3D, o menu aparece sozinho, sem abrir o painel N e sem rolar: os
campos do objeto selecionado (o painel "Armário em L" para o L; "Medidas do componente" para um
componente) e as ações Mover, Fixar e as demais que hoje só existem no N-panel.

Mecanismo: um diálogo de propriedades (`invoke_props_dialog`, o mesmo dos diálogos de Renderização
e de Luz que o addon já usa) — ele não consome os eventos da viewport, então a órbita e a
navegação 3D continuam funcionando com ele aberto. A abertura automática é ouvida pelo `msgbus`
na chave `(LayerObjects, "active")` (a mesma que abre a seção Selecionado da sidebar) e adiada
por um timer de 0,15 s, para não abrir no meio de uma seleção em rajada; o diálogo só abre quando
o objeto ativo é um armário v2 (em L ou reto) ou um componente, e só uma vez por seleção — fechar com OK/Esc
não reabre até a seleção mudar de objeto. A abertura automática pode ser desligada no próprio
menu (cena, `btm_menu_contexto_auto`); reabrir é pelo botão direito ("Menu do objeto").

O diálogo abre sempre no mesmo lugar, no canto superior direito da região (lado do painel N):
antes de abrir, o cursor é movido para esse ponto fixo (`_ancorar_posicao_fixa`, via
`Window.cursor_warp`) e volta ao mouse original logo depois de abrir — o `invoke_props_dialog`
não recebe posição e abre sempre no cursor. A posição não segue o objeto (o truque da PR #91, que
ancorava junto ao objeto, foi retirado a pedido do Leonardo, 2026-12-09 15:24 -03). Ao fim do
Mover (`place_choose`), o menu reabre no mesmo ponto fixo (`reabrir_apos_mover`). O popup aberto
não pode ser movido nem reposicionado ao vivo (não há API para isso): durante um movimento padrão
(tecla G, gizmo), o diálogo fica onde abriu. O menu pode ser minimizado (item 4, 2026-12-09
15:50 -03): minimizado, vira uma barra só com o título e o restaurar; o estado persiste entre
seleções e nas preferências do addon (`menu_minimizado`), então selecionar outro objeto não
reabre grande; tocar na barra minimizada restaura o tamanho normal.

O diálogo desenha os campos do objeto ATIVO no momento do desenho (não um instantâneo da
abertura), então trocar a seleção com ele aberto atualiza o conteúdo; sem objeto válido, mostra o
estado vazio em vez de um contorno que parece móvel. Em `--background` não há janela: o timer não
abre nada e o operador recusa o `invoke`.
"""

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from bpy.app.handlers import persistent  # type: ignore

from ..data.i18n import N_, tr

LARGURA_DIALOGO = 380
ATRASO_AUTO_S = 0.15
# Cota inferior padrão do aéreo (ALTURAS_Z['WALL'] em `galeria_v2`): o Fixar pendura o aéreo na
# altura de projeto, não o derruba no piso.
ALTURA_AEREO_MM = 1500.0

_OWNER = object()
_dialogo_aberto = False
_ultimo_mostrado = ""


def _ativo(context):
    """Objeto ativo da camada, ou None."""
    camada = getattr(context, 'view_layer', None)
    return camada.objects.active if camada is not None else None


def _raiz_l_de(obj):
    """Raiz do armário em L do objeto (a própria raiz ou o dono da peça), ou None."""
    if obj is None:
        return None
    from ..armario_v2 import build as build_mod

    raiz = build_mod.raiz_de(obj)
    if raiz is None:
        return None
    if str(getattr(raiz.btm_armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    return raiz


def conteudo_menu(obj):
    """Conteúdo do menu para o objeto, ou None quando ele não tem menu.

    Devolve {'tipo': 'L'|'ARMARIO'|'IMPORTADO'|'COMPONENTE'|'PECA', 'titulo': str, 'raiz': obj|None,
    'objeto': obj, 'acoes': [(chave, idname, rotulo, icone), ...]}. Só decide; não desenha nem abre nada, então
    é chamável do `poll`, do botão direito e dos testes.
    """
    raiz = _raiz_l_de(obj)
    if raiz is not None:
        return {'tipo': 'L', 'titulo': tr("Armário em L"), 'raiz': raiz, 'objeto': obj,
                'acoes': [('MOVER', 'caffmob.armario_v2_place_choose', tr("Mover"), 'ORIENTATION_VIEW'),
                          ('FIXAR', 'caffmob.menu_contexto_fixar', tr("Fixar no piso/parede"),
                           'SNAP_FACE'),
                          ('ORIGEM', 'caffmob.origem_definir', tr("Definir origem"), 'PIVOT_ACTIVE'),
                          ('EDITOR', 'caffmob.cabinet_editor', tr("Abrir editor de armário"),
                           'MOD_BUILD')]}
    # Armário v2 reto (item 4, 2026-12-09 16:02 -03): gaveteiro, balcão, aéreo, torre, roupeiro —
    # raiz v2 que não é L. Antes caía nos dois filtros e ficava sem menu (só o N-panel mostrava
    # as propriedades dele). As medidas são as do `btm_armario`; sem Medida A/B, sem o slider de
    # portas e sem a origem — esses só valem no L.
    from ..armario_v2 import build as build_mod

    raiz_v2 = build_mod.raiz_de(obj)
    if raiz_v2 is not None:
        acoes = [('MOVER', 'caffmob.armario_v2_place_choose', tr("Mover"), 'ORIENTATION_VIEW'),
                 ('FIXAR', 'caffmob.menu_contexto_fixar', tr("Fixar no piso/parede"), 'SNAP_FACE'),
                 ('EDITOR', 'caffmob.cabinet_editor', tr("Abrir editor de armário"), 'MOD_BUILD')]
        # 126, D1/D2: troca rápida do tipo de porta e diagrama de abertura, quando há folhas.
        from ..aggregates.ops_authored_leaf import folhas_de

        if folhas_de(raiz_v2):
            acoes.append(('PORTA_TIPO', 'caffmob_draw.porta_tipo', tr("Tipo de porta"), 'MODIFIER'))
            acoes.append(('DIAGRAMA', 'caffmob.diagrama_abertura', tr("Diagrama de abertura"),
                          'DRIVER_DISTANCE'))
        return {'tipo': 'ARMARIO', 'titulo': tr("Armário"), 'raiz': raiz_v2, 'objeto': obj,
                'acoes': acoes}
    # Armário importado (126, item 3): raiz com `btm_promob_item` — salvar na Biblioteca,
    # reparar matrizes e trocar o tipo de porta vivem aqui, sem passar pelo painel N.
    if obj is not None and obj.get('btm_promob_item') is not None:
        acoes = [('SALVAR_BIBLIOTECA', 'caffmob.promob_salvar_na_biblioteca',
                  tr("Salvar na Biblioteca"), 'BOOKMARKS'),
                 ('REPARAR', 'caffmob.promob_reparar_matrizes', tr("Reparar matrizes"),
                  'MODIFIER_ON')]
        from ..aggregates.ops_authored_leaf import folhas_de

        if folhas_de(obj):
            acoes.append(('PORTA_TIPO', 'caffmob_draw.porta_tipo', tr("Tipo de porta"), 'MODIFIER'))
            acoes.append(('DIAGRAMA', 'caffmob.diagrama_abertura', tr("Diagrama de abertura"),
                          'DRIVER_DISTANCE'))
        return {'tipo': 'IMPORTADO', 'titulo': tr("Armário importado"), 'raiz': obj,
                'objeto': obj, 'acoes': acoes}
    from ..selection import medidas as medidas_mod

    if medidas_mod._e_componente(obj):
        acoes = [('MOVER', 'caffmob.move_over_toggle', tr("Mover"), 'ORIENTATION_VIEW'),
                 ('FIXAR', 'caffmob.menu_contexto_fixar', tr("Fixar no piso"), 'SNAP_FACE'),
                 ('RETEXTURIZAR', 'caffmob.object_retexture_finish', tr("Retexturizar"),
                  'MATERIAL')]
        # Grudar numa face só aparece quando o componente aceita (o mesmo que o botão direito).
        from ..stick.ops_stick import stickable as stickable_fn

        if stickable_fn(obj):
            acoes.insert(2, ('GRUDAR', 'caffmob.stick_to_face', tr("Grudar numa face"),
                             'SNAP_FACE'))
        # "Aplicar na seleção" não está aqui: já vem no desenho das medidas (`medidas.draw`).
        return {'tipo': 'COMPONENTE', 'titulo': tr("Medidas do componente"), 'raiz': None,
                'objeto': obj, 'acoes': acoes}
    if obj is not None and obj.type == 'MESH':
        parte = getattr(obj, 'btm_armario_parte', None)
        if parte is not None and str(parte.papel or ''):
            # Peça solta do armário (não é raiz em L nem componente): o menu abre só para ela — é
            # por aqui que o botão direito em qualquer peça mostra o veio (item 6, 2026-12-09 15:43 -03).
            return {'tipo': 'PECA', 'titulo': tr("Peça do armário"), 'raiz': None,
                    'objeto': obj, 'acoes': []}
    return None


def deve_mostrar(obj):
    """O objeto tem menu (é o que a abertura automática pergunta)."""
    return conteudo_menu(obj) is not None


# Aba TEXTURA do Menu do objeto (Leonardo, 2026-12-09 12:27 -03): o menu de texturas vive dentro
# da mesma janela, como segunda aba — nada de janela separada para textura. A grade vem do catálogo
# (`texture_library.catalog.search`); escolher a textura prepara o material no rascunho de
# acabamentos (`WindowManager.btm_finish_draft`) e o botão Aplicar é o `finish_apply_draft` de
# sempre, com os domínios e o escopo do rascunho. "Toda a peça" marca os quatro domínios;
# "Somente a face" marca só o Externo (a face aparente).
LIMITE_GRADE_TEXTURAS = 24
_TAMANHO_NOME_TEXTURA = 16


class BTM_PG_MenuTextura(bpy.types.PropertyGroup):
    """Escolha da aba TEXTURA: busca e textura selecionada (o material vai para o rascunho)."""
    busca: bpy.props.StringProperty(name=N_("Buscar textura"), options=set())  # type: ignore
    item_id: bpy.props.StringProperty(name=N_("Textura"), options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore


def _notify(text):
    from . import save_feedback

    save_feedback.show(text)


def _texturas(busca, limite=LIMITE_GRADE_TEXTURAS):
    """Entradas do catálogo de texturas com o nome da busca, no máximo `limite`."""
    from ..texture_library import catalog as catalog_mod

    try:
        entradas = catalog_mod.search(busca or '')
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return []
    return list(entradas)[:limite]


def _nome_curto(entrada):
    """Nome da textura para a célula da grade (a janela tem 380 px)."""
    from ..texture_library import catalog as catalog_mod

    nome = catalog_mod.nome_de(entrada.get('id', '')) or str(entrada.get('name', ''))
    return nome if len(nome) <= _TAMANHO_NOME_TEXTURA else nome[:_TAMANHO_NOME_TEXTURA - 1] + "…"


def _icone_textura(entrada):
    """Ícone da miniatura da textura (0 sem miniatura em cache)."""
    from ..texture_library.ops_finish_drop import _thumb_icon

    try:
        return _thumb_icon(entrada)
    except (KeyError, RuntimeError, TypeError, ValueError):
        return 0


def _desenhar_textura(layout, context):
    """Aba TEXTURA: busca, grade de texturas e aplicar (toda a peça ou só a face)."""
    wm = context.window_manager
    escolha = wm.btm_menu_textura
    rascunho = wm.btm_finish_draft
    caixa = layout.box()
    caixa.label(text=tr("Textura"), icon='TEXTURE')
    caixa.prop(escolha, 'busca', text='', icon='VIEWZOOM')
    grade = caixa.grid_flow(columns=3, even_columns=True, align=True)
    for entrada in _texturas(escolha.busca):
        botao = grade.operator('caffmob.menu_textura_escolher', text=_nome_curto(entrada),
                               icon_value=_icone_textura(entrada))
        botao.item_id = str(entrada.get('id', ''))
    if escolha.item_id:
        from ..texture_library import catalog as catalog_mod

        caixa.label(text=tr("Selecionada: {}").format(catalog_mod.nome_de(escolha.item_id)),
                    icon='CHECKMARK')
    # INTERNO / EXTERNO / PORTAS só aparecem no objeto com estrutura de papéis (armário, balcão ou
    # outro objeto do addon com domínios). Peça solta ou objeto qualquer só tem a peça selecionada,
    # sem domínios (item 5, 2026-12-09 15:54 -03): aplicar na peça inteira, sem papéis.
    alvo = _ativo(context)
    from ..customize import finish

    dono = finish.owner_of(alvo) if alvo is not None else None
    if dono is not None and finish.tem_estrutura_papeis(dono):
        caixa.prop(rascunho, 'domain', expand=True, text=tr("Aplicar em"))
        linha = caixa.row(align=True)
        linha.operator('caffmob.menu_textura_dominios', text=tr("Toda a peça")).modo = 'TODA'
        linha.operator('caffmob.menu_textura_dominios', text=tr("Somente a face")).modo = 'FACE'
        caixa.prop(rascunho, 'scope', expand=True, text=tr("Escopo"))
        caixa.operator_context = 'INVOKE_DEFAULT'
        caixa.operator('caffmob.finish_apply_draft', text=tr("Aplicar textura"), icon='MATERIAL')
        caixa.operator_context = 'EXEC_DEFAULT'
    else:
        caixa.label(text=tr("Peça selecionada"), icon='MESH_CUBE')
        linha = caixa.row()
        linha.enabled = rascunho.material is not None
        linha.operator_context = 'INVOKE_DEFAULT'
        botao = linha.operator('caffmob.finish_apply', text=tr("Aplicar na peça selecionada"),
                               icon='MATERIAL')
        botao.domains = {'EXTERNAL'}
        botao.scope = 'PART'
        botao.material = rascunho.material.name if rascunho.material is not None else ''
        botao.object_name = alvo.name if alvo is not None else ''
        linha.operator_context = 'EXEC_DEFAULT'


class BTM_OT_MenuTexturaEscolher(bpy.types.Operator):
    """Escolhe a textura da aba TEXTURA (prepara o material do rascunho; Aplicar leva ao móvel)"""

    bl_idname = 'caffmob.menu_textura_escolher'
    bl_label = N_("Escolher textura")
    bl_options = {'REGISTER'}

    item_id: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore

    def execute(self, context):
        from ..object_library import retexture
        from ..texture_library import catalog as catalog_mod
        from ..texture_library.ops_finish_drop import fetch, material_for

        wm = context.window_manager
        escolha = wm.btm_menu_textura
        escolha.item_id = self.item_id
        if catalog_mod.item(self.item_id) is None:
            self.report({'WARNING'}, tr("Textura fora do catálogo"))
            return {'CANCELLED'}
        item_id = self.item_id
        nome = catalog_mod.nome_de(item_id)
        # A projeção é a do alvo (16:22): sem ela o material nascia em caixa e a textura ignorava o UV.
        alvo = context.active_object
        projecao = retexture.projection_for(alvo) if alvo is not None else None
        resultado = {}

        def done(path, error, immediate):
            rascunho = bpy.context.window_manager.btm_finish_draft
            if error:
                if immediate:
                    resultado['error'] = error
                elif error.get("code") != "cancelled":
                    _notify(tr("Textura {} não aplicada: {}").format(nome, tr(error.get("message") or "")))
                return
            material, width = material_for(item_id, path, projection=projecao)
            rascunho.material = material
            rascunho.scale_mm = width
            if not rascunho.domain:
                from ..customize import finish_core as fc

                rascunho.domain = {fc.INTERNAL, fc.EXTERNAL, fc.FRONTS, fc.EDGE}
            if immediate:
                resultado['done'] = True
                return
            _notify(tr("Textura {} pronta: clique em Aplicar textura").format(nome))

        fetch(item_id, done)
        if 'error' in resultado:
            self.report({'WARNING'}, tr(resultado['error'].get("message") or ""))
            return {'CANCELLED'}
        if 'done' in resultado:
            self.report({'INFO'}, tr("Textura {} pronta para aplicar").format(nome))
            return {'FINISHED'}
        self.report({'INFO'}, tr("Baixando {}… a textura entra quando o download terminar").format(nome))
        return {'FINISHED'}


class BTM_OT_MenuTexturaDominios(bpy.types.Operator):
    """Atalho dos domínios da aba TEXTURA: toda a peça ou somente a face externa"""

    bl_idname = 'caffmob.menu_textura_dominios'
    bl_label = N_("Domínios da textura")
    bl_options = {'REGISTER'}

    modo: bpy.props.EnumProperty(items=(('TODA', N_("Toda a peça"), N_("Todos os domínios")),
                                        ('FACE', N_("Somente a face"), N_("Só a face aparente (Externo)"))),
                                 default='TODA')  # type: ignore

    def execute(self, context):
        from ..customize import finish_core as fc

        rascunho = context.window_manager.btm_finish_draft
        if self.modo == 'FACE':
            rascunho.domain = {fc.EXTERNAL}
        else:
            rascunho.domain = {fc.INTERNAL, fc.EXTERNAL, fc.FRONTS, fc.EDGE}
        return {'FINISHED'}


def _pecas_do_veio(info):
    """Peças que a aba VEIO controla: as do L, as do armário, as do dono do componente, ou a peça sozinha."""
    if info is None:
        return []
    if info['tipo'] == 'PECA':
        return [info['objeto']]
    from ..customize import finish

    dono = info['raiz'] if info['tipo'] in ('L', 'ARMARIO') else finish.owner_of(info['objeto'])
    if dono is None:
        return [info['objeto']]
    pecas = finish.pieces_of(dono)
    return pecas if pecas else [info['objeto']]


def _rotulo_veio(veio):
    """Rótulo do veio na grafia do armário v2 ('VERTICAL' | 'HORIZONTAL' | 'NONE')."""
    return {'VERTICAL': tr("Vertical"), 'HORIZONTAL': tr("Horizontal"), 'V': tr("Vertical"),
            'H': tr("Horizontal"), 'NONE': tr("Sem veio")}.get(str(veio or 'NONE').upper(),
                                                              tr("Sem veio"))


def _desenhar_veio(layout, context):
    """Aba VEIO: o veio de cada peça do objeto e os controles da peça ativa (item 6).

    O botão direito em qualquer peça cai aqui (o tipo 'PECA' do `conteudo_menu`); girar é por peça,
    e os três botões de baixo definem o veio da peça ativa — com a trava de confirmação da Seção 1
    (o `invoke` dos operadores pergunta antes de aplicar).
    """
    from ..texture_library import ops_grain as ops_grain_mod

    obj = _ativo(context)
    info = conteudo_menu(obj)
    pecas = _pecas_do_veio(info)
    caixa = layout.box()
    caixa.label(text=tr("Veio da textura"), icon='DRIVER_ROTATION')
    if not pecas:
        caixa.label(text=tr("Nenhuma peça com veio aqui"), icon='INFO')
        return
    for peca in pecas:
        papel = ops_grain_mod._papel(peca)
        veio = ops_grain_mod._veio_atual(peca)
        linha = caixa.row(align=True)
        texto = peca.name
        if papel:
            texto += " ({})".format(papel)
        linha.label(text="{}: {}".format(texto, _rotulo_veio(veio)))
        sub = linha.row(align=True)
        sub.enabled = veio != 'NONE'
        sub.operator_context = 'INVOKE_DEFAULT'
        girar = sub.operator('caffmob.veio_girar', text=tr("Girar 90°"), icon='DRIVER_ROTATION')
        girar.object_name = peca.name
        girar.scope = 'PECA'
        sub.operator_context = 'EXEC_DEFAULT'
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is not None and hasattr(parte, 'grain_angle'):
        caixa.prop(parte, 'grain_angle', text=tr("Veio (graus)"))
    linha = caixa.row(align=True)
    linha.operator_context = 'INVOKE_DEFAULT'
    for veio, rotulo in (('VERTICAL', tr("Vertical")), ('HORIZONTAL', tr("Horizontal")),
                         ('NONE', tr("Sem veio"))):
        botao = linha.operator('caffmob.veio_definir', text=rotulo)
        botao.veio = veio
        botao.object_name = obj.name if obj is not None else ''
        botao.scope = 'PECA'
    linha.operator_context = 'EXEC_DEFAULT'


def _desenhar_campos_armario(layout, raiz):
    """Campos do armário v2 reto (gaveteiro, balcão, aéreo, torre): medidas e cotas do `btm_armario`.

    O mesmo que a sidebar desenha para o armário reto (`panel._estrutura`, caixa "Dimensões do
    armário"): largura/altura/profundidade e afastamento/cotas. Sem Medida A/B, sem diagrama do L
    e sem o slider de portas — esses só valem no L.
    """
    armario = raiz.btm_armario
    caixa = layout.box()
    caixa.label(text=tr("Cotas"), icon='DRIVER_DISTANCE')
    coluna = caixa.column(align=True)
    coluna.prop(armario, "afastamento_mm", text=tr("Afastamento"))
    coluna.prop(armario, "cota_inferior_mm", text=tr("Cota inferior"))
    coluna.prop(armario, "cota_superior_mm", text=tr("Cota superior"))
    caixa = layout.box()
    caixa.label(text=tr("Dimensões"), icon='MESH_GRID')
    coluna = caixa.column(align=True)
    coluna.prop(armario, "largura", text=tr("Largura"))
    coluna.prop(armario, "altura", text=tr("Altura"))
    coluna.prop(armario, "profundidade", text=tr("Profundidade"))


def _min_z_mundo(obj):
    """Menor Z mundial da caixa do objeto (malha ou filhos), ou None sem geometria."""
    pontos = []
    if obj.type == 'MESH':
        pontos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    elif obj.type == 'EMPTY':
        for filho in obj.children_recursive:
            if filho.type == 'MESH':
                pontos += [filho.matrix_world @ Vector(canto) for canto in filho.bound_box]
    if not pontos:
        return None
    return min(ponto.z for ponto in pontos)


def _fixar_componente_no_piso(obj):
    """Desce o componente até a base da caixa tocar o piso (z = 0); devolve False sem geometria."""
    min_z = _min_z_mundo(obj)
    if min_z is None:
        return False
    if abs(min_z) < 0.001:
        return True
    obj.matrix_world = Matrix.Translation((0.0, 0.0, -min_z)) @ obj.matrix_world
    return True


def _desenhar_importado(layout, info):
    """126: armário importado — item, medidas e folhas (sem `btm_armario`)."""
    from ..object_library import item_io

    obj = info['objeto']
    layout.label(text=tr("Item: {}").format(obj.get('btm_promob_item') or ''), icon='MESH_CUBE')
    lo, hi = item_io.world_box([obj] + list(obj.children_recursive))
    layout.label(text=tr("{} × {} × {} mm").format(
        round((hi[0] - lo[0]) * 1000.0, 1), round((hi[1] - lo[1]) * 1000.0, 1),
        round((hi[2] - lo[2]) * 1000.0, 1)), icon='DRIVER_DISTANCE')
    from ..aggregates.ops_authored_leaf import folhas_de

    folhas = folhas_de(obj)
    if folhas:
        layout.label(text=tr("{} porta(s)").format(len(folhas)), icon='MODIFIER')


def _desenhar_auto(layout, context):
    """Interruptor da abertura automática (vive na cena; padrão ligado)."""
    cena = getattr(context, 'scene', None)
    if cena is not None:
        layout.prop(cena, 'btm_menu_contexto_auto', text=tr("Mostrar ao clicar num objeto"))


def _ponto_fixo(largura_regiao, altura_regiao, largura_dialogo=LARGURA_DIALOGO, margem=16.0):
    """Ponto do cursor (coordenadas da região) para o diálogo abrir sempre no mesmo lugar.

    O `invoke_props_dialog` abre o diálogo com o cursor no topo e centrado na horizontal: a âncora
    fica no canto superior direito da região, lado do painel N — o centro do diálogo a `margem` da
    borda direita e o topo a `margem` do topo da região. Não depende do objeto: todo objeto abre o
    menu no mesmo ponto. Função pura, para testar sem viewport.
    """
    x = float(largura_regiao) - largura_dialogo / 2.0 - margem
    y = float(altura_regiao) - margem
    x = max(0.0, min(x, float(largura_regiao)))
    y = max(0.0, min(y, float(altura_regiao)))
    return (x, y)


def _ancorar_posicao_fixa(context):
    """Move o cursor para o ponto fixo do menu: o diálogo abre no cursor, não no mouse.

    Sem janela ou sem região (`--background`), não faz nada e o diálogo abre no mouse, como antes.
    Quem chama devolve o cursor ao mouse original.
    """
    janela = getattr(context, 'window', None)
    regiao = getattr(context, 'region', None)
    if janela is None or regiao is None:
        return
    x, y = _ponto_fixo(regiao.width, regiao.height)
    try:
        janela.cursor_warp(int(regiao.x + x), int(regiao.y + y))
    except (AttributeError, RuntimeError, TypeError):
        pass


def _prefs_menu(context):
    """Preferências do addon (None sem o addon habilitado — nos testes, por exemplo)."""
    try:
        addon = context.preferences.addons.get('caffmob_draw')
    except (AttributeError, RuntimeError):
        return None
    return getattr(addon, 'preferences', None) if addon is not None else None


def _ler_minimizado(context):
    """Estado minimizado do menu: a preferência do addon quando existe, senão o da cena (sessão)."""
    prefs = _prefs_menu(context)
    if prefs is not None and hasattr(prefs, 'menu_minimizado'):
        return bool(prefs.menu_minimizado)
    cena = getattr(context, 'scene', None)
    return bool(getattr(cena, 'btm_menu_minimizado', False)) if cena is not None else False


def _gravar_minimizado(context, valor):
    """Grava o estado minimizado na preferência do addon e na cena (sessão)."""
    prefs = _prefs_menu(context)
    if prefs is not None and hasattr(prefs, 'menu_minimizado'):
        try:
            prefs.menu_minimizado = bool(valor)
        except (AttributeError, RuntimeError, TypeError):
            pass
    cena = getattr(context, 'scene', None)
    if cena is not None and hasattr(cena, 'btm_menu_minimizado'):
        try:
            cena.btm_menu_minimizado = bool(valor)
        except (AttributeError, RuntimeError, TypeError):
            pass


def _minimizado_changed(self, context):
    """Trocar o minimizado no diálogo grava a preferência: a próxima seleção já abre minimizada."""
    _gravar_minimizado(context, bool(self.minimizado))


class BTM_OT_MenuContexto(bpy.types.Operator):
    """Menu do objeto selecionado, na viewport (sem abrir o painel N)"""

    bl_idname = "caffmob.menu_contexto"
    bl_label = "Menu do objeto"
    bl_options = {'REGISTER'}

    aba: bpy.props.EnumProperty(name=N_("Aba"), items=(('ESTRUTURA', N_("Estrutura"),
                                                        N_("Cotas, dimensões, portas e ações")),
                                                       ('TEXTURA', N_("Textura"),
                                                        N_("Grade de texturas e aplicar")),
                                                       ('VEIO', N_("Veio"),
                                                        N_("Veio da textura de cada peça"))),
                                default='ESTRUTURA')  # type: ignore
    minimizado: bpy.props.BoolProperty(name=N_("Minimizado"), default=False,
                                      description=N_("Menu minimizado: só a barra, que restaura ao tocar"),
                                      update=_minimizado_changed)  # type: ignore

    @classmethod
    def poll(cls, context):
        return conteudo_menu(_ativo(context)) is not None

    def invoke(self, context, event):
        global _dialogo_aberto, _ultimo_mostrado
        if context.window is None:
            return {'CANCELLED'}
        _dialogo_aberto = True
        obj = _ativo(context)
        _ultimo_mostrado = obj.name if obj is not None else ""
        # O estado minimizado persiste entre seleções: cada abertura nova já nasce minimizada.
        self.minimizado = _ler_minimizado(context)
        # O diálogo abre no cursor: ancora o cursor no ponto fixo (canto superior direito) e
        # devolve-o ao mouse original logo depois de abrir, para o mouse não saltar na tela.
        mouse_original = None
        if event is not None:
            try:
                mouse_original = (event.mouse_x, event.mouse_y)
            except (AttributeError, ReferenceError):
                mouse_original = None
        _ancorar_posicao_fixa(context)
        try:
            return context.window_manager.invoke_props_dialog(self, width=LARGURA_DIALOGO)
        finally:
            if mouse_original is not None and context.window is not None:
                try:
                    context.window.cursor_warp(*mouse_original)
                except (AttributeError, RuntimeError, TypeError):
                    pass

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        obj = _ativo(context)
        info = conteudo_menu(obj)
        if info is None:
            layout.label(text=tr("Selecione um armário ou um componente"), icon='INFO')
            _desenhar_auto(layout, context)
            return
        if self.minimizado:
            # Barra minimizada: tocar nela restaura o tamanho normal (item 4, 2026-12-09 15:50 -03).
            layout.prop(self, 'minimizado',
                        text=tr("Menu do objeto — minimizado (tocar para restaurar)"),
                        icon='COLLAPSEMENU', toggle=True)
            return
        cabecalho = layout.row(align=True)
        cabecalho.alignment = 'RIGHT'
        cabecalho.prop(self, 'minimizado', text=tr("Minimizar"), icon='COLLAPSEMENU', toggle=True)
        layout.prop(self, 'aba', expand=True)
        if self.aba == 'TEXTURA':
            _desenhar_textura(layout, context)
            return
        if self.aba == 'VEIO':
            _desenhar_veio(layout, context)
            return
        layout.label(text=info['titulo'],
                     icon='DRIVER_DISTANCE' if info['tipo'] == 'COMPONENTE' else 'MESH_GRID')
        if info['tipo'] == 'L':
            from ..armario_v2 import panel as panel_mod

            panel_mod.desenhar_campos_l(layout, info['raiz'])
        elif info['tipo'] == 'ARMARIO':
            _desenhar_campos_armario(layout, info['raiz'])
        elif info['tipo'] == 'IMPORTADO':
            _desenhar_importado(layout, info)
        elif info['tipo'] == 'PECA':
            parte = getattr(info['objeto'], 'btm_armario_parte', None)
            papel = str(getattr(parte, 'papel', '') or '') if parte is not None else ''
            layout.label(text=tr("Peça: {} ({})").format(info['objeto'].name,
                                                         papel or tr("sem papel")),
                         icon='MESH_CUBE')
        else:
            cena = getattr(context, 'scene', None)
            if cena is not None and not getattr(cena, 'btm_component_select', False):
                layout.label(text=tr("Seleção por componente desligada"), icon='INFO')
                layout.prop(cena, 'btm_component_select', text=tr("Seleção por componente"))
            from ..selection import medidas as medidas_mod

            medidas_mod.draw(layout, context)
        caixa = layout.box()
        caixa.label(text=tr("Ações"), icon='TOOL_SETTINGS')
        for _chave, idname, rotulo, icone in info['acoes']:
            caixa.operator(idname, text=rotulo, icon=icone)
        _desenhar_auto(layout, context)

    def execute(self, context):
        global _dialogo_aberto, _ultimo_mostrado
        _dialogo_aberto = False
        _ultimo_mostrado = ""
        return {'FINISHED'}

    def cancel(self, context):
        global _dialogo_aberto, _ultimo_mostrado
        _dialogo_aberto = False
        _ultimo_mostrado = ""


class BTM_OT_MenuContextoFixar(bpy.types.Operator):
    """Fixa o objeto no piso (e na parede, para o armário em L)"""

    bl_idname = "caffmob.menu_contexto_fixar"
    bl_label = "Fixar no piso/parede"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return conteudo_menu(_ativo(context)) is not None

    def execute(self, context):
        info = conteudo_menu(_ativo(context))
        if info is None:
            return {'CANCELLED'}
        if info['tipo'] == 'L':
            raiz = info['raiz']
            grupo = raiz.caff_l_cabinet
            tipo = str(getattr(raiz.btm_cabinet, 'cabinet_type', 'BASE') or 'BASE').upper()
            # O aéreo não desce para o piso: pendura na altura de projeto e só encosta na parede.
            if tipo == 'WALL':
                grupo.cota_inferior = ALTURA_AEREO_MM
                grupo.afastamento_parede = 0.0
                self.report({'INFO'}, tr("Aéreo fixado na parede (altura 1500 mm)"))
            else:
                grupo.cota_inferior = 0.0
                grupo.afastamento_parede = 0.0
                self.report({'INFO'}, tr("Armário em L fixado no piso e na parede"))
            return {'FINISHED'}
        if info['tipo'] == 'ARMARIO':
            # Armário reto: as mesmas cotas, direto no `btm_armario` (o grupo do L delega para cá).
            raiz = info['raiz']
            armario = raiz.btm_armario
            tipo = str(getattr(raiz.btm_cabinet, 'cabinet_type', 'BASE') or 'BASE').upper()
            if tipo == 'WALL':
                armario.cota_inferior_mm = ALTURA_AEREO_MM
                armario.afastamento_mm = 0.0
                self.report({'INFO'}, tr("Aéreo fixado na parede (altura 1500 mm)"))
            else:
                armario.cota_inferior_mm = 0.0
                armario.afastamento_mm = 0.0
                self.report({'INFO'}, tr("Armário fixado no piso e na parede"))
            return {'FINISHED'}
        if _fixar_componente_no_piso(info['objeto']):
            self.report({'INFO'}, tr("Componente fixado no piso"))
            return {'FINISHED'}
        self.report({'WARNING'}, tr("Não consegui fixar este componente no piso"))
        return {'CANCELLED'}


def on_active_changed(*_args):
    """O ativo mudou: agenda a abertura (o `msgbus` não pode abrir o diálogo direto)."""
    try:
        bpy.app.timers.register(_tique_auto, first_interval=ATRASO_AUTO_S)
    except (ValueError, RuntimeError, TypeError):
        pass


def _tique_auto():
    """Abre o menu quando a seleção nova é um L ou um componente; senão, não faz nada."""
    context = bpy.context
    if _dialogo_aberto:
        return None
    if context.window is None:
        return None
    cena = getattr(context, 'scene', None)
    if cena is not None and not getattr(cena, 'btm_menu_contexto_auto', True):
        return None
    obj = _ativo(context)
    if obj is None or obj.name == _ultimo_mostrado:
        return None
    if conteudo_menu(obj) is None:
        return None
    try:
        bpy.ops.caffmob.menu_contexto('INVOKE_DEFAULT')
    except (RuntimeError, AttributeError, TypeError):
        return None
    return None


def reabrir_apos_mover():
    """Reabre o menu no ponto fixo, ao fim do Mover (`place_choose`).

    O diálogo fecha quando o usuário clica em Mover; ao confirmar (ou cancelar) o Mover, o menu
    volta — no mesmo ponto fixo, pelo `_tique_auto`. Sem janela ou com a abertura automática
    desligada, `_tique_auto` não abre nada.
    """
    global _ultimo_mostrado
    _ultimo_mostrado = ""
    on_active_changed()


classes = (BTM_PG_MenuTextura, BTM_OT_MenuContexto, BTM_OT_MenuContextoFixar, BTM_OT_MenuTexturaEscolher,
           BTM_OT_MenuTexturaDominios)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if not hasattr(bpy.types.WindowManager, 'btm_menu_textura'):
        bpy.types.WindowManager.btm_menu_textura = bpy.props.PointerProperty(type=BTM_PG_MenuTextura)  # type: ignore
    if not hasattr(bpy.types.Scene, 'btm_menu_contexto_auto'):
        bpy.types.Scene.btm_menu_contexto_auto = bpy.props.BoolProperty(  # type: ignore
            name=tr("Mostrar menu ao clicar num objeto"), default=True,
            description=tr("Abrir sozinho o menu do objeto ao clicar nele na viewport"))
    if not hasattr(bpy.types.Scene, 'btm_menu_minimizado'):
        bpy.types.Scene.btm_menu_minimizado = bpy.props.BoolProperty(  # type: ignore
            name=tr("Menu do objeto minimizado"), default=False,
            description=tr("O menu do objeto fica minimizado ao selecionar um objeto"))
    bpy.msgbus.clear_by_owner(_OWNER)
    bpy.msgbus.subscribe_rna(key=(bpy.types.LayerObjects, "active"), owner=_OWNER, args=(),
                             notify=on_active_changed)
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)


@persistent
def _on_load_post(*_args):
    """A assinatura some quando outro arquivo é aberto; refaz no `load_post` (como a sidebar)."""
    bpy.msgbus.clear_by_owner(_OWNER)
    bpy.msgbus.subscribe_rna(key=(bpy.types.LayerObjects, "active"), owner=_OWNER, args=(),
                             notify=on_active_changed)


def unregister():
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
    bpy.msgbus.clear_by_owner(_OWNER)
    if hasattr(bpy.types.WindowManager, 'btm_menu_textura'):
        delattr(bpy.types.WindowManager, 'btm_menu_textura')
    if hasattr(bpy.types.Scene, 'btm_menu_contexto_auto'):
        delattr(bpy.types.Scene, 'btm_menu_contexto_auto')
    if hasattr(bpy.types.Scene, 'btm_menu_minimizado'):
        delattr(bpy.types.Scene, 'btm_menu_minimizado')
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
