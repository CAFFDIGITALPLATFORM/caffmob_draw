"""Lançador do construtor de armário v2 na vista 3D (feature 017, T023; atualizado pelo BUG-20261129-V24Y).

Desde o item 1 da análise de usabilidade de 2026-12-08 o painel **volta a editar** o armário, inline, sem a janela
em tela cheia: com o editor inline aberto (`inline.abrir_inline`), este painel desenha as sete abas, o estado e os
comandos; sem ele, mostra o estado e os dois caminhos de abertura (Editar no 3D, o padrão, e o Editor 2D na janela,
que guarda o preview 2D). A seleção de um módulo de biblioteca continua abrindo a conversão em armário.

O histórico abaixo descreve o painel anterior e fica como referência das funções que a janela reaproveita:

- **Cabeçalho** com o tipo de montagem, o vão da peça escolhida na coleção ativa e a chapa máxima do contrato.
- **Janela vazia** (RN-01): sem nenhuma das quatro chapas da caixa ligada, a janela mostra o estado vazio com Montar
  Caixa, que liga laterais, bases e fundo e gera (RF-01).
- **Móvel da construção antiga** (RN-23, RF-26): selecionar um móvel do construtor anterior, sem `btm_armario`, mostra
  só o aviso de que a edição exige recriar pelo motor novo. Gerar e Aplicar não aparecem, e nada no móvel é alterado.
- **Ações**: Gerar, Aplicar, Cancelar e Limpar são os operadores de `ops` (T021); Montar Caixa é o operador de montagem
  rápida. Gerar fica desabilitado enquanto o contrato de chapas não permitir (`chapas.pode_gerar`), com os motivos
  escritos abaixo do botão (RN-02).
- **Contrato de chapas** (D-11, RF-03): o contrato é semeado do Padrão de Dimensões ativo ao **abrir** o construtor
  (`ops.semear_contrato`) e pelo botão `Semear do Padrão de Dimensões`, que aparece quando ainda não há contrato. O
  desenho do painel só lê — desenhar não escreve na cena.

As listas de divisórias, gavetas e internos são as coleções gravadas no armário: o painel edita o que existe, campo a
campo, e **insere** pelas ações de D-21 (`Inserir divisória`, `Inserir prateleira`, `Inserir matriz`, `Criar bloco de
gavetas` e `Inserir interno`), que regravam a coleção e geram de novo num único passo de desfazer. Os campos de
variante, matriz e bloco ficam no armário, como as sub-abas, porque o painel só desenha: quem escreve é o operador.
"""

import bpy  # type: ignore

from ..data.i18n import tr
from ..data.units import formatar_mm
from . import anim
from . import assets_ferragens as assets_mod
from . import build
from . import chapas as chapas_mod
from . import conferencia
from . import corredica as corredica_mod
from . import direcao as direcao_mod
from . import dobradica as dobradica_mod
from . import ops
from . import ponte
from . import resumo
from . import spec as spec_mod
from . import window as win_mod

CATEGORIA = "CAFFMob Draw"


# Armário da cena -------------------------------------------------------------------------------------------------
def raiz_da_selecao(context):
    """Armário v2 da seleção ativa, subindo a hierarquia; `None` quando a seleção não é de um armário v2."""
    return build.raiz_de(getattr(context, 'active_object', None))


def raiz_da_cena(context):
    """Armário v2 da seleção ativa ou, sem seleção de peça, o primeiro da coleção do construtor."""
    obj = raiz_da_selecao(context)
    if obj is not None:
        return obj
    colecao = bpy.data.collections.get(build.COLECAO)
    if colecao is None:
        return None
    for candidato in colecao.objects:
        if build.e_raiz(candidato):
            return candidato
    return None


def movel_antigo(context):
    """Móvel do construtor anterior na seleção: tem os grupos do editor 2D e não tem `btm_armario` (D-14).

    Módulo de biblioteca fica de fora: desde T026 ele é editável pelo motor novo, pela ponte de `ponte.py` (RN-21).
    """
    obj = getattr(context, 'active_object', None)
    if ponte.modulo_da_selecao(context) is not None:
        return False
    return ops.e_construcao_antiga(obj)


# Estado do armário -----------------------------------------------------------------------------------------------
def _vao_ativo(armario):
    """Vão da peça escolhida na coleção ativa; o mesmo critério da inserção (D-21)."""
    return ops.vao_ativo(armario)


def peca_da_selecao(context):
    """Peça do armário v2 na seleção ativa, ou `None`.

    O grupo `btm_armario_parte` existe em **todo** `Object`, vazio por padrão, então testar se ele está preenchido
    aceitava qualquer objeto da cena. A peça é o objeto com papel gravado e a raiz v2 acima (`build.raiz_de`), o mesmo
    critério de root do resto do pacote (T033/T034).
    """
    obj = getattr(context, 'active_object', None)
    parte = getattr(obj, 'btm_armario_parte', None) if obj is not None else None
    if parte is None or not parte.papel:
        return None
    return obj if build.raiz_de(obj) is not None else None


def _peca_escolhida(context):
    obj = peca_da_selecao(context)
    return obj.name if obj is not None else ''


def _violacoes(raiz, spec, contrato):
    """Peças que passam da chapa, para a linha de estado (RN-03, RN-16); vazio sem contrato configurado."""
    if chapas_mod.pode_gerar(contrato):
        return ()
    armario = raiz.btm_armario
    itens = build.pecas(spec, ops.divisoes_do_armario(armario), ops.gavetas_do_armario(armario),
                        ops.internos_do_armario(armario))
    pecas = [conferencia.Peca(item['papel'], item['nome'], *build.medidas_de_corte(item), item['espessura'])
             for item in itens]
    return tuple(conferencia.conferir(pecas, contrato))


def _caixa_ligada(armario):
    return any((armario.lateral_esq_ativa, armario.lateral_dir_ativa, armario.base_inf_ativa, armario.base_sup_ativa))


# Sub-abas -------------------------------------------------------------------------------------------------------
def _divisoes_da_subaba(armario, subaba):
    """Divisórias da sub-aba: Vertical e Horizontal filtram o eixo; Múltipla mostra os dois."""
    if subaba == 'VERTICAL':
        return [item for item in armario.divisoes if item.eixo == 'VERTICAL']
    if subaba == 'HORIZONTAL':
        return [item for item in armario.divisoes if item.eixo == 'HORIZONTAL']
    return list(armario.divisoes)


def _gavetas_da_subaba(armario, subaba):
    """Gavetas da sub-aba.

    O modelo da gaveta não tem coluna de tipo: interna e externa saem do próprio modelo (s/ e c/ contra-frente, como o
    mockup), a sapateira é uma gaveta qualquer e `Prat. c/ Corrediça` pede a corrediça 3D ligada.
    """
    itens = list(armario.gavetas)
    if subaba == 'INTERNAS':
        return [item for item in itens if item.modelo.startswith('s_cf_')]
    if subaba == 'EXTERNAS':
        return [item for item in itens if item.modelo.startswith('c_cf_')]
    if subaba == 'PRAT_CORREDICA':
        return [item for item in itens if item.corredica_3d]
    return itens


# Desenho ---------------------------------------------------------------------------------------------------------
def _cabecalho(layout, context, raiz, spec, contrato):
    violacoes = _violacoes(raiz, spec, contrato)

    # Barra de título estilo mockup (título + status de chapa + acesso rápido ao Plano de Corte)
    # Título em linha própria: com os dois atalhos na mesma linha, o painel estreito truncava o título e os botões.
    topo = layout.box()
    titulo = topo.row(align=True)
    titulo.label(text=tr("Construtor de Armários"), icon='MESH_CUBE')
    linha = topo.row(align=True)
    linha.operator("caffmob.opcut_generate", text=tr("Plano de Corte"), icon='MOD_ARRAY')
    linha.operator("caffmob.armario_v2_window_open", text=tr("Editor 2D (janela)"), icon='FULLSCREEN_ENTER')

    # Badge de status de chapa + dimensões + montagem
    status = topo.row(align=True)
    if contrato.configurado:
        status_txt = tr("Chapa OK ({}×{})").format(f"{contrato.comprimento_max:g}", f"{contrato.largura_max:g}")
        status.label(text=tr("Fora da chapa ({})").format(len(violacoes)) if violacoes else status_txt,
                     icon='ERROR' if violacoes else 'CHECKMARK')
    else:
        status.label(text=tr("Contrato de chapas pendente"), icon='INFO')

    # Barra de ferramentas superior estilo mockup (Montar Caixa | Limpar | Abrir/Fechar)
    tb = layout.row(align=True)
    tb.operator("caffmob.armario_v2_montar_caixa", text=tr("Montar Caixa"), icon='CUBE')
    tb.operator("caffmob.armario_v2_limpar", text=tr("Limpar"), icon='TRASH')
    alvo = anim.alvo_de(context)
    if alvo is not None:
        tb.operator("caffmob.armario_v2_alternar", text=anim.rotulo(alvo),
                    icon='TRIA_DOWN' if anim.estado(alvo) else 'TRIA_RIGHT')


def _desenhar_abas(layout, armario):
    """Grade de 7 abas em 2 colunas (4 linhas) com ícones: os rótulos completos cabem na largura do painel.

    A grade de 4 + 3 numa linha só (como no mockup, que tem a janela inteira) truncava "Estrutura", "Divisões",
    "Gavetas" e "Internos" na barra lateral padrão de 280 px; em duas colunas o texto do mockup aparece inteiro.
    """
    abas = (
        ('ESTRUTURA', "Estrutura", 'CUBE'),
        ('DIVISOES', "Divisões", 'GRID'),
        ('GAVETAS', "Gavetas", 'MOD_ARRAY'),
        ('INTERNOS', "Internos", 'MOD_BEVEL'),
        ('PORTAS', "Portas", 'MESH_PLANE'),
        ('DESLIZANTES', "Deslizantes", 'ARROW_LEFTRIGHT'),
        ('FUNDOS', "Fundos", 'MOD_SOLIDIFY'),
    )
    for inicio in range(0, len(abas), 2):
        linha = layout.row(align=True)
        for chave, rotulo, icone in abas[inicio:inicio + 2]:
            linha.prop_enum(armario, 'aba', chave, text=tr(rotulo), icon=icone)


def _subcabecalho(layout, raiz, spec):
    armario = raiz.btm_armario
    sub = layout.box()
    r1 = sub.row(align=True)
    r1.label(text=tr("Armário: {} × {} × {} mm").format(
        formatar_mm(spec.largura), formatar_mm(spec.altura), formatar_mm(spec.profundidade)
    ), icon='FULLSCREEN_ENTER')
    r2 = sub.row(align=True)
    r2.label(text=tr("Montagem: {}").format(tr(resumo.MONTAGENS.get(armario.tipo_montagem, armario.tipo_montagem))))
    r3 = sub.row(align=True)
    r3.label(text=tr("Vão ativo: {}").format(_vao_ativo(armario)))


def _janela_vazia(layout, armario):
    if _caixa_ligada(armario):
        return
    caixa = layout.box()
    caixa.label(text=tr("Janela de armário vazia"), icon='INFO')
    caixa.label(text=tr("Ative as laterais, a base inferior e a base superior, ou use Montar Caixa"))


def _estrutura(layout, context, raiz):
    armario = raiz.btm_armario
    contrato = context.scene.btm_armario_contrato

    caixa = layout.box()
    caixa.label(text=tr("Contrato de chapas"), icon='MESH_PLANE')
    linha = caixa.row(align=True)
    linha.prop(contrato, 'comprimento_max')
    linha.prop(contrato, 'largura_max')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    for papel in chapas_mod.PAPEIS:
        grade.prop(contrato, papel + '_mm')
    if not contrato.configurado:
        caixa.operator("caffmob.armario_v2_semear_contrato", text=tr("Semear do Padrão de Dimensões"),
                       icon='IMPORT')

    # Em L, as dimensões são as 4 seções do mockup (PR #81): Afastamento/Cotas, Dimensões, Portas e
    # Visualização, Posição Absoluta. Sem elas, a caixa de dimensões do armário reto.
    if armario.corner_kind == 'L':
        from . import panel_window as panel_window_mod

        panel_window_mod._desenhar_l(layout, raiz, armario, inline=True)
    else:
        caixa = layout.box()
        caixa.label(text=tr("Dimensões do armário"), icon='FULLSCREEN_ENTER')
        for campo in ('largura', 'altura', 'profundidade'):
            caixa.prop(armario, campo)
    caixa = layout.box()
    caixa.label(text=tr("Espessuras do armário"), icon='MOD_SOLIDIFY')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    for campo in spec_mod.THICKNESS_FIELDS:
        grade.prop(armario, campo + '_mm')
    caixa.prop(armario, 'bloquear_chapa', text=tr("Bloquear peça fora da chapa"))

    caixa = layout.box()
    caixa.label(text=tr("Caixa do armário"), icon='CUBE')
    linha = caixa.row(align=True)
    linha.prop(armario, 'lateral_esq_ativa')
    linha.prop(armario, 'lateral_dir_ativa')
    linha = caixa.row(align=True)
    linha.prop(armario, 'base_inf_ativa')
    linha.prop(armario, 'base_sup_ativa')
    caixa.prop(armario, 'acabamento')
    linha = caixa.row(align=True)
    linha.operator("caffmob.armario_v2_acabamento_todos", text=tr("Aplicar em todos"),
                   icon='MATERIAL').acabamento = armario.acabamento


    caixa = layout.box()
    caixa.label(text=tr("Montagem e orientações"), icon='MOD_BUILD')
    caixa.prop(armario, 'tipo_montagem')
    linha = caixa.row(align=True)
    linha.prop(armario, 'orientacao_frente')
    linha.prop(armario, 'orientacao_tras')

    caixa = layout.box()
    caixa.label(text=tr("Travessas"), icon='MOD_LENGTH')
    linha = caixa.row(align=True)
    linha.prop(armario, 'contra_frente_ativa', text=tr("Contra-frente"))
    linha.prop(armario, 'peca_tras_ativa', text=tr("Peça de trás"))
    caixa.prop(armario, 'travessa_altura', text=tr("Altura da travessa (mm)"))

    # Corrediças (031, RF01): o seletor só aparece quando há gavetas; mostra o desconto e o nominal automático.
    caixa = layout.box()
    caixa.label(text=tr("Corrediças das gavetas"), icon='MOD_SHRINKWRAP')
    if len(armario.gavetas):
        caixa.prop(armario, 'corredica')
        caixa.prop(armario, 'corredica_comprimento', text=tr("Comprimento nominal (0 = automático)"))
        disponivel = armario.profundidade - float(armario.espessura_porta_mm)
        folga = corredica_mod.folga_lateral(armario.corredica)
        nominal = corredica_mod.comprimento_nominal(armario.corredica, disponivel)
        caixa.label(text=tr("Desconto na largura: {} mm · comprimento automático: {} mm").format(
            f"{folga:g}", f"{nominal:g}"), icon='INFO')
        manual = float(armario.corredica_comprimento or 0.0) or None
        # Malha da Quadro V6 (031): de onde sai o modelo 3D do nominal efetivo — pasta do usuário, pacote ou fallback.
        if str(armario.corredica or '').upper() == corredica_mod.OCULTA_QUADRO:
            origem, artigo = assets_mod.origem_da_corredica_quadro(
                manual or nominal, 'ESQUERDA', pasta_usuario=assets_mod.pasta_usuario_ferragens())
            if origem == 'usuario':
                caixa.label(text=tr("Malha da corrediça: {} (pasta do usuário)").format(artigo), icon='INFO')
            elif origem == 'repo':
                caixa.label(text=tr("Malha da corrediça: {} (modelo do pacote)").format(artigo), icon='INFO')
            else:
                caixa.label(text=tr("Malha da corrediça: fallback procedural (sem arquivo)"), icon='INFO')
        largura_vao = armario.largura - (float(armario.espessura_lateral_mm) if armario.lateral_esq_ativa else 0.0) \
            - (float(armario.espessura_lateral_mm) if armario.lateral_dir_ativa else 0.0)
        for problema in corredica_mod.validar_corredica(armario.corredica, disponivel, manual, largura_vao):
            caixa.label(text=problema, icon='ERROR')
    else:
        caixa.label(text=tr("Sem gavetas: a corrediça não se aplica a este armário"), icon='INFO')

    caixa = layout.box()
    caixa.label(text=tr("Frentes (layout e folgas)"), icon='MOD_LENGTH')
    caixa.prop(armario, 'layout_frentes')
    caixa.prop(armario, 'frente_montagem')
    caixa.prop(armario, 'frente_estilo')
    if armario.frente_estilo == 'BICOLOR':
        caixa.prop(armario, 'frente_miolo_material')
    if armario.frente_estilo == 'COUNTRY':
        caixa.prop(armario, 'frente_country_desenho')
    caixa.prop(armario, 'borda_aluminio')
    caixa.prop(armario, 'borda_aluminio_filete_mm')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.prop(armario, 'folga_superior')
    grade.prop(armario, 'folga_inferior')
    grade.prop(armario, 'folga_frentes')
    grade.prop(armario, 'recuo_lateral_frente')
    caixa.prop(armario, 'misto_lado_a_lado')
    if armario.misto_lado_a_lado:
        caixa.prop(armario, 'misto_lado')
        caixa.prop(armario, 'misto_dobradica')
    caixa.prop(armario, 'porta_abaixo_das_gavetas')

    caixa = layout.box()
    caixa.label(text=tr("Puxadores"), icon='HAND')
    caixa.prop(armario, 'puxador')
    caixa.prop(armario, 'puxador_orientacao')
    caixa.prop(armario, 'puxador_modelo')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.prop(armario, 'puxador_altura_perfil')
    grade.prop(armario, 'puxador_furacao')

    caixa = layout.box()
    caixa.label(text=tr("Base do módulo"), icon='MOD_BUILD')
    caixa.prop(armario, 'base_tipo')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.prop(armario, 'base_altura')
    grade.prop(armario, 'rodape_recuo')
    grade.prop(armario, 'pes_quantidade')
    linha = caixa.row()
    linha.prop(armario, 'rodizio_trava')

    caixa = layout.box()
    caixa.label(text=tr("Tamponamento"), icon='MOD_SOLIDIFY')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.prop(armario, 'tamponamento_lat_esq')
    grade.prop(armario, 'tamponamento_lat_dir')
    grade.prop(armario, 'tamponamento_topo')
    grade.prop(armario, 'tamponamento_base')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.prop(armario, 'tamponamento_espessura')
    grade.prop(armario, 'tamponamento_avanco')

    caixa = layout.box()
    caixa.label(text=tr("Acessórios"), icon='ADD')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.prop(armario, 'acessorio_tapete')
    grade.prop(armario, 'acessorio_divisor')
    grade.prop(armario, 'acessorio_led')
    grade.prop(armario, 'acessorio_lixeira')
    desenhar_led(layout, raiz)
    caixa = layout.box()
    caixa.label(text=tr("Exibição"), icon='HIDE_OFF')
    caixa.prop(armario, 'vista')

    # Alertas inteligentes (spec 8.3): leem o spec e as frentes geradas. O `spec_mod` já vem do topo do módulo —
    # um import local aqui tornaria o nome local da função inteira e quebraria o uso em "Espessuras" acima.
    from . import alertas as alertas_mod
    raiz = context.active_object
    while raiz is not None and getattr(raiz, 'btm_armario', None) is None:
        raiz = raiz.parent
    if raiz is not None:
        dados = {}
        for campo in spec_mod.Spec.__dataclass_fields__:
            if not hasattr(armario, campo):
                continue
            # As espessuras são floats em mm nos campos `_mm` (decisão 11); o enum legado não é lido.
            valor = getattr(armario, campo + '_mm', getattr(armario, campo)) \
                if campo in spec_mod.THICKNESS_FIELDS else getattr(armario, campo)
            dados[campo] = float(valor) if campo in spec_mod.THICKNESS_FIELDS else valor
        larguras = [o.dimensions.x * 1000.0 for o in raiz.children_recursive
                    if getattr(o, 'btm_armario_parte', None) is not None
                    and o.btm_armario_parte.papel == 'FRENTE_GAVETA']
        interna = any(getattr(g, 'interna', False) for g in armario.gavetas)
        avisos = alertas_mod.alertas(spec_mod.Spec(**dados), larguras, interna)
        caixa = layout.box()
        caixa.label(text=tr('Alertas'), icon='ERROR' if avisos else 'CHECKMARK')
        if not avisos:
            caixa.label(text=tr('Nenhum alerta.'), icon='CHECKMARK')
        for aviso in avisos:
            caixa.label(text=aviso['texto'], icon='CANCEL' if aviso['nivel'] == 'ERROR' else 'ERROR')

    # Inspetor da peça (spec 8.1): mostra a peça ativa do armário.
    ativo = context.active_object
    parte = getattr(ativo, 'btm_armario_parte', None) if ativo is not None else None
    caixa = layout.box()
    caixa.label(text=tr('Peça selecionada'), icon='OBJECT_DATA')
    if parte is None:
        caixa.label(text=tr('Clique numa peça do armário.'), icon='INFO')
    else:
        caixa.label(text=f"{parte.papel or '-'}  {parte.ferragem if parte.ferragem != 'NENHUMA' else ''}")
        caixa.label(text=f"{parte.comprimento_mm:.0f} x {parte.largura_mm:.0f} x {parte.espessura_mm:g} mm")
        caixa.label(text=f"{parte.material or '-'}  |  veio {parte.veio}")
        # Veio da peça no inspetor (item 6): girar 90° e o ângulo livre — a trava de confirmação
        # da Seção 1 aparece no diálogo do operador (`operator_context` INVOKE_DEFAULT).
        linha = caixa.row(align=True)
        linha.operator_context = 'INVOKE_DEFAULT'
        girar = linha.operator('caffmob.veio_girar', text=tr("Girar veio 90°"),
                               icon='DRIVER_ROTATION')
        girar.object_name = ativo.name
        girar.scope = 'PECA'
        linha.operator_context = 'EXEC_DEFAULT'
        caixa.prop(parte, 'grain_angle', text=tr("Veio (graus)"))
        fitas = [nome for nome, ativa in (('C1', parte.fita_l1), ('C2', parte.fita_l2),
                                          ('L1', parte.fita_w1), ('L2', parte.fita_w2)) if ativa]
        caixa.label(text=tr('Fita: {}').format(', '.join(fitas) if fitas else tr('nenhuma')))
        try:
            import json as _json
            usinagens = _json.loads(getattr(parte, 'usinagens', '') or '[]')
        except Exception:
            usinagens = []
        for item in usinagens:
            caixa.label(text='  ' + str(item.get('tipo', '')) + ' ' +                        ' '.join(f'{k} {v}' for k, v in item.items() if k != 'tipo'), icon='TOOL_SETTINGS')



def desenhar_led(layout, raiz):
    """Painel "Iluminação LED" do nicho (032), em PT-BR: só desenha, quem escreve é o operador.

    O checkbox "Nicho" marca o módulo sem portas; com o LED ativo aparecem posição, temperatura e intensidade, a
    informação automática do plano de corte e os problemas da validação. A intensidade vale no Gerar e no botão
    "Aplicar intensidade", que atualiza a luz e o difusor sem refazer as chapas.
    """
    from . import nicho as nicho_mod

    armario = raiz.btm_armario
    caixa = layout.box()
    caixa.label(text=tr("Iluminação LED"), icon='LIGHT')
    caixa.prop(armario, 'nicho')
    if not armario.nicho:
        return
    caixa.prop(armario, 'led_ativo')
    if not armario.led_ativo:
        return
    caixa.prop(armario, 'led_posicao')
    caixa.prop(armario, 'led_temperatura')
    caixa.prop(armario, 'led_intensidade')
    linha = caixa.row(align=True)
    linha.operator("caffmob.armario_v2_led_aplicar", text=tr("Aplicar intensidade"), icon='LIGHT')
    spec = ops.spec_do_armario(raiz)
    n_prateleiras = sum(1 for item in armario.divisoes if item.eixo == 'HORIZONTAL')
    metros = nicho_mod.metros_perfil(spec, spec.led_posicao, n_prateleiras)
    caixa.label(text=tr("Usinagem de canaleta 17x8mm incluída + Perfil LED {} metros na Lista de Materiais").format(
        f"{metros:g}"), icon='INFO')
    if spec.led_posicao == nicho_mod.LATERAIS:
        caixa.label(text=tr("LED lateral: recuo frontal mínimo de 35 mm nas prateleiras (aplicado no Gerar)"),
                    icon='INFO')
    for problema in nicho_mod.validar_nicho(spec, ops.divisoes_do_armario(armario)):
        caixa.label(text=problema, icon='ERROR')


def _divisoes(layout, _context, raiz):
    armario = raiz.btm_armario
    layout.prop(armario, 'subaba_divisoes', expand=True)
    if armario.subaba_divisoes in ('VERTICAL', 'MULTIPLA'):
        layout.prop(armario, 'variante_divisoria')
        layout.operator("caffmob.armario_v2_inserir_divisoria", text=tr("Inserir divisória"), icon='ADD')
    if armario.subaba_divisoes in ('HORIZONTAL', 'MULTIPLA'):
        layout.prop(armario, 'variante_prateleira')
        layout.operator("caffmob.armario_v2_inserir_prateleira", text=tr("Inserir prateleira"), icon='ADD')
    if armario.subaba_divisoes == 'MULTIPLA':
        caixa = layout.box()
        caixa.label(text=tr("Inserção múltipla"), icon='GRID')
        linha = caixa.row(align=True)
        linha.prop(armario, 'matriz_linhas')
        linha.prop(armario, 'matriz_colunas')
        caixa.prop(armario, 'matriz_prioridade', expand=True)
        caixa.operator("caffmob.armario_v2_inserir_matriz", text=tr("Inserir matriz"), icon='ADD')
    itens = _divisoes_da_subaba(armario, armario.subaba_divisoes)
    if not itens:
        layout.label(text=tr("Sem divisórias neste vão"), icon='INFO')
        return
    for item in itens:
        caixa = layout.box()
        linha = caixa.row(align=True)
        linha.prop(item, 'vao')
        linha.prop(item, 'posicao')
        linha = caixa.row(align=True)
        linha.prop(item, 'tipo')
        linha.prop(item, 'espessura_mm')


def _gavetas(layout, _context, raiz):
    armario = raiz.btm_armario
    layout.prop(armario, 'subaba_gavetas', expand=True)
    caixa = layout.box()
    caixa.label(text=tr("Bloco de gavetas"), icon='MOD_BEVEL')
    linha = caixa.row(align=True)
    linha.prop(armario, 'bloco_quantidade')
    linha.prop(armario, 'bloco_altura')
    caixa.prop(armario, 'bloco_modelo')
    caixa.operator("caffmob.armario_v2_criar_bloco_gavetas", text=tr("Criar bloco de gavetas"), icon='ADD')
    itens = _gavetas_da_subaba(armario, armario.subaba_gavetas)
    if not itens:
        layout.label(text=tr("Sem gavetas nesta sub-aba"), icon='INFO')
        return
    for item in itens:
        caixa = layout.box()
        linha = caixa.row(align=True)
        linha.prop(item, 'vao')
        linha.prop(item, 'altura')
        caixa.prop(item, 'modelo')
        caixa.prop(item, 'corredica_3d')
        linha = caixa.row(align=True)
        linha.prop(item, 'separador_colunas')
        linha.prop(item, 'separador_linhas')
        linha = caixa.row(align=True)
        linha.prop(item, 'afastador_frente')
        linha.prop(item, 'afastador_tras')
        linha = caixa.row(align=True)
        linha.prop(item, 'afastador_esq')
        linha.prop(item, 'afastador_dir')


def _internos(layout, _context, raiz):
    armario = raiz.btm_armario
    caixa = layout.box()
    caixa.label(text=tr("Interno a inserir"), icon='MOD_BEVEL')
    caixa.prop(armario, 'interno_tipo', expand=True)
    caixa.operator("caffmob.armario_v2_inserir_interno", text=tr("Inserir interno"), icon='ADD')
    if not len(armario.internos):
        layout.label(text=tr("Sem internos neste vão"), icon='INFO')
        return
    for item in armario.internos:
        caixa = layout.box()
        linha = caixa.row(align=True)
        linha.prop(item, 'vao')
        linha.prop(item, 'altura')
        caixa.prop(item, 'tipo')


def _portas(layout, _context, raiz):
    armario = raiz.btm_armario
    caixa = layout.box()
    caixa.prop(armario, 'porta_ativa')
    if armario.porta_ativa:
        caixa.prop(armario, 'porta_folhas')
        caixa.prop(armario, 'porta_dobradica')
        # Dobradiça do catálogo v2 (031, RF01): tipo, ângulo, tecnologia, caneco e fixação.
        caixa.prop(armario, 'dobradica_tipo')
        caixa.prop(armario, 'dobradica_angulo')
        caixa.prop(armario, 'dobradica_tecnologia')
        caixa.prop(armario, 'dobradica_caneco')
        caixa.prop(armario, 'dobradica_fixacao')
        altura_porta = armario.altura \
            - (float(armario.espessura_base_inferior_mm) if armario.base_inf_ativa else 0.0) \
            - (float(armario.espessura_base_superior_mm) if armario.base_sup_ativa else 0.0)
        caixa.label(text=tr("Dobradiças por folha (altura {} mm): {}").format(
            f"{altura_porta:g}", dobradica_mod.quantidade(altura_porta)), icon='INFO')
        # Malha da dobradiça (031): de onde sai o modelo 3D — pasta do usuário, pacote ou fallback.
        origem, artigo = assets_mod.origem_da_dobradica(
            armario.dobradica_tipo, armario.dobradica_angulo,
            pasta_usuario=assets_mod.pasta_usuario_ferragens())
        if origem == 'usuario':
            caixa.label(text=tr("Malha da dobradiça: {} (pasta do usuário)").format(artigo), icon='INFO')
        elif origem == 'repo':
            if artigo:
                caixa.label(text=tr("Malha da dobradiça: {} (modelo do pacote)").format(artigo), icon='INFO')
            else:
                caixa.label(text=tr("Malha da dobradiça: modelo do pacote (sem malha medida)"), icon='INFO')
        else:
            caixa.label(text=tr("Malha da dobradiça: fallback procedural (sem arquivo)"), icon='INFO')
        tem_gaveta_interna = any(item.modelo.startswith('s_cf_') for item in armario.gavetas)
        folga = min(armario.folga_superior, armario.folga_inferior)
        for problema in dobradica_mod.validar_dobradica(armario.dobradica_tipo, armario.dobradica_angulo,
                                                        tem_gaveta_interna, folga):
            caixa.label(text=problema, icon='ERROR')
        # Direção de abertura (044): os quatro lados e a inversão, como nas portas de parede — a direção é do
        # armário inteiro e sobrevive ao Gerar (porta_dobradica + porta_sentido).
        direcao_atual = direcao_mod.ler(raiz)
        caixa.label(text=tr("Direção de abertura: {}").format(
            direcao_mod.rotulo_direcao(direcao_atual) if direcao_atual else tr("sem porta")), icon='ANIM')
        linha_dir = caixa.row(align=True)
        linha_dir.operator("caffmob.door_direcao", text="Escolher direção…", icon='ANIM')
        linha_dir.operator("caffmob.door_inverter_lado", text="Inverter folha", icon='ARROW_LEFTRIGHT')


def _deslizantes(layout, _context, raiz):
    armario = raiz.btm_armario
    caixa = layout.box()
    caixa.prop(armario, 'deslizante_ativa')
    if armario.deslizante_ativa:
        caixa.prop(armario, 'deslizante_folhas')
        caixa.prop(armario, 'deslizante_sobreposicao')
        caixa.prop(armario, 'deslizante_material')
        caixa.prop(armario, 'deslizante_base')
        caixa.prop(armario, 'trilho_profundidade')


def _fundos(layout, _context, raiz):
    armario = raiz.btm_armario
    caixa = layout.box()
    caixa.prop(armario, 'fundo_ativo')
    if armario.fundo_ativo:
        caixa.prop(armario, 'fundo_fixacao')
        caixa.prop(armario, 'fundo_recuo')


ABAS = {'ESTRUTURA': _estrutura, 'DIVISOES': _divisoes, 'GAVETAS': _gavetas, 'INTERNOS': _internos,
        'PORTAS': _portas, 'DESLIZANTES': _deslizantes, 'FUNDOS': _fundos}


def _estado(layout, context, raiz, spec, contrato):
    """Peça escolhida, vão ativo e a linha de estado do armário (resumo do T019)."""
    violacoes = _violacoes(raiz, spec, contrato)
    escolhida = _peca_escolhida(context)
    caixa = layout.box()
    caixa.label(text=tr("Peça escolhida: {}").format(escolhida) if escolhida else tr("Nenhuma peça escolhida"),
                icon='RESTRICT_SELECT_OFF')
    caixa.label(text=tr("Vão ativo: {}").format(_vao_ativo(raiz.btm_armario)), icon='MOD_LENGTH')
    caixa.label(text=resumo.linha_estado(spec, vao=_vao_ativo(raiz.btm_armario), peca=escolhida,
                                        violacoes=violacoes),
                icon='ERROR' if violacoes else 'CHECKMARK')


def _acoes(layout, context, raiz):
    linha = layout.row(align=True)
    linha.operator("caffmob.armario_v2_montar_caixa", text=tr("Montar Caixa"), icon='CUBE')
    linha.operator("caffmob.armario_v2_limpar", text=tr("Limpar"), icon='TRASH')

    contrato = ops.contrato_da_cena(context.scene)
    motivos = chapas_mod.pode_gerar(contrato)
    coluna = layout.column()
    coluna.scale_y = 1.4
    coluna.enabled = not motivos
    coluna.operator("caffmob.armario_v2_gerar", text=tr("Gerar"), icon='FILE_REFRESH')

    # Rodapé do editor inline: OK confirma e fecha, Aplicar fixa o ponto de retorno sem fechar, Cancelar
    # restaura o estado da abertura e fecha — a mesma semântica do rodapé da janela, sem trocar a área.
    linha = layout.row(align=True)
    linha.operator("caffmob.armario_v2_inline_ok", text=tr("OK"), icon='CHECKMARK')
    linha.operator("caffmob.armario_v2_inline_aplicar", text=tr("Aplicar"), icon='FILE_TICK')
    linha.operator("caffmob.armario_v2_inline_cancelar", text=tr("Cancelar"), icon='CANCEL')
    if raiz.btm_armario.origem:
        layout.operator("caffmob.armario_v2_recriar_do_modulo", text=tr("Recriar do módulo"), icon='LOOP_BACK')
    if motivos:
        for motivo in motivos:
            layout.label(text=motivo, icon='ERROR')


def draw_painel(layout, context):
    """Editor inline do armário v2 (item 1 da análise de usabilidade de 2026-12-08).

    Com o editor inline aberto para o armário da cena, desenha o editor completo — cabeçalho, 7 abas, estado e
    ações — sem sair da viewport 3D. Sem ele, fica o lançador: as medidas do armário da cena, a peça escolhida e
    o vão ativo, com o botão de editar no 3D (o padrão) e o do editor 2D na janela; sem armário na cena, o painel
    oferece a conversão de uma peça solta.
    """
    raiz = raiz_da_selecao(context)
    modulo = ponte.modulo_da_selecao(context)
    if raiz is None and modulo is not None:
        ponte.desenhar_modulo(layout, context, modulo)
        return
    raiz = raiz_da_cena(context)
    if movel_antigo(context) and raiz is None:
        caixa = layout.box()
        caixa.label(text=tr("Este móvel é da construção antiga: recrie pelo construtor novo para editar"),
                    icon='ERROR')
        return
    sessao = win_mod.sessao()
    if sessao is not None and win_mod.inline_ativo() and sessao.armario_root is raiz and raiz is not None:
        spec = ops.spec_do_armario(raiz)
        contrato = ops.contrato_da_cena(context.scene)
        _cabecalho(layout, context, raiz, spec, contrato)
        _subcabecalho(layout, raiz, spec)
        _desenhar_abas(layout, raiz.btm_armario)
        ABAS[raiz.btm_armario.aba](layout, context, raiz)
        _estado(layout, context, raiz, spec, contrato)
        _acoes(layout, context, raiz)
        return
    caixa = layout.box()
    caixa.label(text=tr("O editor do armário v2 abre no painel do 3D."), icon='WINDOW')
    spec = contrato = None
    if raiz is not None:
        spec = ops.spec_do_armario(raiz)
        medidas = caixa.row(align=True)
        medidas.label(text=tr("{} × {} × {} mm").format(f"{spec.largura:g}", f"{spec.altura:g}",
                                                        f"{spec.profundidade:g}"), icon='FULLSCREEN_ENTER')
        contrato = ops.contrato_da_cena(context.scene)
        caixa.label(text=tr("Armário: {}").format(raiz.name), icon='OUTLINER_OB_EMPTY')
        if contrato.configurado:
            caixa.label(text=tr("Chapa OK ({}×{})").format(f"{contrato.comprimento_max:g}",
                                                           f"{contrato.largura_max:g}"), icon='CHECKMARK')
        else:
            caixa.label(text=tr("Contrato de chapas pendente"), icon='INFO')
    linha = caixa.row(align=True)
    linha.scale_y = 1.3
    linha.operator("caffmob.armario_v2_inline_abrir", text=tr("Editar no 3D"), icon='MESH_CUBE')
    linha.operator("caffmob.armario_v2_window_open", text=tr("Editor 2D (janela)"),
                   icon='FULLSCREEN_ENTER')
    caixa.operator("caffmob_draw.l_cabinet_novo", text=tr("Novo armário em L"), icon='ADD')
    if raiz is None:
        caixa.label(text=tr("Sem armário na cena: abrir cria um armário vazio."), icon='INFO')
        ponte.desenhar_conversao(layout, context)
        return
    _estado(layout, context, raiz, spec, contrato)


def _raiz_l(context):
    """Raiz do armário em L da seleção ativa, ou None (o painel do L só existe para ele)."""
    raiz = raiz_da_selecao(context)
    if raiz is None:
        return None
    if str(getattr(raiz.btm_armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    return raiz


def _diagrama_l(layout, grupo):
    """Mini-diagrama do L (esquemático): a largura da perna é B/W e a altura do braço é A/P.

    Duas linhas: em cima, a perna (B) do lado do canto e o vão morto vazio; embaixo, o braço da
    frente (A) na largura toda. Os valores vão no rótulo — o desenho só mostra a proporção.
    """
    largura = max(1.0, float(grupo.largura))
    profundidade = max(1.0, float(grupo.profundidade))
    proporcao_b = min(0.85, max(0.15, float(grupo.medida_b) / largura))
    altura_perna = 0.6 + 2.0 * max(0.0, (profundidade - float(grupo.medida_a)) / profundidade)
    altura_braco = 0.6 + 2.0 * max(0.0, float(grupo.medida_a) / profundidade)
    lado_dir = str(grupo.lado_canto).upper() == 'DIREITA'
    perna = layout.split(factor=proporcao_b if not lado_dir else 1.0 - proporcao_b)
    perna.scale_y = altura_perna
    if lado_dir:
        perna.label(text="")
        caixa_b = perna.box()
    else:
        caixa_b = perna.box()
        perna.label(text="")
    caixa_b.label(text=tr("B {}").format(f"{float(grupo.medida_b):g}"))
    braco = layout.box()
    braco.scale_y = altura_braco
    braco.label(text=tr("A {}").format(f"{float(grupo.medida_a):g}"))


def _diagnosticos(layout, raiz):
    """Diagnósticos em linguagem simples (sem código): o que passa do módulo e o erro da regeneração."""
    from . import live as live_mod
    from . import validar as validar_mod

    erro = live_mod.erro_regeneracao(raiz)
    if erro:
        layout.label(text=tr("Não consegui gerar: {}").format(erro), icon='ERROR')
    violacoes = validar_mod.violacoes_da_raiz(raiz)
    if not violacoes and not erro:
        layout.label(text=tr("Medidas dentro do limite."), icon='CHECKMARK')
        return
    for violacao in violacoes:
        layout.label(text=tr("{}: {}").format(violacao.get('nome', ''), violacao.get('detalhe', '')),
                     icon='ERROR')


class BTM_PT_LCabinet(bpy.types.Panel):
    """Armário em L: cotas, dimensões e portas, com edição ao vivo na viewport (Fase 2).

    Dois níveis: o visível (Cotas, Dimensões com o mini-diagrama do L, Portas) e o Avançado,
    recolhido por padrão (Espessura, Tipo de Montagem, Exportar JSON, Plano de Corte,
    diagnósticos). Sem jargão na tela principal: nada de tipo de montagem, contrato ou código
    de erro — só medidas, portas e o aviso do ajuste automático.
    """

    bl_label = "Armário em L"
    bl_idname = "BTM_PT_l_cabinet"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORIA

    @classmethod
    def poll(cls, context):
        return _raiz_l(context) is not None

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        raiz = _raiz_l(context)
        if raiz is None:
            return
        desenhar_campos_l(layout, raiz)


def desenhar_campos_l(layout, raiz):
    """Campos do painel "Armário em L" (Cotas, Dimensões, Portas, Avançado).

    Os mesmos no N-panel e no menu do objeto na viewport (`ui/menu_contexto.py`): uma só fonte,
    para o menu editar pelo mesmo caminho ao vivo.
    """
    grupo = raiz.caff_l_cabinet
    armario = raiz.btm_armario
    # Cotas: afastamento e altura do piso; a superior é derivada (teto − inferior − altura) e
    # editar a superior move a inferior (bidirecional).
    caixa = layout.box()
    caixa.label(text=tr("Cotas"), icon='DRIVER_DISTANCE')
    coluna = caixa.column(align=True)
    coluna.prop(grupo, "afastamento_parede", text=tr("Afastamento"))
    coluna.prop(grupo, "cota_inferior", text=tr("Cota inferior"))
    coluna.prop(grupo, "cota_superior", text=tr("Cota superior"))
    # Dimensões + mini-diagrama do L com A e B + os campos Medida A/B logo depois.
    caixa = layout.box()
    caixa.label(text=tr("Dimensões"), icon='MESH_GRID')
    coluna = caixa.column(align=True)
    coluna.prop(grupo, "largura", text=tr("Largura"))
    coluna.prop(grupo, "altura", text=tr("Altura"))
    coluna.prop(grupo, "profundidade", text=tr("Profundidade"))
    _diagrama_l(coluna, grupo)
    coluna.prop(grupo, "medida_a", text=tr("Medida A"))
    coluna.prop(grupo, "medida_b", text=tr("Medida B"))
    # Portas: liga/desliga e o slider de abertura.
    caixa = layout.box()
    caixa.label(text=tr("Portas"), icon='MESH_PLANE')
    coluna = caixa.column(align=True)
    coluna.prop(grupo, "mostrar_portas", text=tr("Mostrar portas"))
    linha = coluna.row(align=True)
    linha.enabled = bool(grupo.mostrar_portas)
    linha.prop(grupo, "abertura_portas", text=tr("Abertura"), slider=True)
    # Origin (Leonardo, 2026-12-09 12:12 -03): o origin sai do centro da caixa e vai para onde o
    # usuário quiser — o pivô das transformações passa a ser ele (`caffmob.origem_definir`).
    caixa = layout.box()
    caixa.label(text=tr("Origem"), icon='PIVOT_ACTIVE')
    linha = caixa.row(align=True)
    botao = linha.operator("caffmob.origem_definir", text=tr("Clicar na viewport"), icon='MOUSE_LMB')
    botao.alvo = 'CLIQUE'
    botao = linha.operator("caffmob.origem_definir", text=tr("Quina interna"), icon='SNAP_VERTEX')
    botao.alvo = 'QUINA_INTERNA'
    linha = caixa.row(align=True)
    botao = linha.operator("caffmob.origem_definir", text=tr("Canto da parede"), icon='SNAP_VERTEX')
    botao.alvo = 'CANTO_PAREDE'
    botao = linha.operator("caffmob.origem_definir", text=tr("Cursor 3D"), icon='PIVOT_CURSOR')
    botao.alvo = 'CURSOR_3D'
    botao = linha.operator("caffmob.origem_definir", text=tr("Redefinir"), icon='LOOP_BACK')
    botao.alvo = 'CENTRO'
    if grupo.aviso:
        layout.label(text=grupo.aviso, icon='INFO')
    # Erro da regeneração ao vivo no painel principal (fix 2026-12-09): antes ele só aparecia
    # em Avançado → diagnósticos, e o número mudava com a malha parada sem explicação.
    from . import live as live_mod

    erro = live_mod.erro_regeneracao(raiz)
    if erro:
        layout.label(text=tr("Não consegui gerar: {}").format(erro), icon='ERROR')
    # Avançado (recolhido por padrão).
    layout.prop(grupo, "mostrar_avancado", text=tr("Avançado"),
                icon='TRIA_DOWN' if grupo.mostrar_avancado else 'TRIA_RIGHT')
    if grupo.mostrar_avancado:
        caixa = layout.box()
        caixa.label(text=tr("Avançado"), icon='SETTINGS')
        coluna = caixa.column(align=True)
        coluna.prop(grupo, "espessura_chapa", text=tr("Espessura"))
        coluna.prop(armario, "tipo_montagem", text=tr("Tipo de montagem"))
        linha = caixa.row(align=True)
        linha.operator("caffmob_draw.l_cabinet_export_json", text=tr("Exportar JSON"), icon='EXPORT')
        linha.operator("caffmob.opcut_generate", text=tr("Plano de Corte"), icon='MOD_ARRAY')
        _diagnosticos(caixa, raiz)


class BTM_PT_ArmarioV2(bpy.types.Panel):
    """Construtor do armário v2: sete abas, estado da montagem e os comandos do armário"""

    bl_label = "Construtor de Armário v2"
    bl_idname = "BTM_PT_armario_v2"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORIA

    @classmethod
    def poll(cls, context):
        return (ponte.modulo_da_selecao(context) is not None or raiz_da_cena(context) is not None
                or movel_antigo(context))

    def draw(self, context):
        draw_painel(self.layout, context)


classes = (BTM_PT_LCabinet, BTM_PT_ArmarioV2,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
