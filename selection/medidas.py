"""Medidas editáveis do componente selecionado (feature 011): largura, altura e profundidade no editor.

A seleção por componente já desenha a caixa e o texto das medidas na viewport (`component_overlay`), mas o número era
só leitura. Aqui ele vira **campo**: com a seleção por componente ligada, o objeto ativo (o vazio pai do móvel
importado — uma cama, uma cadeira, um eletrodoméstico — ou uma malha solta) ganha três campos na barra lateral que
leem o tamanho atual em milímetros e, ao serem editados, redimensionam a peça.

Como o tamanho é aplicado, e não o valor guardado:

* a caixa envolvente é medida **no referencial do próprio objeto** (o mesmo raciocínio do overlay, que mede no
  referencial do móvel girado) e multiplicada pela escala dele;
* a escrita divide o alvo pelo tamanho atual e multiplica a escala do eixo — o vazio pai leva as peças filhas junto,
  a malha solta leva a si própria. Nada é "aplicado" (apply transform): continua editável.

Fica de fora o que já tem editor próprio: o armário v2 (spec e construtor) e as peças dele.
"""

import bpy  # type: ignore

from ..data.i18n import tr

CAMPOS = ('largura', 'altura', 'profundidade')
# Eixo dos campos: largura é X, altura é Z e profundidade é Y — a mesma ordem do texto do overlay.
EIXOS = {'largura': 0, 'altura': 2, 'profundidade': 1}


def alvo(context):
    """Objeto cujas medidas o painel edita, ou `None`.

    Precisa da seleção por componente ligada e de um alvo simples: o vazio pai do conjunto ou uma malha solta. O
    armário v2 e as peças dele ficam de fora, porque têm construtor e spec próprios. `btm_armario_parte` existe em
    todo Object (é ponteiro no tipo), então a peça é reconhecida pelo `uid` gravado nela.
    """
    cena = getattr(context, 'scene', None)
    camada = getattr(context, 'view_layer', None)
    if cena is None or camada is None or not getattr(cena, 'btm_component_select', False):
        return None
    obj = camada.objects.active
    if obj is None or obj.type not in {'MESH', 'EMPTY'}:
        return None
    if obj.get('btm_armario_v2_root'):
        return None
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is not None and (getattr(parte, 'uid', '') or getattr(parte, 'papel', '')):
        return None
    return obj


def _caixa_local(obj):
    """(lo, hi) da caixa envolvente no referencial do objeto, **sem** a escala dele (metros)."""
    from mathutils import Vector  # type: ignore
    if obj.type == 'MESH':
        pontos = [Vector(canto) for canto in obj.bound_box]
    else:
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


def medidas(obj):
    """(largura, altura, profundidade) em milímetros, ou `None` sem peça para medir."""
    if obj is None:
        return None
    caixa = _caixa_local(obj)
    if caixa is None:
        return None
    lo, hi = caixa
    escala = obj.scale
    bruto = ((hi[0] - lo[0]) * escala.x, (hi[1] - lo[1]) * escala.y, (hi[2] - lo[2]) * escala.z)
    return (round(bruto[0] * 1000.0, 1), round(bruto[2] * 1000.0, 1), round(bruto[1] * 1000.0, 1))


def aplicar(obj, largura=None, altura=None, profundidade=None):
    """Redimensiona o objeto (e as peças filhas) para as medidas pedidas, em milímetros."""
    atual = medidas(obj)
    if obj is None or atual is None:
        return False
    pedidos = {'largura': largura, 'altura': altura, 'profundidade': profundidade}
    escala = obj.scale.copy()
    mudou = False
    for campo, valor in pedidos.items():
        if valor is None or float(valor) <= 0.0:
            continue
        if atual[CAMPOS.index(campo)] <= 0.0:
            continue
        escala[EIXOS[campo]] *= float(valor) / atual[CAMPOS.index(campo)]
        mudou = True
    if mudou:
        obj.scale = escala
    return mudou



# Campos virtuais do painel: não guardam valor, leem e escrevem no alvo --------------------------------------------
def _ler(campo):
    valores = medidas(alvo(bpy.context))
    return 0.0 if valores is None else valores[CAMPOS.index(campo)] / 1000.0


def _travar(context=None):
    """A trava de proporção está ligada? Ela vive na cena (`btm_medida_componente.travar_proporcao`)."""
    cena = getattr(context or bpy.context, 'scene', None)
    campos = getattr(cena, 'btm_medida_componente', None)
    return bool(getattr(campos, 'travar_proporcao', False))


def _escrever(campo, valor):
    """Grava a medida no alvo; com a proporção travada, os outros dois eixos acompanham o mesmo fator."""
    obj = alvo(bpy.context)
    if obj is None:
        return
    pedido = float(valor) * 1000.0
    atual = medidas(obj)
    if _travar() and atual is not None and atual[CAMPOS.index(campo)] > 0.0:
        fator = pedido / atual[CAMPOS.index(campo)]
        aplicar(obj, largura=atual[0] * fator, altura=atual[1] * fator, profundidade=atual[2] * fator)
        return
    aplicar(obj, **{campo: pedido})


def _campo(campo, rotulo):
    return bpy.props.FloatProperty(name=rotulo, subtype='DISTANCE', unit='LENGTH', precision=1,
                                   get=lambda _self: _ler(campo),
                                   set=lambda _self, valor: _escrever(campo, valor), options=set())


class BTM_PG_MedidaComponente(bpy.types.PropertyGroup):
    """Medidas do componente selecionado (largura, altura e profundidade), em milímetros."""

    largura: _campo('largura', tr("Largura"))  # type: ignore
    altura: _campo('altura', tr("Altura"))  # type: ignore
    profundidade: _campo('profundidade', tr("Profundidade"))  # type: ignore
    travar_proporcao: bpy.props.BoolProperty(
        name=tr("Travar proporção"), default=False,
        description=tr("Editar uma medida redimensiona as outras duas no mesmo fator"))  # type: ignore


def _e_componente(obj):
    """Objeto que aceita as medidas do componente (nem armário v2, nem peça de armário)."""
    if obj is None or obj.type not in {'MESH', 'EMPTY'} or obj.get('btm_armario_v2_root'):
        return False
    parte = getattr(obj, 'btm_armario_parte', None)
    return not (parte is not None and (getattr(parte, 'uid', '') or getattr(parte, 'papel', '')))


class BTM_OT_MedidaComponenteAplicar(bpy.types.Operator):
    """Aplica as medidas do componente ativo em todos os componentes selecionados"""

    bl_idname = "caffmob.medida_componente_aplicar"
    bl_label = "Aplicar medida na seleção"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if alvo(context) is None:
            cls.poll_message_set(tr("Selecione um componente"))
            return False
        return True

    def execute(self, context):
        origem = alvo(context)
        valores = medidas(origem)
        if valores is None:
            return {'CANCELLED'}
        feitos = 0
        for obj in list(context.selected_objects):
            if obj is origem or not _e_componente(obj):
                continue
            if aplicar(obj, largura=valores[0], altura=valores[1], profundidade=valores[2]):
                feitos += 1
        if not feitos:
            self.report({'WARNING'}, tr("Nenhum outro componente selecionado para receber a medida"))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Medida aplicada em {} componente(s)").format(feitos))
        return {'FINISHED'}


def draw(layout, context):
    """Caixa das medidas, junto das cotas do selecionado; não desenha nada sem alvo."""
    obj = alvo(context)
    if obj is None:
        return
    valores = medidas(obj)
    caixa = layout.box()
    caixa.label(text=tr("Medidas do componente"), icon='DRIVER_DISTANCE')
    if valores is None:
        caixa.label(text=tr("Esta peça não tem geometria para medir"), icon='INFO')
        return
    caixa.label(text=tr("{} x {} x {} mm").format(f"{valores[0]:g}", f"{valores[1]:g}", f"{valores[2]:g}"),
                icon='FULLSCREEN_ENTER')
    campos = getattr(context.scene, 'btm_medida_componente', None)
    if campos is not None:
        coluna = caixa.column(align=True)
        coluna.prop(campos, 'largura', text=tr("Largura (mm)"))
        coluna.prop(campos, 'altura', text=tr("Altura (mm)"))
        coluna.prop(campos, 'profundidade', text=tr("Profundidade (mm)"))
        linha = caixa.row(align=True)
        linha.prop(campos, 'travar_proporcao', text="", toggle=True, emboss=False,
                   icon='LOCKED' if campos.travar_proporcao else 'UNLOCKED')
        linha.label(text=tr("Travar proporção"))
    caixa.operator("caffmob.medida_componente_aplicar", text=tr("Aplicar na seleção"), icon='DUPLICATE')
    dica = caixa.row()
    dica.enabled = False
    dica.label(text=tr("Editar aqui redimensiona a peça; Alt + clique escolhe só uma parte"))


classes = (BTM_PG_MedidaComponente, BTM_OT_MedidaComponenteAplicar)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if not hasattr(bpy.types.Scene, 'btm_medida_componente'):
        bpy.types.Scene.btm_medida_componente = bpy.props.PointerProperty(type=BTM_PG_MedidaComponente)


def unregister():
    if hasattr(bpy.types.Scene, 'btm_medida_componente'):
        delattr(bpy.types.Scene, 'btm_medida_componente')
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
