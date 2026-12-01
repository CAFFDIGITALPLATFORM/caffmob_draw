"""Núcleo puro da paridade do Construtor (feature 026).

Exportação JSON, cutlist e validação de vista/tema sem `bpy`, para os ensaios rodarem fora do Blender. As peças
vêm de `build.pecas` (dicionários em milímetros), a mesma fonte do preview, do plano de corte e do Gerar.
"""

CAMPOS_SPEC = ('largura', 'altura', 'profundidade', 'tipo_montagem', 'acabamento', 'porta_ativa',
               'porta_folhas', 'deslizante_ativa', 'deslizante_folhas', 'fundo_ativo', 'fundo_fixacao',
               'fundo_recuo')


def spec_para_dict(spec):
    """Campos estáveis do spec do armário, em mm, para o JSON (não depende da versão do PropertyGroup)."""
    if spec is None:
        return {}
    dados = {}
    for campo in CAMPOS_SPEC:
        if hasattr(spec, campo):
            valor = getattr(spec, campo)
            try:
                dados[campo] = round(float(valor), 3) if isinstance(valor, (int, float)) else str(valor)
            except (TypeError, ValueError):
                dados[campo] = str(valor)
    return dados


def peca_para_dict(item):
    """Uma peça da cutlist: nome, papel, caixa em mm, espessura e material."""
    (x0, y0, z0), (x1, y1, z1) = item['box']
    return {
        'nome': str(item.get('nome') or ''),
        'papel': str(item.get('papel') or ''),
        'comprimento_mm': round(max(0.0, x1 - x0), 3),
        'altura_mm': round(max(0.0, z1 - z0), 3),
        'profundidade_mm': round(max(0.0, y1 - y0), 3),
        'espessura_mm': round(float(item.get('espessura') or 0.0), 3),
        'material': str(item.get('material') or ''),
        'ferragem': str(item.get('ferragem') or ''),
    }


def cutlist(itens):
    """Agrupa peças iguais (nome, papel, espessura, comprimento, altura) e conta a quantidade."""
    grupos = {}
    for item in itens or ():
        peca = peca_para_dict(item)
        chave = (peca['nome'], peca['papel'], peca['espessura_mm'], peca['comprimento_mm'], peca['altura_mm'])
        if chave in grupos:
            grupos[chave]['quantidade'] += 1
        else:
            grupos[chave] = dict(peca, quantidade=1)
    return sorted(grupos.values(), key=lambda p: (p['papel'], p['nome'], -p['comprimento_mm']))


def payload(spec, itens):
    """JSON exportável: spec, peças e cutlist agregada, com o schema versionado."""
    pecas = [peca_para_dict(item) for item in itens or ()]
    return {
        'schema': 'caffmob.armario.v1',
        'armario': spec_para_dict(spec),
        'pecas': pecas,
        'cutlist': cutlist(itens),
        'totais': {'pecas': len(pecas), 'grupos_cutlist': len(cutlist(itens))},
    }


def payload_v2(spec, divisoes=(), gavetas=(), internos=()):
    """Payload no schema do mockup (`caff_mob_armario_v2`), em milímetros (RNF-PY-04).

    É o contrato de troca entre o editor e o resto do ecossistema: o mesmo nome de schema do protótipo, com o estado
    do addon traduzido para as chaves que ele usa (`dimensions_mm`, `vertical_dividers`, `shelves`, `drawer_banks`,
    `internos`, portas). O `payload` antigo (`caffmob.armario.v1`) continua existindo para não quebrar quem já lê o
    formato de cutlist.
    """
    if spec is None:
        return {}

    def _num(valor):
        return round(float(valor), 3)

    estrutura = {
        'lateralEsq': bool(getattr(spec, 'lateral_esq_ativa', False)),
        'lateralDir': bool(getattr(spec, 'lateral_dir_ativa', False)),
        'baseInf': bool(getattr(spec, 'base_inf_ativa', False)),
        'baseSup': bool(getattr(spec, 'base_sup_ativa', False)),
        'fundo': bool(getattr(spec, 'fundo_ativo', False)),
    }
    espessuras = {
        'lateralEsq': _num(getattr(spec, 'espessura_lateral', 0.0)),
        'lateralDir': _num(getattr(spec, 'espessura_lateral', 0.0)),
        'baseInf': _num(getattr(spec, 'espessura_base_inferior', 0.0)),
        'baseSup': _num(getattr(spec, 'espessura_base_superior', 0.0)),
        'divisoria': _num(getattr(spec, 'espessura_divisoria', 0.0)),
        'prateleira': _num(getattr(spec, 'espessura_prateleira', 0.0)),
        'fundo': _num(getattr(spec, 'espessura_fundo', 0.0)),
        'gaveta': _num(getattr(spec, 'espessura_gaveta', 0.0)),
    }
    verticais, horizontais = [], []
    for divisao in divisoes or ():
        eixo = str(getattr(divisao, 'eixo', '')).upper()
        dados = {
            'id': str(getattr(divisao, 'uid', '')),
            'vao': str(getattr(divisao, 'vao', '')),
            'posicao_mm': _num(getattr(divisao, 'posicao', 0.0)),
            'thickness': _num(getattr(divisao, 'espessura', 0.0)),
            'tipo': str(getattr(divisao, 'tipo', '')),
        }
        (verticais if eixo == 'VERTICAL' else horizontais).append(dados)
    return {
        'schema': 'caff_mob_armario_v2',
        'blender_target': '5.2.0',
        'dimensions_mm': {'width': _num(spec.largura), 'height': _num(spec.altura), 'depth': _num(spec.profundidade)},
        'assembly': str(getattr(spec, 'tipo_montagem', 'LATERAL_PASSANTE')),
        'structure': estrutura,
        'thickness': espessuras,
        'back_config': {'fixacao': str(getattr(spec, 'fundo_fixacao', 'CANAL')),
                        'recuo': _num(getattr(spec, 'fundo_recuo', 0.0))},
        'vertical_dividers': verticais,
        'shelves': horizontais,
        'drawer_banks': [{'id': str(getattr(g, 'uid', '')), 'vao': str(getattr(g, 'vao', '')),
                          'model': str(getattr(g, 'modelo', ''))} for g in gavetas or ()],
        'internos': [{'id': str(getattr(i, 'uid', '')), 'vao': str(getattr(i, 'vao', '')),
                      'tipo': str(getattr(i, 'tipo', ''))} for i in internos or ()],
        'hinged_doors': {'enabled': bool(getattr(spec, 'porta_ativa', False)),
                         'count': int(getattr(spec, 'porta_folhas', 1))},
        'sliding_doors': {'enabled': bool(getattr(spec, 'deslizante_ativa', False)),
                          'leafCount': int(getattr(spec, 'deslizante_folhas', 2)),
                          'overlap': _num(getattr(spec, 'deslizante_sobreposicao', 0.0))},
    }


def vista_valida(vista):
    """Normaliza a vista do preview para SPLIT/FRONTAL/LATERAL."""
    return vista if vista in ('SPLIT', 'FRONTAL', 'LATERAL') else 'SPLIT'


def tema_valido(tema):
    """Normaliza o tema para LIGHT/DARK."""
    return tema if tema in ('LIGHT', 'DARK') else 'LIGHT'


def alternar_tema(tema):
    """Tema oposto, para o botão da toolbar."""
    return 'DARK' if tema_valido(tema) == 'LIGHT' else 'LIGHT'
