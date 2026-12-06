"""Atualizar portas e janelas (feature 010, T022; RN-04, D-16) e inverter a porta pela tecla I.

Caixas de porta e janela de arquivos antigos (sem a porta real) ou de uma versão anterior do gerador são montadas de
novo, nas mesmas posições e medidas. Nunca roda sozinho: a barra lateral só avisa.

Tecla I com uma porta selecionada (a caixa, a folha ou qualquer peça dela): troca a dobradiça de lado, o que inverte o
giro (horário ↔ anti-horário) mantendo o lado da parede para onde ela abre. Sem porta selecionada, o I segue o
padrão do Blender (o `poll` falha e o evento passa adiante).
"""

import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore
from mathutils import Vector  # type: ignore

from .. import hb_placement, hb_snap
from ..data.i18n import tr
from ..operators.doors_windows import boolean_da_abertura, cut_wall, dims_do_vao, parede_mais_proxima_xy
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


def _prender_x(x, comprimento, margem):
    """x preso a [margem, comprimento - margem] e em múltiplos de 5 mm (o passo do arraste)."""
    maximo = max(margem, comprimento - margem)
    x = max(margem, min(maximo, float(x)))
    return round(x / 0.005) * 0.005


def _prender_z(z, altura_parede, altura_abertura):
    """z da base preso a [0, altura da parede - altura da abertura] e em múltiplos de 5 mm."""
    maximo = max(0.0, altura_parede - altura_abertura)
    z = max(0.0, min(maximo, float(z)))
    # O snap é conveniência; o limite é duro: arredondar para cima não pode furar o teto.
    return max(0.0, min(maximo, round(z / 0.005) * 0.005))


def _altura_da_parede(parede):
    """Altura (m) da parede: a entrada Height, ou o pé-direito da cena."""
    try:
        from .. import hb_types
        return float(hb_types.GeoNodeWall(parede).get_input('Height'))
    except Exception:
        pass
    try:
        from ..measure import scene_cotas
        return float(scene_cotas.ceiling_height(bpy.context.scene, parede))
    except Exception:
        return 2.6


def abertura_alvo(obj):
    """Raiz da abertura (porta/janela) que contém `obj`, ou None.

    Vale a caixa do sistema de paredes (`IS_ENTRY_DOOR_BP`/`IS_WINDOW_BP`) e a raiz da
    biblioteca (`btm_plane.object_kind == 'OPENING'` com as medidas do vão guardadas): a porta
    da biblioteca nasce sem a flag e sem parede, e o arraste a hospeda na parede mais próxima.
    """
    while obj is not None:
        if obj.get('IS_ENTRY_DOOR_BP') or obj.get('IS_WINDOW_BP'):
            return obj
        try:
            if (obj.btm_plane.object_kind == 'OPENING'
                    and obj.get('btm_opening_w') is not None):
                return obj
        except (AttributeError, ReferenceError):
            pass
        obj = obj.parent
    return None


def _x_no_raio(origem_local, direcao_local, comprimento, margem):
    """x (m) onde o raio atinge o plano médio da parede (y=0), preso e com snap de 5 mm.

    A parede tem o comprimento no eixo X local e a espessura em Y: o plano que o raio tem de
    atravessar é y=0 e o que se lê é o x do impacto. O modal antigo intersectava x=0 e lia
    local.x — por construção local.x ≡ 0, então a porta pulava sempre para a margem
    (GAP-ARRASTE-01). Raio paralelo ao plano ou para trás devolve None (a porta fica parada).
    """
    if abs(direcao_local.y) < 1e-6:
        return None
    distancia = -origem_local.y / direcao_local.y
    if distancia <= 0.0:
        return None
    x = origem_local.x + direcao_local.x * distancia
    return _prender_x(x, comprimento, margem)


def _x_do_hit(parede, hit_location, comprimento, margem):
    """x na parede a partir do ponto de impacto do raio (mundo), no caminho da colocação.

    É o mesmo cálculo do modal de colocação da janela (`operators/doors_windows.py`:
    `local_loc = parede.matrix_world.inverted() @ hit_location; cursor_x = local_loc.x`) —
    o arraste da porta reusa o mecanismo da janela em vez de uma matemática paralela
    (GAP-ARRASTE-01).
    """
    if hit_location is None or parede is None:
        return None
    local = parede.matrix_world.inverted() @ Vector(hit_location)
    return _prender_x(local.x, comprimento, margem)


def _comprimento_da_parede(parede):
    """Comprimento (m) da parede com modificador de Geometry Nodes, ou None sem ele."""
    from .. import hb_types
    try:
        geo = hb_types.GeoNodeWall(parede)
    except Exception:
        return None
    if not geo.has_modifier():
        return None
    try:
        return float(geo.get_input('Length'))
    except Exception:
        return None


class BTM_OT_DoorArrastar(bpy.types.Operator, hb_placement.PlacementMixin):
    """Arrasta a porta selecionada pela parede: o vão acompanha (o corte vai junto)

    O arraste usa o mesmo mecanismo do modal de colocação da janela (GAP-ARRASTE-01):
    `update_snap` (raycast → ponto de impacto) e o x local do impacto na parede, preso ao
    comprimento e em múltiplos de 5 mm. Agarrar a folha e deslizar (CLICK_DRAG) entra no
    mesmo modal; soltar sobre outra parede re-hospeda a abertura nela.
    """

    bl_idname = "caffmob.door_arrastar"
    bl_label = "Arrastar a porta na parede"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return abertura_alvo(getattr(context, 'active_object', None)) is not None

    def invoke(self, context, event):
        alvo = abertura_alvo(context.active_object)
        if alvo is None:
            return {'CANCELLED'}
        # Arraste direto pela folha (GAP-ARRASTE-03): o atalho é CLICK_DRAG com o botão
        # esquerdo; só entra no modal quando o raio acerta a folha da porta — fora dela o
        # evento passa adiante (a seleção por caixa do Blender continua valendo).
        por_arraste = getattr(event, 'value', '') == 'CLICK_DRAG'
        if por_arraste and not self._acertou_a_folha(context, event, alvo):
            return {'PASS_THROUGH'}
        from .. import hb_types
        parede = alvo.parent if alvo.parent is not None and alvo.parent.get('IS_WALL_BP') else None
        if parede is None:
            # Porta da biblioteca solta (ou sem parede): hospeda na parede mais próxima
            # (0,3 m) e o arraste segue nela; longe de qualquer parede o evento passa
            # adiante e o G nativo continua valendo (a porta fica solta como antes).
            parede = parede_mais_proxima_xy(context, alvo.matrix_world.translation)
            if parede is None:
                return {'PASS_THROUGH'}
            from ..operators.doors_windows import hospedar_abertura_na_parede
            if not hospedar_abertura_na_parede(context, parede, alvo,
                                               alvo.matrix_world.translation):
                return {'PASS_THROUGH'}
        self._cage = alvo
        self._parede = parede
        self._por_arraste = por_arraste
        self._comprimento = float(hb_types.GeoNodeWall(parede).get_input('Length'))
        largura, espessura, altura = dims_do_vao(alvo)
        self._largura = largura
        self._margem = largura / 2.0
        self._inicio_x = float(alvo.location.x)          # GAP-ARRASTE-02: a posição da porta,
        self._inicio_z = float(alvo.location.z)          # não a do Cursor 3D (x e z)
        self._parede_inicio = parede                     # não a do Cursor 3D
        self._espessura_inicio = espessura
        self._altura_abertura = altura
        self._altura_parede = _altura_da_parede(parede)
        self._z_agarrada = None        # deslocamento da pegada no z (só no primeiro MOUSEMOVE)
        try:
            self.init_placement(context)
        except Exception:
            # Sem janela (fundo): o raycast não existe; o modal segue com o estado mínimo e
            # os testes injetam o ponto de impacto direto.
            self.placement_state = hb_placement.PlacementState.PLACING
            self.typing_target = hb_placement.TypingTarget.NONE
            self.typed_value = ""
            self.region = None
            self.hit_location = None
            self.hit_object = None
        from ..selection import component_overlay
        component_overlay.definir_destaque_forcado(alvo.name)   # GAP-ARRASTE-07
        context.window.cursor_set('MOVE_X')
        context.window_manager.modal_handler_add(self)
        self._avisar(context)
        return {'RUNNING_MODAL'}

    def _acertou_a_folha(self, context, event, alvo):
        """True quando o raio do mouse acerta a folha (ou outra peça) da abertura `alvo`.

        Sem região (fundo) não dá para saber — devolve False e o evento passa adiante.
        """
        try:
            from bpy_extras import view3d_utils  # type: ignore
            regiao, dados = context.region, context.region_data
            if regiao is None or dados is None:
                return False
            # Coordenadas DA REGIÃO (não da janela): `region_2d_to_origin_3d` espera o
            # ponto na região, e a região começa em (regiao.x, regiao.y) da janela
            # (aqui: y=97 — o topo da janela). Com as coordenadas da janela o raio
            # saía ~97 px acima e errava a folha (provado pelo ensaio ao vivo MCP).
            origem = view3d_utils.region_2d_to_origin_3d(
                regiao, dados, (event.mouse_region_x, event.mouse_region_y))
            direcao = view3d_utils.region_2d_to_vector_3d(
                regiao, dados, (event.mouse_region_x, event.mouse_region_y))
            depsgraph = context.evaluated_depsgraph_get()
            _ok, _loc, _n, _i, atingido, _m = context.scene.ray_cast(depsgraph, origem, direcao)
        except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
            return False
        if atingido is None:
            return False
        obj = atingido
        while obj is not None:
            if obj is alvo:
                return True
            obj = obj.parent
        if atingido.get('IS_WALL_CUTTER'):
            return _abertura_do_cortador(context.scene, atingido) is alvo
        return False

    def _esconder_para_o_raio(self, esconder, estado=None):
        """Esconde (True) ou restaura (False) a porta, as peças dela e o cortador para o raio.

        O raio do `update_snap` não pode bater na própria porta: o impacto cairia na posição
        atual e a porta ficaria parada. Devolve o estado anterior (lista de (objeto,
        hide_viewport)) para restaurar só o que foi mudado.
        """
        if esconder:
            alvos = [self._cage] + [f for f in self._cage.children_recursive]
            for mod in boolean_da_abertura(self._parede, self._cage):
                if mod.object is not None:
                    alvos.append(mod.object)
            estado = []
            for obj in alvos:
                try:
                    estado.append((obj, bool(obj.hide_viewport)))
                    obj.hide_set(True)
                except (AttributeError, ReferenceError, RuntimeError):
                    continue
            return estado
        for obj, antes in (estado or ()):
            try:
                obj.hide_set(antes)
            except (AttributeError, ReferenceError, RuntimeError):
                continue
        return None

    def _posicao_pelo_mouse(self, context, event):
        """x local na parede a partir do mouse, no caminho da colocação (raycast → impacto → local.x).

        Sem janela (fundo) devolve None — os testes injetam o impacto direto e o ensaio ao
        vivo cobre o raio de verdade.
        """
        x, _z = self._posicao_e_altura_pelo_mouse(context, event)
        return x

    def _posicao_e_altura_pelo_mouse(self, context, event):
        """(x, z) na parede a partir do mouse, com um só raio (raycast → impacto → local).

        O x é o da colocação; o z é a altura do impacto no plano da parede, com o
        deslocamento da pegada (o z do impacto na hora de agarrar menos a base de então),
        para a porta não pular para a altura do mouse no primeiro movimento — e preso a
        [0, altura da parede - altura da abertura], em múltiplos de 5 mm. Sem janela
        (fundo) devolve (None, None).
        """
        escondidos = self._esconder_para_o_raio(True)
        try:
            self.update_snap(context, event)
        except Exception:
            return None, None
        finally:
            self._esconder_para_o_raio(False, escondidos)
        if getattr(self, 'hit_location', None) is None or self._parede is None:
            return None, None
        x = _x_do_hit(self._parede, self.hit_location, self._comprimento, self._margem)
        local = self._parede.matrix_world.inverted() @ Vector(self.hit_location)
        if getattr(self, '_z_agarrada', None) is None:
            self._z_agarrada = float(local.z) - float(self._cage.location.z)
        z = _prender_z(float(local.z) - self._z_agarrada, self._altura_parede, self._altura_abertura)
        return x, z

    def _parede_sob_mouse(self, context):
        """Parede sob o mouse: a do objeto atingido pelo raio, ou a mais próxima na planta.

        Sem parede válida (nem atingida, nem a 0,3 m) devolve None — e a porta fica onde está
        (GAP-ARRASTE-04).
        """
        atingido = getattr(self, 'hit_object', None)
        while atingido is not None:
            if atingido.get('IS_WALL_BP'):
                return atingido if _comprimento_da_parede(atingido) is not None else None
            atingido = atingido.parent
        if getattr(self, 'hit_location', None) is not None:
            return parede_mais_proxima_xy(context, self.hit_location)
        return None

    def _trocar_de_parede(self, context, nova_parede, x_local):
        """Re-hospeda a abertura na nova parede e refaz o corte; o vão da parede antiga fecha.

        O boolean da parede antiga sai (sem ele o furo ficava aberto sem porta); `cut_wall`
        na nova cria o boolean e reusa a mesma caixa de corte (`Corte_<uid8>`, achada pelo
        nome), então o cortador não duplica. A caixa assume a espessura da parede nova, como
        na colocação; o handler `acompanhar_cortes` leva o cortador junto daqui em diante.
        """
        from .. import hb_types
        antiga = self._parede
        if antiga is not None and antiga is not nova_parede:
            for mod in boolean_da_abertura(antiga, self._cage):
                try:
                    antiga.modifiers.remove(mod)
                except (AttributeError, ReferenceError, RuntimeError):
                    continue
        self._cage.parent = nova_parede
        self._cage.location = (x_local, 0.0, self._cage.location.z)
        self._cage.rotation_euler = (0.0, 0.0, 0.0)
        geo = hb_types.GeoNodeWall(nova_parede)
        self._comprimento = float(geo.get_input('Length'))
        self._altura_parede = _altura_da_parede(nova_parede)
        try:
            hb_types.GeoNodeCage(self._cage).set_input('Dim Y', float(geo.get_input('Thickness')))
        except Exception:
            pass        # porta da biblioteca: a espessura segue a parede hospedeira (`dims_do_vao`)
        self._parede = nova_parede
        cut_wall(nova_parede, self._cage)

    def _avisar(self, context):
        """Cabeçalho: distância do início e do fim da parede e altura da base, ou o valor digitado."""
        from ..data import i18n
        if getattr(self, 'placement_state', None) is hb_placement.PlacementState.TYPING:
            texto = i18n.tr("{} | Enter confirma | Esc cancela a digitação").format(
                self.get_typed_display_string())
        else:
            do_inicio = self._cage.location.x * 1000.0
            do_fim = (self._comprimento - (self._cage.location.x + self._largura)) * 1000.0
            base = self._cage.location.z * 1000.0
            texto = i18n.tr("Arraste a porta pela parede | {:.0f} mm do início | {:.0f} mm do fim | "
                            "base {:.0f} mm | Esc cancela").format(do_inicio, do_fim, base)
        hb_placement.draw_header_text(context, texto)

    def get_default_typing_target(self):
        """Digitar sem escolher o lado mira a distância do início (o valor do cabeçalho)."""
        return hb_placement.TypingTarget.OFFSET_X

    def get_next_typing_target(self):
        """TAB alterna entre a distância do início, a do fim e a altura da base."""
        atual = getattr(self, 'typing_target', hb_placement.TypingTarget.OFFSET_X)
        if atual is hb_placement.TypingTarget.OFFSET_X:
            return hb_placement.TypingTarget.OFFSET_RIGHT
        if atual is hb_placement.TypingTarget.OFFSET_RIGHT:
            return hb_placement.TypingTarget.OFFSET_Z
        return hb_placement.TypingTarget.OFFSET_X

    def on_typed_value_changed(self):
        """Prévia ao vivo do valor digitado: a porta vai para a medida enquanto se digita."""
        valor = self.parse_typed_distance()
        if valor is None:
            return
        self._aplicar_distancia(valor)

    def apply_typed_value(self):
        """Enter: aplica a distância digitada (presa e com snap) e sai do modo de digitação."""
        valor = self.parse_typed_distance()
        if valor is not None:
            self._aplicar_distancia(valor)
        self.stop_typing()

    def _aplicar_distancia(self, valor_m):
        """Move a porta para a distância `valor_m` do início (OFFSET_X), do fim (OFFSET_RIGHT)
        ou a base para a altura `valor_m` (OFFSET_Z, presa ao pé-direito do vão)."""
        if getattr(self, 'typing_target', None) is hb_placement.TypingTarget.OFFSET_RIGHT:
            x = self._comprimento - self._largura - valor_m
            self._cage.location.x = _prender_x(x, self._comprimento, self._margem)
        elif getattr(self, 'typing_target', None) is hb_placement.TypingTarget.OFFSET_Z:
            self._cage.location.z = _prender_z(valor_m, self._altura_parede, self._altura_abertura)
        else:
            self._cage.location.x = _prender_x(valor_m, self._comprimento, self._margem)

    def _sair(self, context, confirmar):
        """Sai do modal: confirmar mantém a posição; cancelar volta à parede e à posição de antes."""
        from ..selection import component_overlay
        if not confirmar:
            if self._parede is not self._parede_inicio:
                self._trocar_de_parede(context, self._parede_inicio, self._inicio_x)
            else:
                self._cage.location.x = self._inicio_x
            self._cage.location.z = self._inicio_z
        self.placement_state = hb_placement.PlacementState.PLACING
        self.typing_target = hb_placement.TypingTarget.NONE
        self.typed_value = ""
        component_overlay.definir_destaque_forcado(None)      # GAP-ARRASTE-07
        context.window.cursor_set('DEFAULT')
        hb_placement.clear_header_text(context)
        return {'FINISHED'} if confirmar else {'CANCELLED'}

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            if getattr(self, 'placement_state', None) is hb_placement.PlacementState.TYPING:
                return {'RUNNING_MODAL'}          # digitando: o valor digitado manda, não o mouse
            x, z = self._posicao_e_altura_pelo_mouse(context, event)
            if x is None:
                return {'RUNNING_MODAL'}
            parede = self._parede_sob_mouse(context)
            if parede is not None and parede is not self._parede:
                comprimento = _comprimento_da_parede(parede)
                x_novo = _x_do_hit(parede, self.hit_location, comprimento, self._margem)
                if x_novo is not None:
                    self._trocar_de_parede(context, parede, x_novo)
                    if z is not None:
                        self._cage.location.z = z
            elif parede is not None:
                self._cage.location.x = x
                if z is not None:
                    self._cage.location.z = z
            # Sem parede válida sob o mouse a porta fica onde está (GAP-ARRASTE-04).
            self._avisar(context)
            return {'RUNNING_MODAL'}
        if self.handle_typing_event(event):
            self._avisar(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE':
            if event.value == 'PRESS' and not self._por_arraste:
                return self._sair(context, True)
            if event.value == 'RELEASE' and self._por_arraste:
                return self._sair(context, True)
            return {'RUNNING_MODAL'}
        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            return self._sair(context, False)
        if hb_snap.event_is_pass_through(event):
            return {'PASS_THROUGH'}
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
        # GAP-ARRASTE-03: agarrar a folha e deslizar — LEFTMOUSE CLICK_DRAG na 3D View.
        # O invoke só entra no modal quando o raio acerta a folha; fora dela devolve
        # PASS_THROUGH e a seleção por caixa do Blender continua valendo. Limite honesto:
        # um arraste de caixa que comece exatamente sobre a folha de uma porta já
        # selecionada vira arraste de porta em vez de seleção por caixa.
        km_arraste = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
        for item in [i for i in km_arraste.keymap_items if i.idname == BTM_OT_DoorArrastar.bl_idname]:
            km_arraste.keymap_items.remove(item)
        kmi_arraste = km_arraste.keymap_items.new(
            BTM_OT_DoorArrastar.bl_idname, 'LEFTMOUSE', 'CLICK_DRAG', head=True)
        _addon_keymaps.append((km_arraste, kmi_arraste))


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
