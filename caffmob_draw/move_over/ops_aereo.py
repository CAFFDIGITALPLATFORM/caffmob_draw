"""Arrastar o armário aéreo grudado na parede (049; RF do arraste aéreo).

`caffmob.mover_aereo_na_parede` (modal): com o mouse segurado, o armário v2 fica FIXO na parede
mais perto do mouse — inclusive na prévia de posicionamento (`armario_v2/ops_placement.py`,
`posicao_grudada_para_previsao`) — e, sem soltar, passa para a outra parede quando o mouse vai
para ela. O arraste nunca passa por cima de aberturas, portas, cortes e obstáculos na parede: a
posição é limitada pelo `slide` de `measure/cotas.py` (o mesmo do `caffmob.move_on_wall`) e
conferida pela malha em `collision/guard.py` (`guard.clamp`). O cabeçalho mostra as 4 cotas dos
cantos (anterior, posterior, inferior, superior) e o overlay GPU desenha as 4 linhas de cota.

Afastamento: por padrão o arraste NÃO afasta da parede (fica grudado, com o afastamento que já
tinha — 0 para quem vem do piso/prévia). Afastar só pelo botão direito EM CIMA do armário, que
abre `caffmob.aereo_afastamento` ("Afastamento da parede"); o valor é digitado com unidade
(`move_over/aereo.py: parse_distancia`) e vira o offset do fundo em relação à face da parede.
Botão direito fora do armário e Esc voltam à posição de antes; clique confirma.
"""

import math

import bpy  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from ..data.i18n import tr
from ..data import units
from ..measure import cotas, scene_cotas
from . import aereo as aereo_core


def _raiz(context):
    """Raiz v2 do objeto ativo, ou None."""
    from ..armario_v2 import build

    return build.raiz_de(getattr(context, 'active_object', None))


def _quadro_da_parede(parede):
    """(origem (x, y), direção unitária (dx, dy), comprimento, espessura) da parede na planta."""
    from .. import hb_types

    try:
        geo = hb_types.GeoNodeWall(parede)
        if not geo.has_modifier():
            return None
        comprimento = float(geo.get_input('Length'))
        espessura = float(geo.get_input('Thickness'))
    except Exception:
        return None
    matriz = parede.matrix_world
    origem = (matriz[0][3], matriz[1][3])
    direcao = (matriz[0][0], matriz[1][0])
    norma = math.hypot(*direcao)
    if norma < 1e-9:
        return None
    return origem, (direcao[0] / norma, direcao[1] / norma), comprimento, espessura


def _parede_do_objeto(obj):
    """Parede (IS_WALL_BP, com modificador) do objeto ou de um pai dele, ou None."""
    while obj is not None:
        if obj.get('IS_WALL_BP') and _quadro_da_parede(obj) is not None:
            return obj
        obj = obj.parent
    return None


def _obstaculos(parede, excluir, z0, altura):
    """Intervalos (x0, x1, z0, z1) dos filhos da parede na mesma faixa de altura (T014).

    Mesma regra de `scene_cotas.ModuleCotas.obstacles`: a largura/altura sai de `scene_cotas._dims`
    e o intervalo herda a faixa de altura do armário. A raiz v2 tem X centrado (o filho comum tem
    X na borda esquerda), então o intervalo dela é centrado nas medidas do spec.
    """
    from ..armario_v2 import build as build_mod
    from ..armario_v2 import ops as ops_v2

    z1 = z0 + altura
    encontrados = []
    for filho in parede.children:
        if filho in excluir or filho.get('obj_x') or filho.get('IS_2D_ANNOTATION'):
            continue
        if build_mod.e_raiz(filho):
            spec = ops_v2.spec_do_armario(filho)
            largura = float(spec.largura) * 0.001
            altura_filho = float(spec.altura) * 0.001
            cx0 = filho.location.x - largura / 2.0
            cz0 = filho.location.z
        else:
            largura, _prof, altura_filho = scene_cotas._dims(filho)
            cx0, cz0 = filho.location.x, filho.location.z
        if largura <= 0.0 or altura_filho <= 0.0:
            continue
        if z0 < cz0 + altura_filho and cz0 < z1:
            encontrados.append((cx0, cx0 + largura, z0, z1))
    return sorted(encontrados)


def _teto(cena, parede):
    return scene_cotas.ceiling_height(cena, parede)


def posicao_grudada_para_previsao(context, ponto_mundo, largura, altura, z_atual, excluir=()):
    """(localização no mundo, yaw, parede) da prévia grudada na parede sob `ponto_mundo`, ou None.

    É o que `armario_v2/ops_placement.py` usa no modo de escolha: perto de uma parede, a caixa de
    arame gruda nela (afastamento 0, travada no obstáculo); longe, devolve None e a prévia segue
    no piso como antes.
    """
    from ..operators import doors_windows as dw

    parede = dw.parede_mais_proxima_xy(context, ponto_mundo)
    quadro = _quadro_da_parede(parede) if parede is not None else None
    if quadro is None:
        return None
    origem, direcao, comprimento, _espessura = quadro
    teto = _teto(context.scene, parede)
    obstaculos = _obstaculos(parede, set(excluir), z_atual, altura)
    resultado = aereo_core.grudar_na_parede((ponto_mundo[0], ponto_mundo[1]), origem, direcao,
                                            comprimento, largura, altura, z_atual, 0.0,
                                            obstaculos, teto)
    if resultado is None:
        return None
    colocacao, _cotas = resultado
    centro = colocacao.x0 + largura / 2.0
    mundo = parede.matrix_world @ Vector((centro, colocacao.back_y, z_atual))
    yaw = math.atan2(parede.matrix_world[1][0], parede.matrix_world[0][0])
    return mundo, yaw, parede


class BTM_OT_MoverAereoNaParede(bpy.types.Operator):
    """Arrasta o armário aéreo grudado na parede mais perto do mouse (sem afastar da parede)"""
    bl_idname = "caffmob.mover_aereo_na_parede"
    bl_label = "Mover aéreo na parede"
    bl_options = {'REGISTER', 'UNDO'}

    _handle = None

    @classmethod
    def poll(cls, context):
        return (context.area is not None and context.area.type == 'VIEW_3D' and context.mode == 'OBJECT'
                and _raiz(context) is not None)

    def invoke(self, context, event):
        raiz = _raiz(context)
        if raiz is None:
            return {'CANCELLED'}
        from ..armario_v2 import ops as ops_v2

        spec = ops_v2.spec_do_armario(raiz)
        self._raiz = raiz
        self._largura = float(spec.largura) * 0.001
        self._altura = float(spec.altura) * 0.001
        self._profundidade = float(spec.profundidade) * 0.001
        self._original = (raiz.parent, raiz.location.copy(), raiz.rotation_euler.copy(),
                          raiz.matrix_parent_inverse.copy())
        self._regiao = getattr(context, 'region', None)
        self._rv3d = getattr(context, 'region_data', None)
        self._handle = None
        self._z_agarrada = None     # deslocamento da pegada no z (só no primeiro MOUSEMOVE)
        ponto, objeto = self._raio(context, event)
        parede = self._parede_sob_mouse(context, ponto, objeto)
        if parede is None:
            self.report({'WARNING'}, tr("Aproxime o mouse de uma parede para arrastar o aéreo."))
            return {'CANCELLED'}
        # Agarrar já gruda: o armário passa a ser filho da parede sob o mouse, sem sair do lugar.
        # O afastamento é o que ele já tinha numa parede; quem vem do piso ou da prévia gruda (0).
        estava_nesta_parede = raiz.parent is parede
        estava_na_parede = raiz.parent is not None and raiz.parent.get('IS_WALL_BP')
        self._re_hospedar(parede)
        self._parede = parede
        self._comprimento = _quadro_da_parede(parede)[2]
        self._afastamento = max(0.0, -float(raiz.location.y)) if estava_na_parede else 0.0
        raiz.location.y = -self._afastamento
        if estava_nesta_parede or ponto is None:
            # Já estava nesta parede (ou sem ponto): arrasta a partir da posição, sem pulo.
            self._grab_x = self._x_local(parede, ponto) if ponto is not None else float(raiz.location.x)
            self._centro_inicio = float(raiz.location.x)
        else:
            # Veio do piso, da prévia ou de outra parede: gruda no x do mouse.
            self._trocar_de_parede(context, parede, ponto)
        try:
            self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        except (AttributeError, ReferenceError, RuntimeError):
            self._handle = None
        context.window_manager.modal_handler_add(self)
        self._header(context)
        return {'RUNNING_MODAL'}

    # Raio e parede -----------------------------------------------------------------------------------------
    def _raio(self, context, event):
        """(ponto, objeto) do raio do mouse, sem bater no próprio armário; (None, None) sem região.

        Os testes headless trocam este método por um que injeta o ponto (padrão 039).
        """
        regiao, dados = getattr(context, 'region', None), getattr(context, 'region_data', None)
        if regiao is None or dados is None:
            return None, None
        escondidos = []
        try:
            for obj in [self._raiz] + list(self._raiz.children_recursive):
                try:
                    escondidos.append((obj, bool(obj.hide_viewport)))
                    obj.hide_set(True)
                except (AttributeError, ReferenceError, RuntimeError):
                    continue
            origem = view3d_utils.region_2d_to_origin_3d(
                regiao, dados, (event.mouse_region_x, event.mouse_region_y))
            direcao = view3d_utils.region_2d_to_vector_3d(
                regiao, dados, (event.mouse_region_x, event.mouse_region_y))
            depsgraph = context.evaluated_depsgraph_get()
            _ok, local, _normal, _indice, atingido, _matriz = context.scene.ray_cast(
                depsgraph, origem, direcao)
        except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
            return None, None
        finally:
            for obj, antes in escondidos:
                try:
                    obj.hide_set(antes)
                except (AttributeError, ReferenceError, RuntimeError):
                    continue
        return (local.copy(), atingido) if _ok else (None, None)

    def _raio_sem_esconder(self, context, event):
        """(ponto, objeto) do raio do mouse, podendo bater no próprio armário (botão direito)."""
        regiao, dados = getattr(context, 'region', None), getattr(context, 'region_data', None)
        if regiao is None or dados is None:
            return None, None
        try:
            origem = view3d_utils.region_2d_to_origin_3d(
                regiao, dados, (event.mouse_region_x, event.mouse_region_y))
            direcao = view3d_utils.region_2d_to_vector_3d(
                regiao, dados, (event.mouse_region_x, event.mouse_region_y))
            depsgraph = context.evaluated_depsgraph_get()
            _ok, local, _normal, _indice, atingido, _matriz = context.scene.ray_cast(
                depsgraph, origem, direcao)
        except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
            return None, None
        return (local.copy(), atingido) if _ok else (None, None)

    def _parede_sob_mouse(self, context, ponto, objeto):
        """Parede sob o mouse: a do objeto atingido, ou a mais próxima na planta (GAP-ARRASTE-04)."""
        from ..operators import doors_windows as dw

        parede = _parede_do_objeto(objeto)
        if parede is not None:
            return parede
        if ponto is not None:
            return dw.parede_mais_proxima_xy(context, ponto)
        return None

    def _x_local(self, parede, ponto):
        """x do ponto no referencial da parede, ou None sem ponto."""
        if ponto is None or parede is None:
            return None
        return (parede.matrix_world.inverted() @ Vector(ponto)).x

    # Movimento ---------------------------------------------------------------------------------------------
    def _re_hospedar(self, parede):
        """O armário vira filho de `parede`, com a localização no referencial dela.

        O `matrix_parent_inverse` fica identidade e a posição no mundo é preservada: a localização
        passa a ser lida no referencial da parede (o padrão da porta, que só troca o pai e escreve
        a posição local). Preservar o mundo com o inverso da parede — o padrão do Mover Sobre —
        faria a localização valer como mundo depois, e o armário pulava de parede ao trocar (a
        origem da parede nova entrava no y). A atualização antes de ler a matriz é obrigatória: sem
        ela a `matrix_world` fica velha (o Esc restaura pai/local sem reavaliar) e o re-hospedar
        ressuscita a posição anterior.
        """
        try:
            bpy.context.view_layer.update()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        mundo = self._raiz.matrix_world.copy()
        self._raiz.parent = parede
        try:
            self._raiz.matrix_parent_inverse = Matrix.Identity(4)
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        self._raiz.matrix_world = mundo
        self._raiz.rotation_euler = (0.0, 0.0, 0.0)

    def _colocacao_atual(self, z0=None):
        """Placement atual do armário no referencial da parede (X centrado na raiz)."""
        raiz = self._raiz
        return cotas.Placement(float(raiz.location.x) - self._largura / 2.0, self._largura,
                               z0 if z0 is not None else float(raiz.location.z), self._altura,
                               float(raiz.location.y))

    def _z_alvo(self, parede, ponto):
        """Altura da base (m) a partir do ponto do mouse, com o deslocamento da pegada.

        O z do ponto no referencial da parede menos a base de então na hora de agarrar: o
        armário só sobe/desce quando o mouse sobe/desce em relação à pegada. Preso a
        [0, teto - altura do armário] e em múltiplos de 5 mm. None sem ponto ou parede.
        """
        if ponto is None or parede is None:
            return None
        z_local = (parede.matrix_world.inverted() @ Vector(ponto)).z
        if getattr(self, '_z_agarrada', None) is None:
            self._z_agarrada = float(z_local) - float(self._raiz.location.z)
        teto = _teto(bpy.context.scene, parede)
        maximo = max(0.0, teto - self._altura)
        z = max(0.0, min(maximo, float(z_local) - self._z_agarrada))
        # O snap é conveniência; o limite é duro: arredondar para cima não pode furar o teto.
        return max(0.0, min(maximo, round(z / 0.005) * 0.005))

    def _mover(self, context, ponto, objeto):
        """Gruda o armário na parede sob o mouse; troca de parede sem soltar quando o mouse muda."""
        parede = self._parede_sob_mouse(context, ponto, objeto)
        if parede is None or ponto is None:
            return
        if parede is not self._parede:
            self._trocar_de_parede(context, parede, ponto)
            return
        # O afastamento lido ao vivo: o diálogo do botão direito escreve em `location.y` e o
        # arraste seguinte já o respeita, sem o modal guardar valor próprio.
        self._afastamento = max(0.0, -float(self._raiz.location.y))
        x_local = self._x_local(parede, ponto)
        if x_local is None:
            return
        centro_alvo = self._centro_inicio + (x_local - self._grab_x)
        x0_alvo = centro_alvo - self._largura / 2.0
        z_alvo = self._z_alvo(parede, ponto)
        if z_alvo is None:
            z_alvo = float(self._raiz.location.z)
        obstaculos = _obstaculos(parede, {self._raiz}, z_alvo, self._altura)
        atual = self._colocacao_atual(z_alvo)
        x0 = cotas.slide(atual, obstaculos, self._comprimento, x0_alvo)
        x0 = aereo_core.desviar_sobreposicao(x0, self._largura, z_alvo,
                                             self._altura, obstaculos, self._comprimento)
        self._aplicar(context, parede, x0, z_alvo)

    def _trocar_de_parede(self, context, parede, ponto):
        """Re-hospeda o armário na parede sob o mouse, no x do impacto (como o arraste da porta)."""
        self._afastamento = max(0.0, -float(self._raiz.location.y))
        quadro = _quadro_da_parede(parede)
        if quadro is None:
            return
        _origem, _direcao, comprimento, _espessura = quadro
        self._re_hospedar(parede)
        self._parede = parede
        self._comprimento = comprimento
        x_local = self._x_local(parede, ponto)
        if x_local is None:
            return
        # Sem posição atual na parede nova (teleporte): a chegada sobre o obstáculo desliza para o
        # lado livre mais próximo, em vez de ficar por cima dele.
        z_alvo = self._z_alvo(parede, ponto)
        if z_alvo is None:
            z_alvo = float(self._raiz.location.z)
        obstaculos = _obstaculos(parede, {self._raiz}, z_alvo, self._altura)
        teto = _teto(context.scene, parede)
        resultado = aereo_core.grudar_na_parede((ponto[0], ponto[1]), _origem, _direcao, comprimento,
                                                self._largura, self._altura,
                                                z_alvo, self._afastamento,
                                                obstaculos, teto)
        if resultado is None:
            return
        colocacao, _cotas = resultado
        self._aplicar(context, parede, colocacao.x0, z_alvo)
        self._grab_x = x_local
        self._centro_inicio = float(self._raiz.location.x)

    def _aplicar(self, context, parede, x0, z0):
        """Escreve a posição grudada (centro, afastamento, altura) e trava na malha (`guard.clamp`)."""
        raiz = self._raiz
        centro = x0 + self._largura / 2.0
        raiz.location = (centro, -self._afastamento, z0)
        try:
            from ..collision import guard
            from mathutils import Quaternion  # type: ignore

            bpy.context.view_layer.update()
            alvo = parede.matrix_world @ Matrix.LocRotScale(Vector((centro, -self._afastamento, z0)),
                                                            Quaternion(), Vector((1.0, 1.0, 1.0)))
            travada = guard.clamp(raiz, raiz.matrix_world.copy(), alvo)
            local = parede.matrix_world.inverted() @ travada.translation
            raiz.location = (local.x, local.y, local.z)
            raiz.rotation_euler = (0.0, 0.0, 0.0)
        except Exception:
            pass        # sem guarda (ou sem corpo): vale o `slide`, que já travou no obstáculo

    # Cabeçalho e overlay -------------------------------------------------------------------------------------
    def _header(self, context):
        try:
            colocacao = self._colocacao_atual()
            obstaculos = _obstaculos(self._parede, {self._raiz}, float(self._raiz.location.z),
                                     self._altura)
            valores = aereo_core.cotas_dos_cantos(colocacao, obstaculos, self._comprimento,
                                                  _teto(context.scene, self._parede))
            unidade = units.get_scene_length_unit(context.scene)
            fmt = lambda v: units.format_length(v, unidade) if v is not None else "—"  # noqa: E731
            texto = tr("Aéreo na parede | Anterior {} | Posterior {} | Inferior {} | Superior {} | "
                       "Botão direito no armário: afastamento | Clique confirma | Esc cancela").format(
                fmt(valores.anterior), fmt(valores.posterior), fmt(valores.inferior),
                fmt(valores.superior))
            context.area.header_text_set(texto)
        except (AttributeError, ReferenceError, RuntimeError):
            pass

    def _draw(self):
        """Linhas de cota no overlay GPU: dos 4 cantos ao obstáculo ou ao fim da parede mais próximo.

        Desenho GPU não é testável headless — o ensaio ao vivo (só o Leonardo) confere as linhas.
        """
        try:
            from bpy_extras import view3d_utils as _v3d  # type: ignore

            from ..canvas2d import draw
        except (AttributeError, ImportError, ReferenceError):
            return
        try:
            regiao, dados = self._regiao, self._rv3d
            if regiao is None or dados is None or self._parede is None:
                return
            colocacao = self._colocacao_atual()
            obstaculos = _obstaculos(self._parede, {self._raiz}, float(self._raiz.location.z),
                                     self._altura)
            esquerda, direita = cotas.limits(colocacao, obstaculos, self._comprimento)
            teto = _teto(bpy.context.scene, self._parede)
            matriz = self._parede.matrix_world
            meio_z = colocacao.z0 + colocacao.height / 2.0
            meio_y = colocacao.back_y - self._profundidade / 2.0
            frente_y = colocacao.back_y - self._profundidade
            centro_x = colocacao.x0 + colocacao.width / 2.0
            linhas = [((colocacao.x0, meio_y, meio_z), (esquerda, meio_y, meio_z)),
                     ((colocacao.x0 + colocacao.width, meio_y, meio_z),
                      (direita, meio_y, meio_z)),
                     ((centro_x, frente_y, colocacao.z0), (centro_x, frente_y, 0.0)),
                     ((centro_x, frente_y, colocacao.z0 + colocacao.height),
                      (centro_x, frente_y, teto))]
            unidade = units.get_scene_length_unit(bpy.context.scene)
            valores = aereo_core.cotas_dos_cantos(colocacao, obstaculos, self._comprimento, teto)
            rotulos = [units.format_length(valores.anterior, unidade),
                       units.format_length(valores.posterior, unidade),
                       units.format_length(valores.inferior, unidade),
                       units.format_length(valores.superior, unidade)]
            shader = draw.begin()
            for (inicio, fim), rotulo in zip(linhas, rotulos):
                p0 = _v3d.location_3d_to_region_2d(regiao, dados, matriz @ Vector(inicio))
                p1 = _v3d.location_3d_to_region_2d(regiao, dados, matriz @ Vector(fim))
                if p0 is None or p1 is None:
                    continue
                draw.lines(shader, draw.dashed((p0[0], p0[1]), (p1[0], p1[1])), draw.COLORS['moving'])
                draw.text((p0[0] + p1[0]) / 2.0 + 6, (p0[1] + p1[1]) / 2.0 + 6, rotulo,
                          draw.COLORS['text'])
            draw.end()
        except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
            return

    # Saída -----------------------------------------------------------------------------------------------------
    def _acertou_armario(self, context, event):
        """True quando o botão direito caiu em cima do armário (raiz ou peça dele)."""
        _ponto, objeto = self._raio_sem_esconder(context, event)
        while objeto is not None:
            if objeto is self._raiz:
                return True
            objeto = objeto.parent
        return False

    def _sair(self, context, confirmar):
        if self._handle is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            except (AttributeError, ReferenceError, RuntimeError, ValueError):
                pass
            self._handle = None
        if not confirmar:
            pai, local, rotacao, inverso = self._original
            try:
                self._raiz.parent = pai
                self._raiz.matrix_parent_inverse = inverso
                self._raiz.location = local
                self._raiz.rotation_euler = rotacao
            except (AttributeError, ReferenceError, RuntimeError):
                pass
        try:
            context.area.header_text_set(None)
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        return {'FINISHED'} if confirmar else {'CANCELLED'}

    def modal(self, context, event):
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            return {'PASS_THROUGH'}
        if event.type == 'MOUSEMOVE':
            ponto, objeto = self._raio(context, event)
            if ponto is not None:
                self._mover(context, ponto, objeto)
                self._header(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            return self._sair(context, True)
        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
            if self._acertou_armario(context, event):
                try:
                    bpy.ops.caffmob.aereo_afastamento('INVOKE_DEFAULT')
                except Exception:
                    pass        # sem janela (fundo): o diálogo não abre e o modal continua
                return {'RUNNING_MODAL'}
            return self._sair(context, False)
        if event.type == 'ESC' and event.value == 'PRESS':
            return self._sair(context, False)
        return {'RUNNING_MODAL'}

    def cancel(self, context):
        """O Blender interrompeu o modal: o armário volta para onde estava."""
        try:
            self._sair(context, False)
        except (AttributeError, ReferenceError, RuntimeError):
            pass


class BTM_OT_AereoAfastamento(bpy.types.Operator):
    """Pede o afastamento da parede do armário aéreo (mm por padrão, com unidade opcional)"""
    bl_idname = "caffmob.aereo_afastamento"
    bl_label = "Afastamento da parede"
    bl_options = {'REGISTER', 'UNDO'}

    distancia: bpy.props.StringProperty(name="Afastamento", default="")  # type: ignore

    @classmethod
    def poll(cls, context):
        return _raiz(context) is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.label(text=tr("Afastamento do fundo do armário até a face da parede."))
        layout.label(text=tr("Milímetros por padrão; pode digitar a unidade (mm, cm, m)."))
        layout.prop(self, "distancia", text=tr("Afastamento"))

    def execute(self, context):
        raiz = _raiz(context)
        if raiz is None:
            return {'CANCELLED'}
        valor = aereo_core.parse_distancia(self.distancia)
        if valor is None:
            self.report({'WARNING'}, tr("Medida inválida: digite um número, com a unidade opcional "
                                        "(ex.: 50, 50 mm, 5 cm, 0,05 m)."))
            return {'CANCELLED'}
        if raiz.parent is None or not raiz.parent.get('IS_WALL_BP'):
            self.report({'WARNING'}, tr("O armário precisa estar numa parede para afastar."))
            return {'CANCELLED'}
        raiz.location.y = -valor
        try:
            bpy.ops.ed.undo_push(message=tr("Aéreo: afastamento da parede"))
        except RuntimeError:
            pass
        self.report({'INFO'}, tr("Afastamento da parede: {}").format(
            units.format_length(valor, units.get_scene_length_unit(context.scene))))
        return {'FINISHED'}


classes = (BTM_OT_MoverAereoNaParede, BTM_OT_AereoAfastamento)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
