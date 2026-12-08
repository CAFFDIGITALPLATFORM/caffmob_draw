"""Menu de contexto das peças do armário v2 (feature 017, T024; RN-10, RN-11, RN-22, D-06, RF-25).

Um gancho só em `VIEW3D_MT_object_context_menu`, por `_append`/`_remove` como o resto do pacote, com os itens filtrados
pelo armário da seleção: o objeto ativo sobe a hierarquia até quem tem `btm_armario` e, sem armário, o menu não desenha
nada.

- **Abrir/Fechar** na gaveta, na folha deslizante e na porta, com o rótulo da ação oposta ao estado (`anim.rotulo`,
  RN-10). O operador é o de `anim`, então o menu só decide o texto e o ícone. Na porta e na folha deslizante o
  item vive dentro do submenu **"Portas"** (`BTM_MT_ArmarioV2Portas`); na gaveta ele continua avulso, como antes.
- **Portas (106)**: o submenu "Portas" vale para a porta do armário v2 e para a porta de ambiente da biblioteca
  ("Porta de giro lisa", que não tem `MENU_ID` e por isso nunca ganhou o submenu): **Inverter folha**, **Abrir/Fechar**,
  **Duplicar porta** e **Excluir**. Inverter troca só o lado, mantendo a abertura para fora (`inverter_chave`); Abrir/Fechar
  anima e o rótulo vira; Duplicar solta a segunda porta ao lado do armário (a cópia não morre no próximo Gerar);
  Excluir apaga de verdade (cena + orçamento), diferente do OFF, que só desativa. Na porta, o "Apagar peça" genérico
  some — o "Excluir" é a mesma ação com o nome certo.
- **Duplicar** e **Excluir** só em divisória e prateleira (RN-11). A peça de cena não guarda o `uid` da divisão que a
  gerou: a ligação é feita pelo índice do `uid` da peça na lista de `build.pecas`, contando quantas peças de divisão
  vieram antes dela — as divisões e prateleiras entram antes dos internos, então a contagem para na coleção de
  divisórias. Peça de interno cai em `posicao >= len(divisoes)` e fica sem os dois itens.
- Duplicar usa `vaos.duplicar` (meio do maior vão livre, mínimo de 80 mm de cada lado) e Excluir usa `vaos.remover`;
  as duas regravam a coleção com `ops.gravar_divisoes` e refazem as peças quando o armário já estava gerado. Se a
  geração recusar, a coleção volta ao que era.

O menu não aparece em móvel da construção antiga: sem `btm_armario` na hierarquia, nenhum item é desenhado (RN-23).
"""

import bpy  # type: ignore
from mathutils import Matrix, Vector

from .. import stable_id
from ..data.i18n import tr
from . import anim
from . import build
from . import ops
from . import vaos as vaos_mod

PAPEIS_DIVISAO = ('DIVISORIA', 'PRATELEIRA')
PAPEIS_PORTA = ('PORTA', 'FOLHA')          # a porta de giro e a folha deslizante; a gaveta não é porta


def _raiz(obj):
    """Armário v2 dono do objeto (o vazio da coleção, `build.raiz_de`)."""
    return build.raiz_de(obj)


def _peca(context):
    obj = getattr(context, 'active_object', None)
    if obj is None or getattr(obj, 'btm_armario_parte', None) is None:
        return None
    return obj


def _alvo(context):
    """(armário, peça) da seleção; `(None, None)` quando não há peça do armário v2 sob a seleção."""
    peca = _peca(context)
    if peca is None:
        return None, None
    return _raiz(peca), peca


def divisao_da_peca(raiz, obj):
    """(divisão, posição na coleção) da peça escolhida, ou `(None, None)` para interno e outros papéis.

    A linha é resolvida por `parte.origem` (RN-11); sem ela, `vaos.resolver_por_origem` cai na ordem das chapas do
    mesmo papel. O índice estrutural da chapa não identifica a divisão quando a ordem muda.
    """
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is None or parte.papel not in PAPEIS_DIVISAO:
        return None, None
    armario = raiz.btm_armario
    divisoes = ops.divisoes_do_armario(armario)
    mapa, _motivo = vaos_mod.resolver_por_origem(ops.descritores_das_pecas(raiz), divisoes)
    uid = mapa.get(obj.name)
    if not uid:
        return None, None
    for posicao, divisao in enumerate(divisoes):
        if divisao.uid == uid:
            return divisao, posicao
    return None, None


def _alvo_de_divisao(context):
    """(armário, divisão, posição) quando a seleção é divisória ou prateleira do armário."""
    raiz, peca = _alvo(context)
    if raiz is None:
        return None, None, None
    divisao, posicao = divisao_da_peca(raiz, peca)
    return raiz, divisao, posicao


def _regerar(raiz, context, anteriores, avisos_do_operador, acao):
    """Refaz as peças depois de mexer na coleção; se a geração recusar, devolve a coleção anterior."""
    if not raiz.btm_armario.gerado:
        return True
    gerou, avisos = ops.gerar_armario(raiz, context)
    for aviso in avisos:
        avisos_do_operador(aviso)
    if gerou:
        return True
    ops.gravar_divisoes(raiz.btm_armario, anteriores)
    acao.report({'WARNING'}, tr("A geração recusou a mudança: a divisória voltou ao que era"))
    return False


class BTM_OT_ArmarioV2Duplicar(bpy.types.Operator):
    """Duplica a divisória ou a prateleira no maior vão livre disponível"""

    bl_idname = "caffmob.armario_v2_duplicar"
    bl_label = "Duplicar"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _alvo_de_divisao(context)[1] is not None

    def execute(self, context):
        raiz, divisao, _posicao = _alvo_de_divisao(context)
        if raiz is None or divisao is None:
            return {'CANCELLED'}
        anteriores = ops.divisoes_do_armario(raiz.btm_armario)
        divisoes, nova, motivo = vaos_mod.duplicar(anteriores, divisao.uid, ops.spec_do_armario(raiz))
        if nova is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        ops.gravar_divisoes(raiz.btm_armario, divisoes)
        if not _regerar(raiz, context, anteriores, lambda aviso: self.report({'WARNING'}, aviso), self):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2Excluir(bpy.types.Operator):
    """Exclui a divisória ou a prateleira escolhida do armário"""

    bl_idname = "caffmob.armario_v2_excluir"
    bl_label = "Excluir"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        # A peça pode ter ficado sem linha (seleção obsoleta): o operador roda e explica, em vez de responder
        # "Nenhuma peça encontrada" (RN-11).
        peca = _peca(context)
        return peca is not None and getattr(peca.btm_armario_parte, 'papel', '') in PAPEIS_DIVISAO

    def execute(self, context):
        raiz, divisao, _posicao = _alvo_de_divisao(context)
        if raiz is None or divisao is None:
            self.report({'WARNING'},
                        tr("Seleção desatualizada: a peça não corresponde mais à estrutura do armário"))
            return {'CANCELLED'}
        anteriores = ops.divisoes_do_armario(raiz.btm_armario)
        ops.gravar_divisoes(raiz.btm_armario, vaos_mod.remover(anteriores, divisao.uid))
        if not _regerar(raiz, context, anteriores, lambda aviso: self.report({'WARNING'}, aviso), self):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2Girar(bpy.types.Operator):
    """Troca a divisoria por prateleira e a prateleira por divisoria, mantendo a proporcao no vao"""

    bl_idname = "caffmob.armario_v2_girar"
    bl_label = "Girar (divisória <-> prateleira)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _alvo_de_divisao(context)[1] is not None

    def execute(self, context):
        raiz, divisao, _posicao = _alvo_de_divisao(context)
        if raiz is None or divisao is None:
            self.report({'WARNING'}, tr("Selecione uma divisória ou prateleira do armário"))
            return {'CANCELLED'}
        anteriores = ops.divisoes_do_armario(raiz.btm_armario)
        divisoes, nova, motivo = vaos_mod.girar(anteriores, divisao.uid, ops.spec_do_armario(raiz))
        if nova is None:
            self.report({'WARNING'}, motivo)
            return {'CANCELLED'}
        ops.gravar_divisoes(raiz.btm_armario, divisoes)
        if not _regerar(raiz, context, anteriores, lambda aviso: self.report({'WARNING'}, aviso), self):
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2ApagarPeca(bpy.types.Operator):
    """Apaga a peca para valer: grava o ajuste de remocao e regera, entao o Gerar nao traz a peca de volta"""

    bl_idname = "caffmob.armario_v2_apagar_peca"
    bl_label = "Apagar peça"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        raiz, peca = _alvo(context)
        return raiz is not None and peca is not None

    def execute(self, context):
        from . import window as win
        raiz, peca = _alvo(context)
        if raiz is None or peca is None:
            self.report({'WARNING'}, tr("Selecione uma peça do armário"))
            return {'CANCELLED'}
        ajuste = win._ajuste_de(raiz, peca)
        if ajuste is None:
            self.report({'WARNING'}, tr("Esta peça não tem ajuste para gravar"))
            return {'CANCELLED'}
        ajuste.removida = True
        ops.gerar_armario(raiz, context)
        return {'FINISHED'}


def _porta_biblioteca(context):
    """Raiz da porta da biblioteca sob a seleção (ou None): a porta de ambiente solta, sem `MENU_ID`."""
    try:
        from ..inspection.adapters import library_openings as lib_mod
    except (ImportError, AttributeError):
        return None
    ativo = getattr(context, 'active_object', None)
    return lib_mod.raiz_da_porta_biblioteca(ativo)


_PONTEIROS_AGREGADO = ('pivot', 'parent_ref', 'orig_parent', 'cutter')


def _copiar_com_filhos(objetos, colecao):
    """Copia os objetos (com os dados) e liga as cópias; devolve `{original: cópia}`.

    Os pais são remapeados entre as cópias e os ponteiros do agregado (`pivot`, `parent_ref`, `orig_parent`,
    `cutter`), do `btm_member.owner` e do `uid` da abertura também — sem isso a cópia continuaria apontando para a
    folha original e dividiria a chave da frente com ela. Ponteiros para fora do conjunto (a dobradiça do armário,
    o cortador da parede) ficam como estão e quem usa a cópia os limpa.
    """
    copias = {}
    for original in objetos:
        copia = original.copy()
        if original.data is not None:
            copia.data = original.data.copy()
        colecao.objects.link(copia)
        copias[original] = copia
    por_nome = {original.name: copia for original, copia in copias.items()}
    for original, copia in copias.items():
        if original.parent is not None and original.parent.name in por_nome:
            copia.parent = por_nome[original.parent.name]
            copia.matrix_parent_inverse = original.matrix_parent_inverse.copy()
        agregado = getattr(copia, 'btm_aggregate', None)
        if agregado is not None:
            for nome in _PONTEIROS_AGREGADO:
                alvo = getattr(agregado, nome, None)
                if alvo is not None and alvo.name in por_nome:
                    setattr(agregado, nome, por_nome[alvo.name])
        membro = getattr(copia, 'btm_member', None)
        if membro is not None:
            if getattr(membro, 'uid', ''):
                membro.uid = stable_id.new_uid()        # a cópia não divide a chave da frente com a original
            dono = getattr(membro, 'owner', None)
            if dono is not None and dono.name in por_nome:
                membro.owner = por_nome[dono.name]
        if getattr(copia, 'btm_opening_real', None) is not None \
                and getattr(copia.btm_plane, 'object_kind', '') == 'OPENING':
            copia.btm_opening_real.uid = stable_id.new_uid()   # a cópia é uma abertura nova, com uid próprio
    return copias


def _nova_raiz_abertura(colecao, nome, matriz_mundo, largura_m, altura_m, curso_graus):
    """Raiz de abertura da biblioteca (um vazio, como o `popover` monta): sem gaiola, sem corte na parede."""
    raiz = bpy.data.objects.new(nome, None)
    colecao.objects.link(raiz)
    raiz.matrix_world = matriz_mundo
    raiz.btm_plane.object_kind = 'OPENING'
    raiz.btm_opening_real['opening_model'] = ''
    raiz['btm_opening_w'] = float(largura_m)
    raiz['btm_opening_h'] = float(altura_m)
    raiz.btm_opening_real.kind = 'DOOR'
    raiz.btm_opening.opening_type = 'DOOR'
    raiz.btm_opening_real.swing_limit = float(curso_graus)
    stable_id.ensure_uid(raiz.btm_opening_real)
    return raiz


class BTM_OT_ArmarioV2DuplicarPorta(bpy.types.Operator):
    """Duplica a porta do armário como porta solta da biblioteca, ao lado do armário"""

    bl_idname = "caffmob.armario_v2_duplicar_porta"
    bl_label = "Duplicar porta"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        _raiz, peca = _alvo(context)
        return (peca is not None and anim.animavel(peca)
                and getattr(peca.btm_armario_parte, 'papel', '') in PAPEIS_PORTA)

    def execute(self, context):
        from ..aggregates import leaf as leaf_mod
        raiz, folha = _alvo(context)
        if raiz is None or folha is None:
            self.report({'WARNING'}, tr("Selecione uma porta do armário"))
            return {'CANCELLED'}
        colecao = context.scene.collection
        curso = float(folha.btm_armario_parte.curso_mm)
        largura = float(folha.dimensions.x)
        altura = float(folha.dimensions.z)
        copias = _copiar_com_filhos([folha] + list(folha.children), colecao)
        copia_folha = copias[folha]
        # Neutraliza os dados do armário v2 (106): a cópia é uma porta solta da biblioteca — sem curso ela some do
        # menu e da inspeção do armário, e o adaptador da biblioteca a converte no primeiro toque. Os ponteiros do
        # agregado apontavam para o pivô e o pai do armário original e não servem na cópia solta.
        copia_folha.btm_armario_parte.curso_mm = 0.0
        for nome in _PONTEIROS_AGREGADO:
            setattr(copia_folha.btm_aggregate, nome, None)
        if leaf_mod.REST_KEY in copia_folha:
            del copia_folha[leaf_mod.REST_KEY]
        copia_folha.name = "Folha 1"
        nova_raiz = _nova_raiz_abertura(colecao, f"{folha.name} (cópia)", raiz.matrix_world.copy(),
                                         largura, altura, curso)
        # A folha cai no mesmo lugar da original e a raiz nova a empurra para o lado do armário, na largura da
        # folha mais 10 cm de folga.
        copia_folha.parent = nova_raiz
        copia_folha.matrix_parent_inverse = Matrix.Identity(4)
        copia_folha.matrix_world = folha.matrix_world.copy()
        nova_raiz.location = nova_raiz.location + raiz.matrix_world.to_3x3() @ Vector((largura + 0.1, 0.0, 0.0))
        context.view_layer.objects.active = nova_raiz
        bpy.ops.object.select_all(action='DESELECT')
        nova_raiz.select_set(True)
        self.report({'INFO'}, tr("Porta duplicada como porta solta"))
        return {'FINISHED'}


_animacoes_biblioteca = {}      # chave da frente -> função do timer (para bombear no teste e cancelar o anterior)


def _animar_frente(frente, abrir):
    """Abre/fecha a frente da biblioteca com a animação do modo abrir (0,35 s, 60 Hz).

    A pose vem de `front.apply` a cada quadro e o estado persiste no `commit` final, como o `inspect` faz; no último
    quadro empurra um passo de desfazer. O timer fica em `_animacoes_biblioteca` para o teste bombear (o headless
    não roda o loop de eventos) e um segundo toque no meio cancela o anterior. Sem movimento, só confirma o estado.
    """
    inicio = frente.to_fraction(frente.get())
    destino = 1.0 if abrir else 0.0
    if abs(destino - inicio) <= 1e-6:
        frente.commit(frente.open_value() if abrir else 0.0)
        return
    chave = frente.key
    anterior = _animacoes_biblioteca.pop(chave, None)
    if anterior is not None:
        try:
            bpy.app.timers.unregister(anterior)
        except ValueError:
            pass
    valor_aberto = frente.open_value()
    estado = {'quadro': 0, 'total': 21}

    def quadro():
        estado['quadro'] += 1
        progresso = min(1.0, estado['quadro'] / estado['total'])
        misto = inicio + (destino - inicio) * progresso
        frente.apply(valor_aberto * misto)
        if progresso >= 1.0:
            frente.commit(valor_aberto if abrir else 0.0)
            bpy.ops.ed.undo_push(message=tr("Abrir") if abrir else tr("Fechar"))
            _animacoes_biblioteca.pop(chave, None)
            return None
        return 1.0 / 60.0

    _animacoes_biblioteca[chave] = quadro
    bpy.app.timers.register(quadro, first_interval=0.0)


class BTM_OT_BibliotecaAlternar(bpy.types.Operator):
    """Abre ou fecha a porta da biblioteca selecionada (o marco abre/fecha todas as folhas)"""

    bl_idname = "caffmob.porta_biblioteca_alternar"
    bl_label = "Abrir / Fechar"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _porta_biblioteca(context) is not None

    def execute(self, context):
        from ..inspection.adapters import library_openings as lib_mod
        ativo = getattr(context, 'active_object', None)
        frentes = lib_mod.fronts_for_object(ativo, context.scene)
        if not frentes:
            self.report({'WARNING'}, tr("Selecione uma porta da biblioteca"))
            return {'CANCELLED'}
        for frente in frentes:
            _animar_frente(frente, not frente.is_open())
        return {'FINISHED'}


class BTM_OT_BibliotecaDuplicar(bpy.types.Operator):
    """Duplica a porta da biblioteca, ao lado da original"""

    bl_idname = "caffmob.porta_biblioteca_duplicar"
    bl_label = "Duplicar porta"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _porta_biblioteca(context) is not None

    def execute(self, context):
        raiz = _porta_biblioteca(context)
        if raiz is None:
            self.report({'WARNING'}, tr("Selecione uma porta da biblioteca"))
            return {'CANCELLED'}
        # A raiz hospedada na parede vira cópia solta: sem o corte na parede, sem a marca de porta de ambiente e
        # sem o pai da parede — a cópia nasce ao lado, sem furar nada.
        copias = _copiar_com_filhos([raiz] + list(raiz.children_recursive), context.scene.collection)
        copia_raiz = copias[raiz]
        for marca in ('IS_ENTRY_DOOR_BP', 'IS_WINDOW_BP'):
            if marca in copia_raiz:
                del copia_raiz[marca]
        copia_raiz.btm_opening_real.host_wall = None
        largura = float(raiz.get('btm_opening_w') or 0.0)
        copia_raiz.location = copia_raiz.location + raiz.matrix_world.to_3x3() @ Vector((largura + 0.1, 0.0, 0.0))
        context.view_layer.objects.active = copia_raiz
        bpy.ops.object.select_all(action='DESELECT')
        copia_raiz.select_set(True)
        self.report({'INFO'}, tr("Porta duplicada"))
        return {'FINISHED'}


class BTM_OT_BibliotecaExcluir(bpy.types.Operator):
    """Exclui a porta da biblioteca de verdade (a parede hospedeira volta a ser inteira)"""

    bl_idname = "caffmob.porta_biblioteca_excluir"
    bl_label = "Excluir"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _porta_biblioteca(context) is not None

    def execute(self, context):
        from ..operators import doors_windows as portas_mod
        raiz = _porta_biblioteca(context)
        if raiz is None:
            self.report({'WARNING'}, tr("Selecione uma porta da biblioteca"))
            return {'CANCELLED'}
        parede = raiz.btm_opening_real.host_wall
        if parede is not None:
            # Devolve o volume da parede: tira os booleans do corte e apaga o cortador, antes da porta sumir.
            for modificador in portas_mod.boolean_da_abertura(parede, raiz):
                parede.modifiers.remove(modificador)
            cortador = next((obj for obj in context.scene.objects
                             if obj.get('IS_WALL_CUTTER')
                             and obj.get('btm_opening_uid') == raiz.btm_opening_real.uid), None)
            if cortador is not None:
                bpy.data.objects.remove(cortador, do_unlink=True)
        for objeto in [raiz] + list(raiz.children_recursive):
            bpy.data.objects.remove(objeto, do_unlink=True)
        self.report({'INFO'}, tr("Porta excluída"))
        return {'FINISHED'}


def desenhar_menu(layout, context):
    """Itens do menu de contexto para a peça sob a seleção; sem armário v2 nem porta da biblioteca, nada.

    A porta da biblioteca (a solta, ou a cópia da porta do armário) só ganha o submenu "Portas", junto com as
    opções de hoje do menu de contexto — sem "Abrir janela do construtor" nem "Apagar peça" do armário.
    """
    if _porta_biblioteca(context) is not None:
        layout.separator()
        layout.menu(BTM_MT_ArmarioV2Portas.bl_idname, text=tr("Portas"), icon='TRIA_RIGHT')
        return
    raiz, peca = _alvo(context)
    if raiz is None or peca is None:
        return
    layout.separator()
    layout.operator("caffmob.armario_v2_window_open", text=tr("Abrir janela do construtor"), icon='WINDOW')
    # Na porta, o "Excluir" do submenu é a mesma ação com o nome certo — o genérico some.
    if getattr(peca.btm_armario_parte, 'papel', '') not in PAPEIS_PORTA:
        layout.operator("caffmob.armario_v2_apagar_peca", text=tr("Apagar peça"), icon='TRASH')
    if anim.animavel(peca):
        layout.separator()
        if getattr(peca.btm_armario_parte, 'papel', '') in PAPEIS_PORTA:
            # A porta (giro ou correr) abre/fecha dentro do submenu "Portas", com as 4 opções da porta (106).
            layout.menu(BTM_MT_ArmarioV2Portas.bl_idname, text=tr("Portas"),
                        icon='TRIA_DOWN' if anim.estado(peca) else 'TRIA_RIGHT')
        else:
            # Gaveta (e o resto animável que não é porta): o item avulso de antes, sem submenu.
            layout.operator("caffmob.armario_v2_alternar", text=anim.rotulo(peca),
                            icon='TRIA_DOWN' if anim.estado(peca) else 'TRIA_RIGHT')
    if divisao_da_peca(raiz, peca)[0] is not None:
        layout.separator()
        layout.operator("caffmob.armario_v2_duplicar", text=tr("Duplicar"), icon='DUPLICATE')
        layout.operator("caffmob.armario_v2_excluir", text=tr("Excluir"), icon='X')
        layout.operator("caffmob.armario_v2_girar", text=tr("Girar (divisória <-> prateleira)"),
                        icon='LOOP_BACK')


class BTM_MT_ArmarioV2Portas(bpy.types.Menu):
    """Submenu "Portas" do botão direito: as 4 opções da porta, na porta do armário v2 e na da biblioteca (106).

    - **Inverter folha**: troca a dobradiça de lado, mantendo a abertura para fora (`inverter_chave` no v2; a folha
      da biblioteca vira a dobradiça no agregado).
    - **Abrir/Fechar**: um único item de alternância com o rótulo da ação oposta ao estado — a animação é o próprio
      abrir, não há opção separada de "animar". Na biblioteca o marco abre/fecha todas as folhas.
    - **Duplicar porta**: a segunda porta nasce solta ao lado (no v2, fora do armário, para o próximo Gerar não a
      apagar; na biblioteca, ao lado da original, sem furar a parede).
    - **Excluir**: apaga de verdade (cena + orçamento) — diferente do OFF, que só desativa; na biblioteca a parede
      hospedeira volta a ser inteira.
    Sem porta animável sob a seleção o submenu nem é oferecido; sem curso a porta não anima e o item some em vez de
    fingir que abriu.
    """

    bl_idname = "BTM_MT_ArmarioV2Portas"
    bl_label = "Portas"

    def draw(self, context):
        layout = self.layout
        if _porta_biblioteca(context) is not None:
            from ..inspection.adapters import library_openings as lib_mod
            ativo = getattr(context, 'active_object', None)
            frentes = lib_mod.fronts_for_object(ativo, context.scene)
            layout.operator("caffmob.door_inverter_lado", text=tr("Inverter folha"), icon='LOOP_BACK')
            if frentes:
                aberta = any(frente.is_open() for frente in frentes)
                layout.operator("caffmob.porta_biblioteca_alternar",
                                text=tr("Fechar") if aberta else tr("Abrir"),
                                icon='TRIA_DOWN' if aberta else 'TRIA_RIGHT')
            layout.operator("caffmob.porta_biblioteca_duplicar", text=tr("Duplicar porta"), icon='DUPLICATE')
            layout.operator("caffmob.porta_biblioteca_excluir", text=tr("Excluir"), icon='X')
            return
        _raiz, peca = _alvo(context)
        if peca is None or not anim.animavel(peca):
            return
        if getattr(peca.btm_armario_parte, 'papel', '') not in PAPEIS_PORTA:
            return
        layout.operator("caffmob.door_inverter_lado", text=tr("Inverter folha"), icon='LOOP_BACK')
        layout.operator("caffmob.armario_v2_alternar", text=anim.rotulo(peca),
                        icon='TRIA_DOWN' if anim.estado(peca) else 'TRIA_RIGHT')
        layout.operator("caffmob.armario_v2_duplicar_porta", text=tr("Duplicar porta"), icon='DUPLICATE')
        layout.operator("caffmob.armario_v2_apagar_peca", text=tr("Excluir"), icon='X')


def _menu(self, context):
    desenhar_menu(self.layout, context)


classes = (BTM_OT_ArmarioV2Duplicar, BTM_OT_ArmarioV2Excluir, BTM_OT_ArmarioV2Girar,
           BTM_OT_ArmarioV2ApagarPeca, BTM_OT_ArmarioV2DuplicarPorta, BTM_OT_BibliotecaAlternar,
           BTM_OT_BibliotecaDuplicar, BTM_OT_BibliotecaExcluir, BTM_MT_ArmarioV2Portas)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_MT_object_context_menu.append(_menu)


def unregister():
    bpy.types.VIEW3D_MT_object_context_menu.remove(_menu)
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)


# Valor inline da edição (029, T016/T018; RN-03) ---------------------------------------------------------------------

MARGEM_MENU = 6.0
COR_VALOR_FUNDO = (0.122, 0.149, 0.188, 1.0)
COR_VALOR_TEXTO = (0.984, 0.988, 0.996, 1.0)


def _retangulo(shader, x0, y0, x1, y1, cor):
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    batch = batch_for_shader(shader, 'TRI_FAN', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _texto(texto, x, y, cor, tamanho=11):
    import blf  # type: ignore

    blf.size(0, tamanho)
    blf.position(0, x, y, 0.0)
    blf.color(0, *cor[:3], 1.0)
    blf.draw(0, texto)


ROTULOS_LADO_INLINE = {'esq': 'esq', 'dir': 'dir', 'baixo': 'baixo', 'cima': 'cima'}


def _rotulo_inline(edicao):
    """O que o valor inline mede (P5 da análise do vídeo do editor, 2026-12-08).

    O número sozinho ("120 mm") não diz a referência — e no MOVER ela mudava sem avisar (a distância até a
    vizinha mais próxima, de um lado ou do outro). O rótulo nomeia a referência: o lado da vizinha no MOVER,
    a espessura no REDIMENSIONAR, a peça original no DUPLICAR.
    """
    modo = str(edicao.get('modo') or '')
    if modo == 'REDIMENSIONAR':
        return 'espessura'
    if modo == 'DUPLICAR':
        return 'da original'
    lado = str(edicao.get('lado_min') or '')
    if lado not in ROTULOS_LADO_INLINE:
        lado = str(edicao.get('lado') or '')
    return ROTULOS_LADO_INLINE.get(lado, 'à vizinha')


def texto_inline(sessao):
    """Texto do campo inline do modo corrente, em mm e com a referência (string vazia sem edição)."""
    edicao = getattr(sessao, 'edicao', None)
    if not edicao:
        return ''
    rotulo = _rotulo_inline(edicao)
    if edicao.get('campo'):
        return f"{rotulo} {edicao['campo']} mm"
    return f"{rotulo} {float(edicao.get('valor', 0.0)):g} mm"


def desenhar_sobreposicoes(region, sessao):
    """Desenha o valor inline da edição sobre o preview (RF-02, RN-03).

    O menu branco de toque longo (4 s) foi removido no bug 043: o menu de contexto da janela é só o preto
    (`BTM_MT_ArmarioV2WindowContext`, botão direito), com todas as opções. Aqui fica só o campo do modo corrente.
    """
    if region is None or sessao is None:
        return
    valor = texto_inline(sessao)
    if not valor:
        return
    try:
        import gpu  # type: ignore
        import blf  # type: ignore
    except ImportError:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    # A caixa cresce com o rótulo (P5): "espessura 15 mm" não cabe nos 82 px do número sozinho.
    blf.size(0, 11)
    largura_caixa = max(82.0, blf.dimensions(0, valor)[0] + 12.0)
    ancora = _ancora_do_valor(sessao, region)
    x0 = min(max(MARGEM_MENU, float(ancora[0])),
             max(MARGEM_MENU, float(region.width) - largura_caixa - 8.0))
    y0 = max(MARGEM_MENU, float(ancora[1]))
    _retangulo(shader, x0, y0, x0 + largura_caixa, y0 + 20.0, COR_VALOR_FUNDO)
    _texto(valor, x0 + 6.0, y0 + 5.0, COR_VALOR_TEXTO)


def _ancora_do_valor(sessao, region):
    """Canto do campo inline: acima da peça em edição (RN-03).

    O campo preso ao ponto do toque ficava no canto da janela quando a edição começava sem menu (teclado ou
    operador): na sessão gráfica de 2026-12-02 o "675 mm" apareceu no rodapé, longe da prateleira. A peça é
    procurada pela origem (bug 043): duas prateleiras têm o mesmo nome e a âncora caía na primeira.
    """
    selecionado = getattr(sessao, 'selecionado', None) or {}
    chave = selecionado.get('origem_uid') or selecionado.get('nome')
    for hit in getattr(sessao, 'hits', ()) or ():
        rect = hit.get('rect')
        if chave and (hit.get('origem_uid') or hit.get('nome')) == chave and rect:
            x0, _y0, _x1, y1 = rect
            if y1 + 24.0 <= float(region.height):
                return x0, y1 + 4.0
            return x0, max(MARGEM_MENU, _y0 - 24.0)
    return 10.0, 10.0
