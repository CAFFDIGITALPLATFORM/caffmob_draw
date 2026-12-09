"""Operadores do construtor de armário v2 (feature 017, T021; RN-18, RF-01, RF-22, D-03).

- `caffmob.cabinet_editor` abre o construtor: confirma que a seleção é a raiz do armário e grava o instantâneo do estado
  atual, que é o ponto de retorno do Cancelar. Sem raiz na cena, cria o armário vazio (RF-01); num móvel da construção
  antiga não cria nada e avisa que a edição exige recriar (RN-23). Sem `UNDO`: abrir o painel não cria passo de desfazer
  (RN-18).
- `caffmob.armario_v2_montar_caixa` é a montagem rápida da janela vazia: liga laterais, bases e fundo e gera (RF-01).
- `caffmob.armario_v2_gerar` lê o spec e as coleções gravadas no armário, confere o contrato de chapas e as medidas e
  chama `build.gerar`. Recusa sem contrato (RN-02) e, com o bloqueio de chapa ligado, recusa a peça que passa da chapa
  (RN-03, RN-16).
- `caffmob.armario_v2_aplicar` grava um passo de desfazer e fixa o estado atual como novo ponto de retorno, sem fechar.
- `caffmob.armario_v2_cancelar` devolve o armário ao instantâneo da abertura e refaz as peças a partir dele (ou apaga as
  peças, se a abertura ainda não tinha gerado nada).
- `caffmob.armario_v2_limpar` apaga as peças geradas e deixa o armário em pé para novo Gerar.

O `bl_idname` `caffmob.cabinet_editor` é o mesmo do editor 2D de propósito (D-03): quando este módulo entrar na cascata
de registro (T030), o editor antigo já terá saído de `cabinet_editor._modules()` (T027), então não há dois operadores com
o mesmo nome. Enquanto T027 não roda, `_MODULES` não carrega este módulo.

O que vai para o Blender é sempre derivado do que está gravado no armário: as coleções de divisórias, gavetas e internos
são lidas de `btm_armario` a cada Gerar, e não guardadas em memória, para o resultado ser o mesmo depois de salvar e
reabrir o arquivo.
"""

import json
from dataclasses import replace

import bpy  # type: ignore

from ..data import dimension_schema as schema
from ..data.i18n import tr
from ..standards import api
from . import build
from . import chapas as chapas_mod
from . import conferencia
from . import gavetas as gavetas_mod
from . import props as props_mod
from . import puxadores as puxadores_mod
from . import internos as internos_mod
from . import spec as spec_mod
from . import vaos as vaos_mod

CAMPOS_DIVISAO = ('uid', 'eixo', 'vao', 'posicao', 'tipo', 'espessura_mm')

# Componente do Padrão de Dimensões de cada papel do contrato de chapas (D-11, RN-02).
COMPONENTES_CONTRATO = {
    'espessura_lateral': 'LAT',
    'espessura_base_inferior': 'BAS',
    'espessura_base_superior': 'BAS',
    'espessura_divisoria': 'DIV',
    'espessura_prateleira': 'PRAT',
    'espessura_fundo': 'FUN_INF',
    'espessura_gaveta': 'FRE_GAV_INT',
    'espessura_porta': 'POR',
}
MONTAGEM_DA_API = {'LATERAL': 'LATERAL_PASSANTE', 'BASE': 'BASE_PASSANTE'}
CAMPOS_GAVETA = ('uid', 'vao', 'indice', 'altura', 'modelo', 'separador_colunas', 'separador_linhas',
                 'afastador_frente', 'afastador_tras', 'afastador_esq', 'afastador_dir', 'corredica_3d', 'interna')
CAMPOS_INTERNO = ('uid', 'vao', 'tipo', 'altura')
CAMPOS_AJUSTE = ('uid', 'nome', 'papel', 'dx', 'dy', 'dz', 'espelho_x', 'removida', 'duplicada')


# Spec e coleções -------------------------------------------------------------------------------------------------
def _dados(root):
    """Medidas e enums do armário como dicionário; as espessuras saem dos campos `_mm` em mm (float, decisão 11).

    O enum legado (`espessura_lateral`) não é lido aqui: ele só existe para o arquivo antigo carregar, e a
    migração já copiou o valor dele para o `_mm` na abertura.
    """
    armario = root.btm_armario
    dados = {}
    for campo in spec_mod.Spec.__dataclass_fields__:
        if not hasattr(armario, campo):
            continue
        valor = getattr(armario, campo)
        if campo in spec_mod.THICKNESS_FIELDS:
            valor = getattr(armario, campo + '_mm', valor)
        dados[campo] = float(valor) if campo in spec_mod.THICKNESS_FIELDS else valor
    return dados


def spec_de_dados(dados):
    """Spec a partir do dicionário de medidas do armário (ou de um instantâneo), em milímetros.

    O spec em L no modelo antigo (A/B como extensões, `profundidade` = braço) é convertido para o
    modelo do mockup na leitura (`cantos.migrar_l_antigo`), então o preview, o Gerar e os testes
    veem o modelo novo mesmo antes de o arquivo ser regravado com as medidas novas.
    """
    campos = {}
    for campo in spec_mod.Spec.__dataclass_fields__:
        if campo not in dados:
            continue
        valor = dados[campo]
        campos[campo] = float(valor) if campo in spec_mod.THICKNESS_FIELDS else valor
    from . import cantos as cantos_mod

    campos = cantos_mod.migrar_l_antigo(campos)
    return spec_mod.Spec(**campos)


def spec_do_armario(root):
    return spec_de_dados(_dados(root))


def _itens(colecao, campos):
    # Campo que a sessao ainda nao registra (codigo novo em arquivo aberto) fica de fora e o dataclass usa o
    # padrao; sem isso, gerar levantaria AttributeError no meio.
    return [{campo: getattr(item, campo) for campo in campos if hasattr(item, campo)} for item in colecao]


def divisoes_do_armario(armario):
    """`vaos.Divisao` de cada divisória gravada no armário.

    Os recuos ficam em zero: o modelo de dados (§2.1) grava eixo, vão, posição, tipo e espessura, sem os recuos do
    mockup. Quando o Painel (T023) editar a divisória, o recuo volta a ser proposto pela variante escolhida.
    """
    return [vaos_mod.Divisao(uid=item['uid'], eixo=item['eixo'], vao=item['vao'], posicao=item['posicao'],
                             tipo=item['tipo'], espessura=float(item['espessura_mm']))
            for item in _itens(armario.divisoes, CAMPOS_DIVISAO)]


def descritores_das_pecas(root):
    """Chapas da cena em ordem de criação: nome, papel e `origem` gravada pelo Gerar (RN-11).

    A ordem é a do índice estrutural do `uid` (`raiz/PAPEL/índice`); a peça sem esse formato entra no começo.
    """
    pares = []
    for filho in root.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None:
            continue
        try:
            indice = int(str(parte.uid).rsplit('/', 1)[-1])
        except (TypeError, ValueError):
            indice = 0
        pares.append((indice, {'nome': filho.name, 'papel': parte.papel or '',
                               'origem': getattr(parte, 'origem', '') or ''}))
    pares.sort(key=lambda par: par[0])
    return [descritor for _indice, descritor in pares]


def gavetas_do_armario(armario):
    """`gavetas.Gaveta` de cada gaveta gravada, com o separador, os afastadores e a corrediça 3D."""
    return [gavetas_mod.Gaveta(**item) for item in _itens(armario.gavetas, CAMPOS_GAVETA)]


def internos_do_armario(armario):
    """`internos.Interno` de cada interno gravado, com o vão e a altura."""
    return [internos_mod.Interno(**item) for item in _itens(armario.internos, CAMPOS_INTERNO)]


def contrato_da_cena(scene):
    """Contrato de chapas da cena; sem o PropertyGroup, um contrato vazio — e o Gerar recusa."""
    dados = getattr(scene, 'btm_armario_contrato', None)
    if dados is None:
        return chapas_mod.contrato_vazio()
    return chapas_mod.Contrato(
        comprimento_max=dados.comprimento_max,
        largura_max=dados.largura_max,
        espessuras={papel: float(getattr(dados, papel + '_mm')) for papel in chapas_mod.PAPEIS},
        montagem_padrao=dados.montagem_padrao,
        orientacao_frente_padrao=dados.orientacao_frente_padrao,
        orientacao_tras_padrao=dados.orientacao_tras_padrao,
        configurado=dados.configurado)


# Contrato de chapas ----------------------------------------------------------------------------------------------
def semear_contrato(scene, forcar=False):
    """Semeia `Scene.btm_armario_contrato` do Padrão de Dimensões ativo (D-11, RF-03).

    `True` quando escreveu. Roda na abertura do construtor e no botão do painel, nunca no desenho: o contrato é dado
    do arquivo e desenhar painel não pode alterar a cena. Sem definição ativa, os valores são os padrões do esquema BR,
    o mesmo fallback do corte.
    """
    dados = getattr(scene, 'btm_armario_contrato', None)
    if dados is None or (dados.configurado and not forcar):
        return False
    valores = {papel: float(api.get_value(scene, schema.sheet_key('COZ', componente, 'thickness')))
               for papel, componente in COMPONENTES_CONTRATO.items()}
    # O Padrão guarda a chapa em `GLOBAL.max.sheet_*`, com os eixos trocados em relação ao contrato
    # (`sheet_width_max` é o lado maior do fornecedor): o contrato recebe maior com maior.
    limites = sorted((float(api.get_value(scene, schema.max_key('sheet_length_max'))),
                      float(api.get_value(scene, schema.max_key('sheet_width_max')))))
    contrato = chapas_mod.apply_host_contract(limites[1], limites[0], valores)
    dados.comprimento_max = contrato.comprimento_max
    dados.largura_max = contrato.largura_max
    for papel in chapas_mod.PAPEIS:
        # O Padrão de Dimensões traz chapas padrão (6/15/18/25), então o valor semeado encaixa no item mais
        # próximo; grava os dois campos — o float `_mm` é o canônico (decisão 11) e o enum legado fica
        # sincronizado para o arquivo seguir legível pela versão antiga do addon.
        item = spec_mod.espessura_item(contrato.espessuras[papel])
        setattr(dados, papel, item)
        setattr(dados, papel + '_mm', float(item))
    dados.montagem_padrao = MONTAGEM_DA_API.get(api.active_assembly(scene), 'LATERAL_PASSANTE')
    dados.configurado = True
    return True


# Coleções gravadas ------------------------------------------------------------------------------------------------
def vao_ativo(armario):
    """Vão da peça escolhida na coleção ativa; sem escolha, o vão raiz (D-21).

    O `data-delta` §2 não tem campo de vão ativo: a escolha é o `active_index` das três coleções, lido na ordem em
    que o painel as desenha. A inserção usa o mesmo critério do cabeçalho, para a peça nascer onde o vão anunciado diz.
    """
    for colecao in (armario.divisoes, armario.gavetas, armario.internos):
        indice = getattr(colecao, 'active_index', -1)
        if 0 <= indice < len(colecao):
            return colecao[indice].vao or vaos_mod.RAIZ
    return vaos_mod.RAIZ


def _regiao_do_vao(root, armario, vao):
    """(largura, altura) livres do vão, pela árvore das divisórias gravadas."""
    regioes = vaos_mod.regioes(divisoes_do_armario(armario), spec_do_armario(root))
    if vao not in regioes:
        raise ValueError(tr("Vão desconhecido: {}").format(vao))
    _x, _z, largura, altura = regioes[vao]
    return largura, altura


def gravar_divisoes(armario, divisoes):
    """Regrava a coleção de divisórias a partir das `vaos.Divisao` (Duplicar e Excluir do menu).

    A espessura é float em mm (decisão 11): 15,5 mm grava 15,5 no `espessura_mm`, sem encaixar em chapa
    padrão. O enum legado (`espessura`) é gravado junto, com o item mais próximo, para o arquivo seguir
    legível pela versão antiga do addon. Fora da faixa aceita (6–25 mm) levanta `ValueError` — é o que recusa
    o passo no editor quando o `fixar_largura` estica a prateleira para 270 mm (bug 043); antes a validação
    era contra as chapas padrão 6/15/18/25, e o `setattr` do enum quebrava o operador com `TypeError`.
    """
    for divisao in divisoes:
        if not spec_mod.thickness_ok(divisao.espessura):
            raise ValueError(tr("A espessura de {} mm da peça {} não é uma chapa válida (use 6–25 mm)").format(
                f"{float(divisao.espessura):g}", divisao.uid))
    _repovoar(armario.divisoes, [
        {'uid': divisao.uid, 'eixo': divisao.eixo, 'vao': divisao.vao, 'posicao': divisao.posicao,
         'tipo': divisao.tipo, 'espessura': spec_mod.espessura_item(divisao.espessura),
         'espessura_mm': float(divisao.espessura)} for divisao in divisoes])


def gravar_gavetas(armario, lista_gavetas):
    """Regrava a coleção de gavetas a partir das `gavetas.Gaveta` (bloco novo, D-21)."""
    _repovoar(armario.gavetas, [
        {'uid': gaveta.uid, 'vao': gaveta.vao, 'indice': gaveta.indice, 'altura': gaveta.altura,
         'modelo': gaveta.modelo, 'separador_colunas': gaveta.separador_colunas,
         'separador_linhas': gaveta.separador_linhas, 'afastador_frente': gaveta.afastador_frente,
         'afastador_tras': gaveta.afastador_tras, 'afastador_esq': gaveta.afastador_esq,
         'afastador_dir': gaveta.afastador_dir, 'corredica_3d': gaveta.corredica_3d}
        for gaveta in lista_gavetas])


def gravar_internos(armario, lista_internos):
    """Regrava a coleção de internos a partir dos `internos.Interno` (inserção do painel, D-21)."""
    _repovoar(armario.internos, [
        {'uid': interno.uid, 'vao': interno.vao, 'tipo': interno.tipo, 'altura': interno.altura}
        for interno in lista_internos])


# Instantâneo (o ponto de retorno do Cancelar) ---------------------------------------------------------------------
def snapshot_de(root):
    """JSON do estado do armário — spec, coleções, se gerou e se o construtor está aberto."""
    armario = root.btm_armario
    estado = {
        'spec': _dados(root),
        'gerado': bool(armario.gerado),
        'aberto': bool(armario.aberto),
        # Marca d'água da porta na última geração: o Cancelar restaura o estado E a marca, senão o Gerar
        # seguinte veria a porta mudada e restauraria a folha que o instantâneo apagou.
        'porta_gerada': {'ativa': bool(armario.porta_ativa_gerada),
                         'folhas': int(armario.porta_folhas_gerado)},
        'divisoes': _itens(armario.divisoes, CAMPOS_DIVISAO),
        'gavetas': _itens(armario.gavetas, CAMPOS_GAVETA),
        'internos': _itens(armario.internos, CAMPOS_INTERNO),
        'ajustes': _itens(armario.ajustes, CAMPOS_AJUSTE),
    }
    return json.dumps(estado, sort_keys=True)


def _preencher(alvo, dados):
    for campo, valor in dados.items():
        if hasattr(alvo, campo):
            setattr(alvo, campo, valor)


def _repovoar(colecao, itens):
    while len(colecao):
        colecao.remove(0)
    for item in itens or ():
        if isinstance(item, dict):
            _preencher(colecao.add(), item)


def _divisoes_do_snapshot(itens):
    """Divisões do instantâneo com os dois campos de espessura sincronizados.

    Instantâneo novo traz `espessura_mm` (float); instantâneo antigo traz `espessura` (texto do enum). Nos dois
    casos os dois campos são gravados, para o Cancelar nunca deixar o float e o enum discordando.
    """
    saida = []
    for item in itens or ():
        if not isinstance(item, dict):
            continue
        item = dict(item)
        if 'espessura_mm' in item:
            item['espessura'] = spec_mod.espessura_item(item['espessura_mm'])
        elif 'espessura' in item:
            item['espessura_mm'] = float(item['espessura'])
            item['espessura'] = spec_mod.espessura_item(item['espessura'])
        saida.append(item)
    return saida


def aplicar_snapshot(root, texto):
    """Devolve o armário ao estado do instantâneo; levanta `ValueError` se o texto não servir."""
    try:
        estado = json.loads(texto)
    except (TypeError, ValueError) as erro:
        raise ValueError(tr("Instantâneo inválido: {}").format(erro)) from erro
    if not isinstance(estado, dict) or not isinstance(estado.get('spec'), dict):
        raise ValueError(tr("Instantâneo inválido: falta o spec do armário"))
    armario = root.btm_armario
    for campo, valor in estado['spec'].items():
        if not hasattr(armario, campo):
            continue
        if campo in spec_mod.THICKNESS_FIELDS:
            # As espessuras são float em mm (decisão 11): o instantâneo guarda 15.5 como 15.5. Grava o `_mm`
            # canônico e sincroniza o enum legado com o item mais próximo.
            if hasattr(armario, campo + '_mm'):
                setattr(armario, campo + '_mm', float(valor))
            setattr(armario, campo, spec_mod.espessura_item(valor))
        else:
            setattr(armario, campo, valor)
    _repovoar(armario.divisoes, _divisoes_do_snapshot(estado.get('divisoes')))
    _repovoar(armario.gavetas, estado.get('gavetas'))
    _repovoar(armario.internos, estado.get('internos'))
    if 'ajustes' in estado:                       # instantâneos antigos não têm ajustes: não mexe nos atuais
        _repovoar(armario.ajustes, estado.get('ajustes'))
    marca = estado.get('porta_gerada') or {}       # instantâneos antigos não têm a marca: mantém a atual
    if isinstance(marca, dict):
        if 'ativa' in marca:
            armario.porta_ativa_gerada = bool(marca['ativa'])
        if 'folhas' in marca:
            armario.porta_folhas_gerado = int(marca['folhas'])
    armario.gerado = bool(estado.get('gerado'))
    armario.aberto = bool(estado.get('aberto', False))
    return estado


# Geração -----------------------------------------------------------------------------------------------------------
def _raiz(context):
    """Raiz do armário a partir da seleção: o próprio objeto ativo ou um pai dele."""
    return build.raiz_de(getattr(context, 'active_object', None))


def _raiz_para_abrir(context):
    """Raiz do armário que o construtor deve abrir: ativo → selecionado → o único armário v2 da cena.

    Só devolve None (o `execute` cria raiz nova) quando a cena não tem armário v2 nenhum. Sem esta procura, abrir o
    construtor com nada ativo criava um armário vazio ("Armário v2.001") ao lado do armário do usuário — a janela
    abria num móvel em branco (bug de 2026-12-04).
    """
    root = _raiz(context)
    if root is not None:
        return root
    for obj in getattr(context, 'selected_objects', ()) or ():
        root = build.raiz_de(obj)
        if root is not None:
            return root
    raizes = [obj for obj in getattr(context.scene, 'objects', ()) if build.e_raiz(obj)]
    return raizes[0] if len(raizes) == 1 else None


def e_raiz(obj):
    """O objeto é a raiz vazia do armário v2 (o critério de `build.e_raiz`)."""
    return build.e_raiz(obj)


def e_construcao_antiga(obj):
    """Móvel do construtor anterior: módulo de biblioteca/`btm` sem armário v2 na hierarquia (RN-23).

    Não dá para testar `btm_cabinet`/`btm_structure`: os grupos existem em todo `Object`, com valores padrão. O que
    identifica o móvel é a marca de módulo, a mesma que `cutting.part_sources.iter_modules` usa.
    """
    if build.raiz_de(obj) is not None:
        return False
    while obj is not None:
        if _e_modulo(obj):
            return True
        obj = obj.parent
    return False


def _e_modulo(obj):
    if obj.get('caffmob_modulo') or obj.get('IS_FRAMELESS_CABINET_CAGE') or obj.get('IS_CLOSET_STARTER_CAGE'):
        return True
    plano = getattr(obj, 'btm_plane', None)
    return plano is not None and getattr(plano, 'object_kind', '') == 'MODULE'


def restaurar_portas_apagadas(root):
    """Limpa `removida` das folhas de porta quando o usuário mudou a porta desde a última geração.

    O uid da peça é posicional (`raiz/PAPEL/índice`, `build.gerar`): apagar a "Porta 1", desligar a porta e
    ligá-la de novo com 2 folhas recria a "Porta 1" com o MESMO uid, e o Gerar a apaga na hora pelo ajuste
    velho — só a "Porta 2" (uid novo) sobrevive. A ação explícita sobre a porta (ligar `porta_ativa` ou
    mudar `porta_folhas`, comparada com a marca d'água da última geração) restaura as folhas apagadas
    antes do Gerar. Sem mudança na porta nada é restaurado: apagar a folha e gerar de novo mantém a folha
    apagada (a exclusão externa adotada como remoção, commit 1ee0d56). Devolve quantas folhas restaurou.
    """
    armario = root.btm_armario
    if bool(armario.porta_ativa) == bool(armario.porta_ativa_gerada) \
            and int(armario.porta_folhas) == int(armario.porta_folhas_gerado):
        return 0
    restauradas = 0
    for ajuste in armario.ajustes:
        if ajuste.papel == 'PORTA' and ajuste.removida:
            ajuste.removida = False
            restauradas += 1
    return restauradas


def _migrar_l_para_novo(root):
    """Grava nas props do armário em L as medidas do modelo do mockup (migração/init, uma vez só).

    A mesma conversão pura de `cantos.migrar_l_antigo` que `spec_de_dados` aplica na leitura — aqui
    ela é persistida nas props, para o painel mostrar os números novos (e não os zeros do spec
    antigo) depois do primeiro Gerar. Só escreve quando a conversão muda alguma coisa; depois da
    primeira vez, A/B já estão preenchidos e nada mais é tocado.
    """
    armario = getattr(root, 'btm_armario', None)
    if armario is None or str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return
    from . import cantos as cantos_mod

    antes = _dados(root)
    depois = cantos_mod.migrar_l_antigo(antes)
    for campo in ('profundidade', 'right_width_mm', 'medida_a_mm', 'medida_b_mm', 'porta_dobradica'):
        if campo in depois and depois[campo] != antes.get(campo):
            setattr(armario, campo, depois[campo])


def _reaplicar_abertura_portas(root):
    """Repõe o ângulo do slider nas portas do L depois de regenerar (o Gerar recria as folhas fechadas)."""
    armario = getattr(root, 'btm_armario', None)
    if armario is None or str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return
    graus = float(getattr(armario, 'abertura_portas_graus', 0.0) or 0.0)
    if graus <= 0.0:
        return
    from . import anim as anim_mod

    for filho in list(getattr(root, 'children', ()) or ()):
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and parte.papel == 'PORTA' and float(parte.curso_mm) > 0.0:
            anim_mod.aplicar(filho, graus / float(parte.curso_mm))


def gerar_armario(root, context):
    """Confere o contrato e as medidas e refaz as chapas; devolve (gerou, avisos)."""
    _migrar_l_para_novo(root)
    spec = spec_do_armario(root)
    contrato = contrato_da_cena(context.scene)
    motivos = chapas_mod.pode_gerar(contrato)
    if motivos:
        return False, tuple(motivos)
    problemas = spec_mod.validate(spec)
    if problemas:
        return False, tuple(problemas)
    armario = root.btm_armario
    # Misto lado a lado: o `misto_lado` do painel espelha a divisória e troca as colunas (o spec
    # manda, a estrutura gravada segue) — sem isso, trocar o lado no painel não moveria nada no Gerar.
    from . import galeria_v2 as galeria_mod
    galeria_mod.sincronizar_lado_misto(root, spec)
    divisoes = divisoes_do_armario(armario)
    lista_gavetas = gavetas_do_armario(armario)
    lista_internos = internos_do_armario(armario)
    lista = [conferencia.Peca(item['papel'], item['nome'], *build.medidas_de_corte(item), item['espessura'])
             for item in build.pecas(spec, divisoes, lista_gavetas, lista_internos)]
    decisao = conferencia.decidir(lista, contrato, spec.bloquear_chapa)
    if not decisao.gera:
        return False, tuple(decisao.avisos)
    restaurar_portas_apagadas(root)
    build.gerar(root, spec, divisoes, lista_gavetas, lista_internos)
    _reaplicar_abertura_portas(root)
    armario.porta_ativa_gerada = bool(armario.porta_ativa)
    armario.porta_folhas_gerado = int(armario.porta_folhas)
    return True, tuple(decisao.avisos)


class _ArmarioOperator:
    """Base dos operadores do armário: exigem a raiz do armário na seleção."""

    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if _raiz(context) is None:
            cls.poll_message_set(tr("Selecione o armário v2"))
            return False
        return True

    def _avisar(self, avisos):
        for aviso in avisos:
            self.report({'WARNING'}, aviso)


class BTM_OT_ArmarioV2Abrir(_ArmarioOperator, bpy.types.Operator):
    """Abre o construtor do armário e guarda o estado atual para o Cancelar"""
    bl_idname = "caffmob.cabinet_editor"
    bl_label = "Abrir armário v2"
    bl_options = {'REGISTER'}          # abrir não cria passo de desfazer (RN-18)

    @classmethod
    def poll(cls, context):
        """Abrir serve também para começar: sem armário v2 ele cria a raiz (RF-01).

        A herança de `_ArmarioOperator` exigiria a raiz na seleção e o construtor nunca abriria num projeto limpo
        (provado na fumaça de T033); o móvel da construção antiga continua recusado, agora com o motivo no `poll`.
        """
        if _raiz(context) is not None:
            return True
        if e_construcao_antiga(getattr(context, 'active_object', None)):
            cls.poll_message_set(tr("Este móvel é da construção antiga: recrie pelo construtor novo para editar"))
            return False
        return True

    def execute(self, context):
        # BUG-20261129-QCMM: com a janela do construtor aberta, o segundo clique não pode criar raiz, sobrescrever
        # o snapshot nem trocar a seleção. Recusa antes de qualquer escrita e mantém a sessão como está.
        from . import window as win_mod
        if not bpy.app.background and win_mod.janela_existe():
            self.report({'INFO'}, tr("A janela do construtor já está aberta"))
            return {'CANCELLED'}
        root = _raiz_para_abrir(context)
        if root is None:
            if e_construcao_antiga(getattr(context, 'active_object', None)):
                self.report({'WARNING'},
                            tr("Este móvel é da construção antiga: recrie pelo construtor novo para editar"))
                return {'CANCELLED'}
            # Construtor vazio (RF-01): sem armário v2 na cena, abrir cria a raiz e deixa a janela vazia.
            root = build.criar_raiz(context.scene)
            if getattr(context, 'view_layer', None) is not None:
                context.view_layer.objects.active = root
            root.select_set(True)
        semear_contrato(context.scene)
        armario = root.btm_armario
        armario.snapshot = snapshot_de(root)
        armario.aberto = False
        # Item 1 da análise de usabilidade (2026-12-08): criar/abrir o armário leva direto ao editor inline
        # no painel do 3D. Antes (027) abria a janela própria em tela cheia; a janela continua existindo (o
        # preview 2D), mas só abre pelo cabeçalho do painel ou pelo menu. Sem interface (`--background`, script)
        # ou com uma janela já aberta, o `poll` do inline recusa e o construtor continua na vista 3D, como antes.
        if bpy.ops.caffmob.armario_v2_inline_abrir.poll():
            bpy.ops.caffmob.armario_v2_inline_abrir('INVOKE_DEFAULT')
        return {'FINISHED'}


class BTM_OT_ArmarioV2Gerar(_ArmarioOperator, bpy.types.Operator):
    """Gera as chapas do armário a partir do spec, das divisórias, das gavetas e dos internos"""
    bl_idname = "caffmob.armario_v2_gerar"
    bl_label = "Gerar armário"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        gerou, avisos = gerar_armario(root, context)
        self._avisar(avisos)
        if not gerou:
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2Aplicar(_ArmarioOperator, bpy.types.Operator):
    """Grava um passo de desfazer e fixa o estado atual como ponto de retorno, sem fechar"""
    bl_idname = "caffmob.armario_v2_aplicar"
    bl_label = "Aplicar"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        bpy.ops.ed.undo_push(message=tr("Armário: Aplicar"))
        root.btm_armario.snapshot = snapshot_de(root)
        # Feature 025: depois de aplicar, o armário pergunta onde entra na cena. O aviso é opcional; se a janela
        # gráfica não estiver disponível (script/--background), o Aplicar continua valendo.
        try:
            from . import ops_placement
            ops_placement.abrir_prompt(context)
        except Exception as erro:
            self.report({'WARNING'}, tr("Não foi possível abrir o posicionamento: {}").format(erro))
        return {'FINISHED'}


class BTM_OT_ArmarioV2Cancelar(_ArmarioOperator, bpy.types.Operator):
    """Devolve o armário ao estado da abertura e apaga as peças geradas"""
    bl_idname = "caffmob.armario_v2_cancelar"
    bl_label = "Cancelar"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        if not armario.snapshot:
            self.report({'WARNING'}, tr("Sem estado guardado: nada para cancelar"))
            return {'CANCELLED'}
        try:
            aplicar_snapshot(root, armario.snapshot)
        except ValueError as erro:
            self.report({'WARNING'}, str(erro))
            return {'CANCELLED'}
        if armario.gerado:
            gerou, avisos = gerar_armario(root, context)
            self._avisar(avisos)
            if not gerou:
                return {'CANCELLED'}
        else:
            build.limpar(root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2SemearContrato(bpy.types.Operator):
    """Semeia o contrato de chapas do Padrão de Dimensões ativo"""

    bl_idname = "caffmob.armario_v2_semear_contrato"
    bl_label = "Semear do Padrão de Dimensões"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if not semear_contrato(context.scene, forcar=True):
            self.report({'WARNING'}, tr("Sem contrato de chapas na cena"))
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2MontarCaixa(_ArmarioOperator, bpy.types.Operator):
    """Liga laterais, base inferior, base superior e fundo e gera o armário"""

    bl_idname = "caffmob.armario_v2_montar_caixa"
    bl_label = "Montar Caixa"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        armario.lateral_esq_ativa = True
        armario.lateral_dir_ativa = True
        armario.base_inf_ativa = True
        armario.base_sup_ativa = True
        armario.fundo_ativo = True
        gerou, avisos = gerar_armario(root, context)
        self._avisar(avisos)
        if not gerou:
            return {'CANCELLED'}
        return {'FINISHED'}


class _InserirOperator(_ArmarioOperator):
    """Base das inserções do painel (D-21): escreve a coleção e gera de novo só quando o armário já existe."""

    def _regerar(self, context, root):
        if not root.btm_armario.gerado:
            return
        _gerou, avisos = gerar_armario(root, context)
        self._avisar(avisos)

    def _gravar(self, montar):
        """Executa a operação do núcleo e devolve `(resultado, None)` ou `(None, erro)`."""
        try:
            return montar(), None
        except ValueError as erro:
            self.report({'WARNING'}, str(erro))
            return None, erro


class BTM_OT_ArmarioV2InserirDivisoria(_InserirOperator, bpy.types.Operator):
    """Insere uma divisória vertical no vão ativo, com a variante gravada no armário"""
    bl_idname = "caffmob.armario_v2_inserir_divisoria"
    bl_label = "Inserir divisória"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        vao = vao_ativo(armario)
        resultado, erro = self._gravar(lambda: vaos_mod.inserir_vertical(
            divisoes_do_armario(armario), spec_do_armario(root), vao, armario.variante_divisoria))
        if erro is not None:
            return {'CANCELLED'}
        gravar_divisoes(armario, resultado[0])
        self._regerar(context, root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2InserirPrateleira(_InserirOperator, bpy.types.Operator):
    """Insere uma prateleira horizontal no vão ativo, com a variante gravada no armário"""
    bl_idname = "caffmob.armario_v2_inserir_prateleira"
    bl_label = "Inserir prateleira"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        vao = vao_ativo(armario)
        resultado, erro = self._gravar(lambda: vaos_mod.inserir_horizontal(
            divisoes_do_armario(armario), spec_do_armario(root), vao, armario.variante_prateleira))
        if erro is not None:
            return {'CANCELLED'}
        gravar_divisoes(armario, resultado[0])
        self._regerar(context, root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2InserirMatriz(_InserirOperator, bpy.types.Operator):
    """Insere a matriz de divisórias e prateleiras no vão ativo"""
    bl_idname = "caffmob.armario_v2_inserir_matriz"
    bl_label = "Inserir matriz"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        vao = vao_ativo(armario)
        prioridade = vaos_mod.HORIZONTAL if armario.matriz_prioridade == 'HORIZONTAL' else vaos_mod.VERTICAL
        resultado, erro = self._gravar(lambda: vaos_mod.matriz(
            divisoes_do_armario(armario), spec_do_armario(root), vao,
            armario.matriz_linhas, armario.matriz_colunas, prioridade))
        if erro is not None:
            return {'CANCELLED'}
        gravar_divisoes(armario, resultado)
        self._regerar(context, root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2CriarBlocoGavetas(_InserirOperator, bpy.types.Operator):
    """Cria o bloco de gavetas no vão ativo, com quantidade, altura e modelo gravados no armário"""
    bl_idname = "caffmob.armario_v2_criar_bloco_gavetas"
    bl_label = "Criar bloco de gavetas"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        vao = vao_ativo(armario)

        def montar():
            _largura, altura_vao = _regiao_do_vao(root, armario, vao)
            # bloco_altura = 0 é o padrão e quer dizer "ocupar o vão inteiro": com 760 mm num vão de 815 mm sobravam
            # 43 mm sem frente no topo (buraco na frente do gaveteiro — bug de 2026-12-04).
            altura_bloco = float(armario.bloco_altura) or float(altura_vao)
            if altura_bloco > altura_vao + 1e-9:
                raise ValueError(tr("Bloco de {} mm não cabe no vão de {} mm").format(
                    f"{altura_bloco:g}", f"{altura_vao:g}"))
            lista = gavetas_do_armario(armario)
            novas = gavetas_mod.bloco(altura_bloco, armario.bloco_quantidade,
                                      modelo=armario.bloco_modelo, vao=vao, layout=armario.layout_frentes,
                                      folga=puxadores_mod.folga_entre(spec_do_armario(root)))
            base = len([item for item in lista if item.vao == vao])
            novas = [replace(item, indice=item.indice + base) for item in novas]
            return lista + novas

        resultado, erro = self._gravar(montar)
        if erro is not None:
            return {'CANCELLED'}
        gravar_gavetas(armario, resultado)
        self._regerar(context, root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2InserirGaveta(_InserirOperator, bpy.types.Operator):
    """Insere uma gaveta avulsa no vão ativo, com a altura gravada no armário.

    É o que "Adicionar gaveta" do editor faz: exatamente 1 gaveta + 1 frente. O bloco de gavetas continua existindo
    (`caffmob.armario_v2_criar_bloco_gavetas`, "Criar bloco de gavetas") — o menu do editor é que apontava para o
    operador errado. A gaveta nova empilha sobre as que já estão no vão (índice seguinte) e é recusada com aviso
    quando a altura não cabe no vão livre.
    """
    bl_idname = "caffmob.armario_v2_inserir_gaveta"
    bl_label = "Inserir gaveta"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        vao = vao_ativo(armario)

        def montar():
            spec = spec_do_armario(root)
            _largura, altura_vao = _regiao_do_vao(root, armario, vao)
            altura = float(armario.gaveta_altura)
            if altura <= 0.0:
                raise ValueError(tr("Altura da gaveta inválida: {} mm").format(f"{altura:g}"))
            lista = gavetas_do_armario(armario)
            # Altura livre do vão: o que as gavetas que já estão lá ainda não consumiram. Cada uma consome
            # altura + folga entre frentes, como build.pecas empilha; a oculta (interna) não consome nada.
            folga_inf = float(getattr(spec, 'folga_inferior', gavetas_mod.FOLGA))
            folga_entre = puxadores_mod.folga_entre(spec)
            consumido = folga_inf + sum(gaveta.altura + folga_entre for gaveta in lista
                                        if gaveta.vao == vao and not bool(getattr(gaveta, 'interna', False)))
            livre = float(altura_vao) - consumido
            if altura > livre + 1e-9:
                raise ValueError(tr("Gaveta de {} mm não cabe no vão (restam {} mm)").format(
                    f"{altura:g}", f"{max(0.0, livre):g}"))
            novas = gavetas_mod.bloco(altura, 1, modelo=armario.bloco_modelo, vao=vao, layout='IGUAIS')
            base = len([item for item in lista if item.vao == vao])
            novas = [replace(item, indice=item.indice + base) for item in novas]
            return lista + novas

        resultado, erro = self._gravar(montar)
        if erro is not None:
            return {'CANCELLED'}
        gravar_gavetas(armario, resultado)
        self._regerar(context, root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2InserirInterno(_InserirOperator, bpy.types.Operator):
    """Insere o interno do tipo gravado no armário, no vão ativo"""
    bl_idname = "caffmob.armario_v2_inserir_interno"
    bl_label = "Inserir interno"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        armario = root.btm_armario
        vao = vao_ativo(armario)
        spec = spec_do_armario(root)

        def montar():
            _largura, altura_vao = _regiao_do_vao(root, armario, vao)
            return internos_mod.inserir(internos_do_armario(armario), vao, armario.interno_tipo,
                                        altura_vao, spec.espessura_prateleira)[0]

        resultado, erro = self._gravar(montar)
        if erro is not None:
            return {'CANCELLED'}
        gravar_internos(armario, resultado)
        self._regerar(context, root)
        return {'FINISHED'}


class BTM_OT_ArmarioV2Limpar(_ArmarioOperator, bpy.types.Operator):
    """Apaga as chapas geradas do armário, sem tocar no resto da cena"""
    bl_idname = "caffmob.armario_v2_limpar"
    bl_label = "Limpar armário"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        build.limpar(root)
        root.btm_armario.gerado = False
        return {'FINISHED'}


class BTM_OT_ArmarioV2LedAplicar(_ArmarioOperator, bpy.types.Operator):
    """Aplica a intensidade e a temperatura do LED no sistema já gerado, sem refazer as chapas (032)"""

    bl_idname = "caffmob.armario_v2_led_aplicar"
    bl_label = "Aplicar intensidade do LED"

    def execute(self, context):
        root = _raiz(context)
        if root is None:
            return {'CANCELLED'}
        from . import led as led_mod

        armario = root.btm_armario
        n_luzes, _energia = led_mod.atualizar_intensidade(root, float(armario.led_intensidade),
                                                          int(armario.led_temperatura))
        if not n_luzes:
            self.report({'WARNING'}, tr("Sem sistema LED gerado: gere o nicho primeiro"))
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_ArmarioV2AcabamentoTodos(bpy.types.Operator):
    """Aplica o acabamento em todos os armários v2 da cena e regenera (o branco é o padrão)"""

    bl_idname = "caffmob.armario_v2_acabamento_todos"
    bl_label = "Acabamento em todos os armários"
    bl_options = {'REGISTER', 'UNDO'}

    acabamento: bpy.props.EnumProperty(name="Acabamento", items=props_mod.FINISH_ITEMS,
                                       default='BRANCO')  # type: ignore
    regerar: bpy.props.BoolProperty(name="Regerar", default=True,
                                    description="Refaz as peças para o material novo entrar")  # type: ignore

    def execute(self, context):
        raizes = [obj for obj in context.scene.objects if obj.get('btm_armario_v2_root')]
        if not raizes:
            self.report({'WARNING'}, tr("Nenhum armário v2 na cena"))
            return {'CANCELLED'}
        trocados, avisos = 0, []
        for raiz in raizes:
            if raiz.btm_armario.acabamento != self.acabamento:
                raiz.btm_armario.acabamento = self.acabamento
                trocados += 1
            if not self.regerar:
                continue
            gerou, recados = gerar_armario(raiz, context)
            avisos.extend(recados)
            if not gerou:
                avisos.append(tr("{} não regerou").format(raiz.name))
        for aviso in avisos[:4]:
            self.report({'WARNING'}, aviso)
        self.report({'INFO'}, tr("Acabamento {} em {} armário(s)").format(self.acabamento.lower(), len(raizes)))
        return {'FINISHED'}


classes = (BTM_OT_ArmarioV2Abrir, BTM_OT_ArmarioV2Gerar, BTM_OT_ArmarioV2Aplicar, BTM_OT_ArmarioV2Cancelar,
           BTM_OT_ArmarioV2MontarCaixa, BTM_OT_ArmarioV2SemearContrato, BTM_OT_ArmarioV2Limpar,
           BTM_OT_ArmarioV2InserirDivisoria, BTM_OT_ArmarioV2InserirPrateleira, BTM_OT_ArmarioV2InserirMatriz,
           BTM_OT_ArmarioV2CriarBlocoGavetas, BTM_OT_ArmarioV2InserirGaveta, BTM_OT_ArmarioV2InserirInterno,
           BTM_OT_ArmarioV2AcabamentoTodos, BTM_OT_ArmarioV2LedAplicar)


def _outro_no_idname(idname):
    """Classe de operador registrada que responde por `idname`, ou `None`.

    `hasattr(bpy.ops.caffmob, 'cabinet_editor')` não serve: o atributo existe mesmo sem operador registrado, e a guarda
    nunca deixava o `Abrir` entrar (provado na fumaça de T033). O registro de verdade está nas classes de `bpy.types`.
    """
    for nome in dir(bpy.types):
        classe = getattr(bpy.types, nome, None)
        if isinstance(classe, type) and issubclass(classe, bpy.types.Operator) \
                and getattr(classe, 'bl_idname', '') == idname:
            return classe
    return None


def _dividido(cls):
    """O editor 2D antigo ainda ocupa `caffmob.cabinet_editor`: a classe do armário espera a vez (D-03).

    `Abrir` reusa o `bl_idname` do editor antigo de propósito, e T027 tira a interface antiga do registro. Enquanto ela
    estiver lá, registrar as duas deixaria dois operadores com o mesmo id; a guarda some sozinha quando o antigo sair.
    """
    return cls is BTM_OT_ArmarioV2Abrir and not cls.is_registered \
        and _outro_no_idname(BTM_OT_ArmarioV2Abrir.bl_idname) is not None


def register():
    for cls in classes:
        if not _dividido(cls):
            bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
