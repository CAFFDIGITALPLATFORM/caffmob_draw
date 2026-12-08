"""Adaptador das portas e janelas da biblioteca soltas na cena (T0XX).

Uma porta/janela da biblioteca (`library_panel/popover.py`) nasce solta no Cursor 3D: raiz EMPTY com
`btm_plane.object_kind == 'OPENING'`, `btm_opening.opening_type` ('DOOR'/'WINDOW') e as peças montadas por
`openings/build.py` ("Folha N", "Ferragens da folha N", "Marco", "Ferragens do marco") — sem gaiola
(`IS_ENTRY_DOOR_BP`/`IS_WINDOW_BP`), sem montagem real (`openings/sync.py`) e sem pivô. Sem adaptador, o modo
"Abrir Portas e Gavetas" não achava nenhuma frente nelas e o toque não fazia nada (caso do GEISE: a
"Janela de correr 2 folhas" e a "Porta de giro lisa" soltas na cena).

No primeiro toque, a folha vira uma folha de verdade (`aggregates/leaf.make_leaf`, como o `sync` faz na
montagem real): a de correr desliza no trilho (`SLIDE`, curso de `window_core.travel`/`door_core.door_travel`)
e a de giro gira na dobradiça (`SWING`, dobradiça à esquerda — a biblioteca não grava o lado). As ferragens
da folha passam a filhas dela, para a maçaneta andar junto. Depois da conversão, a frente é a
`AggregateLeafFront` de sempre (varredura, contato, `open_value`); `find_fronts` só lista as folhas já
convertidas — a leitura não converte nada, só o toque.
"""

from mathutils import Matrix  # type: ignore

from ...aggregates import leaf
from ...openings import door_core, window_core
from . import aggregate_leaf


def _papel(nome):
    """(papel, índice) da peça da biblioteca pelo nome (`openings/build.group_name`): 'FOLHA' N,
    'FERRAGEM_FOLHA' N, 'MARCO' ou (None, None)."""
    base = nome.split('.')[0].strip()
    if base.startswith('Folha '):
        resto = base[len('Folha '):].strip()
        return ('FOLHA', int(resto) - 1) if resto.isdigit() else (None, None)
    if base.startswith('Ferragens da folha '):
        resto = base[len('Ferragens da folha '):].strip()
        return ('FERRAGEM_FOLHA', int(resto) - 1) if resto.isdigit() else (None, None)
    if base in ('Marco', 'Ferragens do marco'):
        return ('MARCO', None)
    return (None, None)


def _tipo(raiz):
    """'WINDOW' ou 'DOOR' da abertura: o tipo real gravado (`btm_opening_real.kind`) vale mais que o
    `btm_opening.opening_type` — arquivos antigos (BUG-20261204-KIND) guardam 'DOOR' nele mesmo na janela."""
    real = getattr(raiz, 'btm_opening_real', None)
    kind = getattr(real, 'kind', '') if real is not None else ''
    if kind == 'WINDOW':
        return 'WINDOW'
    if kind in ('DOOR', 'DOUBLE_DOOR', 'OPEN_DOOR'):
        return 'DOOR'
    abertura = getattr(raiz, 'btm_opening', None)
    tipo = getattr(abertura, 'opening_type', '') if abertura is not None else ''
    return tipo if tipo in ('DOOR', 'WINDOW') else ''


def _eh_porta_real(obj):
    """A abertura é a porta real da feature 010 (gaiola com o símbolo de giro), não a da biblioteca.

    O flag `IS_ENTRY_DOOR_BP` sozinho não distingue: a porta da biblioteca hospedada na parede também o ganha
    (`hospedar_abertura_na_parede`) — o que distingue a real é o símbolo de giro (`Swing Inside`) da gaiola.
    """
    if not (obj.get('IS_ENTRY_DOOR_BP') or obj.get('IS_WINDOW_BP')):
        return False
    from ..room_door_leaf import swing_of
    return swing_of(obj) is not None


def _eh_abertura_biblioteca(obj):
    """Raiz de porta/janela da biblioteca solta ou hospedada na parede: sem gaiola e sem montagem real."""
    if obj is None or obj.type != 'EMPTY':
        return False
    if _eh_porta_real(obj):
        return False                                  # gaiola com símbolo de giro: é abertura real
    plano = getattr(obj, 'btm_plane', None)
    if plano is None or getattr(plano, 'object_kind', '') != 'OPENING':
        return False
    if _tipo(obj) == '':
        return False
    real = getattr(obj, 'btm_opening_real', None)
    if real is not None and getattr(real, 'assembly', None) is not None:
        return False                                  # já sincronizada: valem as folhas da montagem real
    return True


def _raiz_abertura(obj):
    """Raiz da abertura da biblioteca dona de `obj`, ou None."""
    atual = obj
    while atual is not None:
        if _eh_abertura_biblioteca(atual):
            return atual
        atual = atual.parent
    return None


def _folhas(raiz):
    """{índice: malha da folha} da abertura da biblioteca (busca recursiva: depois da conversão a folha
    fica filha do pivô, não mais da raiz)."""
    folhas = {}
    for filho in raiz.children_recursive:
        if filho.type != 'MESH':
            continue
        papel, indice = _papel(filho.name)
        if papel == 'FOLHA' and indice is not None:
            folhas[indice] = filho
    return folhas


def _manter_mundo(obj, pai):
    """Torna `obj` filho de `pai` sem sair do lugar (como o `sync` faz com as ferragens)."""
    mundo = obj.matrix_world.copy()
    obj.parent = pai
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = mundo


def _converter_folha(raiz, folha, indice):
    """Vira a malha da folha numa folha de verdade (pivô + agregado LEAF); `False` quando já era uma."""
    if aggregate_leaf.is_leaf(folha) or 'btm_leaf_rest' in folha:
        return False
    tipo = _tipo(raiz)
    modelo = raiz.btm_opening_real.opening_model or ""
    if not modelo and tipo == 'WINDOW':               # como o `sync`: sem modelo, a janela é a de correr padrão
        modelo = window_core.SLIDING_WINDOW_MODELS[0]
    largura = float(raiz.get('btm_opening_w') or 0.0)
    limite = float(raiz.btm_opening_real.swing_limit)
    for filho in list(raiz.children_recursive):       # a maçaneta anda com a folha, não fica para trás
        papel, outro = _papel(filho.name)
        if papel == 'FERRAGEM_FOLHA' and outro == indice and filho.parent is raiz:
            _manter_mundo(filho, folha)
    if tipo == 'WINDOW':
        if window_core.is_sliding_window(modelo):
            leaf.make_leaf(folha, raiz, 'SLIDE',
                           slide_dir='POS_X' if indice % 2 == 0 else 'NEG_X',
                           travel=window_core.travel(largura, model=modelo))
        else:
            leaf.make_leaf(folha, raiz, 'SWING',
                           hinge='LEFT' if indice % 2 == 0 else 'RIGHT', swing_sign='OUT',
                           max_angle=limite)
    elif door_core.is_sliding(modelo):
        leaf.make_leaf(folha, raiz, 'SLIDE',
                       slide_dir='POS_X' if indice % 2 == 0 else 'NEG_X',
                       travel=door_core.door_travel(largura, model=modelo))
    else:                                             # de giro: a biblioteca não grava o lado (dobradiça à esquerda)
        leaf.make_leaf(folha, raiz, 'SWING', hinge='LEFT', swing_sign='OUT', max_angle=limite)
    folha.btm_aggregate.leaf_index = indice
    return True


def find_fronts(scene):
    """Frentes das aberturas da biblioteca já convertidas (o primeiro toque converte; a leitura não)."""
    frentes = []
    for obj in scene.objects:
        if _eh_abertura_biblioteca(obj):
            for folha in _folhas(obj).values():
                if aggregate_leaf.is_leaf(folha):
                    frentes.append(aggregate_leaf.AggregateLeafFront(folha))
    return frentes


def raiz_da_porta_biblioteca(obj):
    """Raiz da porta da biblioteca dona de `obj`, ou None (janela não é porta).

    Leitura pura (sem converter nada): é o que o menu e o inverter usam no `poll`.
    """
    raiz = _raiz_abertura(obj)
    if raiz is None or _tipo(raiz) != 'DOOR':
        return None
    return raiz


def fronts_for_object(obj, scene):
    """Frentes donas do objeto clicado: como `front_for_object`, mas o marco de uma porta/janela de
    várias folhas devolve uma frente por folha (106: qualquer parte da porta abre a porta — o marco é
    parte da porta, então um toque nele abre/fecha todas as folhas, não só uma)."""
    if obj is None:
        return []
    raiz = _raiz_abertura(obj)
    if raiz is None:
        return []
    folhas = _folhas(raiz)
    if not folhas:
        return []
    papel, _indice = _papel(obj.name)
    if papel == 'MARCO':
        frentes = []
        for indice in sorted(folhas):
            try:
                _converter_folha(raiz, folhas[indice], indice)
                frentes.append(aggregate_leaf.AggregateLeafFront(folhas[indice]))
            except Exception as exc:
                print(f"CAFFMob Draw: folha da biblioteca não convertida ({exc})")
        return frentes
    frente = front_for_object(obj, scene)
    return [frente] if frente is not None else []


def front_for_object(obj, scene):
    """Frente dona do objeto clicado: a folha da abertura da biblioteca (convertida no primeiro toque).

    A folha e as ferragens dela abrem a folha; o marco só abre quando há uma folha só (com duas ou mais, o
    marco não sabe qual folha abrir)."""
    if obj is None:
        return None
    raiz = _raiz_abertura(obj)
    if raiz is None:
        return None
    folhas = _folhas(raiz)
    if not folhas:
        return None
    papel, indice = _papel(obj.name)
    folha = None
    if papel in ('FOLHA', 'FERRAGEM_FOLHA'):
        folha = folhas.get(indice)
    elif papel == 'MARCO' and len(folhas) == 1:
        folha, indice = folhas[0], 0
    else:                                             # filho da folha (puxador solto, etc.): sobe até ela
        atual = obj.parent
        while atual is not None and atual is not raiz:
            papel_atual, indice_atual = _papel(atual.name)
            if papel_atual == 'FOLHA':
                folha, indice = folhas.get(indice_atual), indice_atual
                break
            atual = atual.parent
    if folha is None or indice is None:
        return None
    try:
        _converter_folha(raiz, folha, indice)
    except Exception as exc:
        print(f"CAFFMob Draw: folha da biblioteca não convertida ({exc})")
        return None
    return aggregate_leaf.AggregateLeafFront(folha)
