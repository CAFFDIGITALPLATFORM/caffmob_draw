"""Mapa Promob → textura do addon (importador .promob, 2026-12-10). Puro (sem `bpy`).

O importador já casava códigos de chapa (`Dur_Cri_titanio_h` → `duratex/cristallo/titanio-cristallo`,
`texturas.resolver`); o que ficava para trás eram os materiais que chegam só com o nome de exibição
(`Freijó Imperial(1)`, `Cinza(5)`, `coz_branco`) e os códigos genéricos de cor (`cin_cor_001`, do
acessório da lixeira). Este módulo resolve esses casos e guarda a escolha do usuário:

- mapa curado: os nomes medidos no ELEDE, com a confiança de cada um;
- mapa do usuário: `promob_mapeamento.json` na pasta do usuário; vale para os próximos imports;
- alvo: ('catalogo', id) | ('cor', (r, g, b) 0..255) | ('metal', (r, g, b)) | ('vidro', cor),
  onde `cor` é sólida e `vidro`/`metal` descrevem o acabamento sem textura de imagem.

Nenhum material fica "(não resolvido)" sem aparecer na lista de `nao_resolvidos` com sugestão.
"""
import json
import os
import re

from . import texturas

# chave normalizada (fold, sem sufixo (N)) -> (alvo, confiança 'alta'|'media')
MAPA_CURADO = {
    'freijo imperial': (('catalogo', 'duratex/thera/freijo-imperial-thera'), 'alta'),
    'cinza': (('catalogo', 'duratex/cristallo/cinza-fossil-cristallo'), 'media'),
    'coz branco': (('catalogo', 'duratex/cristallo/branco-diamante-cristallo'), 'media'),
    'dor branco': (('catalogo', 'duratex/cristallo/branco-diamante-cristallo'), 'media'),
    'aluminio': (('metal', (0xC0, 0xC0, 0xC0)), 'alta'),
    'reflecta bronze': (('metal', (0x8C, 0x6A, 0x3C)), 'alta'),
    'acril incolor': (('vidro', 'incolor'), 'alta'),
    'coz vid pre': (('vidro', 'preto'), 'alta'),
    'dec met lis bro': (('metal', (0x8C, 0x6A, 0x3C)), 'media'),
    'cin cor 001': (('cor', (0x9A, 0x9A, 0x9A)), 'alta'),
}

ARQUIVO_MAPA = 'promob_mapeamento.json'


def normalizar(nome):
    """Chave do mapa: minúsculas sem acento, sem sufixo `(N)` e sem `(Marca)`; `_` vira espaço.

    O prefixo 'Importado · ' do material sai: a chave é o nome do Promob, não o do addon.
    """
    limpo = re.sub(r'\(\d+\)$', '', str(nome or '')).strip()
    limpo = re.sub(r'\([^)]*\)$', '', limpo).strip()
    chave = ' '.join(texturas.fold(limpo).replace('_', ' ').split())
    return chave[len('importado '):] if chave.startswith('importado ') else chave


def resolver_com_mapa(nome, itens, mapa_usuario=None):
    """(alvo, confiança, origem) ou (None, None, None).

    Ordem: mapa do usuário → mapa curado → código (`texturas.resolver`) → nome
    (`texturas.resolver_por_nome`). `origem` é 'manual' | 'curado' | 'codigo' | 'nome'.
    """
    chave = normalizar(nome)
    if mapa_usuario:
        achado = mapa_usuario.get(chave)
        if achado is not None:
            return tuple(achado[0]), achado[1], 'manual'
    curado = MAPA_CURADO.get(chave)
    if curado is not None:
        return curado[0], curado[1], 'curado'
    item, _veio = texturas.resolver(nome, itens)
    if item is not None:
        return ('catalogo', item['id']), 'alta', 'codigo'
    item, confianca = texturas.resolver_por_nome(nome, itens)
    if item is not None:
        return ('catalogo', item['id']), confianca, 'nome'
    return None, None, None


def caminho_mapa_usuario(pasta_usuario):
    return os.path.join(pasta_usuario, ARQUIVO_MAPA)


def carregar_mapa_usuario(pasta_usuario):
    """{chave: (alvo, confiança)} do usuário, ou {} quando não existe/está inválido."""
    try:
        with open(caminho_mapa_usuario(pasta_usuario), encoding='utf-8') as handle:
            dados = json.load(handle)
    except (OSError, ValueError):
        return {}
    mapa = {}
    for chave, valor in (dados or {}).items():
        if not isinstance(valor, list) or len(valor) != 2:
            continue
        alvo, confianca = valor
        if not isinstance(alvo, list) or len(alvo) != 2:
            continue
        mapa[str(chave)] = (tuple(alvo), str(confianca))
    return mapa


def gravar_mapa_usuario(pasta_usuario, mapa):
    """Grava o mapa do usuário (chave → [alvo, confiança]); devolve True ou False."""
    try:
        os.makedirs(pasta_usuario, exist_ok=True)
        with open(caminho_mapa_usuario(pasta_usuario), 'w', encoding='utf-8') as handle:
            json.dump({k: [list(v[0]), v[1]] for k, v in sorted(mapa.items())}, handle,
                      ensure_ascii=False, indent=1)
        return True
    except OSError:
        return False


def nao_resolvidos(materiais, itens, mapa_usuario=None):
    """[(nome, usos, alvo, confiança, origem)] dos materiais sem textura, com sugestão."""
    saida = []
    for mat in materiais:
        nome = mat.get('nome') or ''
        if mat.get('tem_imagem'):
            continue
        if 'não resolvido' not in nome and not nome.startswith('Importado ·'):
            continue
        alvo, confianca, origem = resolver_com_mapa(nome, itens, mapa_usuario)
        saida.append((nome, int(mat.get('usos') or 0), alvo, confianca, origem))
    return saida
