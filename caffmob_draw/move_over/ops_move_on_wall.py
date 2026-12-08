"""Arrastar o módulo só no plano da sua parede (T036; RF-34, D-17).

`caffmob.move_on_wall` (modal): o módulo segue o mouse ao longo da parede (X local); com Shift, sobe e desce (Z).
O afastamento da parede não muda. Com "Evitar Sobreposição" ligado, o módulo para no vizinho da mesma faixa de altura
e nas pontas da parede (`measure/cotas.slide`, `PlacementMixin.avoid_overlap`); a altura prende no piso e no teto.

Como no Promob (vídeo de 2026-12-08, §6): o sólido fica na posição original durante o gesto e um fantasma verde em
wireframe mostra a pegada no destino; as 4 cotas (anterior, posterior, inferior, superior) são desenhadas ao vivo no
viewport a partir do fantasma e os campos de cota do painel leem o destino (prévia em `measure/scene_cotas`).
Botão direito troca a parede (o plano de inserção) sem soltar; clique confirma (um passo de desfazer); Esc volta à
posição original.
"""

import bpy  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from mathutils import Matrix, Vector  # type: ignore
from mathutils.geometry import intersect_line_plane  # type: ignore

from ..data.i18n import tr
from ..data import units
from ..measure import cotas, scene_cotas

COR_FANTASMA = (0.25, 0.85, 0.35, 0.95)  # verde do fantasma (Promob: wireframe verde da pegada no destino)


def arestas_fantasma(colocacao, profundidade):
    """12 arestas da caixa do módulo no referencial da parede (x0..x1, y fundo..frente, z0..z1).

    Python puro (sem `bpy`): o teste confere a geometria do fantasma sem precisar renderizar.
    """
    x0, x1 = colocacao.x0, colocacao.x0 + colocacao.width
    y_atras, y_frente = colocacao.back_y, colocacao.back_y - profundidade
    z0, z1 = colocacao.z0, colocacao.z0 + colocacao.height
    cantos = [(x0, y_atras, z0), (x1, y_atras, z0), (x1, y_frente, z0), (x0, y_frente, z0),
              (x0, y_atras, z1), (x1, y_atras, z1), (x1, y_frente, z1), (x0, y_frente, z1)]
    pares = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
             (0, 4), (1, 5), (2, 6), (3, 7)]
    return [(cantos[i], cantos[j]) for i, j in pares]


def linhas_cota(colocacao, valores, limites, teto, profundidade):
    """4 linhas de cota do fantasma, no referencial da parede: (nome, início, fim, valor em metros).

    Anterior/posterior na meia-altura, do módulo ao limite (vizinho ou fim da parede); inferior/superior no meio do
    módulo, da base ao piso e do topo ao teto. Python puro (sem `bpy`).
    """
    esquerda, direita = limites
    meio_z = colocacao.z0 + colocacao.height / 2.0
    meio_y = colocacao.back_y - profundidade / 2.0
    frente_y = colocacao.back_y - profundidade
    centro_x = colocacao.x0 + colocacao.width / 2.0
    return [
        ('anterior', (colocacao.x0, meio_y, meio_z), (esquerda, meio_y, meio_z), valores.anterior),
        ('posterior', (colocacao.x0 + colocacao.width, meio_y, meio_z), (direita, meio_y, meio_z),
         valores.posterior),
        ('inferior', (centro_x, frente_y, colocacao.z0), (centro_x, frente_y, 0.0), valores.inferior),
        ('superior', (centro_x, frente_y, colocacao.z0 + colocacao.height), (centro_x, frente_y, teto),
         valores.superior),
    ]


def _module_cotas(context):
    obj = context.active_object
    mc = scene_cotas.for_object(obj, context.scene) if obj is not None else None
    return mc if mc is not None and mc.on_wall else None


def _eh_l(raiz):
    """O armário é em L (o snap ao canto só vale para ele)."""
    if raiz is None:
        return False
    armario = getattr(raiz, 'btm_armario', None)
    return armario is not None and str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() == 'L'


def _parede_do_objeto(obj):
    """Parede (IS_WALL_BP, com modificador) do objeto ou de um pai dele, ou None."""
    from .. import hb_types

    while obj is not None:
        if obj.get('IS_WALL_BP'):
            try:
                if hb_types.GeoNodeWall(obj).has_modifier():
                    return obj
            except Exception:
                pass
        obj = obj.parent
    return None


def _comprimento_da_parede(parede):
    """Comprimento da parede (m) pelo modificador Geometry Nodes."""
    from .. import hb_types

    return float(hb_types.GeoNodeWall(parede).get_input('Length'))


class BTM_OT_MoveOnWall(bpy.types.Operator):
    """Arrasta o módulo ao longo da parede em que ele está, sem afastá-lo dela (Shift: altura)"""
    bl_idname = "caffmob.move_on_wall"
    bl_label = "Mover na Parede"
    bl_options = {'REGISTER', 'UNDO'}

    _handle = None

    @classmethod
    def poll(cls, context):
        return (context.area is not None and context.area.type == 'VIEW_3D' and context.mode == 'OBJECT'
                and _module_cotas(context) is not None)

    def invoke(self, context, event):
        self.mc = _module_cotas(context)
        self.original = (self.mc.root.parent, self.mc.root.location.copy(),
                         self.mc.root.rotation_euler.copy(), self.mc.root.matrix_parent_inverse.copy())
        self.start = self.mc.placement
        self.pending = self.start
        self.pending_wall = self.mc.wall
        self.pending_length = self.mc.wall_length
        self.grab = self._wall_point(context, event)
        if self.grab is None:
            self.report({'WARNING'}, "Não foi possível projetar o mouse na parede.")
            return {'CANCELLED'}
        self._region = getattr(context, 'region', None)
        self._rv3d = getattr(context, 'region_data', None)
        self._handle = None
        scene_cotas.definir_preview(self.mc.root, self.pending_wall, self.pending,
                                    self.pending_length, self.mc.ceiling)
        try:
            self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW', 'POST_PIXEL')
        except (AttributeError, ReferenceError, RuntimeError):
            self._handle = None
        context.window_manager.modal_handler_add(self)
        self._header(context)
        return {'RUNNING_MODAL'}

    def _wall_point(self, context, event):
        """Ponto do mouse no plano da frente do módulo, no referencial da parede do destino."""
        # Também chamado pelo botão do painel lateral: usa sempre a região principal da viewport.
        region = next((r for r in context.area.regions if r.type == 'WINDOW'), None)
        rv3d = context.area.spaces.active.region_3d
        if region is None or rv3d is None:
            return None
        mouse = (event.mouse_x - region.x, event.mouse_y - region.y)
        origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, mouse)
        vector = view3d_utils.region_2d_to_vector_3d(region, rv3d, mouse)
        matrix = self.pending_wall.matrix_world
        front_y = self.pending.back_y - self.mc.depth
        point = matrix @ Vector((0.0, front_y, 0.0))
        normal = (matrix.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        hit = intersect_line_plane(origin, origin + vector * 1.0e6, point, normal)
        return matrix.inverted() @ hit if hit is not None else None

    def _raio(self, context, event):
        """(ponto, objeto) do raio do mouse, sem bater no próprio módulo; (None, None) sem região.

        Os testes headless trocam este método por um que injeta o ponto (padrão 039).
        """
        regiao, dados = getattr(context, 'region', None), getattr(context, 'region_data', None)
        if regiao is None or dados is None:
            return None, None
        raiz = self.mc.root
        escondidos = []
        try:
            for obj in [raiz] + list(raiz.children_recursive):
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

    def _parede_sob_mouse(self, context, ponto, objeto):
        """Parede sob o mouse: a do objeto atingido, ou a mais próxima na planta (GAP-ARRASTE-04)."""
        from ..operators import doors_windows as dw

        parede = _parede_do_objeto(objeto)
        if parede is not None:
            return parede
        if ponto is not None:
            return dw.parede_mais_proxima_xy(context, ponto)
        return None

    def _mc_pendente(self, context):
        """ModuleCotas do destino (prévia); sem prévia, o do sólido (o teste de fumaça chama `_move` direto)."""
        try:
            mc = scene_cotas.for_object(self.mc.root, context.scene)
        except (AttributeError, ReferenceError, ValueError):
            mc = None
        return mc if mc is not None else self.mc

    def modal(self, context, event):
        try:
            if context.area is not None:
                context.area.tag_redraw()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            return {'PASS_THROUGH'}
        if event.type == 'MOUSEMOVE':
            point = self._wall_point(context, event)
            if point is not None:
                self._move(context, point, event.shift)
            return {'RUNNING_MODAL'}
        if event.type in {'LEFTMOUSE', 'RET', 'NUMPAD_ENTER'} and event.value == 'PRESS':
            return self._confirmar(context)
        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
            self._trocar_de_parede(context, event)
            return {'RUNNING_MODAL'}
        if event.type == 'ESC' and event.value == 'PRESS':
            return self._cancelar(context)
        return {'RUNNING_MODAL'}

    def _move(self, context, point, vertical):
        """Atualiza a colocação pendente (o fantasma); o sólido só se move ao confirmar."""
        from ..hb_placement import PlacementMixin

        mc = self._mc_pendente(context)
        if vertical:
            teto = mc.ceiling
            maximo = max(0.0, teto - self.pending.height)
            z0 = max(0.0, min(maximo, self.start.z0 + point.z - self.grab.z))
            new = self.pending._replace(z0=z0)
        else:
            target = self.start.x0 + point.x - self.grab.x
            x0 = cotas.slide(self.pending, mc.obstacles(), mc.wall_length, target,
                             PlacementMixin.avoid_overlap(context))
            # Snap magnético ao canto (mockup do editor em L): perto da ponta esquerda da parede
            # (x = 0), o armário em L encosta nela. Só quando o `slide` não desviou o alvo (sem
            # obstáculo nem fim de parede no caminho) — senão o snap pularia para cima do vizinho.
            # Só no L, para não mudar o arraste dos outros armários.
            if _eh_l(self.mc.root) and x0 == target:
                from ..armario_v2 import posicao as posicao_mod

                x0 = posicao_mod.encaixar_no_canto(x0 * 1000.0) / 1000.0
            new = self.pending._replace(x0=x0)
        self.pending = new
        scene_cotas.definir_preview(self.mc.root, self.pending_wall, new, self.pending_length, mc.ceiling)
        self._header(context)

    def _trocar_de_parede(self, context, event):
        """Botão direito: troca a parede do destino (o plano de inserção) sem soltar o arraste.

        A parede é a que está sob o mouse (raio, ou a mais próxima na planta); sem parede sob o mouse, nada muda.
        A altura e o afastamento são mantidos; a pegada é refeita na parede nova.
        """
        ponto, objeto = self._raio(context, event)
        parede = self._parede_sob_mouse(context, ponto, objeto)
        if parede is None or parede is self.pending_wall:
            return
        try:
            comprimento = _comprimento_da_parede(parede)
        except (AttributeError, ReferenceError, ValueError):
            return
        local = parede.matrix_world.inverted() @ Vector(ponto) if ponto is not None else None
        teto = scene_cotas.ceiling_height(context.scene, parede)
        z0 = max(0.0, min(max(0.0, teto - self.pending.height), self.pending.z0))
        x0_alvo = local.x - self.pending.width / 2.0 if local is not None else self.pending.x0
        # Obstáculos da parede nova na altura do destino: a prévia provisória faz `for_object` lê-los.
        provisorio = self.pending._replace(x0=x0_alvo, z0=z0)
        scene_cotas.definir_preview(self.mc.root, parede, provisorio, comprimento, teto)
        mc = self._mc_pendente(context)
        from ..hb_placement import PlacementMixin

        x0 = cotas.slide(provisorio, mc.obstacles(), comprimento, x0_alvo,
                         PlacementMixin.avoid_overlap(context))
        novo = provisorio._replace(x0=x0)
        self.pending_wall = parede
        self.pending_length = comprimento
        self.pending = novo
        self.start = novo
        if local is not None:
            self.grab = Vector((local.x, 0.0, local.z - z0))
        scene_cotas.definir_preview(self.mc.root, parede, novo, comprimento, teto)
        self._header(context)

    def _aplicar_pendente(self, context):
        """Escreve a colocação pendente no sólido (re-hospeda se a parede trocou)."""
        raiz = self.mc.root
        if self.pending_wall is not self.mc.wall:
            self._re_hospedar(self.pending_wall)
        raiz.location = (self.pending.x0, self.pending.back_y, self.pending.z0)
        raiz.rotation_euler = (0.0, 0.0, 0.0)

    def _re_hospedar(self, parede):
        """O módulo vira filho de `parede`, com a localização no referencial dela (o padrão da porta e do aéreo)."""
        try:
            bpy.context.view_layer.update()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        raiz = self.mc.root
        mundo = raiz.matrix_world.copy()
        raiz.parent = parede
        try:
            raiz.matrix_parent_inverse = Matrix.Identity(4)
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        raiz.matrix_world = mundo
        raiz.rotation_euler = (0.0, 0.0, 0.0)

    def _restaurar_original(self):
        """O sólido volta ao pai, à posição, à rotação e ao inverso de antes do arraste."""
        pai, local, rotacao, inverso = self.original
        try:
            raiz = self.mc.root
            raiz.parent = pai
            raiz.matrix_parent_inverse = inverso
            raiz.location = local
            raiz.rotation_euler = rotacao
        except (AttributeError, ReferenceError, RuntimeError):
            pass

    def _header(self, context):
        try:
            mc = self._mc_pendente(context)
            values = mc.compute()
        except (AttributeError, ReferenceError, ValueError):
            return
        unit = units.get_scene_length_unit()
        fmt = lambda v: units.format_length(v, unit) if v is not None else "—"  # noqa: E731
        try:
            context.area.header_text_set(
                tr("Parede {} | Anterior {} | Posterior {} | Inferior {} | Superior {} | Shift: altura | "
                   "Botão direito: trocar de parede | Clique confirma | Esc cancela").format(
                    self.pending_wall.name, fmt(values.anterior), fmt(values.posterior),
                    fmt(values.inferior), fmt(values.superior)))
        except (AttributeError, ReferenceError, RuntimeError):
            pass

    def _draw(self):
        """Fantasma verde da pegada no destino + as 4 cotas ao vivo (o desenho GPU não é testável headless)."""
        try:
            import gpu  # type: ignore
            from bpy_extras import view3d_utils as _v3d  # type: ignore

            from ..canvas2d import draw
        except (AttributeError, ImportError, ReferenceError):
            return
        try:
            regiao, dados = self._region, self._rv3d
            if regiao is None or dados is None or self.pending_wall is None:
                return
            colocacao = self.pending
            matriz = self.pending_wall.matrix_world
            mc = self._mc_pendente(bpy.context)
            valores = mc.compute()
            esquerda, direita = cotas.limits(colocacao, mc.obstacles(), self.pending_length)
            teto = mc.ceiling
            linhas = linhas_cota(colocacao, valores, (esquerda, direita), teto, self.mc.depth)

            def projetar(ponto_local):
                return _v3d.location_3d_to_region_2d(regiao, dados, matriz @ Vector(ponto_local))

            shader = draw.begin()
            gpu.state.line_width_set(2.0)
            # Fantasma: as 12 arestas da caixa do módulo no destino, em verde.
            segmentos = []
            for inicio, fim in arestas_fantasma(colocacao, self.mc.depth):
                p0, p1 = projetar(inicio), projetar(fim)
                if p0 is None or p1 is None:
                    continue
                segmentos += [p0, p1]
            draw.lines(shader, segmentos, COR_FANTASMA)
            # Cotas: 4 linhas tracejadas com rótulos (o mesmo desenho do aéreo).
            unidade = units.get_scene_length_unit(bpy.context.scene)
            for _nome, inicio, fim, valor in linhas:
                p0, p1 = projetar(inicio), projetar(fim)
                if p0 is None or p1 is None or valor is None:
                    continue
                draw.lines(shader, draw.dashed((p0[0], p0[1]), (p1[0], p1[1])), draw.COLORS['moving'])
                draw.text((p0[0] + p1[0]) / 2.0 + 6, (p0[1] + p1[1]) / 2.0 + 6,
                          units.format_length(valor, unidade), draw.COLORS['text'])
            gpu.state.line_width_set(1.0)
            draw.end()
        except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
            return

    def _confirmar(self, context):
        """Clique: o sólido vai para o destino (troca de parede incluída) e o modal termina."""
        self._aplicar_pendente(context)
        return self._sair(context, {'FINISHED'})

    def _cancelar(self, context):
        """Esc: o sólido volta para onde estava (ele nunca se moveu durante o gesto) e o modal termina."""
        self._restaurar_original()
        return self._sair(context, {'CANCELLED'})

    def _sair(self, context, resultado):
        """Limpa a prévia, o desenho do fantasma e o cabeçalho em todas as saídas."""
        scene_cotas.limpar_preview()
        if getattr(self, '_handle', None) is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            except (AttributeError, ReferenceError, RuntimeError, ValueError):
                pass
            self._handle = None
        try:
            if context.area is not None:
                context.area.header_text_set(None)
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        return resultado

    def cancel(self, context):
        """O Blender interrompeu o modal: o módulo volta para onde estava e o fantasma some."""
        try:
            self._restaurar_original()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        try:
            self._sair(context, {'CANCELLED'})
        except (AttributeError, ReferenceError, RuntimeError):
            pass


classes = (BTM_OT_MoveOnWall,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
