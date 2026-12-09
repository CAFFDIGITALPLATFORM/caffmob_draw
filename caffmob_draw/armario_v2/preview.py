"""Preview dividido da janela própria (feature 023, T005/T011; RF-02; feature 026).

Desenha no Image Editor da janela própria: elevação frontal (X × Z) e corte lateral (Y × Z), espelhando o mockup. As
peças saem de `build.pecas` — as mesmas que o Gerar cria —, então o preview mostra o armário de verdade: caixa,
divisórias, prateleiras, gavetas, portas, deslizantes e fundo, cada uma na cor do papel dela. Só o desenho usa
`gpu`/`blf` (import tardio, dentro das funções de render); o núcleo de cálculo é importável sem `bpy`.

O desenho ocupa só a largura visível da região: o painel lateral do Blender fica por cima à direita, e o corte lateral
era desenhado debaixo dele (achado A006 da auditoria). Cada peça desenhada entra em `hits`, que `selecao` usa para o
clique escolher a peça (A005).

As cores seguem o mockup de referência (paleta do Construtor de Armários CAFF MOB).
"""


import json

from ..data.i18n import tr
from ..data.units import formatar_mm

# Paleta do mockup (conforme mockup_construtor_armarios.html)
COR_BG = (0.925, 0.933, 0.949, 1.0)         # #eceef2
COR_SURFACE = (1.0, 1.0, 1.0, 1.0)          # #ffffff
COR_ACCENT = (0.145, 0.388, 0.922, 1.0)     # #2563eb
COR_WOOD_FILL = (0.847, 0.722, 0.573, 1.0)  # #d8b892
COR_WOOD_STROKE = (0.537, 0.400, 0.263, 1.0)  # #8a6642
COR_WOOD_DARK = (0.722, 0.569, 0.412, 1.0)  # #b89166
COR_FRONT_FILL = (0.906, 0.812, 0.663, 1.0)  # #e7cfa9
COR_BACK_FILL = (0.894, 0.835, 0.765, 1.0)  # #e4d5c3
COR_GRID_LINE = (0.878, 0.898, 0.929, 1.0)  # #e0e5ed
COR_TEXTO = (0.122, 0.149, 0.188, 1.0)      # #1f2630
COR_MUTED = (0.373, 0.420, 0.478, 1.0)      # #5f6b7a
COR_FERRAGEM = (0.612, 0.639, 0.686, 1.0)   # #9ca3af
COR_SELECAO = (0.984, 0.749, 0.141, 1.0)    # #fbbf24
COR_AVISO = (0.839, 0.161, 0.161, 1.0)      # #d62929 — cópia recusada na sincronização (sem espaço no vão)

# Tema do preview (o chrome nativo do Blender não é repintado por add-on; o mockup Light/Dark vale para a área
# desenhada, que é o preview). O Light é o padrão do pacote da Biblioteca e do mockup do construtor.
PALETAS = {
    'LIGHT': {},
    'DARK': {
        'COR_BG': (0.086, 0.086, 0.086, 1.0),          # #161616
        'COR_SURFACE': (0.122, 0.122, 0.122, 1.0),     # #1f1f1f
        'COR_ACCENT': (0.851, 0.467, 0.024, 1.0),      # #d97706
        'COR_WOOD_FILL': (0.478, 0.353, 0.227, 1.0),
        'COR_WOOD_STROKE': (0.788, 0.627, 0.416, 1.0),
        'COR_WOOD_DARK': (0.353, 0.255, 0.157, 1.0),
        'COR_FRONT_FILL': (0.541, 0.416, 0.282, 1.0),
        'COR_BACK_FILL': (0.290, 0.227, 0.165, 1.0),
        'COR_GRID_LINE': (0.200, 0.200, 0.200, 1.0),
        'COR_TEXTO': (0.961, 0.941, 0.910, 1.0),      # #f5f0e8
        'COR_MUTED': (0.659, 0.635, 0.620, 1.0),       # #a8a29e
        'COR_FERRAGEM': (0.400, 0.400, 0.400, 1.0),
        'COR_SELECAO': (0.984, 0.749, 0.141, 1.0),
        'COR_AVISO': (0.957, 0.361, 0.361, 1.0),
    },
}
PALETAS['LIGHT'] = {nome: globals()[nome] for nome in (
    'COR_BG', 'COR_SURFACE', 'COR_ACCENT', 'COR_WOOD_FILL', 'COR_WOOD_STROKE', 'COR_WOOD_DARK', 'COR_FRONT_FILL',
    'COR_BACK_FILL', 'COR_GRID_LINE', 'COR_TEXTO', 'COR_MUTED', 'COR_FERRAGEM', 'COR_SELECAO', 'COR_AVISO')}


def aplicar_tema(tema):
    """Troca os tokens do preview para LIGHT/DARK; devolve o tema aplicado."""
    escolhido = tema if tema in PALETAS else 'LIGHT'
    for nome, valor in PALETAS[escolhido].items():
        globals()[nome] = valor
    return escolhido

# Cor de cada papel de chapa no preview.
CORES = {
    'LATERAL': COR_WOOD_STROKE,
    'BASE_INF': COR_WOOD_STROKE,
    'BASE_SUP': COR_WOOD_STROKE,
    'DIVISORIA': COR_WOOD_DARK,
    'PRATELEIRA': COR_WOOD_FILL,
    'FUNDO': COR_BACK_FILL,
    'CONTRA_FRENTE': COR_WOOD_DARK,
    'PECA_TRAS': COR_WOOD_DARK,
    'FRENTE_GAVETA': COR_FRONT_FILL,
    'REGUA_FRONTAL': COR_FRONT_FILL,
    'SEPARADOR': COR_WOOD_FILL,
    'AFASTADOR': COR_WOOD_FILL,
    'PORTA': COR_FRONT_FILL,
    'FOLHA': COR_FRONT_FILL,
}

ESPACO_DA_GRADE = 100.0     # linha de grade a cada 100 mm, como no mockup
PAPEIS_PORTA = ('PORTA', 'FOLHA')

# Ordem de pintura: o fundo é a peça mais ao fundo do armário e precisa ser desenhado primeiro; portas e frentes de
# gaveta ficam por cima de tudo. Sem isso o FUNDO cobre a vista inteira (achado da sonda de 2026-11-25).
PRIORIDADE = {'FUNDO': 0, 'PECA_TRAS': 1, 'LATERAL': 2, 'BASE_INF': 2, 'BASE_SUP': 2, 'CONTRA_FRENTE': 3,
              'DIVISORIA': 4, 'PRATELEIRA': 4, 'SEPARADOR': 5, 'AFASTADOR': 5, 'FRENTE_GAVETA': 6,
              'REGUA_FRONTAL': 6, 'PORTA': 7, 'FOLHA': 7}


def _identidade(peca):
    """Identidade estável da peça do spec: divisão pelo uid, o resto por (papel, nome).

    As prateleiras chamam-se todas "Prateleira", então o nome não distingue uma da outra — o uid da divisão
    sim. As outras peças têm nome próprio no spec ("Lateral esquerda", "Frente da gaveta 1"), que o Gerar
    também usa para casar o ajuste (uid + papel + nome).
    """
    origem = peca.get('origem_uid') or ''
    if origem:
        return ('div', origem)
    return ('peca', peca.get('papel') or '', peca.get('nome') or '')


def identidades_do_snapshot(texto):
    """{identidades} das peças do spec guardado no instantâneo, ou conjunto vazio.

    É o spec da abertura da sessão: a peça sem objeto que já estava nele é trabalho antigo (a prateleira
    apagada fora do editor, antes de abrir), e a que não estava nele é trabalho novo desta sessão (a
    prateleira acabada de acrescentar, ainda sem Gerar). Sem instantâneo, ou com instantâneo inválido,
    devolve vazio — sem informação, o preview e a sincronização mantêm o comportamento de antes.
    """
    try:
        estado = json.loads(texto)
    except (TypeError, ValueError):
        return set()
    if not isinstance(estado, dict) or not isinstance(estado.get('spec'), dict):
        return set()
    try:
        from . import build, gavetas as gavetas_mod, internos as internos_mod, ops, vaos as vaos_mod

        spec = ops.spec_de_dados(estado['spec'])
        divisoes = [vaos_mod.Divisao(uid=item['uid'], eixo=item['eixo'], vao=item['vao'],
                                     posicao=item['posicao'], tipo=item['tipo'],
                                     espessura=float(item['espessura_mm']))
                    for item in ops._divisoes_do_snapshot(estado.get('divisoes'))]
        gavetas = [gavetas_mod.Gaveta(**item) for item in estado.get('gavetas') or ()]
        internos = [internos_mod.Interno(**item) for item in estado.get('internos') or ()]
        return {_identidade(peca) for peca in build.pecas(spec, divisoes, gavetas, internos)}
    except (TypeError, ValueError, KeyError, AttributeError):
        return set()


def estado_da_raiz(raiz, identidades_abertura=None):
    """(spec, peças) do armário da raiz; `(None, [])` sem raiz ou sem o grupo do armário.

    As peças saem do spec, mas a caixa desenhada é a da cena (`_aplicar_estado_da_cena`): a prateleira movida na
    viewport aparece movida aqui, e a cópia feita fora aparece como peça a mais — o preview era puramente
    paramétrico e não mostrava nenhuma das duas (046). A peça do spec sem objeto na cena só é desenhada quando
    é trabalho novo desta sessão (não está em `identidades_abertura`, o spec da abertura) ou quando o armário
    nunca foi gerado; a que já estava no spec da abertura sem objeto é fantasma — apagada fora do editor antes
    de abrir — e não aparece (097). Sem `identidades_abertura` (sem sessão), desenha tudo, como antes.
    """
    if raiz is None or getattr(raiz, 'btm_armario', None) is None:
        return None, []
    from . import build
    from . import ops

    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    pecas = build.pecas(spec, ops.divisoes_do_armario(armario), ops.gavetas_do_armario(armario),
                        ops.internos_do_armario(armario))
    return spec, _aplicar_estado_da_cena(raiz, pecas, identidades_abertura)


def _posicao_legivel(obj):
    """O deslocamento do objeto serve para transpor a caixa do spec? Peça rodada não tem caixa alinhada."""
    if obj.type != 'MESH' or obj.data is None:
        return False
    rotacao = obj.rotation_euler
    return abs(rotacao.x) <= 1e-6 and abs(rotacao.y) <= 1e-6 and abs(rotacao.z) <= 1e-6


def _transpor_caixa(box, obj):
    """Caixa do spec na posição real do objeto (location + espelho do scale), em mm; None sem leitura.

    A malha é a caixa do spec **na hora da geração**: se a largura mudou sem Gerar, a malha está velha e a caixa
    dela mostraria a medida antiga. O deslocamento é a `location` (a chapa nasce com ela em zero e o Gerar só
    soma o ajuste), então transpõe-se a caixa atual do spec — a medida nova aparece e o movimento também.
    """
    if not _posicao_legivel(obj):
        return None
    (x0, y0, z0), (x1, y1, z1) = box
    loc, esc = obj.location, obj.scale
    return ((loc.x * 1000.0 + min(esc.x * x0, esc.x * x1), loc.y * 1000.0 + min(esc.y * y0, esc.y * y1),
             loc.z * 1000.0 + min(esc.z * z0, esc.z * z1)),
            (loc.x * 1000.0 + max(esc.x * x0, esc.x * x1), loc.y * 1000.0 + max(esc.y * y0, esc.y * y1),
             loc.z * 1000.0 + max(esc.z * z0, esc.z * z1)))


def _transpor_vertices(vertices, obj):
    """Vértices do spec na posição real do objeto (location + escala), em mm; None sem leitura."""
    if not _posicao_legivel(obj) or not vertices:
        return None
    loc, esc = obj.location, obj.scale
    return [(loc.x * 1000.0 + esc.x * float(v[0]), loc.y * 1000.0 + esc.y * float(v[1]),
             loc.z * 1000.0 + esc.z * float(v[2])) for v in vertices]


def _transpor_peca(peca, obj):
    """Peça com a caixa e os vértices na posição real do objeto; a peça original sem leitura.

    A caixa e os vértices andam juntos: sem isso a planta do L desenharia o prisma na posição do
    spec enquanto a caixa dele já estava na posição da cena.
    """
    caixa = _transpor_caixa(peca['box'], obj)
    if caixa is None:
        return peca
    novo = dict(peca, box=caixa)
    if peca.get('vertices'):
        vertices = _transpor_vertices(peca['vertices'], obj)
        if vertices is not None:
            novo['vertices'] = vertices
    return novo


def _caixa_da_cena(obj):
    """Box em mm da peça onde ela está na cena (bound_box + location/escala), ou None.

    Só serve para o órfão, que não tem peça no spec para transpor: a caixa dele é a malha que existe. Peça
    rodada não tem caixa alinhada aos eixos e volta None.
    """
    if not _posicao_legivel(obj):
        return None
    try:
        cantos = obj.bound_box
    except (AttributeError, ReferenceError):
        return None
    loc, esc = obj.location, obj.scale
    xs = [(loc.x + esc.x * cx) * 1000.0 for cx, _cy, _cz in cantos]
    ys = [(loc.y + esc.y * cy) * 1000.0 for _cx, cy, _cz in cantos]
    zs = [(loc.z + esc.z * cz) * 1000.0 for _cx, _cy, cz in cantos]
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def _chapas_da_cena(raiz):
    """({origem_uid: [objetos]}, {uid estrutural: [objetos]}) das chapas simples da cena.

    Só entram as chapas de verdade (`btm_armario_parte`, sem ferragem, com posição legível): são elas que o Gerar
    recria do spec e que o usuário move/duplica na viewport. A cópia feita fora herda `origem` e `uid` da
    original — por isso o valor é a lista, não um objeto só.
    """
    por_origem, por_uid = {}, {}
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None or filho.type != 'MESH':
            continue
        if (parte.ferragem or '') not in ('', 'NENHUMA'):
            continue
        if not _posicao_legivel(filho):
            continue
        if getattr(parte, 'origem', ''):
            por_origem.setdefault(parte.origem, []).append(filho)
        if getattr(parte, 'uid', ''):
            por_uid.setdefault(parte.uid, []).append(filho)
    return por_origem, por_uid


def correspondencias_da_cena(raiz, pecas):
    """([(peça, principal, extras)], [órfãos]) ligando as peças do spec aos objetos da cena.

    A principal é o objeto com o nome da peça (a cópia feita fora ganha sufixo `.001`); os extras são as cópias
    do mesmo `origem_uid`/`uid`. O órfão é a chapa da cena sem peça no spec (a cópia cuja divisão sumiu). A
    sincronização (`window.sincronizar`) usa a mesma correspondência para adotar o movimento e a duplicata — um
    só critério nos dois lugares.
    """
    por_origem, por_uid = _chapas_da_cena(raiz)
    pares = []
    usados = set()
    for indice, peca in enumerate(pecas):
        if (peca.get('ferragem') or '') not in ('', 'NENHUMA'):
            pares.append((peca, None, []))
            continue
        origem = peca.get('origem_uid') or ''
        candidatos = list(por_origem.get(origem, ())) if origem else []
        if not candidatos:
            esperado = f"{raiz.name}/{(peca.get('ferragem') or peca['papel'])}/{indice}"
            candidatos = list(por_uid.get(esperado, ()))
        if not candidatos and not origem:
            # A peça sem origem casa pelo uid estrutural, que é posicional: ao acrescentar uma divisão, o
            # índice das peças seguintes muda e o uid gravado na cena (da geração anterior) já não casa — a
            # porta parecia apagada e a sincronização a marcava removida (097). O nome é único entre as
            # peças sem origem, então casa por (papel, nome) entre os objetos ainda não usados.
            for objetos in por_uid.values():
                for obj in objetos:
                    parte = getattr(obj, 'btm_armario_parte', None)
                    if (parte is not None and parte.papel == peca['papel'] and obj.name == peca['nome']
                            and obj.name not in usados):
                        candidatos.append(obj)
        if not candidatos:
            pares.append((peca, None, []))
            continue
        # A principal é a peça que o Gerar batizou: nome exato do spec, ou o nome mais curto quando nenhum
        # casa — a cópia ganha sempre nome mais longo (o Blender acrescenta sufixo, ou o usuário renomeia).
        # Ordenar só por nome invertia principal e cópia quando a cópia renomeada vinha antes, e a
        # sincronização gravava o deslocamento da cópia como ajuste da original (com o nome dela).
        candidatos.sort(key=lambda obj: (len(obj.name), obj.name))
        principal = next((obj for obj in candidatos if obj.name == peca['nome']), candidatos[0])
        extras = [obj for obj in candidatos if obj.name != principal.name]
        usados.add(principal.name)
        usados.update(obj.name for obj in extras)
        pares.append((peca, principal, extras))
    orfaos = []
    for mapa in (por_origem, por_uid):
        for objetos in mapa.values():
            for obj in objetos:
                if obj.name not in usados:
                    usados.add(obj.name)
                    orfaos.append(obj)
    return pares, orfaos


def _removida(raiz, peca, indice):
    """A peça foi apagada em lote (`ajuste.removida`): o Gerar não a recria e o preview não a desenha (047).

    O ajuste casa por uid estrutural + papel, o mesmo critério posicional de `build.gerar` (`raiz/PAPEL/índice`):
    o nome não entra porque o ajuste guarda o nome do objeto na cena ("Prateleira.001") e a peça do spec se chama
    "Prateleira" — é o que fazia o filtro não casar. Sem o filtro, a peça apagada continuava desenhada e clicável
    no preview mesmo depois do Gerar — que, certo, não a recriava. A peça apagada fora do editor também some daqui:
    a sincronização adota a remoção (a divisão sai do spec, ou o ajuste é criado) antes do próximo desenho.
    """
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return False
    uid = f"{raiz.name}/{(peca.get('ferragem') or peca['papel'])}/{indice}"
    for ajuste in armario.ajustes:
        if ajuste.uid == uid and ajuste.papel == peca['papel']:
            return bool(ajuste.removida)
    return False


def _e_fantasma(raiz, peca, identidades_abertura):
    """A peça do spec sem objeto é fantasma: armário gerado, com identidades da abertura, nela (097).

    A ferragem nunca é fantasma: ela não entra no mapa de chapas (`_chapas_da_cena` só vê chapa simples),
    então nunca tem principal — é desenhada do spec por desenho, e escondê-la apagaria as dobradiças do
    preview. A base também nunca é fantasma: ela é mandada por `base_tipo` (`validar.PAPEIS_BASE`) —
    sem o objeto, o Gerar seguinte a recria, e escondê-la deixava o armário sem rodapé no preview
    enquanto a validação o acusava (o estado do vídeo). Sem `identidades_abertura` (sem sessão), nada
    é fantasma — o comportamento é o de antes.
    """
    if (peca.get('ferragem') or '') not in ('', 'NENHUMA'):
        return False
    from . import validar as validar_mod
    if peca.get('papel') in validar_mod.PAPEIS_BASE:
        return False
    if identidades_abertura is None:
        return False
    if not bool(getattr(getattr(raiz, 'btm_armario', None), 'gerado', False)):
        return False
    return _identidade(peca) in identidades_abertura


def _aplicar_estado_da_cena(raiz, pecas, identidades_abertura=None):
    """Peças do spec com a caixa real da cena, mais as cópias e os órfãos feitos fora do editor.

    Sem isso o preview era só o spec: a prateleira arrastada na viewport continuava desenhada no lugar antigo e
    a duplicata nem aparecia — e o Gerar seguinte apagava as duas mudanças. A principal transpõe a caixa atual
    do spec para a posição do objeto (a malha velha não serve: a medida nova do spec tem de aparecer); cada extra
    vira uma peça a mais com o nome do objeto (`extra_cena`); o órfão entra com o papel e a espessura gravados
    na peça. Ferragem e peça rodada ficam no box do spec. A peça sem objeto só entra quando é trabalho novo
    desta sessão (fora de `identidades_abertura`) ou o armário nunca foi gerado: a que já estava no spec da
    abertura sem objeto é fantasma e fica de fora (097) — sem isso o editor desenhava prateleiras que não
    existem na cena nem no outliner.
    """
    pares, orfaos = correspondencias_da_cena(raiz, pecas)
    saida = []
    for indice, (peca, principal, extras) in enumerate(pares):
        if _removida(raiz, peca, indice):
            continue
        if principal is None:
            if _e_fantasma(raiz, peca, identidades_abertura):
                continue
            saida.append(peca)
            continue
        caixa = _transpor_peca(peca, principal)
        saida.append(caixa)
        for extra in extras:
            caixa_extra = _transpor_peca(peca, extra)
            if caixa_extra is peca:
                continue
            saida.append(dict(caixa_extra, nome=extra.name, extra_cena=True))
    for obj in orfaos:
        caixa = _caixa_da_cena(obj)
        if caixa is None:
            continue
        parte = obj.btm_armario_parte
        saida.append({'papel': parte.papel or '', 'componente': parte.componente or 'ESP', 'nome': obj.name,
                      'box': caixa, 'espessura': float(getattr(parte, 'espessura_mm', 0.0) or 0.0),
                      'veio': parte.veio or 'NONE', 'fitas': (False, False, False, False),
                      'material': 'CHAPA', 'movel': False, 'curso': 0.0, 'eixo': parte.eixo or 'Y',
                      'origem_uid': getattr(parte, 'origem', '') or '', 'extra_cena': True})
    return saida


def marcar_descartadas(pecas, nomes):
    """Marca as cópias recusadas na sincronização (`descartada_no_gerar`).

    `nomes` são os objetos que a sincronização recusou por falta de espaço no vão: a cópia continua na cena
    e no preview, mas o Gerar seguinte não tem onde recriá-la. O desenho pinta a peça de aviso para o usuário
    ver ANTES do Gerar — sem isso ela sumia em silêncio. Devolve a mesma lista, com as peças marcadas.
    """
    recusadas = set(nomes or ())
    if not recusadas:
        return pecas
    for peca in pecas:
        if peca.get('extra_cena') and peca.get('nome') in recusadas:
            peca['descartada_no_gerar'] = True
    return pecas


def profundidade_da_planta(spec):
    """Altura da vista de planta (mm): o total da segunda parede no L/côncavo, o braço no resto.

    A planta do retângulo é largura × profundidade; a do L é largura × profundidade — o total P já
    é a extensão em Y do footprint (`pontos_l`: y −A..P−A), e `right_width_mm` é a largura da
    segunda perna em X, não uma extensão em Y: usar `max(P, right_width_mm)` no L deixava a régua
    em 950 mm com a profundidade real em 607,56 mm (o preset `canto_l_dir_950`, nunca
    re-proporcionado). No CONCAVO o `max()` continua: lá a segunda perna é de verdade e pode
    passar de P (`carcassa_concavo`).
    """
    canto = str(getattr(spec, 'corner_kind', 'NONE') or 'NONE').upper()
    if canto == 'CONCAVO':
        return max(float(spec.profundidade), float(getattr(spec, 'right_width_mm', 0.0) or 0.0))
    return float(spec.profundidade)


def tem_estrutura(spec):
    """Há alguma chapa da caixa ligada (o preview mostra o empty state quando não há)."""
    return bool(spec is not None and (spec.lateral_esq_ativa or spec.lateral_dir_ativa or spec.base_inf_ativa
                                      or spec.base_sup_ativa or spec.fundo_ativo))


def _retangulo(shader, x0, y0, x1, y1, cor):
    """Retângulo preenchido (a ordem dos cantos fecha o TRI_FAN)."""
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    batch = batch_for_shader(shader, 'TRI_FAN', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _recortar_retangulo(px0, py0, px1, py1, caixa):
    """(px0, py0, px1, py1) da interseção com a caixa da vista, ou None quando nada fica dentro.

    A peça fora da moldura (o rodapé abaixo de z=0 na frontal) não desenha fora nem entra no
    clique — sem isto a faixa do rodapé aparecia abaixo da frontal, fora da moldura.
    """
    x0, y0, largura, altura = caixa
    rx0, ry0 = max(px0, x0), max(py0, y0)
    rx1, ry1 = min(px1, x0 + largura), min(py1, y0 + altura)
    if rx1 - rx0 <= 0.0 or ry1 - ry0 <= 0.0:
        return None
    return (rx0, ry0, rx1, ry1)


def _recortar_poligono(pontos, caixa):
    """Polígono recortado à caixa da vista (Sutherland–Hodgman): nada sai da moldura."""
    x0, y0, largura, altura = caixa
    x1, y1 = x0 + largura, y0 + altura

    def _cortar(entrada, dentro, intersecao):
        if not entrada:
            return []
        saida = []
        anterior = entrada[-1]
        anterior_dentro = dentro(anterior)
        for atual in entrada:
            atual_dentro = dentro(atual)
            if atual_dentro:
                if not anterior_dentro:
                    saida.append(intersecao(anterior, atual))
                saida.append(atual)
            elif anterior_dentro:
                saida.append(intersecao(anterior, atual))
            anterior, anterior_dentro = atual, atual_dentro
        return saida

    saida = list(pontos)
    saida = _cortar(saida, lambda p: p[0] >= x0,
                    lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0])))
    saida = _cortar(saida, lambda p: p[0] <= x1,
                    lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0])))
    saida = _cortar(saida, lambda p: p[1] >= y0,
                    lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0))
    saida = _cortar(saida, lambda p: p[1] <= y1,
                    lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1))
    return saida


def _contorno(shader, x0, y0, x1, y1, cor):
    """Contorno de um retângulo."""
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _anel_inferior(vertices):
    """Anel inferior do prisma (primeira metade dos vértices): o polígono da planta, em mm."""
    n = len(vertices) // 2
    return list(vertices[:n]) if n >= 3 else []


def _area_com_sinal(pontos):
    """Área com sinal do polígono (positiva = anti-horário)."""
    total = 0.0
    for (x0, y0), (x1, y1) in zip(pontos, pontos[1:] + pontos[:1]):
        total += x0 * y1 - x1 * y0
    return total / 2.0


def _ponto_dentro_triangulo(ponto, triangulo):
    """Ponto estritamente dentro do triângulo anti-horário (na borda não conta)."""
    (px, py) = ponto
    (ax, ay), (bx, by), (cx, cy) = triangulo

    def _cruz(x0, y0, x1, y1, x2, y2):
        return (x0 - x2) * (y1 - y2) - (x1 - x2) * (y0 - y2)

    d0 = _cruz(px, py, ax, ay, bx, by)
    d1 = _cruz(px, py, bx, by, cx, cy)
    d2 = _cruz(px, py, cx, cy, ax, ay)
    return d0 > 0.0 and d1 > 0.0 and d2 > 0.0


def _triangular(pontos):
    """[triângulo] do polígono por recorte de orelhas (ear clipping): exato no côncavo.

    O leque TRI_FAN a partir do vértice 0 só é exato no convexo: no L côncavo ele cruza o vão
    morto e desenha a diagonal fantasma (o comentário antigo, "exato para o L", era falso). O
    recorte de orelhas corta um vértice convexo por vez, só quando nenhum outro vértice cai
    dentro da orelha — e a soma das áreas dos triângulos é a área do polígono. Anel degenerado
    (sem orelha) devolve o que cortou: desenhar nada é mais honesto que inventar triângulo.
    """
    anel = [(float(x), float(y)) for x, y in pontos]
    while len(anel) > 1 and anel[0] == anel[-1]:
        anel.pop()
    unicos = []
    for ponto in anel:
        if not unicos or ponto != unicos[-1]:
            unicos.append(ponto)
    anel = unicos
    if len(anel) < 3:
        return []
    if _area_com_sinal(anel) < 0.0:
        anel = list(reversed(anel))
    restantes = list(anel)
    triangulos = []
    while len(restantes) > 3:
        cortou = False
        for indice in range(len(restantes)):
            anterior = restantes[indice - 1]
            atual = restantes[indice]
            proximo = restantes[(indice + 1) % len(restantes)]
            cruz = ((atual[0] - anterior[0]) * (proximo[1] - atual[1])
                    - (atual[1] - anterior[1]) * (proximo[0] - atual[0]))
            if cruz <= 0.0:
                continue
            orelha = (anterior, atual, proximo)
            if any(_ponto_dentro_triangulo(p, orelha) for p in restantes
                   if p not in orelha):
                continue
            triangulos.append(orelha)
            del restantes[indice]
            cortou = True
            break
        if not cortou:
            return triangulos
    triangulos.append(tuple(restantes))
    return triangulos


def _poligono(shader, pontos, cor):
    """Polígono preenchido por recorte de orelhas: exato no côncavo (o L não desenha o vão morto)."""
    from gpu_extras.batch import batch_for_shader  # type: ignore

    triangulos = _triangular(pontos)
    if not triangulos:
        return
    coords = [vertice for triangulo in triangulos for vertice in triangulo]
    batch = batch_for_shader(shader, 'TRIS', {"pos": coords})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _contorno_poligono(shader, pontos, cor):
    """Contorno de um polígono (fechado)."""
    from gpu_extras.batch import batch_for_shader  # type: ignore

    batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": list(pontos) + [pontos[0]]})
    shader.uniform_float("color", cor)
    batch.draw(shader)


def _grade(shader, x0, y0, largura, altura, passo):
    """Grade de 100 mm por trás das peças, num lote só (um `draw` por vista)."""
    from gpu_extras.batch import batch_for_shader  # type: ignore

    coords = []
    x = passo
    while x < largura:
        coords.extend([(x0 + x, y0), (x0 + x, y0 + altura)])
        x += passo
    y = passo
    while y < altura:
        coords.extend([(x0, y0 + y), (x0 + largura, y0 + y)])
        y += passo
    if not coords:
        return
    batch = batch_for_shader(shader, 'LINES', {"pos": coords})
    shader.uniform_float("color", COR_GRID_LINE)
    batch.draw(shader)


def _cor_do_papel(papel):
    """Cor do papel lida dos tokens atuais (o tema Light/Dark troca os globais em `aplicar_tema`)."""
    return {
        'LATERAL': COR_WOOD_STROKE, 'BASE_INF': COR_WOOD_STROKE, 'BASE_SUP': COR_WOOD_STROKE,
        'DIVISORIA': COR_WOOD_DARK, 'PRATELEIRA': COR_WOOD_FILL, 'FUNDO': COR_BACK_FILL,
        'CONTRA_FRENTE': COR_WOOD_DARK, 'PECA_TRAS': COR_WOOD_DARK, 'FRENTE_GAVETA': COR_FRONT_FILL,
        'REGUA_FRONTAL': COR_FRONT_FILL, 'SEPARADOR': COR_WOOD_FILL, 'AFASTADOR': COR_WOOD_FILL,
        'PORTA': COR_FRONT_FILL, 'FOLHA': COR_FRONT_FILL,
    }.get(papel, COR_WOOD_FILL)


def entra_no_clique(peca, vista):
    """A peca entra na escolha do clique nesta vista?

    O FUNDO cobre a vista inteira: na frontal ele nao pode ser escolhido, senao todo clique dentro do armario caia
    nele. Continua desenhado e passa a ser escolhido nos cortes laterais e na planta, que e onde a peca aparece.
    """
    return not (peca.get('papel') == 'FUNDO' and vista == 'FRONTAL')


def _vista(shader, pecas, caixa, eixo, deslocamento, escala, vista, chaves=(), eixo_vertical='z',
           deslocamento_vertical=0.0, espelhar=False, wireframe=False):
    """Fundo, grade e peças de uma vista; devolve os retângulos desenhados (para o clique escolher a peça).

    `eixo` é a horizontal da vista ('x' na frontal e na planta, 'y' nos cortes) e `eixo_vertical` a vertical
    ('z' em todas menos a planta, que desenha a profundidade). `espelhar` rebate a vista no eixo horizontal,
    para o corte esquerdo. Com `wireframe`, só os contornos (sem preenchimento) — o modo Arestas do editor.
    """
    x0, y0, largura, altura = caixa
    _retangulo(shader, x0, y0, x0 + largura, y0 + altura, COR_SURFACE)
    _grade(shader, x0, y0, largura, altura, ESPACO_DA_GRADE * escala)
    hits = []
    selecionados = []
    for peca in pecas:
        (ax0, ay0, az0), (ax1, ay1, az1) = peca['box']
        inicio, fim = (ax0 + deslocamento, ax1 + deslocamento) if eixo == 'x' else (ay0 + deslocamento,
                                                                                 ay1 + deslocamento)
        vertice0, vertice1 = ((az0, az1) if eixo_vertical == 'z'
                              else (ay0 + deslocamento_vertical, ay1 + deslocamento_vertical))
        if fim - inicio <= 0.0 or vertice1 - vertice0 <= 0.0:
            continue
        cor = COR_FERRAGEM if peca.get('ferragem') else _cor_do_papel(peca['papel'])
        px0, py0 = x0 + inicio * escala, y0 + vertice0 * escala
        px1, py1 = x0 + fim * escala, y0 + vertice1 * escala
        if espelhar:
            px0, px1 = x0 + largura - (px1 - x0), x0 + largura - (px0 - x0)
        # Planta: a peça prismática (base em L, porta diagonal/curva) desenha o polígono do anel
        # inferior, não o retângulo da caixa envolvente — a caixa desenharia um retângulo no lugar
        # do L (a mesma enganação da galeria antiga). O clique usa a caixa envolvente.
        poligono = None
        if vista == 'PLANTA' and peca.get('vertices'):
            anel = _anel_inferior(peca['vertices'])
            if len(anel) >= 3:
                poligono = [(x0 + (float(v[0]) + deslocamento) * escala,
                             y0 + (float(v[1]) + deslocamento_vertical) * escala) for v in anel]
                if espelhar:
                    poligono = [(x0 + largura - (px - x0), py) for px, py in poligono]
        # Recorte à moldura da vista: a peça fora (rodapé abaixo de z=0 na frontal) não desenha
        # fora da moldura nem entra no clique — o retângulo e o polígono são cortados à caixa, e a
        # peça que some inteira é pulada (sem desenho, sem contorno e sem hit).
        if poligono is not None:
            poligono = _recortar_poligono(poligono, (x0, y0, largura, altura))
            if len(poligono) < 3:
                continue
            if not wireframe:
                _poligono(shader, poligono, cor)
            _contorno_poligono(shader, poligono, COR_WOOD_STROKE)
            px0 = min(p[0] for p in poligono)
            py0 = min(p[1] for p in poligono)
            px1 = max(p[0] for p in poligono)
            py1 = max(p[1] for p in poligono)
        else:
            recorte = _recortar_retangulo(px0, py0, px1, py1, (x0, y0, largura, altura))
            if recorte is None:
                continue
            px0, py0, px1, py1 = recorte
            if not wireframe:
                _retangulo(shader, px0, py0, px1, py1, cor)
            _contorno(shader, px0, py0, px1, py1, COR_WOOD_STROKE)
        # A chave é a origem da peça quando há (bug 043): duas prateleiras têm o mesmo nome e o contorno marcava
        # as duas quando só uma estava escolhida.
        escolhida = (peca.get('origem_uid') or peca['nome'], vista) in chaves
        if peca.get('descartada_no_gerar'):
            # Cópia recusada na sincronização: contorno de aviso e rótulo, para o usuário ver antes do Gerar.
            if poligono is not None:
                _contorno_poligono(shader, poligono, COR_AVISO)
            else:
                _contorno(shader, px0, py0, px1, py1, COR_AVISO)
            _rotulo(tr('sem espaço'), px0, py1 + 4.0, COR_AVISO, 10)
        if escolhida:
            selecionados.append(('poli', poligono) if poligono is not None
                                else ('rect', (px0, py0, px1, py1)))
        if entra_no_clique(peca, vista):
            hits.append({'nome': peca['nome'], 'papel': peca['papel'],
                         'ferragem': bool(peca.get('ferragem')), 'vista': vista,
                         'componente': peca.get('componente', ''), 'rect': (px0, py0, px1, py1),
                         # A `origem_uid` da divisão que gerou a peça (bug 043): duas prateleiras têm o mesmo nome
                         # no preview e só a origem distingue a clicada da outra.
                         'origem_uid': peca.get('origem_uid', '')})
    # O contorno da seleção é uma segunda passada: desenhado junto da peça, ele era coberto pelas peças
    # seguintes (porta sobre prateleira), e o usuário via só a raiz selecionada.
    for tipo, geometria in selecionados:
        if tipo == 'poli':
            _contorno_poligono(shader, geometria, COR_SELECAO)
        else:
            _contorno(shader, *geometria, COR_SELECAO)
    _contorno(shader, x0, y0, x0 + largura, y0 + altura, COR_ACCENT)
    return hits


def _linha(shader, x0, y0, x1, y1, cor):
    """Segmento de reta em pixels da regiao (mesmo shader do resto do preview)."""
    from gpu_extras.batch import batch_for_shader  # type: ignore

    shader.bind()
    shader.uniform_float('color', cor)
    batch_for_shader(shader, 'LINE_STRIP', {'pos': [(x0, y0), (x1, y1)]}).draw(shader)


def _cota(shader, x, y, comprimento, valor, horizontal=True, texto=None):
    """Linha de cota com as duas pontas e o valor em milimetros, fora do desenho (regua do mockup).

    `texto` troca o valor ("A: 450 mm"): o prefixo liga a régua à medida, sem rótulo solto.
    Devolve o retângulo clicável da régua.
    """
    traco = 5.0
    texto = texto if texto is not None else f"{formatar_mm(valor)} mm"
    if horizontal:
        linha_y = y + 16.0
        _linha(shader, x, linha_y, x + comprimento, linha_y, COR_MUTED)
        _linha(shader, x, linha_y - traco, x, linha_y + traco, COR_MUTED)
        _linha(shader, x + comprimento, linha_y - traco, x + comprimento, linha_y + traco, COR_MUTED)
        _rotulo(texto, x + max(0.0, comprimento / 2.0 - 18.0), linha_y + 3.0, COR_MUTED, 10)
        return (x, linha_y - 12.0, x + comprimento, linha_y + 16.0)
    else:
        linha_x = x + 16.0
        _linha(shader, linha_x, y, linha_x, y + comprimento, COR_MUTED)
        _linha(shader, linha_x - traco, y, linha_x + traco, y, COR_MUTED)
        _linha(shader, linha_x - traco, y + comprimento, linha_x + traco, y + comprimento, COR_MUTED)
        _rotulo(texto, linha_x + 6.0, y + comprimento / 2.0, COR_MUTED, 10)
        return (linha_x - 8.0, y, linha_x + 46.0, y + comprimento)


def _rotulo(texto, x, y, cor, tamanho=12):
    """Texto de 2D na posição pedida."""
    import blf  # type: ignore

    blf.size(0, tamanho)                 # blf.size(fontid, size) — sem argumento dpi (5.2)
    blf.position(0, x, y, 0.0)
    blf.color(0, *cor[:3], 1.0)
    blf.draw(0, texto)


VISTAS_DO_PREVIEW = ('FRONTAL', 'PLANTA', 'DIREITA', 'ESQUERDA')
ROTULOS_DE_VISTA = {'FRONTAL': 'Frontal', 'PLANTA': 'Planta baixa', 'DIREITA': 'Corte direito',
                    'ESQUERDA': 'Corte esquerdo'}


def vistas_da_sessao(sessao):
    """Vistas a desenhar: as da sessão (frontal obrigatória) ou só a frontal (RN-13).

    O armário em L mostra a planta sempre: é o diagrama do editor de L — sem ela o usuário não vê
    o L que está editando.
    """
    if sessao is None:
        return ('FRONTAL',)
    from . import interacao

    vistas = interacao.vistas_ativas(sessao)
    if 'PLANTA' not in vistas:
        try:
            raiz = getattr(sessao, 'armario_root', None)
            armario = getattr(raiz, 'btm_armario', None) if raiz is not None else None
            if armario is not None and str(getattr(armario, 'corner_kind', 'NONE') or 'NONE') == 'L':
                vistas = vistas + ('PLANTA',)
        except ReferenceError:
            pass
    return vistas


def desenhar_preview(region, raiz, area=None, sessao=None):
    """Desenha N vistas em grade — frontal fixa, planta e cortes opcionais — na região WINDOW da área."""
    if region is None or region.width <= 0 or region.height <= 0:
        return
    try:
        import gpu  # type: ignore
    except ImportError:
        return
    spec, pecas = estado_da_raiz(raiz, getattr(sessao, 'identidades_abertura', None))
    if spec is None:
        return
    eh_l = str(getattr(spec, 'corner_kind', 'NONE') or 'NONE') == 'L'

    tema = aplicar_tema(getattr(sessao, 'tema', 'LIGHT'))
    if sessao is not None:
        sessao.tema = tema
    if sessao is not None:
        # A cópia recusada por falta de espaço é marcada antes de desenhar: sem isso ela sumia no Gerar
        # sem o usuário saber que a sincronização a tinha recusado.
        marcar_descartadas(pecas, getattr(sessao, 'duplicatas_descartadas', ()) or ())
    if sessao is not None and not sessao.mostrar_portas:
        pecas = [p for p in pecas if p['papel'] not in PAPEIS_PORTA]
    if sessao is not None and getattr(sessao, 'apenas_laterais', False):
        pecas = [p for p in pecas if p['papel'] == 'LATERAL']
    pecas = sorted(pecas, key=lambda p: PRIORIDADE.get(p['papel'], 9))

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    largura_area, altura_area = float(region.width), float(region.height)
    if area is not None:
        from ..canvas2d import window as canvas_window
        largura_area = canvas_window.visible_width(area, region)

    # Fundo do viewport, como o `.viewport-frame` do mockup.
    _retangulo(shader, 0.0, 0.0, float(region.width), float(region.height), COR_BG)

    from . import interacao
    from . import cantos as cantos_mod

    vistas = vistas_da_sessao(sessao)
    caixas = interacao.layout_em_grade(len(vistas), largura_area, altura_area)
    if len(caixas) != len(vistas):
        return
    selecionados = getattr(sessao, 'selecionados', ()) or ()
    chaves = {(item.get('origem_uid') or item.get('nome'), item.get('vista')) for item in selecionados}
    if not chaves:
        unico = getattr(sessao, 'selecionado', None)
        chaves = {(unico.get('origem_uid') or unico.get('nome'), unico.get('vista'))} if unico else set()

    hits = []
    rects = []
    escalas = {}
    cotas = []
    # Réguas a desenhar depois de todas as vistas (ver o fim do laço): a régua ALTURA da frontal
    # era coberta pelo preenchimento opaco da planta — que desenha depois da frontal — e o valor
    # ("720 mm") sumia (C1). (campo, x, y, comprimento, valor, horizontal, texto).
    regras = []
    # Encaixe de cada vista na celula; com mais de uma vista aberta vale a MENOR escala, para frontal e lateral
    # ficarem na mesma proporcao (modo dividido, spec 8.2).
    encaixes = []
    for vista, caixa in zip(vistas, caixas):
        eixo = 'y' if vista in ('DIREITA', 'ESQUERDA') else 'x'
        largura_vista = spec.profundidade if eixo == 'y' else spec.largura
        altura_vista = profundidade_da_planta(spec) if vista == 'PLANTA' else spec.altura
        encaixes.append(min(caixa[2] / max(1.0, largura_vista), caixa[3] / max(1.0, altura_vista)))
    comum = interacao.escala_compartilhada(encaixes)
    for indice, (vista, caixa) in enumerate(zip(vistas, caixas)):
        eixo = 'y' if vista in ('DIREITA', 'ESQUERDA') else 'x'
        largura_vista = spec.profundidade if eixo == 'y' else spec.largura
        altura_vista = profundidade_da_planta(spec) if vista == 'PLANTA' else spec.altura
        zoom = interacao.zoom_da_vista(sessao, vista) if sessao is not None else 1.0
        escala = (comum if len(vistas) > 1 else encaixes[indice]) * zoom
        largura_desenho, altura_desenho = largura_vista * escala, altura_vista * escala
        pan = interacao.pan_da_vista(sessao, vista) if sessao is not None else (0.0, 0.0)
        ox = caixa[0] + (caixa[2] - largura_desenho) / 2.0 + pan[0]
        oy = caixa[1] + (caixa[3] - altura_desenho) / 2.0 + pan[1]
        deslocamento = spec.profundidade if eixo == 'y' else spec.largura / 2.0
        # A planta do L sobe A (não P): as peças do L vivem em y −A..P−A e a altura da vista é P.
        deslocamento_vertical = 0.0
        if vista == 'PLANTA':
            deslocamento_vertical = cantos_mod.medida_a(spec) if eh_l else spec.profundidade
        hits += _vista(shader, pecas, (ox, oy, largura_desenho, altura_desenho), eixo, deslocamento, escala,
                       vista, chaves, 'y' if vista == 'PLANTA' else 'z', deslocamento_vertical,
                       vista == 'ESQUERDA',
                       wireframe=bool(getattr(sessao, 'wireframe', False)) if sessao is not None else False)
        _rotulo(tr(ROTULOS_DE_VISTA.get(vista, vista)), ox, oy + altura_desenho + 5.0, COR_ACCENT, 12)
        if sessao is not None and sessao.mostrar_cotas:
            # Regua do mockup: largura em cima e altura a direita da vista, fora do desenho, e clicavel.
            campo_h = 'PROFUNDIDADE' if vista in ('DIREITA', 'ESQUERDA') else 'LARGURA'
            campo_v = 'PROFUNDIDADE' if vista == 'PLANTA' else 'ALTURA'
            regras.append((campo_h, ox, oy + altura_desenho, largura_desenho, largura_vista, True, None))
            regras.append((campo_v, ox + largura_desenho, oy, altura_desenho, altura_vista, False, None))
            if vista == 'PLANTA' and eh_l:
                # Cotas da planta do L, clicáveis como as outras: Medida A vertical à esquerda da
                # planta e Medida B horizontal embaixo — as mesmas medidas que o painel edita. A
                # régua A antiga caía em ox−92, dentro da célula da FRONTAL, e o rótulo "Medida A"
                # ficava acima da planta, sem ligação com a régua (C1): agora a linha fica no vão
                # entre as células (ox−28, no máximo a 4 px da borda) e o valor leva o prefixo "A:".
                # O rótulo "Medida B" ficava 62 px à esquerda da régua, abaixo da frontal: agora o
                # valor leva o prefixo "B:" e não há rótulo solto. As duas entram em `sessao.cotas`,
                # então `cota_no_ponto` as acha e o clique abre a medida.
                medida_a = cantos_mod.medida_a(spec)
                medida_b = cantos_mod.medida_b(spec)
                lado = str(getattr(spec, 'corner_side', 'ESQ') or 'ESQ').upper()
                x_a = max(4.0, ox - 28.0)
                regras.append(('MEDIDA_A', x_a, oy, medida_a * escala, medida_a, False,
                               tr("A: {} mm").format(formatar_mm(medida_a))))
                x_b = ox if lado == 'ESQ' else ox + largura_desenho - medida_b * escala
                regras.append(('MEDIDA_B', x_b, oy - 40.0, medida_b * escala, medida_b, True,
                               tr("B: {} mm").format(formatar_mm(medida_b))))
        rects.append((vista, (ox, oy, ox + largura_desenho, oy + altura_desenho)))
        escalas[vista] = escala

    # As réguas desenham depois de todas as vistas (e não durante o laço de cada vista): a planta
    # cobre a régua ALTURA da frontal quando desenha depois dela — com o desenho diferido, nenhuma
    # régua some sob o preenchimento da vista seguinte.
    for campo, x, y, comprimento, valor, horizontal, texto in regras:
        cotas.append({'campo': campo,
                      'rect': _cota(shader, x, y, comprimento, valor, horizontal=horizontal, texto=texto)})

    if sessao is not None:
        sessao.hits = hits
        sessao.cotas = cotas      # reguas clicaveis (campo do spec + retangulo)
        sessao.vistas_rects = rects
        sessao.escala_frontal = escalas.get('FRONTAL', 1.0)
        sessao.escala_lateral = escalas.get('DIREITA', escalas.get('FRONTAL', 1.0))
        if sessao.mostrar_cotas:
            x0, y0, _largura, _altura = caixas[0]
            _rotulo(tr("{} × {} × {} mm").format(formatar_mm(spec.largura), formatar_mm(spec.altura),
                                                 formatar_mm(spec.profundidade)),
                    x0, max(2.0, y0 - 4.0), COR_MUTED, 11)

    # Empty state do mockup: nenhuma chapa da caixa ligada.
    if not tem_estrutura(spec):
        x0, y0, largura, altura = caixas[0]
        _rotulo(tr("Janela de Armário Vazia — ative as chapas na aba Estrutura"), x0 + 8.0, y0 + altura / 2.0,
                COR_MUTED, 12)
