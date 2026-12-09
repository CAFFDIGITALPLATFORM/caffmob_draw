"""Definir o origin do armário em L (Leonardo, 2026-12-09 12:12 -03).

O problema, nas palavras dele: "o origin nesse conjunto de elementos fica impossivel". A raiz do L
é um vazio no centro inferior do braço da frente; o pivô "Bounding Box Center" põe o gizmo no
centro da caixa — que no L cai no vão morto, onde não dá para agarrar nem usar como pivô. O
"Affect Only Origins" nativo não resolve para este conjunto: ele move a location da raiz e
compensa as matrizes locais das filhas, mas a regeneração seguinte reconstrói as filhas no
referencial padrão, sem a compensação, e o armário inteiro salta; além disso o pivô continua no
centro da caixa, então o gizmo continua no vão morto mesmo com o origin movido.

O que este operador faz, em vez disso: guarda o deslocamento do origin no spec (`btm_armario`,
`origem_dx_mm/dy_mm/dz_mm`, em mm, no referencial local da raiz) e move a raiz e as peças juntas,
sem mover a geometria no mundo — `build.gerar` desloca cada peça de -offset, então o origin
escolhido sobrevive à regeneração. Ao definir, o pivô vai para "Active Element" e a raiz fica
ativa: escalar, aumentar e mover o conjunto pivotam sempre no origin, e não no centro da caixa.

Alvos: clicar num ponto da viewport (modal, com snap aos cantos da pegada do L), a quina interna
do L, o canto da parede, o Cursor 3D ou redefinir para o centro. O clique só vale numa peça do
próprio armário; sem viewport (scripts, `--background`), use um alvo nomeado.
"""

import bpy  # type: ignore
from bpy_extras import view3d_utils  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from ..data.i18n import tr

# Distância máxima (mm) do clique a um canto da pegada para o snap agarrar o canto.
SNAP_MM = 50.0
_IDENTIDADE = Matrix.Identity(4)

ALVOS = (('CLIQUE', "Clicar na viewport", "Escolher o ponto clicando numa peça do armário"),
         ('QUINA_INTERNA', "Quina interna do L",
          "O canto côncavo do L, onde os dois braços se encontram"),
         ('CANTO_PAREDE', "Canto da parede", "O canto de trás do braço lateral, encostado na parede"),
         ('CURSOR_3D', "Cursor 3D", "A posição do Cursor 3D"),
         ('CENTRO', "Redefinir (centro)", "Volta o origin para o ponto padrão"))


def _raiz_l(context):
    """Raiz do L do objeto ativo (a própria raiz ou o dono da peça), ou None."""
    camada = getattr(context, 'view_layer', None)
    obj = camada.objects.active if camada is not None else None
    if obj is None:
        return None
    from . import build as build_mod

    raiz = build_mod.raiz_de(obj)
    if raiz is None:
        return None
    if str(getattr(raiz.btm_armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    return raiz


def _medidas_l(raiz):
    """(largura, profundidade, medida_a, medida_b, lado) do L em mm, ou None sem o spec."""
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return None
    return (float(armario.largura), float(armario.profundidade), float(armario.medida_a_mm),
            float(armario.medida_b_mm), str(getattr(armario, 'corner_side', 'ESQ') or 'ESQ').upper())


def _pegada_local(raiz):
    """Os 6 cantos da pegada do L no plano do piso, em mm, no referencial local ATUAL da raiz.

    DIR (braço lateral à direita, +x): o vão morto fica entre (W/2−B, 0) e (W/2, P−A); ESQ espelha
    em x. Confirmado na sonda 2026-12-09 (L 650×607.56, A/B 300: quina em (25, 0), canto da parede
    em (325, 307.56)). O referencial é o atual — o spec menos o offset do origin — então a pegada
    continua sendo a geometria mesmo depois de o origin se mover.
    """
    medidas = _medidas_l(raiz)
    if medidas is None:
        return []
    largura, profundidade, a, b, lado = medidas
    x0, x1 = -largura / 2.0, largura / 2.0
    y0, y1 = -a, profundidade - a
    if lado == 'DIR':
        cantos = [(x0, y0), (x1, y0), (x1, y1), (x1 - b, y1), (x1 - b, 0.0), (x0, 0.0)]
    else:
        cantos = [(x1, y0), (x0, y0), (x0, y1), (x0 + b, y1), (x0 + b, 0.0), (x1, 0.0)]
    offset = _deslocamento_origem(raiz) * 1000.0
    return [(x - offset.x, y - offset.y) for x, y in cantos]


def _alvo_local(raiz, alvo):
    """Ponto do alvo nomeado em mm, no referencial local ATUAL da raiz (z = 0, no piso), ou None.

    A quina interna é o 5º canto da pegada e o canto da parede é o 3º; o centro é o ponto padrão
    (0, 0, 0) menos o offset — definir o centro duas vezes não move nada (idempotente). O z é o do
    piso no referencial atual (-offset.z), não zero.
    """
    pegada = _pegada_local(raiz)
    if not pegada:
        return None
    offset = _deslocamento_origem(raiz) * 1000.0
    if alvo == 'QUINA_INTERNA':
        return (pegada[4][0], pegada[4][1], -offset.z)
    if alvo == 'CANTO_PAREDE':
        return (pegada[2][0], pegada[2][1], -offset.z)
    if alvo == 'CENTRO':
        return (-offset.x, -offset.y, -offset.z)
    return None


def _pontos_snap_mundo(raiz):
    """Cantos da pegada do L no piso e no topo, em metros no mundo (para o snap do clique)."""
    pegada = _pegada_local(raiz)
    if not pegada:
        return []
    altura = float(getattr(raiz.btm_armario, 'altura', 0.0) or 0.0)
    offset_z = _deslocamento_origem(raiz).z * 1000.0
    matriz = raiz.matrix_world
    return [matriz @ Vector((x / 1000.0, y / 1000.0, (z - offset_z) / 1000.0))
            for x, y in pegada for z in (0.0, altura)]


def _snap(ponto_mundo, pontos_mundo, tolerancia_mm=SNAP_MM):
    """O ponto de snap mais próximo dentro da tolerância, ou o próprio ponto clicado."""
    melhor, melhor_dist = None, float(tolerancia_mm) / 1000.0
    for candidato in pontos_mundo:
        distancia = (candidato - ponto_mundo).length
        if distancia <= melhor_dist:
            melhor, melhor_dist = candidato, distancia
    return melhor if melhor is not None else ponto_mundo


def _deslocamento_origem(raiz):
    """Deslocamento do origin guardado no spec (mm, referencial local da raiz), em metros."""
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return Vector((0.0, 0.0, 0.0))
    return Vector((float(getattr(armario, 'origem_dx_mm', 0.0) or 0.0),
                   float(getattr(armario, 'origem_dy_mm', 0.0) or 0.0),
                   float(getattr(armario, 'origem_dz_mm', 0.0) or 0.0))) / 1000.0


def _definir_origem(raiz, ponto_mundo):
    """Move o origin da raiz para `ponto_mundo` (metros, no mundo) sem mover a geometria.

    O deslocamento local é somado ao guardado no spec; a raiz vai para o ponto e cada peça filha
    direta (matriz inversa identidade, como as gera o `build.gerar`) é deslocada de
    -deslocamento local. Devolve o deslocamento local em metros.
    """
    matriz = raiz.matrix_world
    deslocamento_local = matriz.inverted() @ Vector(ponto_mundo)  # o origin local é (0, 0, 0)
    armario = raiz.btm_armario
    novo = _deslocamento_origem(raiz) + deslocamento_local
    armario.origem_dx_mm = novo.x * 1000.0
    armario.origem_dy_mm = novo.y * 1000.0
    armario.origem_dz_mm = novo.z * 1000.0
    raiz.location = Vector(ponto_mundo)
    for filho in raiz.children:
        if filho.matrix_parent_inverse != _IDENTIDADE:
            continue
        filho.location -= deslocamento_local
    return deslocamento_local


def _ativar_origem(context, raiz):
    """Deixa a raiz ativa e o pivô no elemento ativo: o gizmo senta no origin."""
    try:
        context.view_layer.objects.active = raiz
    except (AttributeError, RuntimeError):
        pass
    try:
        context.scene.tool_settings.transform_pivot_point = 'ACTIVE_ELEMENT'
    except (AttributeError, RuntimeError):
        pass


def _ponto_do_clique(context, regiao, rv3d, raiz, mouse_region):
    """Ponto clicado na viewport com snap aos cantos da pegada, ou None sem acerto no armário."""
    origem = view3d_utils.region_2d_to_origin_3d(regiao, rv3d, mouse_region)
    direcao = view3d_utils.region_2d_to_vector_3d(regiao, rv3d, mouse_region)
    acerto, ponto, _normal, _indice, obj, _matriz = context.scene.ray_cast(
        context.evaluated_depsgraph_get(), origem, direcao)
    if not acerto or ponto is None or obj is None:
        return None
    if obj is not raiz and obj.parent is not raiz:
        return None
    return _snap(Vector(ponto), _pontos_snap_mundo(raiz))


def _area_3d(context):
    """(área, região) de uma Vista 3D na janela atual ou em qualquer janela aberta."""
    area = getattr(context, 'area', None)
    if area is not None and area.type == 'VIEW_3D':
        regiao = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if regiao is not None:
            return area, regiao
    janela = getattr(context, 'window', None)
    if janela is not None:
        for area in janela.screen.areas:
            if area.type == 'VIEW_3D':
                regiao = next((r for r in area.regions if r.type == 'WINDOW'), None)
                if regiao is not None:
                    return area, regiao
    return None, None


class BTM_OT_OrigemDefinir(bpy.types.Operator):
    """Move o origin do armário em L para onde o usuário quiser (quina, canto, cursor ou clique)"""

    bl_idname = "caffmob.origem_definir"
    bl_label = "Definir origem do armário"
    bl_options = {'REGISTER', 'UNDO'}

    alvo: bpy.props.EnumProperty(name="Alvo", items=ALVOS, default='CLIQUE')  # type: ignore

    _raiz = None
    _area = None
    _regiao = None
    _rv3d = None

    @classmethod
    def poll(cls, context):
        return _raiz_l(context) is not None

    def invoke(self, context, event):
        if self.alvo != 'CLIQUE':
            return self.execute(context)
        area, regiao = _area_3d(context)
        if area is None or regiao is None:
            self.report({'WARNING'}, tr("Sem viewport 3D para clicar: use um alvo nomeado"))
            return {'CANCELLED'}
        self._raiz = _raiz_l(context)
        if self._raiz is None:
            return {'CANCELLED'}
        self._area, self._regiao, self._rv3d = area, regiao, regiao.data
        self._area.header_text_set(tr("Clique no ponto do novo origin · Esc: cancelar"))
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        raiz = _raiz_l(context)
        if raiz is None:
            self.report({'WARNING'}, tr("Selecione um armário em L"))
            return {'CANCELLED'}
        if self.alvo == 'CLIQUE':
            self.report({'WARNING'}, tr("Clique num ponto da viewport para definir o origin"))
            return {'CANCELLED'}
        if self.alvo == 'CURSOR_3D':
            ponto = Vector(context.scene.cursor.location)
        else:
            local = _alvo_local(raiz, self.alvo)
            if local is None:
                return {'CANCELLED'}
            ponto = raiz.matrix_world @ Vector((local[0] / 1000.0, local[1] / 1000.0,
                                               local[2] / 1000.0))
        _definir_origem(raiz, ponto)
        _ativar_origem(context, raiz)
        self.report({'INFO'}, tr("Origin movido para {}").format(
            ", ".join(f"{v * 1000.0:.0f}" for v in ponto)))
        return {'FINISHED'}

    def _limpar(self):
        if self._area is not None:
            try:
                self._area.header_text_set(None)
            except (AttributeError, ReferenceError):
                pass
        self._area = None
        self._regiao = None
        self._rv3d = None
        self._raiz = None

    def modal(self, context, event):
        if self._raiz is None or self._regiao is None or self._rv3d is None:
            self._limpar()
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            ponto = _ponto_do_clique(context, self._regiao, self._rv3d, self._raiz,
                                     (event.mouse_region_x, event.mouse_region_y))
            if ponto is None:
                self.report({'WARNING'}, tr("Clique numa peça do armário"))
                return {'RUNNING_MODAL'}
            _definir_origem(self._raiz, ponto)
            _ativar_origem(context, self._raiz)
            self._limpar()
            self.report({'INFO'}, tr("Origin movido"))
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._limpar()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


classes = (BTM_OT_OrigemDefinir,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
