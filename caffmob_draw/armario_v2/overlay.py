"""Overlay 3D do armário em L na viewport (Fase 2, 2026-12-09).

Quando um armário em L está selecionado, a viewport mostra:

- o contorno do L em vermelho (#FF2222): anel em cima e embaixo + verticais nas 6 quinas;
- as cotas verticais: base→piso (cota inferior) e topo→teto (cota superior), linha azul com o
  valor em vermelho;
- a linha guia azul até a parede, com o afastamento.

O desenho só existe com um L selecionado: um observador de depsgraph liga os handlers quando
o ativo vira um L e desliga quando deixa de ser — sem handler órfão. O `unregister()` desliga
tudo (observador + handlers + gizmos). O grupo de gizmos (`BTM_GGT_LCabinet`) traz as quatro
setas vermelhas nas faces externas (X e X-=largura, Y=profundidade, Z=altura): arrastar a seta
muda a medida pelo delta do arraste, com a mesma regeneração ao vivo do painel.

Sem peças geradas (o Gerar recusou e a raiz ficou vazia), o contorno NÃO é desenhado: um
contorno vermelho sem móvel parece um armário e esconde o erro (fix 2026-12-09). No lugar
disso o texto 2D mostra o estado de erro — o motivo da recusa, quando registrado.
"""

import bpy  # type: ignore
from bpy.app.handlers import persistent
from bpy_extras import view3d_utils  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from ..canvas2d import draw as draw2d
from ..data.i18n import tr

# Vermelho do contorno (#FF2222) e azul das cotas/guia (o accent do preview).
COR_VERMELHO = (1.0, 0.133, 0.133, 1.0)
COR_VERMELHO_TEXTO = (1.0, 0.133, 0.133, 1.0)
COR_AZUL = (0.145, 0.388, 0.922, 1.0)
# Comprimento parado da seta do gizmo (m): arrastar muda a medida pelo delta, não pelo valor.
# 0,20 m (era 0,12 m): da frente, a seta Y encurtava para ~26 px e sumia no corpo do armário —
# com 0,20 m ela lê ~44 px, perto dos ~60 px das setas X/Z no mesmo ângulo (sonda 2026-12-09).
COMPRIMENTO_SETA_M = 0.20

_handles = []


def raiz_l_ativa(context=None):
    """Raiz do armário em L do objeto ativo (ou da peça dele), ou None."""
    ctx = context if context is not None else bpy.context
    ativo = getattr(ctx, 'active_object', None)
    if ativo is None:
        return None
    from . import build

    raiz = build.raiz_de(ativo)
    if raiz is None:
        return None
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return None
    if str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    return raiz


def tem_pecas_geradas(raiz):
    """True quando a raiz tem ao menos uma peça gerada (filha com `btm_armario_parte`).

    O overlay lê daqui: sem peça gerada não há móvel para contornar — só o estado de erro.
    """
    if raiz is None:
        return False
    try:
        filhos = list(raiz.children)
    except ReferenceError:
        return False
    return any(getattr(filho, 'btm_armario_parte', None) is not None for filho in filhos)


def mensagem_sem_pecas(raiz):
    """Texto do estado de erro da raiz sem peças geradas (motivo da recusa, quando registrado)."""
    from . import live as live_mod

    erro = live_mod.erro_regeneracao(raiz)
    if erro:
        return tr("Sem peças geradas: {}").format(erro)
    return tr("Sem peças geradas: o Gerar recusou; confira o contrato de chapas")


def dados_overlay(raiz):
    """Geometria do overlay da raiz, em metros no mundo (ou None sem raiz em L).

    Sem `bpy` não roda (precisa da `matrix_world`): o teste chama com a raiz na cena. As cotas
    saem das props (`cota_inferior_mm`, `cota_superior_mm`, `afastamento_mm`); o teto, da cena.
    """
    if raiz is None:
        return None
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None or str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    from . import build as build_mod
    from . import cantos as cantos_mod
    from . import props as props_mod

    largura = float(armario.largura)
    altura = float(armario.altura)
    profundidade = float(armario.profundidade)
    medida_a = cantos_mod.medida_a(armario)
    medida_b = cantos_mod.medida_b(armario)
    lado = str(getattr(armario, 'corner_side', 'ESQ') or 'ESQ').upper()
    matriz = raiz.matrix_world
    # O origin deslocado (PR #91) não pode arrastar o contorno: os pontos do `pontos_l` estão no
    # referencial do spec e a geometria vive no referencial atual (spec menos o offset) — o mesmo
    # que já faz `ops_origem._pegada_local`. Sem descontar o offset, o anel ficava deslocado da
    # geometria pelo tanto que o origin andou (item 8, V3).
    offset = build_mod._deslocamento_origem_em_metros(raiz)
    pontos = cantos_mod.pontos_l(largura, profundidade, medida_a, medida_b, lado)
    anel_base = [matriz @ Vector((x / 1000.0 - offset.x, y / 1000.0 - offset.y, -offset.z))
                 for x, y in pontos]
    anel_topo = [matriz @ Vector((x / 1000.0 - offset.x, y / 1000.0 - offset.y,
                                  altura / 1000.0 - offset.z)) for x, y in pontos]
    # Canto externo da frente (x=W/2, y=−A): as cotas verticais ficam nele.
    canto = matriz @ Vector((largura / 2000.0 - offset.x, -medida_a / 1000.0 - offset.y, -offset.z))
    topo = matriz @ Vector((largura / 2000.0 - offset.x, -medida_a / 1000.0 - offset.y,
                            altura / 1000.0 - offset.z))
    teto_m = props_mod._teto_mm() / 1000.0
    afastamento_m = float(armario.afastamento_mm) / 1000.0
    origem = matriz @ Vector((0.0, 0.0, 0.0))
    parede = matriz @ Vector((0.0, -afastamento_m, 0.0))
    return {
        'anel_base': anel_base, 'anel_topo': anel_topo,
        'cota_inferior': (Vector((canto.x, canto.y, 0.0)), Vector((canto.x, canto.y, canto.z))),
        'cota_superior': (Vector((topo.x, topo.y, topo.z)), Vector((topo.x, topo.y, teto_m))),
        'guia': (origem, parede),
        'cota_inferior_mm': float(armario.cota_inferior_mm),
        'cota_superior_mm': float(armario.cota_superior_mm),
        'afastamento_mm': float(armario.afastamento_mm),
        'teto_mm': props_mod._teto_mm(),
    }


# Desenho ----------------------------------------------------------------------------------------------------------
def _segmentos_anel(anel):
    """[pares] do anel fechado (6 pontos → 6 segmentos)."""
    return [(anel[i], anel[(i + 1) % len(anel)]) for i in range(len(anel))]


def _desenhar_3d():
    """POST_VIEW: contorno vermelho do L + cotas e guia azuis. Só lê a cena.

    Sem peças geradas não desenha o contorno: um anel vermelho sem móvel parece um armário e
    esconde que o Gerar recusou — o estado de erro aparece no texto 2D (`_desenhar_2d`).
    """
    try:
        raiz = raiz_l_ativa()
        if raiz is None or not tem_pecas_geradas(raiz):
            return
        dados = dados_overlay(raiz)
        if dados is None:
            return
    except (ReferenceError, RuntimeError):
        return
    import gpu  # type: ignore
    from gpu_extras.batch import batch_for_shader  # type: ignore

    segmentos = []
    for anel in (dados['anel_base'], dados['anel_topo']):
        for inicio, fim in _segmentos_anel(anel):
            segmentos += [tuple(inicio), tuple(fim)]
    for base, topo in zip(dados['anel_base'], dados['anel_topo']):
        segmentos += [tuple(base), tuple(topo)]
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    try:
        shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
        shader.uniform_float("lineWidth", 2.0)
        shader.uniform_float("color", COR_VERMELHO)
        batch_for_shader(shader, 'LINES', {"pos": segmentos}).draw(shader)
        azuis = []
        for inicio, fim in (dados['cota_inferior'], dados['cota_superior'], dados['guia']):
            azuis += [tuple(inicio), tuple(fim)]
        shader.uniform_float("color", COR_AZUL)
        batch_for_shader(shader, 'LINES', {"pos": azuis}).draw(shader)
    except (ReferenceError, RuntimeError):
        return
    finally:
        gpu.state.blend_set('NONE')


def _texto_3d(regiao, dados_regiao, ponto_3d, texto, cor):
    """Texto 2D no ponto 3D projetado; nada quando o ponto está fora da vista."""
    projetado = view3d_utils.location_3d_to_region_2d(regiao, dados_regiao, ponto_3d, default=None)
    if projetado is None:
        return
    draw2d.text(projetado[0] + 6.0, projetado[1] + 4.0, texto, cor, 12)


def _desenhar_2d():
    """POST_PIXEL: os valores das cotas (vermelho) e do afastamento (azul). Só lê a cena.

    Sem peças geradas mostra o estado de erro no lugar das cotas (não há medida para cotar).
    """
    try:
        raiz = raiz_l_ativa()
        if raiz is None:
            return
        dados = dados_overlay(raiz)
        if dados is None:
            return
    except (ReferenceError, RuntimeError):
        return
    context = bpy.context
    regiao, dados_regiao = context.region, getattr(context, 'region_data', None)
    if regiao is None or dados_regiao is None:
        return
    draw2d.begin()
    try:
        if not tem_pecas_geradas(raiz):
            origem = raiz.matrix_world.translation
            _texto_3d(regiao, dados_regiao, origem, mensagem_sem_pecas(raiz), COR_VERMELHO_TEXTO)
            return
        for chave, texto in (('cota_inferior', tr("Cota inferior: {} mm").format(f"{dados['cota_inferior_mm']:g}")),
                             ('cota_superior', tr("Cota superior: {} mm").format(f"{dados['cota_superior_mm']:g}"))):
            inicio, fim = dados[chave]
            meio = (inicio + fim) / 2.0
            _texto_3d(regiao, dados_regiao, meio, texto, COR_VERMELHO_TEXTO)
        inicio, fim = dados['guia']
        _texto_3d(regiao, dados_regiao, (inicio + fim) / 2.0,
                  tr("Afastamento: {} mm").format(f"{dados['afastamento_mm']:g}"), COR_AZUL)
    except (ReferenceError, RuntimeError):
        return
    finally:
        draw2d.end()


def _ligar():
    """Adiciona os handlers de desenho (idempotente)."""
    if _handles:
        return
    _handles.append(bpy.types.SpaceView3D.draw_handler_add(_desenhar_3d, (), 'WINDOW', 'POST_VIEW'))
    _handles.append(bpy.types.SpaceView3D.draw_handler_add(_desenhar_2d, (), 'WINDOW', 'POST_PIXEL'))


def _desligar():
    """Remove os handlers de desenho (idempotente)."""
    for handle in _handles:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(handle, 'WINDOW')
        except (ReferenceError, RuntimeError, ValueError):
            pass
    _handles.clear()


@persistent
def _ao_atualizar_depsgraph(_cena, _depsgraph):
    """Liga o overlay quando o ativo vira um L e desliga quando deixa de ser. Nada aqui escreve na cena."""
    try:
        raiz = raiz_l_ativa()
    except ReferenceError:
        raiz = None
    if raiz is not None:
        _ligar()
    else:
        _desligar()


def handlers_ativos():
    """Quantos handlers de desenho estão ligados (o teste lê daqui)."""
    return len(_handles)


# Gizmos -----------------------------------------------------------------------------------------------------------
def _matriz_seta(ponto, eixo):
    """Matriz da seta: origem no ponto, eixo local Z ao longo de `eixo` (mundo)."""
    z = Vector(eixo).normalized()
    referencia = Vector((0.0, 0.0, 1.0)) if abs(z.z) < 0.9 else Vector((0.0, 1.0, 0.0))
    x = referencia.cross(z).normalized()
    y = z.cross(x)
    return Matrix(((x.x, y.x, z.x, ponto.x), (x.y, y.y, z.y, ponto.y), (x.z, y.z, z.z, ponto.z),
                   (0.0, 0.0, 0.0, 1.0)))


def _ponto_da_face(raiz, eixo):
    """Ponto no mundo no meio da face externa do eixo ('X', 'X-', 'Y' ou 'Z').

    As setas apontam no sentido em que a medida cresce. A face do Y é o fundo da perna do
    canto (x=0 cai no vão morto — não é face); a do Z é o tampo do braço da frente (o ponto (0, 0)
    é a quina interna do L, não o meio de uma face). A seta Y fica na ARESTA SUPERIOR do fundo
    da perna (z=H, sobre o tampo): no meio da face de trás (z=H/2) ela caía dentro da silhueta
    do armário vista da frente e não se lia como seta de profundidade — na aresta do tampo ela
    fica sobre uma face visível e continua a acompanhar P (a aresta é y=P−A).
    A seta 'X-' é a segunda seta da largura, na face esquerda (item 9, V4): ela não existia e
    era o gizmo que faltava. Como o contorno (`dados_overlay`), as setas descontam o offset do
    origin — sem isso elas ficavam deslocadas da geometria quando o origin se movia (item 8).
    """
    armario = raiz.btm_armario
    largura = float(armario.largura)
    altura = float(armario.altura)
    profundidade = float(armario.profundidade)
    from . import build as build_mod
    from . import cantos as cantos_mod

    medida_a = cantos_mod.medida_a(armario)
    medida_b = cantos_mod.medida_b(armario)
    lado = str(getattr(armario, 'corner_side', 'ESQ') or 'ESQ').upper()
    matriz = raiz.matrix_world
    offset = build_mod._deslocamento_origem_em_metros(raiz)
    if eixo == 'X':
        # Ponta direita do braço da frente (face externa, y −A..0).
        return matriz @ Vector((largura / 2000.0 - offset.x, -medida_a / 2000.0 - offset.y,
                                altura / 2000.0 - offset.z))
    if eixo == 'X-':
        # Ponta esquerda do braço da frente (face externa, y −A..0): o outro gizmo da largura.
        return matriz @ Vector((-largura / 2000.0 - offset.x, -medida_a / 2000.0 - offset.y,
                                altura / 2000.0 - offset.z))
    if eixo == 'Y':
        # Fundo da perna do canto, na aresta superior (tampo): ESQ à esquerda, DIR à direita.
        centro_perna = (-largura / 2.0 + medida_b / 2.0) if lado == 'ESQ' else (largura / 2.0 - medida_b / 2.0)
        return matriz @ Vector((centro_perna / 1000.0 - offset.x, (profundidade - medida_a) / 1000.0 - offset.y,
                                altura / 1000.0 - offset.z))
    # Tampo do braço da frente (face externa, y −A..0).
    return matriz @ Vector((0.0 - offset.x, -medida_a / 2000.0 - offset.y, altura / 1000.0 - offset.z))


def _eixo_mundo(raiz, eixo):
    """Direção do eixo no mundo (a raiz pode estar rodada). A seta 'X-' aponta −X."""
    matriz = raiz.matrix_world
    base = {'X': Vector((1.0, 0.0, 0.0)), 'X-': Vector((-1.0, 0.0, 0.0)),
            'Y': Vector((0.0, 1.0, 0.0)), 'Z': Vector((0.0, 0.0, 1.0))}[eixo]
    return (matriz.to_3x3() @ base).normalized()


def _medida_do_eixo(raiz, eixo):
    """Valor atual da medida do eixo, em metros (o `offset` do gizmo é em metros)."""
    grupo = getattr(raiz, 'caff_l_cabinet', None)
    if grupo is None:
        return 0.0
    campo = {'X': 'largura', 'X-': 'largura', 'Y': 'profundidade', 'Z': 'altura'}[eixo]
    return float(getattr(grupo, campo)) / 1000.0


def _aplicar_medida(raiz, eixo, metros):
    """Escreve a medida do eixo em metros (o `set` do gizmo); o `update=` regenera ao vivo."""
    grupo = getattr(raiz, 'caff_l_cabinet', None)
    if grupo is None:
        return
    campo = {'X': 'largura', 'X-': 'largura', 'Y': 'profundidade', 'Z': 'altura'}[eixo]
    setattr(grupo, campo, float(metros) * 1000.0)


def _limites_arraste_mm(raiz, eixo):
    """(mínimo, máximo) do arraste do gizmo em milímetros.

    A face arrastada para no limite e o braço oposto fica intocado: o mínimo do eixo é o maior
    entre o mínimo da medida (400 mm) e o braço oposto + o vão morto visível (150 mm) — abaixo
    disso o `aplicar_clamp` encolheria o outro braço (ERRO 2 do vídeo 2026-12-09: W→400 levava
    B 550→250, P→400 levava A 457→250). O máximo é o da propriedade. A edição numérica do
    painel não muda (a re-proporção A/B dela é decisão registrada da PR #87); só o gizmo trava.
    """
    from . import cantos as cantos_mod
    from . import props as props_mod

    armario = raiz.btm_armario
    if eixo in ('X', 'X-'):
        minimo = max(props_mod._LARGURA_L_MINIMA_MM,
                     cantos_mod.medida_b(armario) + cantos_mod.VAO_MORTO_MINIMO_VISIVEL_MM)
        return minimo, props_mod._LARGURA_L_MAXIMA_MM
    if eixo == 'Y':
        minimo = max(props_mod._PROFUNDIDADE_L_MINIMA_MM,
                     cantos_mod.medida_a(armario) + cantos_mod.VAO_MORTO_MINIMO_VISIVEL_MM)
        return minimo, props_mod._PROFUNDIDADE_L_MAXIMA_MM
    return props_mod._ALTURA_L_MINIMA_MM, props_mod._ALTURA_L_MAXIMA_MM


class BTM_GGT_LCabinet(bpy.types.GizmoGroup):
    """Setas vermelhas nas faces externas do L: arrastar muda a medida do eixo.

    São quatro: 'X' e 'X-' são as duas da largura (direita e esquerda), 'Y' a da profundidade
    e 'Z' a da altura. Cada seta da largura mexe só no seu lado (item 9, V4): ao crescer W de
    delta, o offset do origin absorve ∓delta/2 e a face oposta fica parada no mundo — a raiz não
    se move e o origin do usuário não deriva. Y e Z já eram unilaterais (frente em y=−A e base
    em z=0 fixas) e continuam como estão.
    """
    bl_idname = "BTM_GGT_l_cabinet"
    bl_label = "Medidas do armário em L"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = {'3D', 'PERSISTENT'}

    @classmethod
    def poll(cls, context):
        return raiz_l_ativa(context) is not None

    def setup(self, context):
        self.setas = {}
        # O `offset` é o comprimento da seta: parado, curto (0,12 m); arrastar muda a medida
        # pelo delta — o valor parado não é a medida (ela chegaria a 2 m de seta).
        self._parado = dict.fromkeys(('X', 'X-', 'Y', 'Z'), COMPRIMENTO_SETA_M)
        for eixo in ('X', 'X-', 'Y', 'Z'):
            seta = self.gizmos.new("GIZMO_GT_arrow_3d")
            seta.target_set_handler("offset", get=lambda eixo=eixo: self._seta_get(eixo),
                                    set=lambda valor, eixo=eixo: self._seta_set(eixo, valor))
            seta.use_draw_value = False
            seta.scale_basis = 1.0
            seta.color = COR_VERMELHO[:3]
            seta.alpha = 0.9
            seta.color_highlight = (1.0, 0.4, 0.4)
            seta.alpha_highlight = 1.0
            self.setas[eixo] = seta

    def _raiz(self, context):
        return raiz_l_ativa(context)

    def _seta_get(self, eixo):
        return self._parado.get(eixo, COMPRIMENTO_SETA_M)

    def _seta_set(self, eixo, valor):
        raiz = self._raiz(bpy.context)
        if raiz is None:
            return
        parado = self._parado.get(eixo, COMPRIMENTO_SETA_M)
        delta_m = float(valor) - parado
        if abs(delta_m) < 1e-6:
            return
        # Trava no limite efetivo do arraste (o braço oposto não se move): o parado acompanha o
        # que FOI aplicado, não o valor cru — na trava a seta para no limite e o arraste volta
        # sem salto; fora da trava, é o mesmo de antes.
        atual_m = _medida_do_eixo(raiz, eixo)
        minimo_mm, maximo_mm = _limites_arraste_mm(raiz, eixo)
        novo_mm = min(max((atual_m + delta_m) * 1000.0, minimo_mm), maximo_mm)
        self._parado[eixo] = parado + (novo_mm / 1000.0 - atual_m)
        if eixo in ('X', 'X-'):
            # Uma seta da largura mexe só no seu lado (item 9): a face oposta fica parada no
            # mundo. O offset do origin absorve ∓delta/2 — a raiz não se move e o origin do
            # usuário não deriva. O offset não tem `update=` (não regenera sozinho), então ele
            # vai ANTES da medida: a regeneração do `update=` da largura já lê o offset novo e
            # as peças nascem no lugar certo numa só regeneração. 'X' (direita): offset −delta/2
            # (a face esquerda volta); 'X-' (esquerda): offset +delta/2 (a direita volta).
            delta_mm = novo_mm - atual_m * 1000.0
            armario = getattr(raiz, 'btm_armario', None)
            if armario is not None and abs(delta_mm) > 1e-6:
                sinal = -1.0 if eixo == 'X' else 1.0
                armario.origem_dx_mm = float(getattr(armario, 'origem_dx_mm', 0.0) or 0.0) \
                    + sinal * delta_mm / 2.0
        _aplicar_medida(raiz, eixo, novo_mm / 1000.0)

    def refresh(self, context):
        self._posicionar(context)

    def draw_prepare(self, context):
        self._posicionar(context)
        # Soltou a seta: o comprimento parado volta a 0,12 m no próximo desenho.
        for eixo, seta in self.setas.items():
            if not seta.is_modal:
                self._parado[eixo] = COMPRIMENTO_SETA_M

    def _posicionar(self, context):
        raiz = self._raiz(context)
        if raiz is None:
            for seta in self.setas.values():
                seta.hide = True
            return
        for eixo, seta in self.setas.items():
            try:
                ponto = _ponto_da_face(raiz, eixo)
                direcao = _eixo_mundo(raiz, eixo)
            except (ReferenceError, AttributeError, ValueError):
                seta.hide = True
                continue
            seta.hide = False
            seta.matrix_basis = _matriz_seta(ponto, direcao)


classes = (BTM_GGT_LCabinet,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if _ao_atualizar_depsgraph not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_ao_atualizar_depsgraph)


def unregister():
    if _ao_atualizar_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_ao_atualizar_depsgraph)
    _desligar()
    for cls in reversed(classes):
        # GizmoGroup não tem `is_registered` no 5.2 (o `unregister()` levantava AttributeError e
        # quebrava o `addon.unregister()` — o teste 002 falhava igual no master): o padrão é o
        # `unregister_class` direto de `inspection/gizmo.py`; o RuntimeError cobre o duplo unregister.
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
