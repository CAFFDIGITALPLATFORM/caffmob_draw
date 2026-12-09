"""Editor live do armário em L (Fase 2, 2026-12-09): regeneração ao vivo das medidas.

O bug da incoerência (B5): editar largura/altura/profundidade/A/B pelo painel escrevia o spec
e as cotas, mas a malha ficava velha até o próximo Gerar manual. O conserto é regenerar no
caminho do painel, com debounce por assinatura — o mesmo tique de dois passos do editor inline
(PR #83, referência): só gera quando a assinatura do spec está igual à do tique anterior (o
usuário parou de arrastar/digitar) e diferente da última geração.

Por que um timer (`bpy.app.timers`) e não gerar dentro do `update=` da propriedade: o `update=`
roda no contexto RNA e não pode recriar objetos; o timer roda no laço principal, fora dele.
Em `--background` o timer não dispara (o Blender não gira o laço): quem testa chama `tique()`
direto, e a UI real usa o timer. A regeneração é a mesma `ops.gerar_armario` do botão Gerar —
não há segundo motor: o `bmesh` direto foi descartado porque duplicaria `build.gerar` (que já
usa `bmesh` por baixo) e divergiria do corte/BOM.

Validação não-bloqueante: Medida A/B fora do limite do mockup (A < P−50, B < W−50, A/B ≥ 150 mm)
é ajustada sozinha para o limite e o aviso vai para `caff_l_cabinet.aviso`, sem erro GEO e sem
travar o módulo — o armário continua editável. O limite do ajuste não é o do `validate` (50 mm):
é o vão morto visível (`cantos.VAO_MORTO_MINIMO_VISIVEL_MM`, 150 mm) — com 51 mm o L vira uma
caixa aos olhos, então o clamp re-proporciona A/B quando W/P encolhem, em vez de deixar o spec
válido mas degenerado.
"""

import bpy  # type: ignore

from ..data.i18n import tr

# Debounce: o tique roda a cada 0,15 s; a regeneração sai no segundo tique estável (~0,3 s
# depois da última edição). O valor é o mesmo passo do modal da janela (0,1 s), arredondado
# para cima para não gerar no meio do arraste do slider.
INTERVALO_TIQUE = 0.15
# Seções da assinatura que regeneram o armário (as mesmas do inline da PR #83).
_SECOES_SPEC = ('spec', 'divisoes', 'gavetas', 'internos')

# Padrões do armário em L novo (o "Novo armário em L" do painel): aéreo 900×900, braços 350/350,
# pendurado a 1100 mm do piso.
NOVO_LARGURA_MM = 900.0
NOVO_ALTURA_MM = 700.0
NOVO_PROFUNDIDADE_MM = 900.0
NOVO_MEDIDA_A_MM = 350.0
NOVO_MEDIDA_B_MM = 350.0
NOVO_COTA_INFERIOR_MM = 1100.0

# Estado por raiz (chave: ponteiro do objeto): {'anterior', 'gerada', 'tentada', 'erro'}.
# `gerada` é a última assinatura que gerou de verdade; `tentada` é a última que o Gerar recusou
# (fix 2026-12-09: marcar a falha como `gerada` escondia o erro e travava a retentativa — a
# assinatura recusada ficava "gerada" para sempre e a próxima edição igual nem tentava de novo).
_ESTADO = {}
# Guarda de reentrância do clamp: escrever a medida dentro do próprio `update=` dela.
_CLAMPANDO = False


def _raiz_valida(raiz):
    """True quando a raiz ainda existe na cena (o objeto apagado levanta ReferenceError)."""
    if raiz is None:
        return False
    try:
        return bool(raiz.name) and raiz.name in bpy.data.objects
    except ReferenceError:
        return False


def _estado(raiz):
    """Estado de debounce da raiz (cria zerado); None sem raiz válida."""
    if not _raiz_valida(raiz):
        return None
    chave = raiz.as_pointer()
    estado = _ESTADO.get(chave)
    if estado is None:
        estado = {'raiz': raiz, 'anterior': None, 'gerada': None, 'tentada': None, 'erro': ''}
        _ESTADO[chave] = estado
    return estado


def assinatura_spec(raiz):
    """Impressão digital só do spec (medidas, divisões, gavetas, internos): o que regenera o armário."""
    from . import window as win_mod

    assinatura = win_mod.assinatura_do_estado(raiz)
    return tuple(assinatura.get(secao, '') for secao in _SECOES_SPEC)


def erro_regeneracao(raiz):
    """Último erro da regeneração ao vivo da raiz, ou '' (o painel de diagnósticos lê daqui)."""
    estado = _ESTADO.get(raiz.as_pointer()) if _raiz_valida(raiz) else None
    return (estado or {}).get('erro', '')


def tique(raiz, context=None):
    """Um passo do debounce: regenera quando o spec estabilizou e mudou desde a última geração.

    Devolve True quando regenerou a cena. Sem armário gerado, não regenera sozinho (Montar
    Caixa/Gerar, como antes). Quando a geração falha, a assinatura é marcada como TENTADA — nunca
    como gerada: o erro fica em `erro_regeneracao` (o painel principal o mostra), o timer para, e
    a próxima edição (assinatura nova) tenta de novo. Sem isso o número mudava e a malha não.
    """
    if not _raiz_valida(raiz):
        return False
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None or not bool(getattr(armario, 'gerado', False)):
        return False
    estado = _estado(raiz)
    if estado is None:
        return False
    atual = assinatura_spec(raiz)
    gerada = estado.get('gerada')
    tentada = estado.get('tentada')
    anterior = estado.get('anterior')
    estado['anterior'] = atual
    if atual == gerada or atual == tentada or atual != anterior:
        return False
    from . import ops as ops_mod

    contexto = context if context is not None else bpy.context
    gerou, avisos = ops_mod.gerar_armario(raiz, contexto)
    if gerou:
        estado['gerada'] = atual
        estado['tentada'] = None
        estado['erro'] = ''
    else:
        estado['tentada'] = atual
        estado['erro'] = '; '.join(avisos)
    return gerou


def _tique_timer():
    """Timer do debounce: um passo por raiz suja; para quando nenhuma espera mais."""
    global _ESTADO
    esperando = False
    for chave in list(_ESTADO):
        estado = _ESTADO.get(chave)
        raiz = (estado or {}).get('raiz')
        if not _raiz_valida(raiz):
            _ESTADO.pop(chave, None)
            continue
        tique(raiz)
        estado = _ESTADO.get(chave)
        if estado is not None:
            anterior = estado.get('anterior')
            # Espera enquanto há assinatura nova sem geração e sem tentativa: a recusada (`tentada`)
            # não gira o timer — só uma edição nova (assinatura diferente) retenta.
            if anterior is not None and anterior != estado.get('gerada') \
                    and anterior != estado.get('tentada'):
                esperando = True
    return INTERVALO_TIQUE if esperando else None


def agendar_regeneracao(raiz):
    """Marca a raiz como suja e garante o timer do debounce (idempotente, sem tocar na cena)."""
    if not _raiz_valida(raiz):
        return
    _estado(raiz)
    if not bpy.app.timers.is_registered(_tique_timer):
        bpy.app.timers.register(_tique_timer, first_interval=INTERVALO_TIQUE)


def update_l_cabinet_realtime(self, context):
    """`update=` do `caff_l_cabinet`: a edição agenda a regeneração ao vivo (debounce).

    Não escreve nada na cena aqui: só marca a raiz como suja. O `set()` da propriedade já
    gravou o valor no spec (`btm_armario`) — este grupo é só a face editável dele.
    """
    try:
        raiz = self.id_data
    except (AttributeError, ReferenceError):
        return
    agendar_regeneracao(raiz)


def aplicar_clamp(armario):
    """Ajusta Medida A/B do L para dentro do limite visível; devolve o aviso, ou ''.

    A/B ficam com no máximo o total menos o vão morto visível (`cantos.limite_braco`, 150 mm) e no
    mínimo o braço mínimo do mockup (150 mm). O `validate` aceita até 50 mm de vão morto, mas com
    51 mm o L vira uma caixa aos olhos — por isso o teto aqui é mais curto que o do mockup, e o
    aviso diz o valor ajustado. Sem medida (zero, spec antigo ainda não migrado) não toca: a
    migração resolve no Gerar. Nunca levanta erro — o módulo continua editável e o aviso vai para
    o painel.
    """
    global _CLAMPANDO
    if armario is None or _CLAMPANDO:
        return ''
    if str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return ''
    from . import cantos as cantos_mod

    avisos = []
    minimo = float(cantos_mod.BRACO_MINIMO_MM)
    limites = (('medida_a_mm', 'Medida A', cantos_mod.limite_braco(float(armario.profundidade))),
               ('medida_b_mm', 'Medida B', cantos_mod.limite_braco(float(armario.largura))))
    _CLAMPANDO = True
    try:
        for campo, rotulo, limite in limites:
            valor = float(getattr(armario, campo, 0.0) or 0.0)
            if valor <= 0.0:
                continue
            novo = min(max(valor, minimo), limite)
            if abs(novo - valor) > 1e-9:
                setattr(armario, campo, novo)
                avisos.append(tr("{} ajustada para {} mm (limite: {} mm)").format(rotulo, f"{novo:g}",
                                                                                  f"{limite:g}"))
    finally:
        _CLAMPANDO = False
    return '; '.join(avisos)


def _avisar_clamp(raiz, aviso):
    """Escreve o aviso do clamp no `caff_l_cabinet` da raiz (o painel lê daqui)."""
    if not aviso or not _raiz_valida(raiz):
        return
    try:
        grupo = getattr(raiz, 'caff_l_cabinet', None)
        if grupo is not None:
            grupo.aviso = aviso
    except (AttributeError, ReferenceError):
        return


def dimensao_alterada(armario):
    """`update=` das medidas do spec (`largura/altura/profundidade/medida_a_mm/medida_b_mm`).

    Aplica o clamp de A/B e agenda a regeneração ao vivo. É o caminho do painel antigo
    (`panel.py` / `panel_window.py`): editar o campo regenera a geometria junto com as cotas.
    """
    try:
        raiz = armario.id_data
    except (AttributeError, ReferenceError):
        return
    if not _raiz_valida(raiz):
        return
    if (str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() == 'L'
            and float(getattr(armario, 'medida_b_mm', 0.0) or 0.0) > 0.0):
        # No L novo a profundidade é o total P e `right_width_mm` espelha P (`spec.py`): sem isto
        # o valor ficava travado no preset (950 mm) depois de editar a profundidade, e a planta
        # mostrava a régua errada. Só no L novo (`medida_b_mm > 0`): no spec antigo sem medida B,
        # `cantos.medida_b` lê `right_width_mm − profundidade` como reserva — sincronizar ali
        # zeraria a medida B. `right_width_mm` não tem `update=`, então não recursiona.
        armario.right_width_mm = float(armario.profundidade)
    aviso = aplicar_clamp(armario)
    if aviso:
        _avisar_clamp(raiz, aviso)
    agendar_regeneracao(raiz)


def limpar_aviso(raiz):
    """Limpa o aviso do clamp (a próxima edição sem clamp o apaga sozinha no painel)."""
    try:
        grupo = getattr(raiz, 'caff_l_cabinet', None)
        if grupo is not None:
            grupo.aviso = ''
    except (AttributeError, ReferenceError):
        return


# Operadores ------------------------------------------------------------------------------------------------------


class BTM_OT_LCabinetNovo(bpy.types.Operator):
    """Cria um armário em L novo (aéreo 900×900, braços 350/350, a 1100 mm do piso) e gera"""
    bl_idname = "caffmob_draw.l_cabinet_novo"
    bl_label = "Novo armário em L"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from . import build
        from . import ops as ops_mod

        raiz = build.criar_raiz(context.scene)
        armario = raiz.btm_armario
        armario.corner_kind = 'L'
        armario.corner_side = 'ESQ'
        armario.largura = NOVO_LARGURA_MM
        armario.altura = NOVO_ALTURA_MM
        armario.profundidade = NOVO_PROFUNDIDADE_MM
        # No modelo novo a segunda perna espelha o total P: o `validate` exige `right_width_mm` > 0
        # para o L (sem ele o Gerar recusa com "Segunda perna do canto fora da faixa: 0 mm").
        armario.right_width_mm = NOVO_PROFUNDIDADE_MM
        armario.medida_a_mm = NOVO_MEDIDA_A_MM
        armario.medida_b_mm = NOVO_MEDIDA_B_MM
        armario.lateral_esq_ativa = True
        armario.lateral_dir_ativa = True
        armario.base_inf_ativa = True
        armario.base_sup_ativa = True
        armario.fundo_ativo = True
        armario.porta_ativa = True
        raiz.location = (0.0, 0.0, NOVO_COTA_INFERIOR_MM / 1000.0)
        if getattr(context, 'view_layer', None) is not None:
            context.view_layer.objects.active = raiz
        raiz.select_set(True)
        ops_mod.semear_contrato(context.scene)
        gerou, avisos = ops_mod.gerar_armario(raiz, context)
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if not gerou:
            return {'CANCELLED'}
        # A geração já saiu: marca a assinatura como gerada para o timer do `update=` das medidas
        # acima não regenerar de novo à toa no próximo tique.
        estado = _estado(raiz)
        if estado is not None:
            estado['gerada'] = assinatura_spec(raiz)
            estado['anterior'] = estado['gerada']
            estado['tentada'] = None
            estado['erro'] = ''
        return {'FINISHED'}


class BTM_OT_LCabinetExportJson(bpy.types.Operator):
    """Exporta o armário em L em JSON (spec, peças e cutlist)"""
    bl_idname = "caffmob_draw.l_cabinet_export_json"
    bl_label = "Exportar armário em JSON"
    bl_options = {'REGISTER'}
    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={'HIDDEN'})  # type: ignore
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')  # type: ignore
    esquema: bpy.props.EnumProperty(
        name="Esquema", items=[('V2', "caff_mob_armario_v2", "Estado completo do editor"),
                               ('V1', "caffmob.armario.v1", "Spec e cutlist")], default='V2')  # type: ignore

    @classmethod
    def poll(cls, context):
        from . import build

        raiz = build.raiz_de(getattr(context, 'active_object', None))
        if raiz is None:
            return False
        return str(getattr(raiz.btm_armario, 'corner_kind', 'NONE') or 'NONE').upper() == 'L'

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = "armario_em_l.json"
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        import json

        from . import build
        from . import ops as ops_mod
        from . import parity_core
        from . import validar as validar_mod

        raiz = build.raiz_de(getattr(context, 'active_object', None))
        if raiz is None or not self.filepath:
            return {'CANCELLED'}
        spec, itens = validar_mod.pecas_da_raiz(raiz)
        if spec is None:
            return {'CANCELLED'}
        armario = raiz.btm_armario
        if self.esquema == 'V2':
            dados = parity_core.payload_v2(spec, ops_mod.divisoes_do_armario(armario),
                                           ops_mod.gavetas_do_armario(armario),
                                           ops_mod.internos_do_armario(armario))
        else:
            dados = parity_core.payload(spec, itens)
        with open(self.filepath, 'w', encoding='utf-8') as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, indent=2)
        self.report({'INFO'}, tr("Armário exportado: {}").format(self.filepath))
        return {'FINISHED'}


classes = (BTM_OT_LCabinetNovo, BTM_OT_LCabinetExportJson)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    if bpy.app.timers.is_registered(_tique_timer):
        bpy.app.timers.unregister(_tique_timer)
    _ESTADO.clear()
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
