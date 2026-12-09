"""Calibração do veio da imagem (feature 067, onda 3; RF-061).

`caffmob.grain_calibrate` grava no material de imagem da peça ativa o eixo do veio na imagem fonte (H ou V) e refaz o
giro de todas as peças que usam esse material, num passo de Undo. H e V da peça não supõem imagem horizontal.
"""

import bpy  # type: ignore

from ..data.i18n import N_, tr
from . import grain


class BTM_OT_GrainCalibrate(bpy.types.Operator):
    """Diz em que eixo corre o veio na imagem da textura (H ou V); as peças com essa textura giram de novo"""
    bl_idname = 'caffmob.grain_calibrate'
    bl_label = N_("Calibrar o veio da imagem")
    bl_options = {'REGISTER', 'UNDO'}

    axis: bpy.props.EnumProperty(name=N_("Veio na imagem"), items=(
        ('H', N_("Horizontal"), N_("O veio corre na largura da imagem")),
        ('V', N_("Vertical"), N_("O veio corre na altura da imagem"))), default='H')  # type: ignore

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if obj is None or not grain.image_materials(obj):
            cls.poll_message_set(tr("A peça ativa não tem textura de imagem"))
            return False
        return True

    def execute(self, context):
        materials = grain.image_materials(context.active_object)
        for mat in materials:
            grain.calibrate(mat, self.axis)
        count = 0
        for obj in bpy.data.objects:
            if obj.type == 'MESH' and any(m in materials for m in grain.image_materials(obj)):
                grain.sync(obj)
                count += 1
        self.report({'INFO'}, tr("Veio da imagem: {}; {} peça(s) refeitas").format(self.axis, count))
        return {'FINISHED'}


def _grupo_veio(obj):
    """Grupo que guarda o veio da peça (`btm_armario_parte` ou `btm_part`), ou None."""
    from . import grain

    return grain.piece_group(obj)


def _papel(obj):
    grupo = _grupo_veio(obj)
    if grupo is None:
        return ''
    return str(getattr(grupo, 'papel', '') or '')


def _veio_atual(obj):
    """Veio atual da peça na grafia do armário v2 ('VERTICAL' | 'HORIZONTAL' | 'NONE')."""
    grupo = _grupo_veio(obj)
    if grupo is None:
        return 'NONE'
    veio = getattr(grupo, 'veio', None) or getattr(grupo, 'grain', 'NONE')
    return {'V': 'VERTICAL', 'H': 'HORIZONTAL'}.get(str(veio or 'NONE').upper(), str(veio or 'NONE').upper())


def _motivo_confirmacao(papel, veio_novo):
    """Motivo da trava de confirmação (Seção 1) para o veio novo no papel, ou None quando é livre.

    Frente de gaveta com "Sem Veio" é bloqueada por padrão; porta para horizontal é o caso da basculante
    larga e pede confirmação explícita. As demais trocas manuais são livres — a trava é contra a inversão
    automática, não contra a escolha do usuário.
    """
    if veio_novo == 'NONE' and papel in ('FRENTE_GAVETA', 'FRENTE'):
        return tr("Frente de gaveta sem veio quebra a continuidade visual do gaveteiro.")
    if veio_novo == 'HORIZONTAL' and papel == 'PORTA':
        return tr("Porta com veio horizontal só vale para basculante larga.")
    return None


def _alvos_veio(context, object_name, scope):
    """Peças-alvo do operador: a peça nomeada (ou ativa), expandida ao componente quando o escopo pede."""
    obj = None
    if object_name:
        obj = bpy.data.objects.get(object_name)
    if obj is None:
        obj = getattr(context, 'active_object', None)
    if obj is None:
        return []
    if scope == 'COMPONENTE':
        from ..customize import finish

        dono = finish.owner_of(obj)
        pecas = finish.pieces_of(dono) if dono is not None else [obj]
    else:
        pecas = [obj]
    return [o for o in pecas if o.type == 'MESH' and _grupo_veio(o) is not None]


def _aplicar_veio(obj, veio_novo):
    """Grava o veio na peça e sincroniza o giro visual (o mesmo metadado que o corte lê)."""
    from . import grain

    grupo = _grupo_veio(obj)
    if grupo is None:
        return False
    if hasattr(grupo, 'veio'):
        grupo.veio = veio_novo
    elif hasattr(grupo, 'grain'):
        grupo.grain = {'VERTICAL': 'V', 'HORIZONTAL': 'H'}.get(veio_novo, 'NONE')
    grain.sync(obj)
    return True


class BTM_OT_VeioDefinir(bpy.types.Operator):
    """Define o veio das peças (trava de confirmação nos casos da Seção 1)"""
    bl_idname = 'caffmob.veio_definir'
    bl_label = N_("Definir veio")
    bl_options = {'REGISTER', 'UNDO'}

    veio: bpy.props.EnumProperty(name=N_("Veio"), items=(('VERTICAL', N_("Vertical"), ""),
                                                         ('HORIZONTAL', N_("Horizontal"), ""),
                                                         ('NONE', N_("Sem veio"), "")),
                                 default='VERTICAL')  # type: ignore
    object_name: bpy.props.StringProperty(name=N_("Peça"), default='')  # type: ignore
    scope: bpy.props.EnumProperty(name=N_("Escopo"), items=(('PECA', N_("Peça"), ""),
                                                            ('COMPONENTE', N_("Componente"), "")),
                                  default='PECA')  # type: ignore
    confirmar: bpy.props.BoolProperty(name=N_("Confirmar"), default=False,
                                      options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    def _motivo(self, context):
        for obj in _alvos_veio(context, self.object_name, self.scope):
            motivo = _motivo_confirmacao(_papel(obj), self.veio)
            if motivo is not None:
                return motivo
        return None

    def invoke(self, context, event):
        if self._motivo(context) is not None:
            self.confirmar = True
            return context.window_manager.invoke_props_dialog(self)
        return self.execute(context)

    def draw(self, context):
        motivo = self._motivo(context)
        if motivo is not None:
            linha = self.layout.row()
            linha.alert = True
            linha.label(text=motivo, icon='ERROR')
            self.layout.label(text=tr("Confirmar aplica mesmo assim."), icon='INFO')

    def execute(self, context):
        motivo = self._motivo(context)
        if motivo is not None and not self.confirmar:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        alvos = _alvos_veio(context, self.object_name, self.scope)
        contagem = sum(1 for obj in alvos if _aplicar_veio(obj, self.veio))
        if not contagem:
            self.report({'WARNING'}, tr("Nenhuma peça com veio no alvo"))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Veio {} em {} peça(s)").format(self.veio, contagem))
        return {'FINISHED'}


class BTM_OT_VeioGirar(bpy.types.Operator):
    """Gira o veio da peça 90° (vertical vira horizontal e vice-versa; sem veio não gira)"""
    bl_idname = 'caffmob.veio_girar'
    bl_label = N_("Girar veio 90°")
    bl_options = {'REGISTER', 'UNDO'}

    object_name: bpy.props.StringProperty(name=N_("Peça"), default='')  # type: ignore
    scope: bpy.props.EnumProperty(name=N_("Escopo"), items=(('PECA', N_("Peça"), ""),
                                                            ('COMPONENTE', N_("Componente"), "")),
                                  default='PECA')  # type: ignore
    confirmar: bpy.props.BoolProperty(name=N_("Confirmar"), default=False,
                                      options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    def _motivo(self, context):
        for obj in _alvos_veio(context, self.object_name, self.scope):
            novo = {'VERTICAL': 'HORIZONTAL', 'HORIZONTAL': 'VERTICAL'}.get(_veio_atual(obj))
            if novo is None:
                continue
            motivo = _motivo_confirmacao(_papel(obj), novo)
            if motivo is not None:
                return motivo
        return None

    def invoke(self, context, event):
        if self._motivo(context) is not None:
            self.confirmar = True
            return context.window_manager.invoke_props_dialog(self)
        return self.execute(context)

    def draw(self, context):
        motivo = self._motivo(context)
        if motivo is not None:
            linha = self.layout.row()
            linha.alert = True
            linha.label(text=motivo, icon='ERROR')
            self.layout.label(text=tr("Confirmar gira mesmo assim."), icon='INFO')

    def execute(self, context):
        motivo = self._motivo(context)
        if motivo is not None and not self.confirmar:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        contagem = 0
        for obj in _alvos_veio(context, self.object_name, self.scope):
            novo = {'VERTICAL': 'HORIZONTAL', 'HORIZONTAL': 'VERTICAL'}.get(_veio_atual(obj))
            if novo is None:
                continue
            if _aplicar_veio(obj, novo):
                contagem += 1
        if not contagem:
            self.report({'WARNING'}, tr("Nenhuma peça com veio para girar"))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Veio girado em {} peça(s)").format(contagem))
        return {'FINISHED'}


classes = (BTM_OT_GrainCalibrate, BTM_OT_VeioDefinir, BTM_OT_VeioGirar)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
