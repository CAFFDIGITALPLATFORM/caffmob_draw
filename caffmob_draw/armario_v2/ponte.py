"""Ponte dos módulos de biblioteca para o motor v2 (feature 017, T026; RN-21, D-13, RF-24).

O motor novo passa a desenhar também os módulos frameless, face frame e closets (e os CAFFMob, `BTM`): o módulo vira
um `spec.Spec` em milímetros e o `Gerar` cria o armário v2 ao lado, com as peças do mesmo cálculo (RN-21).

- **Leitura** (`ler_modulo`): medidas de `editing.get_dimension` (metros) para milímetros, montagem de
  `btm_cabinet.assembly`, presença das chapas de `has_*`, espessuras de `btm_cabinet.thickness` com as sobrescritas da
  estrutura (`btm_structure`), portas de `btm_cabinet.door_swing` e as divisões de `scene_divisions.read`, que gravam
  vão, eixo, posição e variante como o `vaos.Divisao` do motor novo.
- **Sem correspondência completa** (`ler_modulo` devolve avisos, não exceção): módulo sem medidas abre a aba vazia do
  construtor em vez de falhar; prateleiras e gavetas das bibliotecas antigas não são convertidas e o aviso pede que
  sejam refeitas nas abas; divisão fora do vão raiz (`s0`) fica de fora, porque a árvore do motor novo nasce de um vão
  só.
- **Gerar**: cria (ou reaproveita) o armário v2 do módulo, grava o spec e as divisões, semeia o contrato e gera. Só
  quando a geração passa é que o módulo antigo é ocultado e marcado com `btm_cut_exclude` — as duas marcas que
  `cutting/part_sources` já respeita —, e os nomes marcados ficam gravados na raiz para a reversão.
- **Recriar do módulo**: desfaz a conversão — devolve a visibilidade e as marcas do módulo e apaga o armário v2 que
  saiu dele. A raiz guarda `btm_armario.origem` com o nome do módulo, o que também é o que o painel lê para oferecer o
  botão.
"""

import json

import bpy  # type: ignore

from ..cabinet_editor import scene_divisions
from ..data.i18n import tr
from ..selection import classify, editing
from . import build
from . import converter
from . import ops
from . import resumo
from . import spec as spec_mod
from . import vaos as vaos_mod

BIBLIOTECAS = ('FRAMELESS', 'FACE_FRAME', 'CLOSETS', 'BTM')

# Papel da estrutura da caixa (legado) -> campo de espessura do armário v2.
PAPEL_DA_ESTRUTURA = {
    'TOP': 'espessura_base_superior',
    'BOTTOM': 'espessura_base_inferior',
    'LEFT': 'espessura_lateral',
    'RIGHT': 'espessura_lateral',
    'BACK': 'espessura_fundo',
}
# Chapas do `btm_cabinet` com espessura própria -> campo do armário v2.
ESPESSURA_DO_CABINET = (
    ('espessura_lateral', 'thickness_left'),
    ('espessura_base_inferior', 'thickness_bottom'),
    ('espessura_base_superior', 'thickness_top'),
    ('espessura_fundo', 'thickness_back'),
)
# `door_swing` do legado -> (porta ligada, folhas, dobradiça).
PORTAS = {
    'NONE': (False, 1, 'ESQUERDA'),
    'LEFT': (True, 1, 'ESQUERDA'),
    'RIGHT': (True, 1, 'DIREITA'),
    'DOUBLE': (True, 2, 'ESQUERDA'),
    'FLIP': (True, 1, 'ESQUERDA'),
}
TIPOS_DE_DIVISAO = {'FIXED': vaos_mod.FIXA, 'MOVABLE': vaos_mod.MOVEL, 'SPACER': vaos_mod.ESPACADOR}

PROP_MODULO = 'btm_armario_modulo'      # nome do módulo de origem gravado na raiz do armário v2
PROP_MARCADOS = 'btm_armario_marcados'  # nomes dos objetos que o Gerar ocultou e marcou
PROP_PAPEL = 'btm_conversao_papel'      # papel que a peça recebeu para a conversão peça por peça



# Leitura -----------------------------------------------------------------------------------------------------------
def modulo_da_selecao(context):
    """Raiz do módulo de biblioteca da seleção (subindo a hierarquia), ou `None`."""
    obj = getattr(context, 'active_object', None)
    raiz, biblioteca = classify.module_root(obj) if obj is not None else (None, None)
    if raiz is None or biblioteca not in BIBLIOTECAS:
        return None
    if ops.e_raiz(raiz):
        return None                     # já é armário do motor novo
    return raiz


def armario_da_selecao(context):
    """Raiz do armário v2 da seleção, subindo a hierarquia (o mesmo critério de `ops._raiz`)."""
    obj = getattr(context, 'active_object', None)
    while obj is not None:
        if ops.e_raiz(obj):
            return obj
        obj = obj.parent
    return None


def medidas_do_modulo(modulo):
    """(largura, altura, profundidade) em milímetros, ou `None` quando o módulo não tem as três medidas."""
    info = classify.classify(modulo)
    medidas = []
    for campo in ('width', 'height', 'depth'):
        try:
            valor = editing.get_dimension(info, campo)
        except (AttributeError, KeyError, TypeError, ValueError):
            return None
        if not valor or float(valor) <= 0.0:
            return None
        medidas.append(float(valor) * 1000.0)
    return tuple(medidas)


def espessuras_do_modulo(modulo):
    """Espessuras por papel em mm: a do `btm_cabinet` e as sobrescritas da estrutura do módulo."""
    cab = getattr(modulo, 'btm_cabinet', None)
    base = float(getattr(cab, 'thickness', 0.0) or 0.0) * 1000.0 or 15.0
    papeis = {campo: base for campo in spec_mod.THICKNESS_FIELDS}
    if cab is not None:
        for papel, campo in ESPESSURA_DO_CABINET:
            valor = float(getattr(cab, campo, 0.0) or 0.0)
            if valor > 0.0:
                papeis[papel] = valor * 1000.0
    estrutura = getattr(modulo, 'btm_structure', None)
    for entrada in getattr(estrutura, 'components', ()) if estrutura is not None else ():
        papel = PAPEL_DA_ESTRUTURA.get(getattr(entrada, 'role', ''))
        valor = float(getattr(entrada, 'thickness', 0.0) or 0.0)
        if papel is not None and valor > 0.0 and not getattr(entrada, 'removed', False):
            papeis[papel] = valor * 1000.0
    return {papel: converter.mm_no_enum(valor) for papel, valor in papeis.items()}


def presenca_do_modulo(modulo):
    """Chapas da caixa do módulo: as flags do `btm_cabinet`; nas outras bibliotecas a caixa existe inteira."""
    cab = getattr(modulo, 'btm_cabinet', None)
    if cab is None:
        return {'lateral_esq_ativa': True, 'lateral_dir_ativa': True, 'base_inf_ativa': True,
                'base_sup_ativa': True, 'fundo_ativo': True}
    return {'lateral_esq_ativa': bool(cab.has_left), 'lateral_dir_ativa': bool(cab.has_right),
            'base_inf_ativa': bool(cab.has_bottom), 'base_sup_ativa': bool(cab.has_top),
            'fundo_ativo': bool(cab.has_back)}


def divisoes_do_modulo(modulo, espessuras):
    """(divisões, avisos) do módulo, já no `vaos.Divisao` do motor novo (mm)."""
    saida, fora_do_raiz = [], False
    for item in scene_divisions.read(modulo):
        vao = str(item.get('space') or '')
        if not vao.startswith(vaos_mod.RAIZ):
            fora_do_raiz = True
            continue
        eixo = vaos_mod.VERTICAL if item.get('orientation') == vaos_mod.VERTICAL else vaos_mod.HORIZONTAL
        espessura = float(item.get('thickness') or 0.0) * 1000.0
        if espessura <= 0.0:
            espessura = espessuras['espessura_divisoria' if eixo == vaos_mod.VERTICAL else
                                   'espessura_prateleira']
        saida.append(vaos_mod.Divisao(
            uid=str(item.get('uid') or ''), eixo=eixo, vao=vao, posicao=float(item.get('offset') or 0.0) * 1000.0,
            tipo=TIPOS_DE_DIVISAO.get(item.get('kind'), vaos_mod.FIXA), espessura=espessura,
            recuo_tras=float(item.get('back') or 0.0) * 1000.0 if item.get('use_back') else 0.0,
            recuo_frente=float(item.get('front') or 0.0) * 1000.0 if item.get('use_front') else 0.0))
    avisos = []
    if fora_do_raiz:
        avisos.append(tr("Divisões fora do vão raiz ficam de fora no motor novo"))
    return saida, avisos


def _prateleiras_do_modulo(cab, spec, divisoes):
    """Prateleiras de `btm_cabinet.shelves` viram prateleiras horizontais do vão raiz, igualmente espaçadas.

    BUG-20261129-2DWD: antes elas só geravam um aviso e a peça sumia na conversão.
    """
    quantidade = int(getattr(cab, 'shelves', 0) or 0)
    if quantidade <= 0:
        return divisoes
    altura = spec_mod.altura_interna(spec)
    if altura <= 0.0:
        return divisoes
    saida = list(divisoes)
    for indice in range(1, quantidade + 1):
        try:
            saida, _prateleira = vaos_mod.inserir_horizontal(
                saida, spec, vaos_mod.RAIZ, 'prat_s_recuo', posicao=altura * indice / (quantidade + 1))
        except ValueError:
            break                       # vão pequeno demais: fica o que coube, sem derrubar a conversão
    return saida


def gavetas_do_modulo(modulo, spec):
    """(gavetas, quantidade lida) do módulo: as frentes de gaveta do adaptador viram um bloco no vão raiz.

    BUG-20261129-2DWD: a conversão só mostrava o aviso de perda; agora as gavetas são recriadas pelo motor novo.
    """
    from ..customize import adapters
    _raiz, adapter = adapters.for_object(modulo)
    if adapter is None:
        return [], 0
    try:
        leitura = adapter.read(modulo)
    except Exception:                   # leitor herdado com dado inesperado: converte sem gavetas
        return [], 0
    total = sum(int(item.drawer_count or 0) for item in leitura.openings if item.front == 'DRAWERS')
    if total <= 0:
        return [], 0
    try:
        from . import gavetas as gavetas_mod
        return gavetas_mod.bloco(spec_mod.altura_interna(spec), total, vao=vaos_mod.RAIZ), total
    except ValueError:
        return [], total


def ler_modulo(modulo):
    """(spec, divisões, avisos) do módulo de biblioteca; spec `None` quando faltam as medidas."""
    medidas = medidas_do_modulo(modulo)
    if medidas is None:
        return None, [], [tr("O módulo não tem medidas para o motor novo")]
    largura, altura, profundidade = medidas
    espessuras = espessuras_do_modulo(modulo)
    divisoes, avisos = divisoes_do_modulo(modulo, espessuras)
    cab = getattr(modulo, 'btm_cabinet', None)
    montagem = (spec_mod.BASE_PASSANTE if getattr(cab, 'assembly', 'LATERAL') == 'BASE'
                else spec_mod.LATERAL_PASSANTE)
    porta_ativa, folhas, dobradica = PORTAS.get(getattr(cab, 'door_swing', 'NONE'), PORTAS['NONE'])
    spec = spec_mod.Spec(largura=largura, altura=altura, profundidade=profundidade, tipo_montagem=montagem,
                         **espessuras, **presenca_do_modulo(modulo), porta_ativa=porta_ativa,
                         porta_folhas=folhas, porta_dobradica=dobradica)
    divisoes = _prateleiras_do_modulo(cab, spec, divisoes)
    if getattr(cab, 'door_swing', 'NONE') == 'FLIP':
        # BUG-20261129-2DWD: o motor v2 não tem basculante; a perda passa a ser declarada, não silenciosa.
        avisos.append(tr("Porta basculante vira porta de abrir à esquerda no motor novo"))
    return spec, divisoes, avisos


def _material_do_modulo(modulo):
    """Material da caixa do módulo: a face da chapa no Geometry Nodes, ou o primeiro slot de malha.

    A mesma procura de `scene_divisions._borrow_material`: nas bibliotecas o acabamento mora no modificador, não no
    slot da malha.
    """
    from .. import compat
    from ..customize import adapters
    from ..customize.adapters import common
    try:
        partes = common.call(adapters.for_root(modulo), 'structure_parts', modulo)
    except Exception:
        partes = {}
    for papel in ('LEFT', 'RIGHT', 'BOTTOM', 'TOP'):
        if partes.get(papel):
            mod = common.gn_modifier(partes[papel][0], 'GeoNodeCutpart')
            fonte = compat.try_get_gn_input(mod, 'Top Surface', None) if mod is not None else None
            if fonte is not None:
                return fonte
    for obj in [modulo] + list(modulo.children_recursive):
        if obj.type == 'MESH' and obj.data.materials and obj.data.materials[0] is not None:
            return obj.data.materials[0]
    return None


def _aplicar_material_do_modulo(raiz, material):
    """Leva o material do módulo às chapas do armário v2 e grava a escolha, para o próximo Gerar mantê-la.

    BUG-20261129-2DWD: sem isso a conversão trocava o acabamento pelo padrão do motor novo. O veio continua o do
    papel (regra do motor v2); vidro e alumínio não são tocados.
    """
    if material is None:
        return
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None or parte.material != 'CHAPA':
            continue
        if filho.type == 'MESH':
            filho.data.materials.clear()
            filho.data.materials.append(material)
        parte.material = material.name


# Aplicação na cena -------------------------------------------------------------------------------------------------
def _gravar_spec(armario, spec):
    """Grava o spec no armário v2; espessura é float em mm (decisão 11), o resto é número ou booleano.

    A espessura vai para o campo `_mm` canônico e o enum legado é sincronizado com o item mais próximo, para
    o arquivo seguir legível pela versão antiga do addon. Campos de enum textual no armário
    (`dobradica_angulo`, `dobradica_caneco`) recebem o valor como texto: o spec guarda número (110, 35) e o
    enum recusa inteiro (031).
    """
    for campo in spec_mod.Spec.__dataclass_fields__:
        if not hasattr(armario, campo):
            continue
        valor = getattr(spec, campo)
        if campo in spec_mod.THICKNESS_FIELDS:
            if hasattr(armario, campo + '_mm'):
                setattr(armario, campo + '_mm', float(valor))
            setattr(armario, campo, spec_mod.espessura_item(valor))
        elif isinstance(getattr(armario, campo), str):
            valor = str(valor)
            setattr(armario, campo, valor)
        else:
            setattr(armario, campo, valor)


def raiz_do_modulo(modulo):
    """Armário v2 já criado a partir do módulo (pelo nome gravado em `btm_armario.origem`)."""
    if modulo is None:
        return None
    for obj in bpy.data.objects:
        if getattr(obj, 'btm_armario', None) is not None and obj.btm_armario.origem == modulo.name:
            return obj
    return None


def _marcar_modulo(modulo):
    """Oculta o módulo inteiro e marca o corte; devolve os nomes que já não estavam marcados.

    BUG-20261204-CTRL: antes só as **malhas** eram ocultadas e os vazios auxiliares da construção antiga
    (`<módulo>_Controller`, `<módulo>_Door_Flip`) continuavam visíveis e clicáveis na viewport — o clique pegava um
    objeto sem dono, o painel não sabia o que fazer com ele e o vazio ficava perdido no meio da cena. Agora a
    conversão oculta **todos** os descendentes, de qualquer tipo, e o Recriar devolve todos.
    """
    marcados = []
    for obj in [modulo] + list(modulo.children_recursive):
        if obj is modulo or obj.type == 'MESH':
            if not getattr(obj, 'btm_cut_exclude', False):
                obj.btm_cut_exclude = True
                marcados.append(obj.name)
        elif obj.name not in marcados:
            marcados.append(obj.name)          # entra na lista para o Recriar devolver o vazio também
        obj.hide_viewport = True
        try:
            obj.hide_set(True)                 # o olho: `hide_viewport` sozinho deixa o vazio clicável na viewport
        except RuntimeError:                   # objeto fora do view layer: só resta a flag do dado
            pass
    return marcados


def gerar_do_modulo(context, modulo):
    """Cria (ou reaproveita) o armário v2 do módulo e gera; oculta o módulo só quando a geração passa."""
    spec, divisoes, avisos = ler_modulo(modulo)
    if spec is None:
        return None, avisos
    raiz = raiz_do_modulo(modulo)
    criada = raiz is None
    if criada:
        raiz = build.criar_raiz(context.scene, nome=f"{modulo.name} (v2)")
        # BUG-20261129-2DWD: posição, rotação, escala e pai do módulo seguem para a raiz nova.
        raiz.parent = modulo.parent
        if modulo.parent is not None:
            raiz.matrix_parent_inverse = modulo.parent.matrix_world.inverted()
        raiz.matrix_world = modulo.matrix_world.copy()
    armario = raiz.btm_armario
    armario.origem = modulo.name
    _gravar_spec(armario, spec)
    # BUG-20261204-CHOC: módulo antigo com duas prateleiras quase na mesma altura (15 mm de diferença) gerava duas
    # peças encostadas no armário novo. A peça de menor prioridade sai, com aviso: melhor uma prateleira do que duas
    # sobrepostas que ninguém consegue separar depois.
    divisoes, encostadas = vaos_mod.depurar(divisoes)
    if encostadas:
        avisos.append(tr("{} peça(s) do módulo encostadas foram descartadas: o armário nasceria com peças "
                         "sobrepostas").format(len(encostadas)))
    ops.gravar_divisoes(armario, divisoes)
    gavetas, total_gavetas = gavetas_do_modulo(modulo, spec)
    ops.gravar_gavetas(armario, gavetas)
    if total_gavetas and not gavetas:
        avisos.append(tr("O vão não comporta as {} gavetas do módulo").format(total_gavetas))
    ops.semear_contrato(context.scene)
    gerou, avisos_geracao = ops.gerar_armario(raiz, context)
    avisos = avisos + list(avisos_geracao)
    if not gerou:
        avisos.append(tr("A geração recusou o módulo: o módulo antigo continua visível"))
        if criada:
            # BUG-20261129-2DWD: a raiz criada nesta chamada não pode ficar órfã na cena quando a geração recusa.
            build.limpar(raiz)
            bpy.data.objects.remove(raiz, do_unlink=True)
            return None, avisos
        return raiz, avisos
    raiz[PROP_MODULO] = modulo.name
    raiz[PROP_MARCADOS] = json.dumps(_marcar_modulo(modulo))
    _aplicar_material_do_modulo(raiz, _material_do_modulo(modulo))
    armario.snapshot = ops.snapshot_de(raiz)
    return raiz, avisos


def recriar_do_modulo(context, raiz):
    """Desfaz a conversão: devolve o módulo à cena e apaga o armário v2 que saiu dele."""
    nome = raiz.get(PROP_MODULO) or raiz.btm_armario.origem
    modulo = bpy.data.objects.get(nome) if nome else None
    if modulo is None:
        return [tr("O módulo de origem não está mais na cena")]
    for nome_obj in json.loads(raiz.get(PROP_MARCADOS) or '[]'):
        obj = bpy.data.objects.get(nome_obj)
        if obj is not None:
            obj.btm_cut_exclude = False
            obj.hide_viewport = False
            try:
                obj.hide_set(False)            # BUG-20261204-CTRL: o vazio auxiliar volta a aparecer e a ser clicável
            except RuntimeError:
                pass
    modulo.hide_viewport = False
    build.limpar(raiz)
    bpy.data.objects.remove(raiz, do_unlink=True)
    return []


# Conversão peça por peça (020) -------------------------------------------------------------------------------------
ROTULOS_DOS_PAPEIS = {
    'lateral_esq': "Lateral esquerda",
    'lateral_dir': "Lateral direita",
    'base_inf': "Base inferior",
    'base_sup': "Base superior",
    'fundo': "Fundo",
    'porta': "Porta",
}


def _caixa_mundo(obj):
    """Caixa de mundo do objeto, em milímetros."""
    from mathutils import Vector  # type: ignore

    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    return (tuple(min(canto[i] for canto in cantos) * 1000.0 for i in range(3)),
            tuple(max(canto[i] for canto in cantos) * 1000.0 for i in range(3)))


def _marcar_pecas(objetos):
    """Oculta e marca o corte das peças de origem, sem apagar nada; devolve os nomes marcados (RN-02).

    A ocultação é a do olho (`hide_set`, por camada de vista), não `hide_viewport` (flag do dado): o desfazer
    devolve as flags do dado e as peças voltavam ocultas, enquanto o olho não faz parte do desfazer (029).
    """
    marcados = []
    for obj in objetos:
        if obj is None:
            continue
        if not getattr(obj, 'btm_cut_exclude', False):
            obj.btm_cut_exclude = True
            marcados.append(obj.name)
        try:
            obj.hide_set(True)
        except RuntimeError:           # objeto fora do view layer (coleção excluída): só resta a flag do dado
            obj.hide_viewport = True
    return marcados


# {nome da cena: {nome do objeto: [hide_viewport, hide_set]}} do que a conversão ocultou.
# Fica no módulo, e não numa propriedade da cena: o desfazer apaga as propriedades escritas dentro do passo que ele
# desfaz, então o handler não achava nada para devolver (medido na sessão real).
_ORIGENS = {}


def _registro(scene):
    return _ORIGENS.setdefault(scene.name, {})


def anotar_origens(scene, estados):
    """Guarda o estado de visibilidade de antes de cada peça que a conversão vai ocultar."""
    if not estados:
        return
    registro = _registro(scene)
    for nome, estado in estados.items():
        registro.setdefault(str(nome), [bool(estado[0]), bool(estado[1])])


def _nomes_absorvidos(scene):
    """Nomes ainda reivindicados por uma raiz de conversão viva (o desfazer leva a raiz junto)."""
    nomes = set()
    for obj in scene.objects:
        bruto = obj.get(PROP_MARCADOS)
        if not bruto:
            continue
        try:
            nomes.update(json.loads(bruto))
        except (TypeError, ValueError):
            continue
    return nomes


def devolver_origens(scene, confirmar=False):
    """Devolve a visibilidade das peças que uma conversão ocultou e cuja raiz não existe mais.

    O desfazer do Blender devolve os objetos, mas **não** as flags que a conversão escreveu
    (`btm_cut_exclude` continua ligado, medido na sessão real): as peças voltavam ocultas e fora do corte.
    O registro fica no módulo (fora do desfazer), então o `undo_post` reconcilia: raiz viva mantém a conversão;
    raiz sumida devolve as peças ao estado de antes.

    `confirmar` manda tirar do registro o que foi devolvido. A primeira passada não confirma porque o desfazer
    reaplica as flags logo depois do handler (medido na sessão real); quem confirma é a passada do tick seguinte.
    Devolve os nomes devolvidos.
    """
    registro = _registro(scene)
    if not registro:
        return []
    absorvidos = _nomes_absorvidos(scene)
    devolvidas, restantes = [], {}
    for nome, estado in registro.items():
        obj = bpy.data.objects.get(nome)
        if obj is None:
            continue                        # a peça saiu da cena de verdade: não há o que devolver
        if nome in absorvidos:
            restantes[nome] = estado        # a raiz continua de pé: a conversão vale, nada a mexer
            continue
        escondido, olho = (list(estado) + [False, False])[:2]
        obj.hide_viewport = bool(escondido)
        try:
            obj.hide_set(bool(olho))
        except RuntimeError:
            pass
        obj.btm_cut_exclude = False
        devolvidas.append(nome)
        if not confirmar:
            restantes[nome] = estado        # só a passada do tick seguinte tira do registro
    if restantes:
        _ORIGENS[scene.name] = restantes
    else:
        _ORIGENS.pop(scene.name, None)
    return devolvidas


def _ainda_pendentes(scene):
    """Peças devolvidas que o desfazer reaplicou: continuam ocultas ou fora do corte sem raiz que as use."""
    registro = _registro(scene)
    if not registro:
        return False
    absorvidos = _nomes_absorvidos(scene)
    for nome, estado in registro.items():
        obj = bpy.data.objects.get(nome)
        if obj is None or nome in absorvidos:
            continue
        escondido, olho = (list(estado) + [False, False])[:2]
        if obj.hide_viewport != bool(escondido) or getattr(obj, 'btm_cut_exclude', False):
            return True
    return False


def _segunda_passada(tentativa=0):
    """Confirma a devolução depois que o desfazer terminou de reaplicar as flags.

    O desfazer reaplica `hide_viewport`/`btm_cut_exclude` um instante depois do handler, então o tick reescreve o
    estado de antes e **confere**: enquanto alguma peça continuar oculta ou fora do corte, o timer se repete.
    """
    pendentes = False
    for scene in bpy.data.scenes:
        try:
            devolver_origens(scene)
            pendentes = pendentes or _ainda_pendentes(scene)
        except Exception as exc:            # o tick não pode derrubar nada
            print('caffmob: falha ao devolver as peças da conversão:', exc)
    if pendentes and tentativa < 10:
        return 0.25                         # repete até o desfazer parar de reaplicar
    for scene in bpy.data.scenes:
        try:
            devolver_origens(scene, confirmar=True)
        except Exception as exc:
            print('caffmob: falha ao confirmar as peças da conversão:', exc)
    return None                             # não repetir o timer


def ao_desfazer(*_args):
    """Handler de `undo_post`: o desfazer não restaura as flags da conversão, então devolvemos aqui."""
    for scene in bpy.data.scenes:
        try:
            devolver_origens(scene)
        except Exception as exc:            # o handler nunca pode atrapalhar o desfazer
            print('caffmob: falha ao devolver as peças da conversão:', exc)
    try:
        if not bpy.app.timers.is_registered(_segunda_passada):
            bpy.app.timers.register(_segunda_passada, first_interval=0.1)
    except (AttributeError, ValueError):
        pass


class BTM_OT_ArmarioV2SepararPecas(bpy.types.Operator):
    """Separa as peças soltas da malha selecionada, para converter uma por uma"""

    bl_idname = "caffmob.armario_v2_separar_pecas"
    bl_label = "Separar peças da malha"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            cls.poll_message_set(tr("Selecione a malha com as peças juntas"))
            return False
        return True

    def execute(self, context):
        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            return {'CANCELLED'}
        for outro in context.selected_objects:
            outro.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        antes = len([item for item in bpy.data.objects if item.type == 'MESH'])
        try:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.separate(type='LOOSE')
        except RuntimeError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        finally:
            if getattr(context, 'object', None) is not None and context.object.mode != 'OBJECT':
                try:
                    bpy.ops.object.mode_set(mode='OBJECT')
                except RuntimeError:
                    pass
        depois = len([item for item in bpy.data.objects if item.type == 'MESH'])
        self.report({'INFO'}, tr("Malha separada em {} peça(s). Selecione cada uma para converter").format(
            depois - antes + 1))
        return {'FINISHED'}


def pecas_marcadas(scene):
    """{papel: objeto} das peças marcadas na cena (`BTM_OT_ArmarioV2MarcarPapel`)."""
    marcadas = {}
    for obj in scene.objects:
        papel = obj.get(PROP_PAPEL)
        if obj.type == 'MESH' and papel in converter.PAPEIS:
            marcadas[papel] = obj
    return marcadas


class BTM_OT_ArmarioV2MarcarPapel(bpy.types.Operator):
    """Marca a peça selecionada com o papel dela na conversão em armário"""

    bl_idname = "caffmob.armario_v2_marcar_papel"
    bl_label = "Marcar peça como"
    bl_options = {'REGISTER', 'UNDO'}

    papel: bpy.props.EnumProperty(
        name="Papel",
        items=[('NENHUM', "Nenhum", ""),
               ('lateral_esq', "Lateral esquerda", ""),
               ('lateral_dir', "Lateral direita", ""),
               ('base_inf', "Base inferior", ""),
               ('base_sup', "Base superior", ""),
               ('fundo', "Fundo", ""),
               ('porta', "Porta", "")],
        default='NENHUM')  # type: ignore

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            cls.poll_message_set(tr("Selecione a peça na viewport"))
            return False
        return True

    def execute(self, context):
        obj = context.active_object
        if obj is None:
            return {'CANCELLED'}
        if self.papel == 'NENHUM':
            if PROP_PAPEL in obj:
                del obj[PROP_PAPEL]
            return {'FINISHED'}
        # Um papel aceita uma peça só: a anterior do mesmo papel perde a marca (RN-03).
        for outro in context.scene.objects:
            if outro is not obj and outro.get(PROP_PAPEL) == self.papel:
                del outro[PROP_PAPEL]
        obj[PROP_PAPEL] = self.papel
        self.report({'INFO'}, tr("Peça marcada como {}").format(tr(ROTULOS_DOS_PAPEIS[self.papel])))
        return {'FINISHED'}


class BTM_OT_ArmarioV2ConverterPecas(bpy.types.Operator):
    """Cria um armário v2 com as peças marcadas, sem gerar peças nem mover nada"""

    bl_idname = "caffmob.armario_v2_converter_pecas"
    bl_label = "Converter em armário (peça por peça)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not pecas_marcadas(context.scene):
            cls.poll_message_set(tr("Marque ao menos uma peça antes de converter"))
            return False
        return True

    def execute(self, context):
        papeis = pecas_marcadas(context.scene)
        if not papeis:
            self.report({'ERROR'}, tr("Marque ao menos uma peça antes de converter"))
            return {'CANCELLED'}
        caixas = {papel: _caixa_mundo(obj) for papel, obj in papeis.items()}
        campos = converter.spec_das_pecas(caixas)
        if campos is None:
            self.report({'ERROR'}, tr("As peças não têm volume para medir"))
            return {'CANCELLED'}
        spec = spec_mod.Spec(**campos)
        problemas = spec_mod.validate(spec)
        if problemas:
            for problema in problemas:
                self.report({'ERROR'}, problema)
            return {'CANCELLED'}
        limite = converter.limites([caixas[papel] for papel in converter.PAPEIS
                                    if papel != 'porta' and caixas.get(papel) is not None])
        limite = limite or converter.limites(caixas.values())
        raiz = build.criar_raiz(context.scene, nome=tr("Armário convertido"))
        (x0, _y0, z0), (x1, y1, _z1) = limite
        # Mesmo referencial de `build`: X centrado, Y de −profundidade a 0 e Z do piso. Assim as peças geradas
        # caem exatamente onde as originais estão (RN-02).
        raiz.location = ((x0 + x1) / 2.0 * build.MM, y1 * build.MM, z0 * build.MM)
        armario = raiz.btm_armario
        _gravar_spec(armario, spec)
        ops.semear_contrato(context.scene)
        antes = {obj.name: [bool(obj.hide_viewport), bool(obj.hide_get())] for obj in papeis.values()}
        marcados = _marcar_pecas(papeis.values())
        raiz[PROP_MARCADOS] = json.dumps(marcados)
        anotar_origens(context.scene, antes)
        for obj in papeis.values():
            if PROP_PAPEL in obj:
                del obj[PROP_PAPEL]
        armario.snapshot = ops.snapshot_de(raiz)
        context.view_layer.update()
        context.view_layer.objects.active = raiz
        self.report({'INFO'}, tr("Armário criado com {} peça(s) apontada(s). Ajuste nas abas e use Gerar quando "
                                 "quiser").format(len(papeis)))
        return {'FINISHED'}


# Painel ------------------------------------------------------------------------------------------------------------
def desenhar_modulo(layout, context, modulo):
    """Aba do construtor para o módulo de biblioteca ainda não convertido (D-13)."""
    spec, _divisoes, avisos = ler_modulo(modulo)
    caixa = layout.box()
    biblioteca = classify.module_library(modulo) or ''
    caixa.label(text=tr("Módulo de biblioteca: {}").format(tr(classify.LIBRARY_LABELS.get(biblioteca, biblioteca))),
                icon='LIBRARY_DATA_DIRECT')
    caixa.label(text=modulo.name, icon='OBJECT_DATA')
    if spec is not None:
        caixa.label(text=tr("{} × {} × {} mm").format(f"{spec.largura:g}", f"{spec.altura:g}",
                                                      f"{spec.profundidade:g}"))
        caixa.label(text=tr("Montagem: {}").format(tr(resumo.MONTAGENS.get(spec.tipo_montagem,
                                                                          spec.tipo_montagem))))
    for aviso in avisos:
        caixa.label(text=aviso, icon='ERROR')
    caixa.operator("caffmob.armario_v2_gerar_do_modulo", text=tr("Gerar pelo motor novo"), icon='FILE_REFRESH')
    caixa.operator_menu_enum("caffmob.armario_v2_marcar_papel", "papel", text=tr("Marcar peça como…"),
                             icon='EYEDROPPER')
    caixa.operator("caffmob.armario_v2_converter_pecas", text=tr("Converter agora"), icon='OUTLINER_OB_EMPTY')


# Operadores --------------------------------------------------------------------------------------------------------
class BTM_OT_ArmarioV2GerarDoModulo(bpy.types.Operator):
    """Gera o armário novo a partir do módulo de biblioteca escolhido e oculta o módulo antigo"""

    bl_idname = "caffmob.armario_v2_gerar_do_modulo"
    bl_label = "Gerar pelo motor novo"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if modulo_da_selecao(context) is None:
            cls.poll_message_set(tr("Selecione um módulo de biblioteca"))
            return False
        return True

    def execute(self, context):
        modulo = modulo_da_selecao(context)
        if modulo is None:
            return {'CANCELLED'}
        raiz, avisos = gerar_do_modulo(context, modulo)
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if raiz is None or not raiz.btm_armario.gerado:
            return {'CANCELLED'}
        if getattr(context, 'view_layer', None) is not None:
            context.view_layer.objects.active = raiz
        return {'FINISHED'}


class BTM_OT_ArmarioV2RecriarDoModulo(bpy.types.Operator):
    """Devolve o módulo de biblioteca à cena e apaga o armário novo que saiu dele"""

    bl_idname = "caffmob.armario_v2_recriar_do_modulo"
    bl_label = "Recriar do módulo"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        raiz = armario_da_selecao(context)
        if raiz is None or not raiz.btm_armario.origem:
            cls.poll_message_set(tr("Selecione um armário criado a partir de um módulo"))
            return False
        return True

    def execute(self, context):
        raiz = armario_da_selecao(context)
        if raiz is None:
            return {'CANCELLED'}
        avisos = recriar_do_modulo(context, raiz)
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if avisos:
            return {'CANCELLED'}
        return {'FINISHED'}


def desenhar_conversao(layout, context):
    """Caixa da conversão peça por peça (020) no painel, com a separação da malha junto."""
    caixa = layout.box()
    caixa.label(text=tr("Converter em armário"), icon='OUTLINER_OB_EMPTY')
    caixa.label(text=tr("Selecione a peça e escolha o papel dela; nada é gerado nem move de lugar"))
    caixa.operator_menu_enum("caffmob.armario_v2_marcar_papel", "papel", text=tr("Marcar peça como…"),
                             icon='EYEDROPPER')
    marcadas = pecas_marcadas(context.scene)
    if marcadas:
        caixa.label(text=tr("{} peça(s) marcada(s)").format(len(marcadas)))
    caixa.operator("caffmob.armario_v2_converter_pecas", text=tr("Converter agora"), icon='OUTLINER_OB_EMPTY')
    caixa.operator("caffmob.armario_v2_converter_assistente", text=tr("Converter com assistente na vista"),
                   icon='MESH_CUBE')
    caixa.operator("caffmob.armario_v2_separar_pecas", text=tr("Separar peças da malha"), icon='MESH_DATA')


classes = (BTM_OT_ArmarioV2GerarDoModulo, BTM_OT_ArmarioV2RecriarDoModulo, BTM_OT_ArmarioV2SepararPecas,
           BTM_OT_ArmarioV2MarcarPapel, BTM_OT_ArmarioV2ConverterPecas)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if ao_desfazer not in bpy.app.handlers.undo_post:
        bpy.app.handlers.undo_post.append(ao_desfazer)


def unregister():
    for handler in list(bpy.app.handlers.undo_post):
        if handler == ao_desfazer:
            bpy.app.handlers.undo_post.remove(handler)
    try:
        if bpy.app.timers.is_registered(_segunda_passada):
            bpy.app.timers.unregister(_segunda_passada)
    except (AttributeError, ValueError):
        pass
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
