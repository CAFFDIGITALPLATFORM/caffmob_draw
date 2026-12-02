"""Índice de extensões do MOBI: leitura, comparação de versão e escolha do pacote (029, T026; RF-15, RF-18).

Tudo o que não precisa de rede é puro e testável sem `bpy`; o `GET` fica em `buscar`, com o `User-Agent` do Blender
montado a partir da versão em uso — a borda do MOBI responde 403 para `curl`/`requests` padrão (interface §2).

O formato vem do índice real gravado em `tests/fixtures/mobi_index_029.json`: `{"version": "v1", "blocklist": [],
"data": [item, ...]}`, um item por plataforma, com `archive_url` relativa (`./caffmob_draw-1.39.0-windows_x64.zip`).
"""

import json
import platform
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Optional

URL_OFICIAL = 'https://mobi.caff.digital/blender/extensoes/index.json'
ID = 'caffmob_draw'
TIMEOUT = 3.0                              # RN-17/RNF: não travar o startup
MAX_INDICE = 1024 * 1024                   # 1 MiB defensivo; o índice real tem ~5 KB
# O pacote real do MOBI tem ~168 MB por plataforma (fixture de 2026-12-02, 1.39.0) — o limite defensivo é bem acima
# disso; o valor de 64 MiB do documento de interface recusaria o pacote verdadeiro.
MAX_PACOTE = 512 * 1024 * 1024

PLATAFORMAS = ('linux-x64', 'linux-arm64', 'windows-x64', 'windows-arm64', 'macos-x64', 'macos-arm64')

_SISTEMAS = {'win32': 'Windows', 'darwin': 'Darwin'}
_ARQUITETURAS = {'amd64': 'AMD64', 'x86_64': 'x86_64', 'arm64': 'arm64', 'aarch64': 'arm64'}


def plataforma_local(sistema=None, maquina=None):
    """`windows-x64`… a partir de `sys.platform` e `platform.machine()` (interface §7)."""
    sistema = (sistema if sistema is not None else sys.platform).lower()
    maquina = (maquina if maquina is not None else platform.machine()).lower()
    if sistema.startswith('win'):
        base = 'windows'
    elif sistema == 'darwin':
        base = 'macos'
    elif sistema.startswith('linux'):
        base = 'linux'
    else:
        return ''
    if maquina in ('arm64', 'aarch64'):
        return base + '-arm64'
    if maquina in ('amd64', 'x86_64', 'x64', 'i386', 'i686'):
        return base + '-x64'
    return ''


def user_agent(versao_blender, sistema=None, maquina=None):
    """`Blender/5.2.2 (Windows AMD64; cycle=release)` — nunca escrito à mão no código que chama."""
    sistema = (sistema if sistema is not None else sys.platform).lower()
    maquina = (maquina if maquina is not None else platform.machine()).lower()
    nome = _SISTEMAS.get(sistema, 'Linux' if sistema.startswith('linux') else sistema)
    return f"Blender/{versao_blender} ({nome} {_ARQUITETURAS.get(maquina, maquina)}; cycle=release)"


def versao_tupla(texto):
    """(maior, menor, micro) de `X.Y.Z`; partes ausentes ou não numéricas valem 0."""
    partes = []
    for pedaco in str(texto or '').split('.'):
        digitos = ''.join(c for c in pedaco if c.isdigit())
        partes.append(int(digitos) if digitos else 0)
    while len(partes) < 3:
        partes.append(0)
    return tuple(partes[:3])


def versao_maior(remota, local):
    """True só quando `remota` é estritamente maior — versão igual ou menor não atualiza (RN-17)."""
    return versao_tupla(remota) > versao_tupla(local)


def carregar(dados):
    """Índice já lido; levanta ValueError com motivo em português quando o corpo não serve."""
    if len(dados) > MAX_INDICE:
        raise ValueError("índice grande demais ({} bytes)".format(len(dados)))
    try:
        indice = json.loads(dados.decode('utf-8') if isinstance(dados, (bytes, bytearray)) else dados)
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise ValueError("índice não é JSON válido: {}".format(erro)) from erro
    if not isinstance(indice, dict) or not isinstance(indice.get('data'), list):
        raise ValueError("índice sem a lista `data`")
    return indice


def itens_do_addon(indice, id_=ID):
    """Itens do índice com o `id` do add-on; outro id é ignorado (RF-18)."""
    return [item for item in (indice or {}).get('data', []) if item.get('id') == id_]


def resolver_url(base, archive_url):
    """`./pacote.zip` resolvido contra a URL do índice; URL absoluta passa igual (interface §3)."""
    return urllib.parse.urljoin(base, archive_url or '')


def item_do_indice(indice, plataforma, versao_blender, versao_local, id_=ID, base=URL_OFICIAL):
    """(item, motivo): o pacote da plataforma local, já filtrando versão e Blender mínimo.

    `motivo` vazio quando há item; senão explica a recusa (RF-19). `item` volta com `url` absoluta.
    """
    itens = itens_do_addon(indice, id_)
    if not itens:
        return None, "o add-on não está no índice"
    da_plataforma = [item for item in itens if plataforma in (item.get('platforms') or ())]
    if not da_plataforma:
        return None, "não há pacote para a plataforma {}".format(plataforma or 'desconhecida')
    compativeis = [item for item in da_plataforma
                   if not versao_maior(item.get('blender_version_min'), versao_blender)]
    if not compativeis:
        minima = min((item.get('blender_version_min') or '?') for item in da_plataforma)
        return None, "a versão publicada pede Blender {} ou mais novo".format(minima)
    mais_novo = max(compativeis, key=lambda item: versao_tupla(item.get('version')))
    if not versao_maior(mais_novo.get('version'), versao_local):
        return None, "já está na versão mais nova ({})".format(versao_local)
    escolhido = dict(mais_novo)
    escolhido['url'] = resolver_url(base, escolhido.get('archive_url'))
    return escolhido, ''


def buscar(url=URL_OFICIAL, abrir=None):
    """(índice, motivo): `GET` do índice com o `User-Agent` do Blender; motivo vazio quando deu certo.

    `abrir` permite trocar o transporte nos testes (`abrir(url, timeout, user_agent) -> bytes`).
    """
    pedido = urllib.request.Request(url, headers={'User-Agent': user_agent(_versao_blender()),
                                                  'Accept': 'application/json'})
    try:
        if abrir is not None:
            return carregar(abrir(url, TIMEOUT, user_agent(_versao_blender()))), ''
        with urllib.request.urlopen(pedido, timeout=TIMEOUT) as resposta:
            return carregar(resposta.read(MAX_INDICE)), ''
    except urllib.error.HTTPError as erro:
        return None, "verificação indisponível ({})".format(erro.code)
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        return None, "verificação indisponível: {}".format(getattr(erro, 'reason', erro))
    except ValueError as erro:
        return None, str(erro)


def _versao_blender():
    try:
        import bpy  # type: ignore
        return bpy.app.version_string
    except Exception:                                     # noqa: BLE001 - fora do Blender (testes)
        return '5.2.0'


@dataclass
class Verificacao:
    """Resultado da verificação de atualização: o que instalar ou por que não instalar."""

    disponivel: bool = False
    item: Optional[dict] = None
    motivo: str = ''
    plataforma: str = ''
    versao_remota: str = ''

    def package_url(self):
        return (self.item or {}).get('url', '')


def verificar(versao_local, versao_blender=None, url=URL_OFICIAL, plataforma=None, abrir=None):
    """Verificação completa: busca, filtra e decide se há versão maior para a plataforma local (RF-15)."""
    plataforma = plataforma if plataforma is not None else plataforma_local()
    indice, motivo = buscar(url, abrir=abrir)
    if indice is None:
        return Verificacao(motivo=motivo, plataforma=plataforma)
    item, motivo = item_do_indice(indice, plataforma, versao_blender or _versao_blender(), versao_local, base=url)
    if item is None:
        return Verificacao(motivo=motivo, plataforma=plataforma)
    return Verificacao(disponivel=True, item=item, plataforma=plataforma, versao_remota=item.get('version', ''))
