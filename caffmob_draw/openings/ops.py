"""Atualizar portas e janelas (feature 010, T022; RN-04, D-16) e inverter a porta pela tecla I.

Caixas de porta e janela de arquivos antigos (sem a porta real) ou de uma versão anterior do gerador são montadas de
novo, nas mesmas posições e medidas. Nunca roda sozinho: a barra lateral só avisa.

Tecla I com uma porta selecionada (a caixa, a folha ou qualquer peça dela): troca a dobradiça de lado, o que inverte o
giro (horário ↔ anti-horário) mantendo o lado da parede para onde ela abre. Sem porta selecionada, o I segue o
padrão do Blender (o `poll` falha e o evento passa adiante).
"""

import bpy  # type: ignore

from ..data.i18n import tr
from . import sync


class BTM_OT_OpeningsUpdate(bpy.types.Operator):
    """Troca as portas e janelas em caixa deste arquivo pelas portas e janelas reais"""
    bl_idname = "caffmob.openings_update"
    bl_label = "Atualizar portas e janelas"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene is not None

    def execute(self, context):
        cages = sync.outdated(context.scene)
        done, failed = sync.sync_each(context, cages, force=True)
        if failed:
            self.report({'WARNING'}, tr("Não foi possível montar a porta ou janela real de: {}").format(", ".join(failed)))
        elif not cages:
            self.report({'INFO'}, tr("Todas as portas e janelas já estão atualizadas"))
        else:
            self.report({'INFO'}, tr("{} porta(s) e janela(s) atualizada(s)").format(done))
        return {'FINISHED'}


def door_of(obj):
    """Caixa da porta (com símbolo de giro) que contém `obj`, ou None."""
    while obj is not None:
        if obj.get(sync.DOOR_FLAG):
            swing_obj = sync._swing(obj)[0]
            return obj if swing_obj is not None else None
        obj = obj.parent
    return None


class BTM_OT_DoorInvertHand(bpy.types.Operator):
    """Troca a dobradiça da porta de lado: inverte o giro (horário ↔ anti-horário)"""
    bl_idname = "caffmob.door_invert_hand"
    bl_label = "Inverter giro da porta"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.select_get() and door_of(obj) is not None

    def execute(self, context):
        from .. import hb_types
        door = door_of(context.active_object)
        swing = hb_types.GeoNodeObject(sync._swing(door)[0])
        swing.set_input('Is Left', not bool(swing.get_input('Is Left')))
        sync.sync(context, door)
        if context.view_layer.objects.active is None:       # a folha selecionada foi refeita: seleciona a nova
            assembly = door.btm_opening_real.assembly
            target = next((o for o in assembly.children_recursive if o.type == 'MESH'), None) if assembly else None
            target = target or door
            target.select_set(True)
            context.view_layer.objects.active = target
        self.report({'INFO'}, tr("Giro da porta invertido"))
        return {'FINISHED'}


def cortadores_orfaos(scene):
    """({'pendurados': [(parede, modificador)], 'sem_abertura': [(parede, modificador, cortador)]})

    Dois casos aparecem na cena real (BUG-20261204-ORFAO):

    - **pendurado**: booleano sem objeto (o cortador foi apagado e o modificador ficou) — não abre nada e suja a
      pilha da parede; é lixo de certeza e sai sempre;
    - **sem abertura**: cortador de parede (`IS_WALL_CUTTER`) que não tem porta/janela irmã na mesma parede — é o
      furo que sobra quando a porta é apagada com Del, mas também pode ser um nicho feito de propósito com a
      ferramenta de corte, então só sai quando o operador pede.
    """
    resultado = {'pendurados': [], 'sem_abertura': []}
    for parede in getattr(scene, 'objects', ()):
        if not parede.get('IS_WALL_BP'):
            continue
        for mod in [m for m in parede.modifiers if m.type == 'BOOLEAN']:
            cortador = mod.object
            if cortador is None:
                resultado['pendurados'].append((parede, mod))
                continue
            if not cortador.get('IS_WALL_CUTTER'):
                continue                     # porta/janela: o próprio vão é o cortador
            irmaos = cortador.parent.children if cortador.parent else ()
            tem_abertura = any(irmao is not cortador and (irmao.get('IS_ENTRY_DOOR_BP') or irmao.get('IS_WINDOW_BP'))
                               for irmao in irmaos)
            if not tem_abertura:
                resultado['sem_abertura'].append((parede, mod, cortador))
    return resultado


class BTM_OT_OpeningsCleanup(bpy.types.Operator):
    """Remove os booleanos pendurados da parede e, se pedido, os cortadores que ficaram sem porta"""

    bl_idname = "caffmob.openings_cleanup"
    bl_label = "Limpar furos sem porta"
    bl_options = {'REGISTER', 'UNDO'}

    cortadores: bpy.props.BoolProperty(
        name="Incluir cortadores sem porta",
        default=False,
        description="Remove também os cortadores de parede que não têm porta nem janela (pode ser um nicho feito "
                    "de propósito: confira antes)")  # type: ignore

    @classmethod
    def poll(cls, context):
        return context.scene is not None

    def execute(self, context):
        achados = cortadores_orfaos(context.scene)
        pendurados = achados['pendurados']
        sem_abertura = achados['sem_abertura'] if self.cortadores else []
        if not pendurados and not sem_abertura:
            aviso = tr("Nenhum booleano pendurado") if not achados['sem_abertura'] else tr(
                "{} cortador(es) sem porta: marque a opção para remover").format(len(achados['sem_abertura']))
            self.report({'INFO'}, aviso)
            return {'CANCELLED'}
        removidos = 0
        for parede, mod in pendurados:
            if mod.name in [m.name for m in parede.modifiers]:
                parede.modifiers.remove(mod)
                removidos += 1
        for parede, mod, cortador in sem_abertura:
            if mod.name in [m.name for m in parede.modifiers]:
                parede.modifiers.remove(mod)
            if cortador.name in bpy.data.objects:
                bpy.data.objects.remove(cortador, do_unlink=True)
                removidos += 1
        self.report({'INFO'}, tr("{} furo(s) órfão(s) removido(s)").format(removidos))
        return {'FINISHED'}


classes = (BTM_OT_OpeningsUpdate, BTM_OT_DoorInvertHand, BTM_OT_OpeningsCleanup)
_addon_keymaps = []


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm else None
    if kc is not None:
        km = kc.keymaps.new(name='Object Mode', space_type='EMPTY')
        kmi = km.keymap_items.new(BTM_OT_DoorInvertHand.bl_idname, 'I', 'PRESS', head=True)
        _addon_keymaps.append((km, kmi))


def unregister():
    for km, kmi in _addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    _addon_keymaps.clear()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
