"""Motor de construção v2 (spec, blocos 1 a 9) — o motor que a Biblioteca usa para inserir.

O nome é histórico: a aba GALERIA (painel antigo, já excluído) desenhava as bibliotecas herdadas
(frameless, face frame, closets) e o módulo saía no motor antigo, precisando da ponte de
`galeria.py` para virar v2. Aqui a **mesma prateleira de modelos** do catálogo da biblioteca
(`data/library_models.json`, o arquivo que o painel BIBLIOTECA CAFFMob desenha) monta o armário
**direto no motor novo**: medidas do Padrão de Dimensões, caixa completa, fundo, frente, base do
módulo, prateleiras e bloco de gavetas entram no spec e o armário já nasce gerado.

O catálogo não guarda altura e profundidade (elas vêm do Padrão de Dimensões da linha e do tipo), então:

* altura e `z` de pé saem de `standard_defaults(context, linha, tipo)` — o mesmo caminho do painel da biblioteca;
* profundidade usa o valor de mercado por tipo (`PROFUNDIDADES`), porque o Padrão não a define por modelo;
* os dois ficam editáveis no construtor depois de inserir.

Nada aqui lê ou escreve nas bibliotecas herdadas: a galeria v2 funciona com elas desligadas.
"""

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

from . import build
from . import cantos as cantos_mod
from . import gavetas as gavetas_mod
from . import misto as misto_mod
from . import ops
from . import pecas_avulsas as pecas_avulsas_mod
from . import spec as spec_mod
from . import vaos as vaos_mod

LINHAS = ('COZ', 'DOR', 'BAN', 'SAL', 'ESC')
LINHA_PADRAO = 'COZ'

# Grupos da galeria, na ordem de leitura do catálogo: (tipo do catálogo, rótulo, ícone)
GRUPOS = (('BASE', "Balcões", 'CUBE'), ('WALL', "Aéreos", 'TRIA_UP'), ('TALL', "Torres", 'MOD_BUILD'))

# Reserva quando o Padrão de Dimensões não responde (mesma da biblioteca) e a profundidade de mercado por tipo.
ALTURAS = {'BASE': 720.0, 'WALL': 700.0, 'TALL': 2200.0}
ALTURAS_Z = {'BASE': 0.0, 'WALL': 1500.0, 'TALL': 0.0}
PROFUNDIDADES = {'BASE': 560.0, 'WALL': 350.0, 'TALL': 560.0}
LARGURA_PADRAO = 800.0
# Base do módulo por tipo (spec 1.1): balcão e torre em rodapé, aéreo suspenso no sarrafo.
BASES = {'BASE': 'RODAPE', 'WALL': 'SUSPENSO', 'TALL': 'RODAPE'}
VARIANTE_PRATELEIRA = 'prat_s_recuo'

# Layout de frente das gavetas por modelo do catálogo (spec 3.1), enquanto o catálogo não traz o campo
# `drawer_layout`: o gaveteiro "2 gavetões + 1 gaveta" é o mesmo conjunto do layout 1 gaveta + 2 gavetões.
LAYOUTS_POR_MODELO = {'gaveteiro_pan': 'GAVETA_2_GAVETOES'}
LAYOUT_GAVETAS = {4: 'GAVETAS_4', 5: 'GAVETAS_5'}
LAYOUT_PADRAO_GAVETAS = 'IGUAIS'


def _layouts_do_catalogo():
    """{id: layout} do campo opcional `drawer_layout` do catálogo — respeitado quando a biblioteca passar a trazê-lo."""
    import json
    try:
        from ..library_panel import models_core
        dados = json.loads(models_core.CATALOG.read_text(encoding='utf-8'))
    except (ImportError, OSError, ValueError, AttributeError):
        return {}
    itens = list(dados.get('models') or []) + list(dados.get('presets') or [])
    return {str(item.get('id')): str(item['drawer_layout']).upper() for item in itens
            if isinstance(item, dict) and item.get('drawer_layout')}


def _extras_do_catalogo():
    """{id: extras} dos campos opcionais do catálogo que o `Model` não carrega (032, Pacote E).

    `porta_abaixo` (misto empilhado: gavetas em cima, porta embaixo — hoje só o basculante),
    `bloco_fracao` (fração da altura interna do bloco de gavetas empilhado), `misto_lado_a_lado`
    (misto lado a lado: portas e gavetas em colunas — Leonardo, 2026-12-04), `misto_lado` (lado da
    coluna de gavetas: 'DIREITA', padrão, ou 'ESQUERDA'), `misto_dobradica` (dobradiça da porta do
    misto: 'PADRAO', padrão, 'EXTERNA' ou 'DIVISORIA'), `misto_fracao` (fração da largura interna
    da coluna de gavetas do misto), `folhas` (nº de folhas do bifold e do DOUBLE com 3 folhas,
    como o balcão 3 portas — a auditoria dos 92 de 2026-12-09 achou o balcão 3p com 2 folhas),
    `pistao`, `dupla_face`, `nicho`, `vazado`, `led_ativo`, `ilha`, `puxador`, `puxador_orientacao`,
    `borda_aluminio`, `dobradica_angulo`.
    """
    import json
    try:
        from ..library_panel import models_core
        dados = json.loads(models_core.CATALOG.read_text(encoding='utf-8'))
    except (ImportError, OSError, ValueError, AttributeError):
        return {}
    itens = list(dados.get('models') or []) + list(dados.get('presets') or [])
    chaves = ('porta_abaixo', 'bloco_fracao', 'misto_lado_a_lado', 'misto_lado', 'misto_dobradica',
              'misto_fracao', 'folhas', 'pistao', 'dupla_face', 'nicho', 'vazado', 'led_ativo', 'ilha',
              'puxador', 'puxador_orientacao', 'borda_aluminio', 'dobradica_angulo')
    return {str(item.get('id')): {chave: item[chave] for chave in chaves if chave in item}
            for item in itens if isinstance(item, dict) and item.get('id')}


def layout_das_gavetas(modelo, quantidade):
    """Layout de frente do bloco: o do catálogo, o da tabela por modelo ou o de 4/5 gavetas iguais."""
    if quantidade <= 0:
        return LAYOUT_PADRAO_GAVETAS
    do_catalogo = _layouts_do_catalogo().get(str(getattr(modelo, 'id', '')))
    tabela = LAYOUTS_POR_MODELO.get(str(getattr(modelo, 'id', '')))
    return do_catalogo or tabela or LAYOUT_GAVETAS.get(quantidade, LAYOUT_PADRAO_GAVETAS)


def _padrao(context, linha, tipo):
    """(largura, altura, z, profundidade) em mm do Padrão de Dimensões para a linha e o tipo, com reserva por tipo."""
    try:
        from ..operators.cabinet_builder import standard_defaults
        encontrado, _definicao = standard_defaults(context, linha, tipo)
        profundidade = float(getattr(encontrado, 'depth', 0.0) or 0.0) * 1000.0
        return (float(encontrado.width) * 1000.0, float(encontrado.height) * 1000.0,
                float(encontrado.z) * 1000.0, profundidade)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        return LARGURA_PADRAO, ALTURAS.get(tipo, 720.0), ALTURAS_Z.get(tipo, 0.0), 0.0


def modelos(linha=LINHA_PADRAO):
    """Modelos de armário do catálogo da biblioteca que servem na linha (`environments` vazio = todos)."""
    try:
        from ..library_panel import models_core
        lista, _avisos = models_core.load_all_cabinets()
    except (ImportError, OSError, ValueError):
        return []
    if not linha:
        return list(lista)
    return [modelo for modelo in lista
            if not getattr(modelo, 'environments', ()) or linha in modelo.environments]


def modelo_por_id(modelo_id, linha=LINHA_PADRAO):
    """Modelo do catálogo pelo identificador (`balcao_2p`), ou `None`."""
    for modelo in modelos(linha):
        if modelo.id == modelo_id:
            return modelo
    return None


def preset(context, modelo, linha=LINHA_PADRAO):
    """O armário v2 que o modelo do catálogo vira: medidas em mm, frentes, base e o que vem montado."""
    tipo = modelo.cabinet_type
    padrao_largura, padrao_altura, padrao_z, padrao_profundidade = _padrao(context, linha, tipo)
    largura = float(modelo.width_mm) if getattr(modelo, 'width_mm', 0) else padrao_largura
    # Altura por modelo (032, Pacote E): o `height_mm` do catálogo vence o Padrão de Dimensões.
    altura = float(getattr(modelo, 'height_mm', 0) or 0) or padrao_altura
    # Profundidade do Padrão de Dimensões (por linha e tipo); a reserva só entra quando ele não responde.
    # O `depth_mm` do modelo vence o Padrão (127: o curvo precisa de profundidade = largura = raio).
    profundidade = float(getattr(modelo, 'depth_mm', 0) or 0) or (
        padrao_profundidade if padrao_profundidade > 0.0 else PROFUNDIDADES.get(tipo, 560.0))
    gavetas = int(getattr(modelo, 'drawers', 0) or 0)
    extras = _extras_do_catalogo().get(str(getattr(modelo, 'id', '')), {})
    abertura = (getattr(modelo, 'door_swing', '') or 'NONE').upper()
    deslizante = abertura == 'SLIDE'
    bifold = abertura == 'BIFOLD'
    basculante = abertura == 'FLIP'
    folhas = {'LEFT': 1, 'RIGHT': 1, 'DOUBLE': int(extras.get('folhas') or 2), 'FLIP': 1,
              'BIFOLD': int(extras.get('folhas') or 2)}.get(abertura, 0)
    porta_abaixo = bool(extras.get('porta_abaixo', False))
    misto = bool(extras.get('misto_lado_a_lado', False))
    if gavetas and not (porta_abaixo or misto):
        folhas = 0                       # gaveteiro tem frente de gaveta, não porta
    if deslizante:
        folhas = 0                       # deslizante tem folhas próprias, não porta de abrir
    dados = {
        'id': modelo.id,
        'label': str(getattr(modelo, 'label', '') or modelo.id),
        'tipo': tipo,
        'largura': largura,
        'altura': altura,
        'profundidade': profundidade,
        'z': padrao_z,
        'folhas': folhas,
        'dobradica': 'DIREITA' if abertura == 'RIGHT' else 'ESQUERDA',
        'prateleiras': int(getattr(modelo, 'shelves', 0) or 0),
        'gavetas': gavetas,
        'layout': layout_das_gavetas(modelo, gavetas),
        'base': BASES.get(tipo, 'RODAPE'),
        'deslizante': deslizante,
        'deslizante_folhas': 2,
        'bifold': bifold,
        'basculante': basculante,
        'pistao': bool(extras.get('pistao', False)),
        'corner_kind': str(getattr(modelo, 'corner_kind', 'NONE') or 'NONE').upper(),
        'corner_side': str(getattr(modelo, 'corner_side', 'ESQ') or 'ESQ').upper(),
        'raio_curvo_mm': float(getattr(modelo, 'raio_curvo_mm', 0) or 0),
        'right_width': float(getattr(modelo, 'right_width_mm', 0) or 0),
        'testa': float(getattr(modelo, 'testa_mm', 0) or 0),
        'dupla_face': bool(extras.get('dupla_face', False)),
        'nicho': bool(extras.get('nicho', False)),
        'vazado': bool(extras.get('vazado', False)),
        'led': bool(extras.get('led_ativo', False)),
        'porta_abaixo': porta_abaixo,
        'bloco_fracao': float(extras.get('bloco_fracao') or 0.0),
        'misto_lado_a_lado': misto,
        'misto_lado': misto_mod.normalizar_lado(extras.get('misto_lado')),
        'misto_dobradica': misto_mod.normalizar_dobradica(extras.get('misto_dobradica')),
        'misto_fracao': float(extras.get('misto_fracao') or 0.0),
        'puxador': str(extras.get('puxador') or 'NENHUM').upper(),
        'puxador_orientacao': str(extras.get('puxador_orientacao') or 'HORIZONTAL').upper(),
        'borda_aluminio': bool(extras.get('borda_aluminio', False)),
        'dobradica_angulo': int(extras.get('dobradica_angulo') or 0),
        'ilha': bool(extras.get('ilha', False)),
    }
    if str(getattr(modelo, 'corner_kind', 'NONE') or 'NONE').upper() == 'L':
        # Modelo do mockup (editor em L): o total P é a segunda perna do catálogo e os braços A/B são
        # a profundidade do Padrão de Dimensões. O "1P/2P" do catálogo antigo (1 ou 2 folhas na frente
        # + porta lateral) não existe mais — o L tem sempre as duas portas do mockup, uma por braço,
        # com a dobradiça na ponta externa (DIREITA no ESQ, ESQUERDA no DIR). Por isso `folhas` fica
        # em 2 nos dois presets (o "2P" do nome é o mesmo L): ver `cantos.py` e o teste 111.
        braco = float(dados['profundidade'])
        total = float(getattr(modelo, 'right_width_mm', 0) or 0) or braco
        dados['profundidade'] = total
        dados['right_width'] = total
        # O braço nasce re-proporcionado aos totais (fix 2026-12-09): com o braço do Padrão (~550)
        # e totais pequenos, o vão morto sumia e o L virava uma caixa — aqui ele já nasce com o vão
        # morto visível (≥ 150 mm nos dois eixos).
        braco = cantos_mod.braco_visivel(braco, float(dados['largura']), total)
        dados['medida_a'] = braco
        dados['medida_b'] = braco
        dados['folhas'] = 2
        dados['dobradica'] = 'DIREITA' if str(getattr(modelo, 'corner_side', 'ESQ')
                                               or 'ESQ').upper() == 'ESQ' else 'ESQUERDA'
    return dados


def linha_da_cena(context):
    """Linha de ambiente escolhida na galeria (`Scene.btm_galeria_linha`), com reserva na linha padrão."""
    cena = getattr(context, 'scene', None)
    return str(getattr(cena, 'btm_galeria_linha', LINHA_PADRAO) or LINHA_PADRAO)


def catalogo(context, linha=None):
    """{tipo: [presets]} dos modelos do catálogo, na ordem dos grupos (só os tipos que têm modelo).

    Sem `linha`, usa a linha escolhida na cena; a linha filtra os modelos e define altura e pé de cada um.
    """
    linha = linha or linha_da_cena(context)
    grupos = {chave: [] for chave, _rotulo, _icone in GRUPOS}
    for modelo in modelos(linha):
        dados = preset(context, modelo, linha)
        grupos.setdefault(dados['tipo'], []).append(dados)
    return {tipo: itens for tipo, itens in grupos.items() if itens}



# Montagem do armário -----------------------------------------------------------------------------------------------
def _prateleiras(raiz, quantidade, vao=None):
    """Espalha `quantidade` prateleiras no vão, em faixas iguais (o vão raiz aceita posição absoluta).

    Sem `vao`, o vão raiz — as prateleiras ficam na primeira coluna, que herda o caminho dele. O misto
    passa o vão da coluna das portas, para a prateleira não cruzar a coluna das gavetas.
    """
    if quantidade <= 0:
        return
    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    livre = spec_mod.altura_interna(spec)
    divisoes = ops.divisoes_do_armario(armario)
    for indice in range(quantidade):
        posicao = livre * (indice + 1) / (quantidade + 1)
        try:
            divisoes, _nova = vaos_mod.inserir_horizontal(divisoes, spec, vao or vaos_mod.RAIZ,
                                                          VARIANTE_PRATELEIRA, posicao)
        except ValueError:                                      # prateleira que não cabe: fica com as de baixo
            break
    ops.gravar_divisoes(armario, divisoes)


def _bloco_gavetas(raiz, quantidade, layout=LAYOUT_PADRAO_GAVETAS, altura_bloco=None,
                   vao=None):
    """Cria o bloco de gavetas ocupando a altura interna do armário (o gaveteiro do catálogo).

    Com `altura_bloco`, o bloco ocupa só essa altura (o misto empilhado: gavetas em cima, porta embaixo).
    Com `vao`, o bloco nasce dentro desse vão (o misto lado a lado: gavetas na coluna do lado escolhido).
    """
    if quantidade <= 0:
        return
    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    altura = float(altura_bloco) if altura_bloco else spec_mod.altura_interna(spec)
    try:
        lista = gavetas_mod.bloco(altura, quantidade, vao=vao or vaos_mod.RAIZ, layout=layout)
    except ValueError:
        return
    ops.gravar_gavetas(armario, lista)


def _coluna_gavetas_misto(raiz, dados):
    """Vão da coluna de gavetas do misto lado a lado: parte o vão raiz com uma divisória fixa.

    Portas numa coluna, gavetas na outra, em altura inteira; o lado das gavetas vem de `misto_lado`
    ('DIREITA', padrão, ou 'ESQUERDA' — Leonardo, 2026-12-04, as duas opções existem e o usuário
    escolhe). `misto_fracao` é a fração da largura interna da coluna de gavetas (0,55 nos presets).
    Devolve o caminho do vão das gavetas: a primeira coluna herda o caminho do pai, a segunda ganha
    o sufixo '.b' (vaos._varrer).
    """
    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    lado = misto_mod.normalizar_lado(dados.get('misto_lado'))
    largura = spec_mod.largura_interna(spec)
    divisoes = ops.divisoes_do_armario(armario)
    posicao = misto_mod.posicao_montante(largura, dados.get('misto_fracao'), lado)
    divisoes, _divisao = vaos_mod.inserir_vertical(divisoes, spec, vaos_mod.RAIZ, 'montante', posicao)
    ops.gravar_divisoes(armario, divisoes)
    return vaos_mod.RAIZ if lado == 'ESQUERDA' else vaos_mod.RAIZ + '.b'


def sincronizar_lado_misto(raiz, spec):
    """Espelha o misto no Gerar quando o `misto_lado` do painel mudou (o spec manda, a estrutura segue).

    A divisória e o vão do bloco são dados gravados: trocar só o spec não moveria nada. No Gerar, a
    estrutura é espelhada e regravada antes das chapas — a escolha sobrevive à regeneração e o editor
    vê a mesma estrutura que foi gerada. Sem misto, sem gavetas ou com estrutura fora do catálogo,
    não faz nada.
    """
    if not getattr(spec, 'misto_lado_a_lado', False):
        return
    armario = raiz.btm_armario
    resultado = misto_mod.espelhar_misto(ops.divisoes_do_armario(armario),
                                         ops.gavetas_do_armario(armario),
                                         ops.internos_do_armario(armario),
                                         spec_mod.largura_interna(spec),
                                         str(getattr(spec, 'misto_lado', 'DIREITA') or 'DIREITA'))
    if resultado is None:
        return
    divisoes, gavetas, internos = resultado
    ops.gravar_divisoes(armario, divisoes)
    ops.gravar_gavetas(armario, gavetas)
    ops.gravar_internos(armario, internos)


def montar(raiz, dados):
    """Escreve no armário o que o preset define: medidas, caixa, fundo, frente, base, prateleiras e gavetas."""
    armario = raiz.btm_armario
    armario.largura = dados['largura']
    armario.altura = dados['altura']
    armario.profundidade = dados['profundidade']
    # Caixa completa e fundo no canal: o armário já nasce montado, como o módulo da biblioteca.
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.fundo_ativo = True
    armario.base_tipo = dados['base']
    # Frentes especiais (032, Pacote E): deslizante, bifold e basculante saem do `door_swing` do catálogo.
    deslizante = bool(dados.get('deslizante', False))
    armario.porta_ativa = dados['folhas'] > 0 and not deslizante
    armario.porta_folhas = max(1, dados['folhas'])
    armario.porta_dobradica = dados['dobradica']
    armario.deslizante_ativa = deslizante
    if deslizante:
        armario.deslizante_folhas = max(2, int(dados.get('deslizante_folhas', 2) or 2))
    armario.bifold = bool(dados.get('bifold', False))
    armario.basculante = bool(dados.get('basculante', False))
    armario.pistao = bool(dados.get('pistao', False))
    # Cantos (032, Pacote E): tipo, lado, segunda perna/vão cego e testa de ajuste.
    armario.corner_kind = dados.get('corner_kind', 'NONE')
    armario.corner_side = dados.get('corner_side', 'ESQ')
    armario.right_width_mm = float(dados.get('right_width', 0.0) or 0.0)
    if dados.get('corner_kind', 'NONE') == 'L':
        # Modelo do mockup: os braços A/B vêm do preset (a profundidade do Padrão de Dimensões).
        armario.medida_a_mm = float(dados.get('medida_a', 0.0) or 0.0)
        armario.medida_b_mm = float(dados.get('medida_b', 0.0) or 0.0)
    if dados.get('corner_kind', 'NONE') == 'CURVO':
        # Curvo (127): o raio vem do preset (0 = o menor entre largura e profundidade).
        armario.raio_curvo_mm = float(dados.get('raio_curvo_mm', 0.0) or 0.0)
    armario.testa_ajuste_mm = float(dados.get('testa', 0.0) or 0.0)
    # Dupla-face e nicho vazado não têm fundo (o vazado é passante; o nicho comum mantém o dele).
    armario.dupla_face = bool(dados.get('dupla_face', False))
    armario.nicho = bool(dados.get('nicho', False))
    armario.nicho_vazado = bool(dados.get('vazado', False))
    armario.led_ativo = bool(dados.get('led', False))
    if dados.get('led'):
        armario.led_posicao = 'PRAT_FRENTE'
    armario.fundo_ativo = not (dados.get('dupla_face', False) or dados.get('vazado', False))
    armario.porta_abaixo_das_gavetas = bool(dados.get('porta_abaixo', False))
    armario.misto_lado_a_lado = bool(dados.get('misto_lado_a_lado', False))
    armario.misto_lado = misto_mod.normalizar_lado(dados.get('misto_lado'))
    armario.misto_dobradica = misto_mod.normalizar_dobradica(dados.get('misto_dobradica'))
    armario.puxador = dados.get('puxador', 'NENHUM')
    armario.puxador_orientacao = dados.get('puxador_orientacao', 'HORIZONTAL')
    armario.borda_aluminio = bool(dados.get('borda_aluminio', False))
    if dados.get('dobradica_angulo'):
        armario.dobradica_angulo = str(int(dados['dobradica_angulo']))
    armario.layout_frentes = dados['layout']
    if dados.get('misto_lado_a_lado', False) and dados['gavetas'] > 0:
        # Misto lado a lado: divisória fixa separa as colunas; o bloco ocupa a altura inteira da
        # coluna de gavetas, no lado escolhido. A fração é de largura, não de altura. As prateleiras
        # vão para a coluna das portas, nunca para a das gavetas.
        vao_gavetas = _coluna_gavetas_misto(raiz, dados)
        _bloco_gavetas(raiz, dados['gavetas'], dados['layout'], vao=vao_gavetas)
        vao_portas = vaos_mod.RAIZ if misto_mod.normalizar_lado(dados.get('misto_lado')) == 'DIREITA' \
            else vaos_mod.RAIZ + '.b'
        _prateleiras(raiz, dados['prateleiras'], vao=vao_portas)
    else:
        _prateleiras(raiz, dados['prateleiras'])
        if float(dados.get('bloco_fracao') or 0.0) > 0.0 and dados['gavetas'] > 0:
            altura_bloco = spec_mod.altura_interna(ops.spec_do_armario(raiz)) * float(dados['bloco_fracao'])
            _bloco_gavetas(raiz, dados['gavetas'], dados['layout'], altura_bloco=altura_bloco)
        else:
            _bloco_gavetas(raiz, dados['gavetas'], dados['layout'])


# Frente do catálogo sem equivalente no enum legado (`btm_cabinet.door_swing`): deslizante e bifold têm
# as flags próprias do v2; no legado ficam sem porta.
_LEGADO_SWING = {'NONE': 'NONE', 'LEFT': 'LEFT', 'RIGHT': 'RIGHT', 'DOUBLE': 'DOUBLE', 'FLIP': 'FLIP'}


def _sincronizar_legado(context, raiz, modelo, dados, linha):
    """Espelha medidas, linha e frente nos props legados (`btm_cabinet`, `btm_line`).

    O caminho antigo (`cabinet_builder.build_module`) grava esses campos; o v2 só escrevia `btm_armario` e
    deixava os legados no padrão (LEFT/COZ/18 mm) — o painel de substituição, a inspeção e a linha do módulo
    (`scene_divisions`, `part_sources`) leem os legados. A raiz v2 é um vazio, então os `update` de geometria
    dos props legados não disparam; mesmo assim escreve com a geometria suspensa, como o `build_module`.
    """
    cab = getattr(raiz, 'btm_cabinet', None)
    if cab is None:
        return
    linha = linha if linha in LINHAS else LINHA_PADRAO
    from ..data.properties import suspended_geometry
    with suspended_geometry():
        cab.width = float(dados['largura']) / 1000.0
        cab.height = float(dados['altura']) / 1000.0
        cab.depth = float(dados['profundidade']) / 1000.0
        cab.cabinet_type = dados['tipo']
        cab.line = linha
        cab.door_swing = _LEGADO_SWING.get((getattr(modelo, 'door_swing', '') or '').upper(), 'NONE')
        cab.shelves = int(getattr(modelo, 'shelves', 0) or 0)
        try:
            from ..operators.cabinet_builder import standard_defaults
            encontrado, _definicao = standard_defaults(context, linha, dados['tipo'])
            cab.thickness = float(encontrado.carcass)
        except (ImportError, AttributeError, KeyError, TypeError, ValueError):
            pass  # sem Padrão, a espessura fica no padrão do prop (18 mm)
    raiz['btm_line'] = linha


# Snap do insert (fix 2026-12-09): o cursor no ar não pode deixar o armário no ar. O raio é
# conservador de propósito — um clique no meio da sala não cola o armário numa parede distante.
RAIO_SNAP_PAREDE_MM = 600.0


def _face_parede_proxima(context, cursor):
    """Y (mm) da face de parede (`IS_WALL_BP`) mais próxima do cursor, ou None.

    Só a face virada para −Y (a que o fundo do armário encosta, vindo do lado de menor Y) e só
    quando o cursor está a até `RAIO_SNAP_PAREDE_MM` dela e dentro do vão da parede em X. A caixa
    é a avaliada (o modificador Geometry Nodes define a parede); sem parede por perto, None — o
    insert mantém o Y do cursor e o usuário arrasta ou usa o afastamento.
    """
    try:
        depsgraph = context.evaluated_depsgraph_get()
    except (AttributeError, ReferenceError):
        return None
    melhor = None  # (distância do cursor à face em mm, Y da face em mm)
    cursor_x = float(cursor.x) * 1000.0
    cursor_y = float(cursor.y) * 1000.0
    for objeto in context.scene.objects:
        if not objeto.get('IS_WALL_BP'):
            continue
        try:
            avaliado = objeto.evaluated_get(depsgraph)
            cantos = [avaliado.matrix_world @ Vector(canto) for canto in avaliado.bound_box]
        except (AttributeError, ReferenceError, TypeError, ValueError):
            continue
        if not cantos:
            continue
        xs = [canto.x * 1000.0 for canto in cantos]
        ys = [canto.y * 1000.0 for canto in cantos]
        face_y = min(ys)
        if not 0.0 <= face_y - cursor_y <= RAIO_SNAP_PAREDE_MM:
            continue
        if not min(xs) <= cursor_x <= max(xs):
            continue
        if melhor is None or face_y - cursor_y < melhor[0]:
            melhor = (face_y - cursor_y, face_y)
    return melhor[1] if melhor is not None else None


def inserir(context, modelo_id, linha=LINHA_PADRAO, largura=None, altura=None, profundidade=None, z=None):
    """Insere o modelo do catálogo como armário v2 no cursor 3D; devolve `(raiz, gerou, avisos)`.

    As medidas do card da biblioteca (`largura`, `altura`, `profundidade`, em mm) entram no lugar das do padrão.
    Sem modelo correspondente devolve `(None, False, ())` sem mexer na cena.

    Posição (fix 2026-12-09): o piso é o do tipo (BASE/TALL nascem no piso, nunca flutuando; WALL
    pendura a `z` do tipo a partir do cursor) e o fundo encosta na parede mais próxima quando o
    cursor está a até 600 mm dela — ilha nunca encosta. Sem parede por perto, o Y é o do cursor.
    """
    modelo = modelo_por_id(modelo_id, linha) or modelo_por_id(modelo_id, '')
    if modelo is None:
        return None, False, tuple()
    dados = preset(context, modelo, linha)
    for campo, valor in (('largura', largura), ('altura', altura), ('profundidade', profundidade), ('z', z)):
        if valor is not None and float(valor) > 0.0:
            dados[campo] = float(valor)
    if dados['corner_kind'] == 'L':
        # O card pode encolher W/P depois do preset: o braço volta a ser re-proporcionado aos
        # totais finais, para o L não nascer degenerado (o clamp do `update=` é só a rede de
        # segurança — aqui o spec já nasce com o vão morto visível).
        braco = cantos_mod.braco_visivel(dados['medida_a'], float(dados['largura']),
                                         float(dados['profundidade']))
        dados['medida_a'] = braco
        dados['medida_b'] = braco
    raiz = build.criar_raiz(context.scene, nome=dados['label'])
    montar(raiz, dados)
    # Ilha: o `reposicionar` do arraste precisa saber que o móvel nunca encosta na parede;
    # o spec não guarda o tipo, então a bandeira fica na raiz (mesmo padrão de `IS_WALL_BP`).
    raiz["btm_ilha"] = bool(dados.get('ilha', False))
    # O spec é validado ANTES de gerar (fix 2026-12-09): um spec inválido recusa o insert em vez
    # de deixar uma raiz sem peças — que na viewport aparece só como o contorno vermelho do
    # overlay, sem móvel e sem erro visível. O braço do L já foi re-proporcionado acima; este é
    # o guarda para as demais medidas (totais fora da faixa, por exemplo).
    problemas = spec_mod.validate(ops.spec_do_armario(raiz))
    if problemas:
        bpy.data.objects.remove(raiz, do_unlink=True)
        return None, False, tuple(problemas)
    _sincronizar_legado(context, raiz, modelo, dados, linha)
    cursor = context.scene.cursor.location
    tipo = str(dados['tipo']).upper()
    if tipo == 'WALL':
        pos_z = max(0.0, float(cursor.z) + dados['z'] / 1000.0)
    else:
        pos_z = dados['z'] / 1000.0
    pos_y = float(cursor.y)
    if not dados.get('ilha', False):
        face_y = _face_parede_proxima(context, cursor)
        if face_y is not None:
            # O fundo do L fica A mm atrás do plano da raiz; o do retangular fica no plano dela.
            recuo_fundo = float(dados['medida_a']) if dados['corner_kind'] == 'L' else 0.0
            pos_y = (face_y + recuo_fundo) / 1000.0
    raiz.location = (cursor.x, pos_y, pos_z)
    ops.semear_contrato(context.scene)
    gerou, avisos = ops.gerar_armario(raiz, context)
    if getattr(context, 'view_layer', None) is not None:
        for obj in list(context.view_layer.objects.selected):
            if obj is not None and obj is not raiz:
                obj.select_set(False)
        raiz.select_set(True)
        context.view_layer.objects.active = raiz
    return raiz, gerou, tuple(avisos)


def reposicionar(context, raiz, ponto):
    """Move a raiz do armário para o ponto (ray-cast, em metros no mundo), com as regras do `inserir`.

    Só X/Y mudam: a altura Z é a do insert (piso para BASE/TALL, pendurado para WALL) e não se
    mexe no arraste. O fundo encosta na parede mais próxima (até 600 mm, com o recuo do fundo
    do L); ilha nunca encosta (`raiz["btm_ilha"]`, gravado no `inserir`). Sem parede por perto,
    o Y é o do ponto. Devolve True quando moveu (fix 2026-12-09: o arraste da galeria).
    """
    if raiz is None or ponto is None:
        return False
    try:
        spec = ops.spec_do_armario(raiz)
    except (AttributeError, ReferenceError, TypeError, ValueError):
        return False
    pos_x = float(ponto.x)
    pos_y = float(ponto.y)
    if not bool(raiz.get('btm_ilha', False)):
        face_y = _face_parede_proxima(context, Vector((ponto.x, ponto.y, ponto.z)))
        if face_y is not None:
            recuo = float(spec.medida_a_mm) if str(spec.corner_kind or 'NONE').upper() == 'L' else 0.0
            pos_y = (face_y + recuo) / 1000.0
    raiz.location = (pos_x, pos_y, float(raiz.location.z))
    return True


# Peças avulsas -----------------------------------------------------------------------------------------------------
def pecas_avulsas_catalogo():
    """Peças avulsas do catálogo (tampos e componentes)."""
    return list(pecas_avulsas_mod.PECAS)


def _malha_peca_avulsa(nome, peca):
    """Malha da peça avulsa em metros, no referencial do armário (X centrado, Y frente -D..0, Z 0..esp)."""
    if peca.get('vertices') is not None:
        malha = bpy.data.meshes.new(nome)
        vertices = [(float(x) * 0.001, float(y) * 0.001, float(z) * 0.001) for x, y, z in peca['vertices']]
        malha.from_pydata(vertices, [], [tuple(face) for face in peca['faces']])
        malha.update()
        build._uv_metros(malha)  # 16:21 — a peça avulsa também nasce com o seu UV, como a caixa de baixo
        return malha
    return build._malha(nome, peca['box'])


def inserir_peca_avulsa(context, peca_id, comprimento=None, profundidade=None, espessura=None,
                        material=None):
    """Insere a peça avulsa como objetos de malha soltos no cursor 3D; devolve [objetos].

    A peça avulsa não é um armário v2 (não tem construtor nem BOM de chapas): é o tampo ou o componente
    solto do catálogo, com as medidas do registro ou as informadas aqui. `material` ('PEDRA'/'METAL')
    substitui o material padrão da peça; pedra e metal ganham material procedural (a biblioteca de
    texturas ainda não tem granito/quartzo — o cinza é o substituto documentado).
    """
    pecas = pecas_avulsas_mod.geometria(peca_id, comprimento, profundidade, espessura,
                                        material=material)
    if not pecas:
        return []
    cursor = context.scene.cursor.location
    criados = []
    for peca in pecas:
        objeto = bpy.data.objects.new(peca['nome'], _malha_peca_avulsa(peca['nome'], peca))
        context.scene.collection.objects.link(objeto)
        objeto.location = (cursor.x, cursor.y, cursor.z)
        material_peca = str(peca.get('material', 'CHAPA') or 'CHAPA').upper()
        if material_peca == 'PEDRA':
            objeto.data.materials.append(build._material('Pedra', (0.58, 0.57, 0.55, 1.0),
                                                         roughness=0.4))
        elif material_peca == 'METAL':
            objeto.data.materials.append(build._material('Metal', (0.75, 0.76, 0.78, 1.0),
                                                         roughness=0.25, metallic=1.0))
        criados.append(objeto)
    if getattr(context, 'view_layer', None) is not None:
        for obj in list(context.view_layer.objects.selected):
            if obj is not None:
                obj.select_set(False)
        for objeto in criados:
            objeto.select_set(True)
        context.view_layer.objects.active = criados[0]
    return criados


# Operador ----------------------------------------------------------------------------------------------------------
class BTM_OT_ArmarioV2GaleriaInserir(bpy.types.Operator):
    """Insere um modelo do catálogo direto como armário v2, já gerado"""

    bl_idname = "caffmob.armario_v2_galeria_inserir"
    bl_label = "Inserir modelo na cena"
    bl_options = {'REGISTER', 'UNDO'}

    modelo: bpy.props.StringProperty(name="Modelo", default="")  # type: ignore
    linha: bpy.props.EnumProperty(name="Linha", items=[(codigo, codigo, "") for codigo in LINHAS],
                                  default=LINHA_PADRAO)  # type: ignore

    @classmethod
    def poll(cls, context):
        return getattr(context, 'scene', None) is not None

    def execute(self, context):
        if not self.modelo:
            self.report({'WARNING'}, "Escolha um modelo da galeria")
            return {'CANCELLED'}
        raiz, gerou, avisos = inserir(context, self.modelo, self.linha)
        if raiz is None:
            self.report({'WARNING'}, f"Modelo da galeria não encontrado: {self.modelo}")
            return {'CANCELLED'}
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if not gerou:
            self.report({'WARNING'}, "Armário criado, mas o Gerar recusou: confira o contrato de chapas")
            return {'FINISHED'}
        self.report({'INFO'}, f"{raiz.btm_armario.largura:.0f} × {raiz.btm_armario.altura:.0f} × "
                              f"{raiz.btm_armario.profundidade:.0f} mm")
        return {'FINISHED'}


class BTM_OT_ArmarioV2ModuloRapido(bpy.types.Operator):
    """Cria um armário v2 com as medidas digitadas, já gerado (o Módulo Rápido no construtor novo)"""

    bl_idname = "caffmob.armario_v2_modulo_rapido"
    bl_label = "Módulo Rápido (v2)"
    bl_options = {'REGISTER', 'UNDO'}

    nome: bpy.props.StringProperty(name="Nome", default="")  # type: ignore
    tipo: bpy.props.EnumProperty(name="Tipo", items=[('BASE', "Balcão", ""), ('WALL', "Aéreo", ""),
                                                     ('TALL', "Torre", "")], default='BASE')  # type: ignore
    largura: bpy.props.FloatProperty(name="Largura (mm)", default=800.0, min=100.0, max=6000.0)  # type: ignore
    altura: bpy.props.FloatProperty(name="Altura (mm)", default=720.0, min=100.0, max=3000.0)  # type: ignore
    profundidade: bpy.props.FloatProperty(name="Profundidade (mm)", default=550.0, min=100.0,
                                          max=1200.0)  # type: ignore
    portas: bpy.props.IntProperty(name="Portas", default=0, min=0, max=4)  # type: ignore
    prateleiras: bpy.props.IntProperty(name="Prateleiras", default=1, min=0, max=10)  # type: ignore
    gavetas: bpy.props.IntProperty(name="Gavetas", default=0, min=0, max=6)  # type: ignore

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        dados = {'label': self.nome or f"Módulo {self.tipo.title()} {self.largura:.0f}",
                 'tipo': self.tipo, 'largura': self.largura, 'altura': self.altura,
                 'profundidade': self.profundidade, 'z': ALTURAS_Z.get(self.tipo, 0.0),
                 'folhas': self.portas, 'dobradica': 'ESQUERDA', 'prateleiras': self.prateleiras,
                 'gavetas': self.gavetas,
                 'layout': LAYOUT_GAVETAS.get(self.gavetas, LAYOUT_PADRAO_GAVETAS),
                 'base': BASES.get(self.tipo, 'RODAPE')}
        raiz = build.criar_raiz(context.scene, nome=dados['label'])
        montar(raiz, dados)
        cursor = context.scene.cursor.location
        raiz.location = (cursor.x, cursor.y, cursor.z + dados['z'] / 1000.0)
        ops.semear_contrato(context.scene)
        gerou, avisos = ops.gerar_armario(raiz, context)
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if getattr(context, 'view_layer', None) is not None:
            for obj in list(context.view_layer.objects.selected):
                if obj is not None and obj is not raiz:
                    obj.select_set(False)
            raiz.select_set(True)
            context.view_layer.objects.active = raiz
        if not gerou:
            self.report({'WARNING'}, "Módulo criado, mas o Gerar recusou: confira o contrato de chapas")
        return {'FINISHED'}


class BTM_OT_ArmarioV2PecaAvulsaInserir(bpy.types.Operator):
    """Insere um tampo ou componente avulso da galeria como objeto de malha solto"""

    bl_idname = "caffmob.armario_v2_peca_avulsa_inserir"
    bl_label = "Inserir peça avulsa"
    bl_options = {'REGISTER', 'UNDO'}

    peca: bpy.props.StringProperty(name="Peça", default="")  # type: ignore
    comprimento: bpy.props.FloatProperty(name="Comprimento (mm)", default=0.0,  # type: ignore
                                         min=0.0, max=6000.0)
    profundidade: bpy.props.FloatProperty(name="Profundidade (mm)", default=0.0,  # type: ignore
                                          min=0.0, max=3000.0)
    espessura: bpy.props.FloatProperty(name="Espessura (mm)", default=0.0,  # type: ignore
                                       min=0.0, max=100.0)
    material: bpy.props.EnumProperty(name="Material", items=[('PADRAO', "Padrão da peça", ""),
                                                             ('PEDRA', "Pedra", ""),
                                                             ('METAL', "Metal", ""),
                                                             ('CHAPA', "Chapa", "")],
                                     default='PADRAO')  # type: ignore

    @classmethod
    def poll(cls, context):
        return getattr(context, 'scene', None) is not None

    def execute(self, context):
        if not self.peca:
            self.report({'WARNING'}, "Escolha uma peça avulsa da galeria")
            return {'CANCELLED'}
        criados = inserir_peca_avulsa(context, self.peca,
                                      self.comprimento or None, self.profundidade or None,
                                      self.espessura or None,
                                      None if self.material == 'PADRAO' else self.material)
        if not criados:
            self.report({'WARNING'}, f"Peça avulsa não encontrada: {self.peca}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"{criados[0].name} ({len(criados)} peça(s))")
        return {'FINISHED'}


_CLASSES = (BTM_OT_ArmarioV2GaleriaInserir, BTM_OT_ArmarioV2ModuloRapido,
            BTM_OT_ArmarioV2PecaAvulsaInserir)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
