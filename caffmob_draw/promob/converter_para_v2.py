"""Conversão paramétrica do importado .promob em armário CAFFMob v2 (teste 127, 2026-12-10).

O importador da #99 traz o armário como malha solta posicionada; este conversor classifica a raiz
importada pelo nome + bbox e recria o armário como v2 (medidas, portas, gavetas editáveis no editor),
guardando o grupo importado numa coleção "Importado · original" oculta com `hide_set` e marcando a
nova raiz com `btm_promob_convertido_de`.

A classificação (`classificar`) é pura: recebe o nome, a bbox em mm no referencial local da raiz, a
altura da base em mm e os nomes dos filhos, e devolve o `dados` que `galeria_v2.montar` espera (ou
`None` quando a raiz não é um armário — nicho, eletrodoméstico, prateleira solta). Nada aqui inventa
medida: largura/profundidade/altura saem da bbox medida; o que o nome não diz (lado do canto, tipo
de porta) fica no padrão do editor e o usuário ajusta depois.

Regras de classificação (nomes do ELEDE, 2026-12-10):
- "canto oblíquo" ou "diagonal" → OBLIQUE (a segunda perna é a profundidade medida);
- "curv" → CURVO (o raio é o menor entre largura e profundidade);
- "basculante" → porta basculante; "gaveta" → gavetas (uma por "Contra Frente de Gaveta");
- "lixeira" junto com "balcão" → balcão com `acessorio_lixeira` (a lixeira solta não é armário);
- "pia" → balcão (BASE); "torre"/"quente" → TALL; "aéreo" → WALL;
- "armário" → WALL quando a base está acima de 1300 mm do piso, senão BASE;
- portas: uma por filho "Frente Reta" ou "Folha_*"; prateleiras: uma por filho "Prateleira".
"""

# A base acima disto é um aéreo pendurado, não um balcão no piso (a mesma faixa do editor).
ALTURA_AEREO_MM = 1300.0

# Nomes que não são armário: o conversor recusa e o operador avisa (não inventa um armário).
NAO_ARMAIROS = ('nicho', 'coifa', 'cooktop', 'forno', 'micro-ondas', 'microondas', 'geladeira',
                'frigobar', 'prateleira', 'tampo', 'lixeira simples', 'lixeira dupla', 'banco',
                'pendente', 'luminária', 'luminaria')


def _tem(nome, *palavras):
    return any(palavra in nome for palavra in palavras)


def _conta(filhos, *palavras):
    return sum(1 for filho in filhos if _tem(filho, *palavras))


def classificar(nome, bbox_mm, z_base_mm, filhos):
    """`dados` do armário v2 para a raiz importada, ou `None` quando ela não é um armário.

    `bbox_mm` é (largura, profundidade, altura) em mm no referencial local da raiz; `z_base_mm` é
    a altura da base da raiz acima do piso, em mm; `filhos` são os nomes dos filhos da raiz.
    Pura — roda sem Blender e é o que o teste 127 confere.
    """
    nome_baixo = str(nome or '').lower().strip()
    filhos_baixo = [str(filho or '').lower() for filho in (filhos or ())]
    largura, profundidade, altura = (float(v) for v in bbox_mm)
    if not nome_baixo or largura <= 0.0 or profundidade <= 0.0 or altura <= 0.0:
        return None
    if _tem(nome_baixo, *NAO_ARMAIROS) and not _tem(nome_baixo, 'balcão', 'balcao', 'armário',
                                                    'armario', 'torre', 'gaveteiro'):
        # "Lixeira Simples" é a lixeira solta; "Balcão 1 Porta c/ Lixeira" é o armário com lixeira.
        return None
    if _tem(nome_baixo, 'lixeira') and not _tem(nome_baixo, 'balcão', 'balcao', 'armário', 'armario'):
        return None
    portas = _conta(filhos_baixo, 'frente reta', 'folha_')
    gavetas = _conta(filhos_baixo, 'contra frente de gaveta')
    prateleiras = _conta(filhos_baixo, 'prateleira')
    corner_kind = 'NONE'
    right_width = 0.0
    raio_curvo = 0.0
    if _tem(nome_baixo, 'curv'):
        corner_kind = 'CURVO'
        raio_curvo = min(largura, profundidade)
    elif _tem(nome_baixo, 'canto oblíquo', 'canto obliquo', 'obliquo', 'oblíquo', 'diagonal'):
        corner_kind = 'OBLIQUE'
        right_width = profundidade
    basculante = _tem(nome_baixo, 'basculante')
    if basculante:
        portas = max(1, portas)
    if _tem(nome_baixo, 'torre', 'quente'):
        tipo = 'TALL'
    elif _tem(nome_baixo, 'aéreo', 'aereo'):
        tipo = 'WALL'
    elif _tem(nome_baixo, 'balcão', 'balcao', 'pia', 'gaveteiro', 'adega'):
        tipo = 'BASE'
    elif float(z_base_mm) > ALTURA_AEREO_MM:
        tipo = 'WALL'
    else:
        tipo = 'BASE'
    # O armário convertido nasce com a frente que o importado mostra: sem porta contada, o vão
    # fica aberto (o usuário põe a porta no editor); com gavetas e sem porta, é um gaveteiro.
    return {
        'id': 'promob_convertido',
        'label': str(nome or 'Armário importado'),
        'tipo': tipo,
        'largura': largura,
        'altura': altura,
        'profundidade': profundidade,
        'z': float(z_base_mm) if tipo == 'WALL' else 0.0,
        'folhas': portas,
        'dobradica': 'ESQUERDA',
        'prateleiras': prateleiras,
        'gavetas': gavetas,
        'layout': 'IGUAIS',
        'base': 'RODAPE' if tipo == 'BASE' else 'NENHUMA',
        'deslizante': False,
        'deslizante_folhas': 2,
        'bifold': False,
        'basculante': basculante,
        'pistao': False,
        'corner_kind': corner_kind,
        'corner_side': 'ESQ',
        'raio_curvo_mm': raio_curvo,
        'right_width': right_width,
        'testa': 0.0,
        'dupla_face': False,
        'nicho': False,
        'vazado': False,
        'led': False,
        'porta_abaixo': False,
        'bloco_fracao': 0.0,
        'misto_lado_a_lado': False,
        'misto_lado': 'DIREITA',
        'misto_dobradica': 'PADRAO',
        'misto_fracao': 0.0,
        'puxador': 'NENHUM',
        'puxador_orientacao': 'HORIZONTAL',
        'borda_aluminio': False,
        'dobradica_angulo': 0,
        'ilha': False,
        'acessorio_lixeira': _tem(nome_baixo, 'lixeira'),
    }


def _bbox_local(raiz):
    """(largura, profundidade, altura) em mm da bbox dos filhos, no referencial local da raiz.

    Mede os cantos da bbox de cada filho no mundo e traz para o referencial da raiz (a matriz
    inversa dela) — a rotação da raiz não contamina as medidas. Sem filho com malha, (0, 0, 0).
    """
    from mathutils import Vector

    inversa = raiz.matrix_world.inverted()
    pontos = []
    for filho in raiz.children_recursive:
        if filho.type != 'MESH' or filho.bound_box is None:
            continue
        for canto in filho.bound_box:
            pontos.append(inversa @ (filho.matrix_world @ Vector(canto)))
    if not pontos:
        return 0.0, 0.0, 0.0
    minimo = Vector((min(p.x for p in pontos), min(p.y for p in pontos), min(p.z for p in pontos)))
    maximo = Vector((max(p.x for p in pontos), max(p.y for p in pontos), max(p.z for p in pontos)))
    tamanho = (maximo - minimo) * 1000.0
    return float(tamanho.x), float(tamanho.y), float(tamanho.z)


def converter(context, raiz):
    """Converte a raiz importada em armário v2; devolve `(nova_raiz, gerou, avisos)`.

    A nova raiz nasce na mesma posição e rotação da importada; o grupo importado vai para a
    coleção "Importado · original" (criada se não existir), oculta com `hide_set`, e a nova raiz
    guarda `btm_promob_convertido_de` com o nome da origem. Sem classificação (não é armário)
    ou com spec inválido, devolve `(None, False, avisos)` sem mexer na cena.
    """
    import bpy

    from ..armario_v2 import build as build_mod
    from ..armario_v2 import galeria_v2 as galeria_mod
    from ..armario_v2 import ops as armario_ops
    from ..armario_v2 import spec as spec_mod

    if getattr(context, 'view_layer', None) is not None:
        context.view_layer.update()
    bbox = _bbox_local(raiz)
    z_base_mm = float(raiz.matrix_world.translation.z) * 1000.0
    dados = classificar(raiz.name, bbox, z_base_mm,
                        [filho.name for filho in raiz.children_recursive])
    if dados is None:
        return None, False, (f"'{raiz.name}' não é um armário (nicho, eletro ou peça solta)",)
    nova = build_mod.criar_raiz(context.scene, nome=dados['label'])
    galeria_mod.montar(nova, dados)
    if dados.get('acessorio_lixeira'):
        nova.btm_armario.acessorio_lixeira = True
    # A nova raiz nasce na mesma matriz de mundo da importada (a origem v2 é o centro do fundo,
    # no piso — se a origem do .promob for outra, o armário nasce deslocado e o usuário arrasta).
    nova.matrix_world = raiz.matrix_world
    problemas = spec_mod.validate(armario_ops.spec_do_armario(nova))
    if problemas:
        bpy.data.objects.remove(nova, do_unlink=True)
        return None, False, tuple(problemas)
    armario_ops.semear_contrato(context.scene)
    gerou, avisos = armario_ops.gerar_armario(nova, context)
    if not gerou:
        bpy.data.objects.remove(nova, do_unlink=True)
        return None, False, tuple(avisos)
    nova['btm_promob_convertido_de'] = raiz.name
    colecao = bpy.data.collections.get("Importado · original")
    if colecao is None:
        colecao = bpy.data.collections.new("Importado · original")
        context.scene.collection.children.link(colecao)
    # O grupo importado inteiro vai para a coleção de originais (não só a raiz, para o grupo não
    # se partir entre coleções) e some da viewport com `hide_set` — nunca `hide_viewport`, que
    # perde a matriz ao salvar/reabrir (a causa do desajuste da #99).
    for objeto in [raiz] + list(raiz.children_recursive):
        for colecao_mae in list(objeto.users_collection):
            colecao_mae.objects.unlink(objeto)
        colecao.objects.link(objeto)
        objeto.hide_set(True)
    if getattr(context, 'view_layer', None) is not None:
        for obj in list(context.view_layer.objects.selected):
            if obj is not None and obj is not nova:
                obj.select_set(False)
        nova.select_set(True)
        context.view_layer.objects.active = nova
    return nova, True, tuple(avisos)
