"""Usinagens CNC por peca (spec 6).

Python puro, em milimetros. Cada peca do armario recebe a lista  com as operacoes de fabrica:

- CANAL_FUNDO_MODULO: canal do fundo do modulo nas laterais e bases, so na fixacao em canal (6,5 x 8 mm a 18 mm da
  traseira);
- CANAL_FUNDO_GAVETA: canal do fundo da gaveta nas laterais, contra-frente e traseira (6,5 x 7 mm), com a altura da
  base do modelo de corredica (10 mm na telescopica, 15 mm na oculta);
- REBAIXO_CORREDICA: recorte de 13 x 35 mm na traseira das laterais da gaveta, so na corredica oculta;
- FURO_32: pre-furos da linha de 32 mm nas laterais internas, um por gaveta, na altura do centro dela;
- DUPLAGEM: indicacao de colar duas chapas quando o tamponamento tem 36 mm.
"""

CANAL_LARGURA = {6: 6.5, 9: 9.5, 15: 15.5}
CANAL_PROFUNDIDADE_MODULO = 8.0
CANAL_DISTANCIA_TRASEIRA = 18.0
CANAL_PROFUNDIDADE_GAVETA = 7.0
REBAIXO_COMPRIMENTO = 35.0
REBAIXO_ALTURA = 13.0
LINHA_32 = 32.0


def _largura_do_canal(espessura):
    return CANAL_LARGURA.get(int(round(float(espessura or 0.0))), 6.5)


def canal_do_fundo(spec):
    """Canal do fundo do modulo, ou None quando a fixacao nao e em canal."""
    if str(getattr(spec, 'fundo_fixacao', '') or '').upper() != 'CANAL':
        return None
    return {'tipo': 'CANAL_FUNDO_MODULO',
            'largura': _largura_do_canal(getattr(spec, 'espessura_fundo', 6.0)),
            'profundidade': CANAL_PROFUNDIDADE_MODULO, 'da_traseira': CANAL_DISTANCIA_TRASEIRA}


def canal_do_fundo_gaveta(spec):
    """Canal do fundo da gaveta, com a altura da base do modelo de corredica."""
    from . import corredica as corredica_mod
    dados = corredica_mod.modelo(getattr(spec, 'corredica', ''))
    return {'tipo': 'CANAL_FUNDO_GAVETA',
            'largura': _largura_do_canal(getattr(spec, 'espessura_fundo', 6.0)),
            'profundidade': CANAL_PROFUNDIDADE_GAVETA,
            'altura_da_base': float(dados.get('fundo_subida', 10.0))}


def rebaixo(spec):
    """Rebaixo de 13 x 35 mm da corredica oculta, ou None nos outros modelos."""
    from . import corredica as corredica_mod
    if str(getattr(spec, 'corredica', '') or '').upper() != corredica_mod.OCULTA:
        return None
    return {'tipo': 'REBAIXO_CORREDICA', 'comprimento': REBAIXO_COMPRIMENTO, 'altura': REBAIXO_ALTURA}


def duplagem(spec):
    """Duplagem de duas chapas quando o tamponamento tem 36 mm, ou None."""
    espessura = float(getattr(spec, 'tamponamento_espessura', 0.0) or 0.0)
    if espessura < 36.0:
        return None
    return {'tipo': 'DUPLAGEM', 'chapas': 2, 'espessura_cada': round(espessura / 2.0, 1)}


def aplicar(pecas, spec, alturas_das_frentes=()):
    """Anexa  a cada peca e devolve a mesma lista (o Gerar grava o campo na peca)."""
    from . import nicho as nicho_mod
    from . import relevo as relevo_mod

    canal_modulo = canal_do_fundo(spec)
    canal_gaveta = canal_do_fundo_gaveta(spec)
    recorte = rebaixo(spec)
    colagem = duplagem(spec)
    furos = [{'tipo': 'FURO_32', 'z': round(float(z), 1), 'passo': LINHA_32} for z in alturas_das_frentes]
    for peca in pecas:
        papel = peca.get('papel') or ''
        lista = []
        # Nicho com LED (032): a canaleta 17x8 mm entra na usinagem da peça que recebe a fita.
        lista.extend(nicho_mod.usinagens_da_peca(spec, papel))
        # Frente perfilada (032, decisão 13): a operação CNC do relevo da folha — o mesmo módulo
        # que gera a geometria, para a usinagem nunca discordar da folha desenhada.
        if papel in ('PORTA', 'FRENTE_GAVETA'):
            lista.extend(relevo_mod.usinagens_da_folha(spec, peca))
        if papel == 'LATERAL':
            if canal_modulo is not None:
                lista.append(dict(canal_modulo))
            lista.extend(dict(item) for item in furos)
        elif papel in ('BASE_INF', 'BASE_SUP'):
            if canal_modulo is not None:
                lista.append(dict(canal_modulo))
        elif papel == 'GAV_LATERAL':
            lista.append(dict(canal_gaveta))
            if recorte is not None:
                lista.append(dict(recorte))
        elif papel in ('GAV_CFRE', 'GAV_TRAS', 'GAV_FUNDO'):
            lista.append(dict(canal_gaveta))
        elif papel.startswith('ENG_') and colagem is not None:
            lista.append(dict(colagem))
        peca['usinagens'] = lista
    return pecas
