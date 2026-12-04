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


def _escrever(campo, valor):
    obj = alvo(bpy.context)
    if obj is not None:
        aplicar(obj, **{campo: float(valor) * 1000.0})


def _campo(campo, rotulo):
    return bpy.props.FloatProperty(name=rotulo, subtype='DISTANCE', unit='LENGTH', precision=1,
                                   get=lambda _self: _ler(campo),
                                   set=lambda _self, valor: _escrever(campo, valor), options=set())


class BTM_PG_MedidaComponente(bpy.types.PropertyGroup):
    """Medidas do componente selecionado (largura, altura e profundidade), em milímetros."""

    largura: _campo('largura', tr("Largura"))  # type: ignore
    altura: _campo('altura', tr("Altura"))  # type: ignore
    profundidade: _campo('profundidade', tr("Profundidade"))  # type: ignore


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
    dica = caixa.row()
    dica.enabled = False
    dica.label(text=tr("Editar aqui redimensiona a peça; Alt + clique escolhe só uma parte"))


classes = (BTM_PG_MedidaComponente,)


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