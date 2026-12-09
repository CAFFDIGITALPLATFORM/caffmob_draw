"""Menu do objeto na viewport (Leonardo, 2026-12-09 11:01 -03, PR 2).

Ao clicar num objeto na viewport 3D, o menu aparece sozinho, sem abrir o painel N e sem rolar: os
campos do objeto selecionado (o painel "Armário em L" para o L; "Medidas do componente" para um
componente) e as ações Mover, Fixar e as demais que hoje só existem no N-panel.

Mecanismo: um diálogo de propriedades (`invoke_props_dialog`, o mesmo dos diálogos de Renderização
e de Luz que o addon já usa) — ele não consome os eventos da viewport, então a órbita e a
navegação 3D continuam funcionando com ele aberto. A abertura automática é ouvida pelo `msgbus`
na chave `(LayerObjects, "active")` (a mesma que abre a seção Selecionado da sidebar) e adiada
por um timer de 0,15 s, para não abrir no meio de uma seleção em rajada; o diálogo só abre quando
o objeto ativo é um armário em L ou um componente, e só uma vez por seleção — fechar com OK/Esc
não reabre até a seleção mudar de objeto. A abertura automática pode ser desligada no próprio
menu (cena, `btm_menu_contexto_auto`); reabrir é pelo botão direito ("Menu do objeto").

O diálogo abre junto ao objeto, não no mouse: antes de abrir, o cursor é movido para o lado do
objeto na tela (`_ancorar_no_objeto`, via `Window.cursor_warp`) e volta ao mouse original logo
depois de abrir — o `invoke_props_dialog` não recebe posição e abre sempre no cursor. Ao fim do
Mover (`place_choose`), o menu reabre na posição nova do objeto (`reabrir_apos_mover`). O popup
aberto não pode ser movido nem reposicionado ao vivo (não há API para isso): durante um
movimento padrão (tecla G, gizmo), o diálogo fica onde abriu — só a abertura e a reabertura
seguem o objeto.

O diálogo desenha os campos do objeto ATIVO no momento do desenho (não um instantâneo da
abertura), então trocar a seleção com ele aberto atualiza o conteúdo; sem objeto válido, mostra o
estado vazio em vez de um contorno que parece móvel. Em `--background` não há janela: o timer não
abre nada e o operador recusa o `invoke`.
"""

import bpy  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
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

    Devolve {'tipo': 'L'|'COMPONENTE', 'titulo': str, 'raiz': obj|None, 'objeto': obj,
    'acoes': [(chave, idname, rotulo, icone), ...]}. Só decide; não desenha nem abre nada, então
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
    caixa.prop(rascunho, 'domain', expand=True, text=tr("Aplicar em"))
    linha = caixa.row(align=True)
    linha.operator('caffmob.menu_textura_dominios', text=tr("Toda a peça")).modo = 'TODA'
    linha.operator('caffmob.menu_textura_dominios', text=tr("Somente a face")).modo = 'FACE'
    caixa.prop(rascunho, 'scope', expand=True, text=tr("Escopo"))
    caixa.operator('caffmob.finish_apply_draft', text=tr("Aplicar textura"), icon='MATERIAL')


class BTM_OT_MenuTexturaEscolher(bpy.types.Operator):
    """Escolhe a textura da aba TEXTURA (prepara o material do rascunho; Aplicar leva ao móvel)"""

    bl_idname = 'caffmob.menu_textura_escolher'
    bl_label = N_("Escolher textura")
    bl_options = {'REGISTER'}

    item_id: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore

    def execute(self, context):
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
        resultado = {}

        def done(path, error, immediate):
            rascunho = bpy.context.window_manager.btm_finish_draft
            if error:
                if immediate:
                    resultado['error'] = error
                elif error.get("code") != "cancelled":
                    _notify(tr("Textura {} não aplicada: {}").format(nome, tr(error.get("message") or "")))
                return
            material, width = material_for(item_id, path)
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


def _desenhar_auto(layout, context):
    """Interruptor da abertura automática (vive na cena; padrão ligado)."""
    cena = getattr(context, 'scene', None)
    if cena is not None:
        layout.prop(cena, 'btm_menu_contexto_auto', text=tr("Mostrar ao clicar num objeto"))


def _retangulo_tela(context, obj):
    """Retângulo do objeto na tela (x0, y0, x1, y1 em coordenadas da região) ou None.

    A raiz do L é um vazio (sem caixa própria): usa as malhas das peças. Sem região, sem objeto
    com malha ou com o objeto atrás da câmera, devolve None.
    """
    regiao = getattr(context, 'region', None)
    rv3d = getattr(context, 'region_data', None)
    if regiao is None or rv3d is None or obj is None:
        return None
    malhas = [obj] if obj.type == 'MESH' else [filho for filho in obj.children_recursive
                                               if filho.type == 'MESH']
    if not malhas:
        return None
    pontos = []
    for malha in malhas:
        for canto in malha.bound_box:
            projetado = view3d_utils.location_3d_to_region_2d(
                regiao, rv3d, malha.matrix_world @ Vector(canto))
            if projetado is None:
                return None
            pontos.append(projetado)
    xs = [p.x for p in pontos]
    ys = [p.y for p in pontos]
    return (min(xs), min(ys), max(xs), max(ys))


def _ponto_ancora(retangulo, largura_regiao, altura_regiao, largura_dialogo=LARGURA_DIALOGO,
                  margem=16.0):
    """Ponto do cursor (coordenadas da região) para o diálogo abrir junto ao objeto.

    O `invoke_props_dialog` abre o diálogo com o cursor no topo e centrado na horizontal: a
    âncora fica à direita do objeto quando o diálogo cabe ali (a borda esquerda dele a `margem`
    da borda direita do objeto), senão à esquerda. O topo do diálogo alinha com o meio do objeto.
    Devolve (x, y, lado). Função pura, para testar sem viewport.
    """
    x0, y0, x1, y1 = retangulo
    centro_x = (x0 + x1) / 2.0
    centro_y = (y0 + y1) / 2.0
    meia_largura = (x1 - x0) / 2.0
    direita = centro_x + meia_largura + margem + largura_dialogo / 2.0
    if direita + largura_dialogo / 2.0 <= largura_regiao:
        x, lado = direita, 'DIREITA'
    else:
        x, lado = centro_x - meia_largura - margem - largura_dialogo / 2.0, 'ESQUERDA'
    x = max(0.0, min(x, float(largura_regiao)))
    y = max(0.0, min(centro_y, float(altura_regiao)))
    return (x, y, lado)


def _ancorar_no_objeto(context, obj):
    """Move o cursor para junto do objeto: o diálogo abre no cursor, não no mouse.

    Sem janela, sem região ou sem projeção (objeto atrás da câmera, `--background`), não faz nada
    e o diálogo abre no mouse, como antes. Quem chama devolve o cursor ao mouse original.
    """
    janela = getattr(context, 'window', None)
    regiao = getattr(context, 'region', None)
    if janela is None or regiao is None:
        return
    retangulo = _retangulo_tela(context, obj)
    if retangulo is None:
        return
    x, y, _lado = _ponto_ancora(retangulo, regiao.width, regiao.height)
    try:
        janela.cursor_warp(int(regiao.x + x), int(regiao.y + y))
    except (AttributeError, RuntimeError, TypeError):
        pass


class BTM_OT_MenuContexto(bpy.types.Operator):
    """Menu do objeto selecionado, na viewport (sem abrir o painel N)"""

    bl_idname = "caffmob.menu_contexto"
    bl_label = "Menu do objeto"
    bl_options = {'REGISTER'}

    aba: bpy.props.EnumProperty(name=N_("Aba"), items=(('ESTRUTURA', N_("Estrutura"),
                                                        N_("Cotas, dimensões, portas e ações")),
                                                       ('TEXTURA', N_("Textura"),
                                                        N_("Grade de texturas e aplicar"))),
                                default='ESTRUTURA')  # type: ignore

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
        # O diálogo abre no cursor: ancora o cursor junto ao objeto e devolve-o ao mouse original
        # logo depois de abrir, para o mouse não saltar na tela do usuário.
        mouse_original = None
        if event is not None:
            try:
                mouse_original = (event.mouse_x, event.mouse_y)
            except (AttributeError, ReferenceError):
                mouse_original = None
        _ancorar_no_objeto(context, obj)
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
            layout.label(text=tr("Selecione um armário em L ou um componente"), icon='INFO')
            _desenhar_auto(layout, context)
            return
        layout.prop(self, 'aba', expand=True)
        if self.aba == 'TEXTURA':
            _desenhar_textura(layout, context)
            return
        layout.label(text=info['titulo'],
                     icon='DRIVER_DISTANCE' if info['tipo'] == 'COMPONENTE' else 'MESH_GRID')
        if info['tipo'] == 'L':
            from ..armario_v2 import panel as panel_mod

            panel_mod.desenhar_campos_l(layout, info['raiz'])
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
    """Reabre o menu na posição atual do objeto, ao fim do Mover (`place_choose`).

    O diálogo fecha quando o usuário clica em Mover; ao confirmar (ou cancelar) o Mover, o menu
    volta — ancorado na posição nova do objeto pelo `_tique_auto`. Sem janela ou com a abertura
    automática desligada, `_tique_auto` não abre nada.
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
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
