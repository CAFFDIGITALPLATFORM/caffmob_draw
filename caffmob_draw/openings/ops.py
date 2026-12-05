"""Atualizar portas e janelas (feature 010, T022; RN-04, D-16) e inverter a porta pela tecla I.

Caixas de porta e janela de arquivos antigos (sem a porta real) ou de uma versão anterior do gerador são montadas de
novo, nas mesmas posições e medidas. Nunca roda sozinho: a barra lateral só avisa.

Tecla I com uma porta selecionada (a caixa, a folha ou qualquer peça dela): troca a dobradiça de lado, o que inverte o
giro (horário ↔ anti-horário) mantendo o lado da parede para onde ela abre. Sem porta selecionada, o I segue o
padrão do Blender (o `poll` falha e o evento passa adiante).
"""

import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore

from ..data.i18n import tr
from ..operators.doors_windows import cut_wall, dims_do_vao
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


_CORTE_BUSY = [False]
_CORTE_MUDOU = [False]        # o acompanhamento mexeu num cortador neste passe (mover, refazer ou remover)


def consumir_corte_mudou():
    """True (e zera) quando o acompanhamento mexeu num cortador desde a última leitura."""
    mudou = _CORTE_MUDOU[0]
    _CORTE_MUDOU[0] = False
    return mudou


def _remover_cortador_orfao(cortador):
    """Remove o cortador sem abertura e os booleanos que o usam, para o vão fechar na parede."""
    cena = bpy.context.scene
    for parede in list(getattr(cena, 'objects', ())):
        if not parede.get('IS_WALL_BP'):
            continue
        for mod in [m for m in parede.modifiers if m.type == 'BOOLEAN' and m.object is cortador]:
            parede.modifiers.remove(mod)
    bpy.data.objects.remove(cortador, do_unlink=True)


def _abertura_do_cortador(cena, cortador):
    """Abertura dona do cortador, pelo uid (renomear não quebra) ou pelo nome (cortador antigo).

    O `btm_opening` guarda o nome, que muda quando a abertura é renomeada — procurar só por ele apagaria o
    cortador de uma porta viva (regressão do door_transfer: renomear → órfão falso → recorte perdido). O uid
    (`btm_opening_uid`, guardado na construção) é estável; o nome só vale para cortador de arquivo antigo, sem
    a propriedade. Quando acha pelo uid e o nome mudou, sincroniza o nome para os caminhos que leem por nome.
    """
    uid = cortador.get('btm_opening_uid')
    if uid:
        for obj in getattr(cena, 'objects', ()):
            if not (obj.get('IS_ENTRY_DOOR_BP') or obj.get('IS_WINDOW_BP')):
                continue
            try:
                if obj.btm_opening_real.uid == uid:
                    if cortador.get('btm_opening') != obj.name:
                        cortador['btm_opening'] = obj.name
                    return obj
            except Exception:
                continue
        return None
    nome = cortador.get('btm_opening')
    return bpy.data.objects.get(nome) if nome else None


def _parede_da_abertura(abertura):
    """Parede que a abertura corta: o `host_wall` guardado no corte, ou a mãe dela quando é parede."""
    try:
        parede = abertura.btm_opening_real.host_wall
    except Exception:
        parede = None
    if parede is not None:
        return parede
    mae = abertura.parent
    return mae if mae is not None and mae.get('IS_WALL_BP') else None


@persistent
def acompanhar_cortes(_scene=None, _depsgraph=None):
    """Leva o corte junto com a abertura: o cortador é de mundo (sem pai), então copia a matriz da caixa.

    BUG-20261204-ARRASTE: o cortador é filho do nada de propósito (pai fechava o ciclo parede → boolean →
    cortador → abertura → parede e o boolean não cortava), mas assim ele ficava parado quando a porta era
    arrastada e o furo ficava para trás. Este handler roda no fim de cada avaliação e reencaixa o cortador na
    abertura dona (`btm_opening`), com trava de reentrada porque mexer em matriz dispara outra avaliação.
    """
    if _CORTE_BUSY[0]:
        return
    cena = getattr(bpy.context, 'scene', None)
    if cena is None:
        return
    _CORTE_BUSY[0] = True
    try:
        orfaos = []
        for objeto in cena.objects:
            if not objeto.get('IS_WALL_CUTTER'):
                continue
            abertura = _abertura_do_cortador(cena, objeto)
            if abertura is None:
                # BUG-20261204-CORTE-ORFAO (T083): a abertura foi apagada e o cortador ficou — o vão não
                # fechava e o revestimento não recompunha as tábuas. Cortador com `btm_opening`/`btm_opening_uid`
                # é de porta ou janela (o nicho da ferramenta de corte não tem nenhum dos dois e fica onde está);
                # coleta para remover depois do laço, sem mexer na coleção durante a iteração.
                if objeto.get('btm_opening') or objeto.get('btm_opening_uid'):
                    orfaos.append(objeto)
                continue
            matriz = abertura.matrix_world
            atual = objeto.matrix_world
            if (atual.translation - matriz.translation).length > 1e-6:
                objeto.matrix_world = matriz.copy()
                # Escrever matrix_world direto não agenda reavaliação: sem o update_tag, o boolean da parede
                # nunca reavaliava com o cortador na posição nova e nenhum handler (ex.: o do revestimento)
                # via o vão se mover — T083 (mover janela não disparava sincronização).
                objeto.update_tag()
                _CORTE_MUDOU[0] = True
            # BUG-20261204-CORTE-DIMS (T083): a abertura também muda de tamanho (ex.: 'Dim X' da caixa) e o
            # cortador é a malha do vão — sem refazer o corte, o furo ficava com a medida antiga. Compara com
            # as medidas guardadas na construção (`btm_cutter_dims`) e refaz o corte quando mudam; sem a
            # propriedade (cortador de arquivo antigo), refaz uma vez para guardá-la.
            medidas = dims_do_vao(abertura)
            guardadas = objeto.get('btm_cutter_dims')
            if guardadas is None or len(guardadas) != 3 or any(
                    abs(float(a) - float(b)) > 1e-6 for a, b in zip(medidas, guardadas)):
                parede = _parede_da_abertura(abertura)
                if parede is not None:
                    cut_wall(parede, abertura)
                    _CORTE_MUDOU[0] = True
        for orfao in orfaos:
            _remover_cortador_orfao(orfao)
            _CORTE_MUDOU[0] = True
    except Exception:
        pass
    finally:
        _CORTE_BUSY[0] = False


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


class BTM_OT_DoorArrastar(bpy.types.Operator):
    """Arrasta a porta selecionada pela parede: o vão acompanha (o corte vai junto)"""

    bl_idname = "caffmob.door_arrastar"
    bl_label = "Arrastar a porta na parede"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        alvo = getattr(context, 'active_object', None)
        while alvo is not None and not (alvo.get('IS_ENTRY_DOOR_BP') or alvo.get('IS_WINDOW_BP')):
            alvo = alvo.parent
        return alvo is not None and alvo.parent is not None and alvo.parent.get('IS_WALL_BP')

    def invoke(self, context, event):
        alvo = context.active_object
        while alvo is not None and not (alvo.get('IS_ENTRY_DOOR_BP') or alvo.get('IS_WINDOW_BP')):
            alvo = alvo.parent
        if alvo is None or alvo.parent is None:
            return {'CANCELLED'}
        from .. import hb_types
        parede = alvo.parent
        self._cage = alvo
        self._parede = parede
        self._comprimento = float(hb_types.GeoNodeWall(parede).get_input('Length'))
        self._largura = float(hb_types.GeoNodeCage(alvo).get_input('Dim X'))
        self._margem = self._largura / 2.0
        self._inicio = context.scene.cursor.location.copy()
        context.window.cursor_set('MOVE_X')
        context.window_manager.modal_handler_add(self)
        self._avisar(context)
        return {'RUNNING_MODAL'}

    def _avisar(self, context):
        from .. import hb_placement
        from ..data import i18n
        texto = i18n.tr("Arraste a porta pela parede | {:.0f} mm do início | Esc cancela").format(
            self._cage.location.x * 1000.0)
        hb_placement.draw_header_text(context, texto)

    def _posicao_pelo_mouse(self, context, event):
        """x local na parede a partir do ponto do mouse (raio na parede), preso ao comprimento e em múltiplos de 5 mm."""
        from bpy_extras import view3d_utils  # type: ignore
        from mathutils import Vector  # type: ignore
        regiao, dados = context.region, context.region_data
        if regiao is None or dados is None:
            return None
        origem = view3d_utils.region_2d_to_origin_3d(regiao, dados, (event.mouse_x, event.mouse_y))
        destino = view3d_utils.region_2d_to_vector_3d(regiao, dados, (event.mouse_x, event.mouse_y))
        inversa = self._parede.matrix_world.inverted()
        ponto = inversa @ origem
        direcao = (inversa.to_3x3() @ destino).normalized()
        if abs(direcao.x) < 1e-6:
            return None
        distancia = -ponto.x / direcao.x
        if distancia <= 0.0:
            return None
        local = ponto + direcao * distancia
        minimo = self._margem
        maximo = max(self._margem, self._comprimento - self._margem)
        x = max(minimo, min(maximo, float(local.x)))
        return round(x / 0.005) * 0.005

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            x = self._posicao_pelo_mouse(context, event)
            if x is not None:
                self._cage.location.x = x
                self._avisar(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            context.window.cursor_set('DEFAULT')
            from .. import hb_placement
            hb_placement.clear_header_text(context)
            return {'FINISHED'}
        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            self._cage.location.x = self._inicio.x      # volta a posição de antes do arraste
            context.window.cursor_set('DEFAULT')
            from .. import hb_placement
            hb_placement.clear_header_text(context)
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


classes = (BTM_OT_OpeningsUpdate, BTM_OT_DoorInvertHand, BTM_OT_OpeningsCleanup, BTM_OT_DoorArrastar)
_addon_keymaps = []


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if acompanhar_cortes not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(acompanhar_cortes)
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm else None
    if kc is not None:
        km = kc.keymaps.new(name='Object Mode', space_type='EMPTY')
        kmi = km.keymap_items.new(BTM_OT_DoorInvertHand.bl_idname, 'I', 'PRESS', head=True)
        _addon_keymaps.append((km, kmi))


def unregister():
    if acompanhar_cortes in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(acompanhar_cortes)
    for km, kmi in _addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    _addon_keymaps.clear()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
