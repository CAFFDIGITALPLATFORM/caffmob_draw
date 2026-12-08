"""Cotas do componente selecionado (feature 011): caixa e medidas da extremidade inteira.

A seleção por componente promove o clique ao vazio pai; este overlay desenha na viewport a caixa envolvente do
conjunto (o vazio e todas as peças filhas) e as três medidas em milímetros: comprimento (X), altura (Z) e
profundidade (Y). Só desenha com o interruptor ligado e com um vazio pai ativo, então não interfere no resto.

No vão de porta ou janela, o contorno é por peça (folha, marco, ferragens) em vez da caixa única — e o vão sob o
cursor já ganha o contorno antes do clique, pelo hover (MOUSEMOVE, sem modal persistente).
"""

import blf  # type: ignore
import bpy  # type: ignore
import gpu  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from gpu_extras.batch import batch_for_shader  # type: ignore
from mathutils import Vector  # type: ignore

from ..data.i18n import tr

_handles = [None, None]
_CHAVE_REGISTRO = 'caffmob_component_overlay'       # chave do registro fora do módulo (sobrevive ao reload)

COR = (0.20, 0.62, 0.86, 0.95)
# Cor de foco do vão sob o cursor: a mesma do seletor de sobreposição (`overlap_select.FOCUS_COLOR`) — laranja para
# o que está sob o mouse, azul (`COR`) para o que está selecionado. Sem paleta nova.
COR_HOVER = (1.0, 0.72, 0.1, 1.0)
TEXTO = (1.0, 1.0, 1.0, 1.0)
# Ordem dos cantos: x em (lo, hi) por fora, depois y e z.
ARESTAS = ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7))
# Ordem dos cantos de `Object.bound_box` (diferente da de `cantos_da_caixa`): o contorno por peça usa esta.
ARESTAS_CAIXA = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))

_hover = [None]          # nome da raiz do vão sob o cursor (nome, não o objeto: o undo invalida referências)
_destaque_forcado = [None]  # nome da raiz do vão a destacar durante um modal (arraste de porta), mesmo com o interruptor desligado
_hover_keymaps = []      # [(keymap, item)] do MOUSEMOVE do hover


def alvo(context):
    """Vazio pai ativo com peças filhas, quando a seleção por componente está ligada; None fora disso."""
    cena = getattr(context, 'scene', None)
    if cena is None or not getattr(cena, 'btm_component_select', False):
        return None
    camada = getattr(context, 'view_layer', None)
    obj = camada.objects.active if camada is not None else None
    if obj is None or getattr(obj, 'type', '') != 'EMPTY':
        return None
    try:
        return obj if any(f.type == 'MESH' for f in obj.children_recursive) else None
    except (ReferenceError, AttributeError):
        return None


def caixa(obj):
    """(lo, hi) da caixa envolvente das peças filhas no referencial do vazio pai (o do móvel).

    O móvel pode estar girado no mundo (90 graus é comum na marcenaria); medir no referencial dele é o que dá
    largura x profundidade x altura de projeto em vez de números trocados pela rotação.
    """
    try:
        inversa = obj.matrix_world.inverted()
    except (ValueError, ReferenceError):
        return None
    pontos = []
    for filho in obj.children_recursive:
        if filho.type != 'MESH':
            continue
        matriz = inversa @ filho.matrix_world
        pontos += [matriz @ Vector(canto) for canto in filho.bound_box]
    if not pontos:
        return None
    lo = Vector((min(p[0] for p in pontos), min(p[1] for p in pontos), min(p[2] for p in pontos)))
    hi = Vector((max(p[0] for p in pontos), max(p[1] for p in pontos), max(p[2] for p in pontos)))
    return lo, hi


def medidas_mm(lo, hi, escala=None):
    """(comprimento, profundidade, altura) em milímetros, arredondados.

    BUG-20261204-TEXTO: `caixa` devolve a caixa no referencial do objeto **sem** a escala dele — é o que o desenho
    precisa, porque depois multiplica pela matriz de mundo. O texto, porém, usava essa medida crua e mostrava o
    tamanho de antes de redimensionar, enquanto a barra lateral já mostrava o novo. `escala` (o `obj.scale`) entra
    no cálculo para o número ser o do mundo.
    """
    fator = (1.0, 1.0, 1.0) if escala is None else tuple(abs(float(valor)) for valor in escala)
    return (round((hi.x - lo.x) * fator[0] * 1000.0), round((hi.y - lo.y) * fator[1] * 1000.0),
            round((hi.z - lo.z) * fator[2] * 1000.0))


def _visivel(obj):
    """Peça visível na viewport (o `visible_get` precisa da camada de vista; sem ela, vale o olho do outliner)."""
    visivel = getattr(obj, 'visible_get', None)
    if callable(visivel):
        try:
            return bool(visivel())
        except (ReferenceError, RuntimeError, TypeError):
            pass
    return not bool(getattr(obj, 'hide_viewport', False))


def _raiz_do_vao(obj):
    """Raiz da abertura de `obj` (folha, marco, cortador, símbolo...), ou None fora de um vão.

    Reutiliza a resolução do Pacote A (`component_root`): o cortador sobe para a abertura dona via `btm_opening`
    e o símbolo sobe pela hierarquia até a caixa; parede, módulo e objeto solto não são vão.
    """
    if obj is None:
        return None
    from . import component
    try:
        raiz = component.component_root(obj)
    except (AttributeError, ReferenceError, TypeError):
        return None
    return raiz if raiz is not None and component.is_opening_root(raiz) else None


def pecas_do_vao(raiz):
    """Peças visíveis do vão, para o contorno por peça: as malhas filhas da abertura.

    O cortador fica de fora (`component.partes` já o exclui — ele é invisível na cena) e a anotação 2D também (o
    símbolo de giro é uma malha vazia com Geometry Nodes e a caixa dela não diz nada).
    """
    if raiz is None:
        return []
    from . import component
    if not component.is_opening_root(raiz):
        return []
    try:
        partes = component.partes(raiz)
    except (AttributeError, ReferenceError, TypeError):
        return []
    return [obj for obj in partes
            if getattr(obj, 'type', None) == 'MESH' and not obj.get('IS_2D_ANNOTATION') and _visivel(obj)]


def conjunto_para_destacar(obj):
    """Peças a destacar quando `obj` é uma peça do vão; [] fora dele (parede, módulo, objeto solto)."""
    return pecas_do_vao(_raiz_do_vao(obj))


def _folha_ativa(contexto):
    """Folha de porta de armário do objeto ativo, ou `None` (a dobradiça resolve para a folha dona)."""
    camada = getattr(contexto, 'view_layer', None)
    try:
        obj = camada.objects.active if camada is not None else None
    except (AttributeError, ReferenceError):
        return None
    if obj is None:
        return None
    try:
        from ..armario_v2 import direcao as direcao_mod
        return direcao_mod.folha_da_porta(obj)
    except (AttributeError, ImportError, ReferenceError, TypeError):
        return None


def arco_da_porta(folha):
    """Arco de abertura da porta de armário (044), em coordenadas de mundo, ou `None` sem folha.

    {'dobradica': ponto do pivô, 'arco': [pontos da ponta fechada até a aberta], 'aberta': ponta da folha
    aberta}. A caixa da folha é lida no referencial do armário (o móvel pode estar girado) e o arco sai de
    `armario_v2.direcao.arco_de_abertura`, então aponta para o lado do giro: para fora do armário no `FORA` e
    para dentro no `DENTRO`.
    """
    if folha is None:
        return None
    try:
        from ..armario_v2 import build as build_mod
        from ..armario_v2 import direcao as direcao_mod
        raiz = build_mod.raiz_de(folha)
        if raiz is None:
            return None
        lado = direcao_mod.lado_da_folha(raiz, folha)
        if lado is None:
            return None
        sentido = str(getattr(getattr(raiz, 'btm_armario', None), 'porta_sentido', 'FORA') or 'FORA')
        inversa = raiz.matrix_world.inverted()
        pontos = [inversa @ folha.matrix_world @ Vector(canto) for canto in folha.bound_box]
        lo = tuple(min(p[i] for p in pontos) * 1000.0 for i in range(3))
        hi = tuple(max(p[i] for p in pontos) * 1000.0 for i in range(3))
        # A traseira (ilha dupla-face, Y ≈ 0) espelha o sentido da frente: o arco aponta para fora do lado dela.
        # A porta lateral do L não espelha (o plano dela é YZ, não XY) e o arco dela precisa do lado do canto.
        armario = getattr(raiz, 'btm_armario', None)
        eh_lateral_l = (str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() == 'L'
                        and direcao_mod.eh_porta_lateral_l((lo, hi)))
        espelhado = (str(getattr(armario, 'corner_side', 'ESQ') or 'ESQ').upper() == 'DIR'
                     if eh_lateral_l else False)
        if not eh_lateral_l:
            sentido = direcao_mod.sentido_efetivo(lo[1], sentido)
        arco = direcao_mod.arco_de_abertura((lo, hi), lado, sentido, espelhado=espelhado)
        if arco is None:
            return None
        matriz = raiz.matrix_world

        def para_mundo(ponto):
            return matriz @ Vector((ponto[0] * 0.001, ponto[1] * 0.001, ponto[2] * 0.001))

        return {'dobradica': para_mundo(arco['dobradica']),
                'arco': [para_mundo(ponto) for ponto in arco['pontos']],
                'aberta': para_mundo(arco['aberta'])}
    except (AttributeError, ReferenceError, TypeError, ValueError):
        return None


def _arestas_das_pecas(pecas):
    """Segmentos (pares de cantos em mundo) do contorno de cada peça, para um só batch de linhas."""
    segmentos = []
    for peca in pecas:
        try:
            cantos = [peca.matrix_world @ Vector(canto) for canto in peca.bound_box]
        except (AttributeError, ReferenceError, TypeError, ValueError):
            continue
        if len({(round(c.x, 6), round(c.y, 6), round(c.z, 6)) for c in cantos}) < 2:
            continue                    # malha vazia ou ponto único não tem contorno
        segmentos += [(cantos[i], cantos[j]) for i, j in ARESTAS_CAIXA]
    return segmentos


def _raiz_ativa(contexto):
    """Raiz da abertura do objeto ativo, ou None (o vão ativo ganha o contorno por peça)."""
    camada = getattr(contexto, 'view_layer', None)
    try:
        obj = camada.objects.active if camada is not None else None
    except (AttributeError, ReferenceError):
        return None
    return _raiz_do_vao(obj)


def _raiz_hover():
    """Raiz do vão sob o cursor (pelo nome guardado), ou None quando o mouse saiu ou o vão sumiu."""
    nome = _hover[0]
    if not nome:
        return None
    try:
        raiz = bpy.data.objects.get(nome)
    except (AttributeError, ReferenceError):
        return None
    return raiz if raiz is not None and _raiz_do_vao(raiz) is raiz else None


def _definir_hover(nome, context):
    """Guarda o vão sob o cursor e redesenha só quando ele muda; devolve o nome guardado."""
    if nome == _hover[0]:
        return nome
    _hover[0] = nome
    area = getattr(context, 'area', None)
    if area is not None:
        try:
            area.tag_redraw()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
    return nome


def definir_destaque_forcado(nome):
    """Fixa o vão a destacar em laranja até a próxima chamada com None (GAP-ARRASTE-07).

    O modal de arraste da porta usa para o conjunto ficar visível antes do clique, mesmo
    com a seleção por componente desligada. Sem janela (fundo) não há o que redesenhar —
    só guarda o nome, que os testes conferem.
    """
    _destaque_forcado[0] = nome
    try:
        for area in bpy.context.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
    except (AttributeError, ReferenceError, RuntimeError):
        pass


def _raiz_forcada():
    """Raiz do vão com destaque forçado, ou None."""
    nome = _destaque_forcado[0]
    if not nome:
        return None
    try:
        raiz = bpy.data.objects.get(nome)
    except (AttributeError, ReferenceError):
        return None
    return raiz if raiz is not None and _raiz_do_vao(raiz) is raiz else None


def _hover_por_raio(context, origem, direcao):
    """Nome da raiz do vão atingido pelo raio, ou None (parede, módulo, vazio).

    O raio bate no cortador antes da folha (a caixa de mundo envolve o vão); `_raiz_do_vao` resolve o cortador
    para a abertura, então o hover acende o vão mesmo com o cortador na frente.
    """
    try:
        depsgraph = context.evaluated_depsgraph_get()
        _ok, _loc, _n, _i, atingido, _m = context.scene.ray_cast(depsgraph, origem, direcao)
    except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
        return None
    raiz = _raiz_do_vao(atingido) if atingido is not None else None
    return raiz.name if raiz is not None else None


def atualizar_hover(context, mouse_x, mouse_y):
    """Atualiza o vão sob o cursor a partir da posição do mouse; devolve o nome da raiz (ou None)."""
    try:
        regiao, r3d = context.region, context.region_data
        origem = view3d_utils.region_2d_to_origin_3d(regiao, r3d, (mouse_x, mouse_y))
        direcao_raio = view3d_utils.region_2d_to_vector_3d(regiao, r3d, (mouse_x, mouse_y))
    except (AttributeError, ReferenceError, TypeError, ValueError):
        return _definir_hover(None, context)
    return _definir_hover(_hover_por_raio(context, origem, direcao_raio), context)


def medidas_do_armario(obj):
    """(largura, altura, profundidade) do spec quando o vazio e um armario v2, senao None.

    E o mesmo raciocinio do editor de armario: as cotas do projeto vem do spec, nao da caixa envolvente
    das pecas (que inclui frentes e tamponamento e por isso le diferente da barra lateral).
    """
    if not obj.get('btm_armario_v2_root'):
        return None
    armario = getattr(obj, 'btm_armario', None)
    if armario is None:
        return None
    try:
        return (round(float(armario.largura)), round(float(armario.altura)), round(float(armario.profundidade)))
    except (AttributeError, TypeError, ValueError):
        return None


def cantos_da_caixa(lo, hi):
    return [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]


def _desenhar_pecas(pecas, cor):
    """Contorno da caixa de cada peça, numa cor só (um batch para o conjunto)."""
    segmentos = _arestas_das_pecas(pecas)
    if not segmentos:
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.line_width_set(1.5)
    shader.bind()
    shader.uniform_float('color', cor)
    batch_for_shader(shader, 'LINES', {'pos': [p for segmento in segmentos for p in segmento]}).draw(shader)
    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


def _desenhar_arco(dados):
    """Arco de abertura da porta de armário + linha da folha aberta, na cor da seleção (azul)."""
    if dados is None or not dados.get('arco'):
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.line_width_set(1.5)
    shader.bind()
    shader.uniform_float('color', COR)
    batch_for_shader(shader, 'LINE_STRIP', {'pos': dados['arco']}).draw(shader)
    batch_for_shader(shader, 'LINES', {'pos': [dados['dobradica'], dados['aberta']]}).draw(shader)
    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


def _desenhar_linhas():
    try:
        contexto = bpy.context
        cena = getattr(contexto, 'scene', None)
        # Destaque forçado de um modal (arraste de porta): o conjunto fica visível antes do
        # clique mesmo com a seleção por componente desligada (GAP-ARRASTE-07).
        raiz_forcada = _raiz_forcada()
        if raiz_forcada is not None:
            _desenhar_pecas(pecas_do_vao(raiz_forcada), COR_HOVER)
        if cena is None or not getattr(cena, 'btm_component_select', False):
            return
        # O vão sob o cursor ganha o contorno de cada peça antes do clique (laranja); se já é o vão ativo, a
        # seleção (azul) cobre — não desenha duas vezes.
        raiz_hover = _raiz_hover()
        raiz_ativa = _raiz_ativa(contexto)
        if raiz_hover is not None and raiz_hover is not raiz_ativa:
            _desenhar_pecas(pecas_do_vao(raiz_hover), COR_HOVER)
        if raiz_ativa is not None:
            _desenhar_pecas(pecas_do_vao(raiz_ativa), COR)
            return
        # A porta de armário selecionada ganha o arco de abertura (044): o arco da ponta fechada até a aberta e
        # a linha da folha aberta, na mesma cor da seleção — o lado e o sentido da direção sem abrir a porta.
        folha = _folha_ativa(contexto)
        if folha is not None:
            _desenhar_arco(arco_da_porta(folha))
            return
        obj = alvo(contexto)
        if obj is None:
            return
        achado = caixa(obj)
        if achado is None:
            return
        mundo = obj.matrix_world
        cantos = [mundo @ canto for canto in cantos_da_caixa(*achado)]
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        gpu.state.blend_set('ALPHA')
        gpu.state.line_width_set(1.5)
        shader.bind()
        shader.uniform_float('color', COR)
        batch_for_shader(shader, 'LINES', {'pos': [cantos[i] for aresta in ARESTAS for i in aresta]}).draw(shader)
        gpu.state.line_width_set(1.0)
        gpu.state.blend_set('NONE')
    except Exception:
        return


def _desenhar_texto():
    try:
        contexto = bpy.context
        obj = alvo(contexto)
        if obj is None:
            return
        achado = caixa(obj)
        if achado is None:
            return
        regiao, r3d = contexto.region, contexto.region_data
        if regiao is None or r3d is None:
            return
        lo, hi = achado
        ponto = view3d_utils.location_3d_to_region_2d(regiao, r3d, obj.matrix_world @ ((lo + hi) / 2.0))
        if ponto is None:
            return
        do_spec = medidas_do_armario(obj)
        if do_spec is not None:
            comprimento, altura, profundidade = do_spec
        else:
            # A escala do objeto entra na conta: sem ela o texto ficava no tamanho de antes do redimensionar.
            comprimento, profundidade, altura = medidas_mm(lo, hi, obj.scale)
        texto = tr("{} x {} x {} mm").format(comprimento, altura, profundidade)
        blf.size(0, 13)
        blf.color(0, *TEXTO)
        blf.position(0, ponto.x + 14, ponto.y + 10, 0)
        blf.draw(0, texto)
    except Exception:
        return


def _registro():
    """Lista dos desenhadores viva **fora** do módulo (em `bpy.app.driver_namespace`).

    BUG-20261204-TEXTO (duplicata): recarregar o módulo zera `_handles`, mas o desenhador antigo continua
    registrado no Blender e desenha o texto velho por cima do novo. Guardando a lista fora do módulo, o `register`
    seguinte remove o desenhador anterior antes de pôr o seu.
    """
    espaco = getattr(bpy.app, 'driver_namespace', None)
    if espaco is None:
        return _handles
    return espaco.setdefault(_CHAVE_REGISTRO, [None, None])


class BTM_OT_ComponentHover(bpy.types.Operator):
    """Atualiza o vão sob o cursor para o overlay: o contorno aparece antes do clique"""
    bl_idname = "caffmob.component_hover"
    bl_label = "Vão sob o cursor"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return (context.mode == 'OBJECT' and context.area is not None and context.area.type == 'VIEW_3D'
                and context.region is not None and context.region.type == 'WINDOW'
                and getattr(context.scene, 'btm_component_select', False))

    def invoke(self, context, event):
        atualizar_hover(context, event.mouse_region_x, event.mouse_region_y)
        return {'PASS_THROUGH'}


classes = (BTM_OT_ComponentHover,)


def _registrar_hover():
    """MOUSEMOVE na 3D View: cada movimento atualiza o vão sob o cursor (o padrão do HUD, sem modal persistente —
    um modal vivo desliga o autosave da sessão inteira). Sem janela (fundo), não há keymap e o desenho continua."""
    wm = getattr(bpy.context, 'window_manager', None)
    kc = wm.keyconfigs.addon if wm is not None and getattr(wm, 'keyconfigs', None) is not None else None
    if kc is None:
        return
    mapa = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
    # Como no atalho de inverter (`openings/direcao`): o reload zera a lista do módulo e o item antigo fica órfão.
    for item in [i for i in mapa.keymap_items if i.idname == BTM_OT_ComponentHover.bl_idname]:
        mapa.keymap_items.remove(item)
    _hover_keymaps.clear()
    item = mapa.keymap_items.new(BTM_OT_ComponentHover.bl_idname, 'MOUSEMOVE', 'ANY', any=True, head=True)
    _hover_keymaps.append((mapa, item))


def _remover_hover():
    for mapa, item in _hover_keymaps:
        try:
            mapa.keymap_items.remove(item)
        except (ReferenceError, RuntimeError):
            pass
    _hover_keymaps.clear()
    _hover[0] = None


def register():
    for cls in classes:
        if not cls.is_registered:
            bpy.utils.register_class(cls)
    handles = _registro()
    if handles[0] is None:
        handles[0] = bpy.types.SpaceView3D.draw_handler_add(_desenhar_linhas, (), 'WINDOW', 'POST_VIEW')
    if handles[1] is None:
        handles[1] = bpy.types.SpaceView3D.draw_handler_add(_desenhar_texto, (), 'WINDOW', 'POST_PIXEL')
    _registrar_hover()


def unregister():
    _remover_hover()
    handles = _registro()
    for indice in (0, 1):
        if handles[indice] is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(handles[indice], 'WINDOW')
            except (ValueError, RuntimeError):
                pass
            handles[indice] = None
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)


