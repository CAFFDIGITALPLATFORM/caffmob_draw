"""Registro de assets 3D das ferragens do armário v2 (feature 031).

Python puro, sem `bpy` — exceto o acesso isolado a `bpy.utils.extension_path_user` em
`pasta_usuario_ferragens()`. Lê `caffmob_draw/assets/ferragens.json` e resolve o arquivo de cada modelo do
catálogo (corrediça ou dobradiça).

As malhas Hettich medidas (Sensys 8645i/8657i, Quadro V6) estão no pacote
(`assets/ferragens/`, CC BY-ND 4.0 — ver `NOTICE.md` na pasta e
`LICENSES/CC-BY-ND-4.0.txt`): entraram no repositório por decisão expressa do titular
em 2026-12-05. A pasta do usuário continua vencendo na resolução — quem tem as
malhas na pasta do usuário da extensão usa as de lá.

Ordem de resolução por modelo: **pasta do usuário** (`.../caffmob_draw/ferragens/`, tabela `usuario` do
registro) → **assets do pacote** (tabelas `corredicas`/`dobradicas` e `corredicas_quadro`) → `None`
(fallback procedural).

Arquivo ausente, registro inválido ou modelo sem arquivo (`null`) devolve `None`: o `build` usa o conjunto de
reserva procedural e a geração nunca falha por falta de asset.
"""

import json
import os

REGISTRO = ('assets', 'ferragens.json')
# Subpasta da pasta de usuário da extensão onde o usuário copia as malhas medidas
# (`bpy.utils.extension_path_user(__package__, path='ferragens')`, ver AGENTS.md).
PASTA_USUARIO = 'ferragens'

_REGISTRO_CACHE = {}


def _raiz_pacote():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pasta_usuario_ferragens():
    """Pasta de assets do usuário (`.../caffmob_draw/ferragens`), ou `None` fora do Blender.

    O único acesso a `bpy` deste módulo fica isolado aqui: o resto é Python puro e testável sem Blender.
    A pasta não precisa existir — o que importa é o arquivo dentro dela; sem Blender, devolve `None`.
    """
    try:
        import bpy  # type: ignore
        caminho = bpy.utils.extension_path_user(
            __package__.split('.')[0], path=PASTA_USUARIO, create=False)
    except (ImportError, AttributeError, TypeError, ValueError):
        return None
    return caminho or None


def carregar_registro(raiz_pacote=None):
    """Dict do registro, ou `{}` quando o arquivo falta ou está inválido.

    O registro é relido quando o arquivo muda (mtime ou tamanho); sem mudança, usa o cache.
    """
    caminho = os.path.join(raiz_pacote or _raiz_pacote(), *REGISTRO)
    try:
        marca = os.stat(caminho)
    except OSError:
        return {}
    chave = (caminho, marca.st_mtime_ns, marca.st_size)
    guardado = _REGISTRO_CACHE.get(caminho)
    if guardado is not None and guardado[0] == chave:
        return guardado[1]
    try:
        with open(caminho, encoding='utf-8') as arquivo:
            dados = json.load(arquivo)
    except (OSError, ValueError):
        return {}
    dados = dados if isinstance(dados, dict) else {}
    _REGISTRO_CACHE[caminho] = (chave, dados)
    return dados


def _arquivo_repo(relativo, raiz_pacote):
    """Caminho absoluto do asset do pacote, ou `None` quando não há entrada ou o arquivo falta."""
    if not relativo:
        return None
    caminho = os.path.join(raiz_pacote or _raiz_pacote(), *str(relativo).replace('\\', '/').split('/'))
    return caminho if os.path.exists(caminho) else None


def _arquivo_usuario(entrada, pasta_usuario):
    """Caminho absoluto do asset da tabela `usuario`, ou `None`.

    `entrada` é o dict da tabela (`{'arquivo': ...}`) e `pasta_usuario` é a pasta do usuário
    (ou `None`, que desliga a busca na pasta do usuário — comportamento antigo, só o pacote).
    """
    if not pasta_usuario or not isinstance(entrada, dict):
        return None
    nome = entrada.get('arquivo')
    if not nome:
        return None
    caminho = os.path.join(str(pasta_usuario), str(nome))
    return caminho if os.path.exists(caminho) else None


def _chave_dobradica(tipo, angulo):
    try:
        return f"{str(tipo or 'RETA').upper()}_{int(float(angulo))}"
    except (TypeError, ValueError):
        return None


def arquivo_da_corredica(codigo, registro=None, raiz_pacote=None):
    """Caminho absoluto do asset da corrediça, ou `None` (fallback procedural)."""
    dados = registro if registro is not None else carregar_registro(raiz_pacote)
    relativo = (dados.get('corredicas') or {}).get(str(codigo or '').upper())
    return _arquivo_repo(relativo, raiz_pacote)


def arquivo_da_dobradica(tipo='RETA', angulo=110, registro=None, raiz_pacote=None, pasta_usuario=None):
    """Caminho absoluto do asset da dobradiça (`TIPO_ANGULO`), ou `None` (fallback procedural).

    Pasta do usuário primeiro, depois o pacote. `pasta_usuario=None` desliga a busca na pasta do usuário.
    """
    dados = registro if registro is not None else carregar_registro(raiz_pacote)
    chave = _chave_dobradica(tipo, angulo)
    if chave is None:
        return None
    usuario = (dados.get('usuario') or {}).get('dobradicas') or {}
    achado = _arquivo_usuario(usuario.get(chave), pasta_usuario)
    if achado is not None:
        return achado
    return _arquivo_repo((dados.get('dobradicas') or {}).get(chave), raiz_pacote)


def arquivo_da_corredica_quadro(comprimento_mm, lado, registro=None, raiz_pacote=None, pasta_usuario=None):
    """Caminho absoluto da malha Quadro V6 do nominal e do lado, ou `None` (fallback procedural).

    Pasta do usuário primeiro, depois o pacote (tabela `corredicas_quadro` do registro, com as
    malhas Hettich medidas — a mesma estrutura da tabela `usuario`). `comprimento_mm` é o nominal
    (250 ou 450 têm malha medida).
    """
    dados = registro if registro is not None else carregar_registro(raiz_pacote)
    try:
        chave = f"OCULTA_QUADRO_{int(float(comprimento_mm))}"
    except (TypeError, ValueError):
        return None
    lados = ((dados.get('usuario') or {}).get('corredicas') or {}).get(chave) or {}
    achado = _arquivo_usuario(lados.get(str(lado or '').upper()), pasta_usuario)
    if achado is not None:
        return achado
    lados_repo = (dados.get('corredicas_quadro') or {}).get(chave) or {}
    entrada = lados_repo.get(str(lado or '').upper())
    if isinstance(entrada, dict):
        return _arquivo_repo(entrada.get('arquivo'), raiz_pacote)
    return None


def origem_da_dobradica(tipo='RETA', angulo=110, registro=None, raiz_pacote=None, pasta_usuario=None):
    """`('usuario'|'repo'|'fallback', artigo|None)`: de onde sai a malha da dobradiça configurada.

    `artigo` é o nome da malha Hettich (ex.: "Hettich Sensys 8645i 9071205"), ou `None`.
    No pacote, o artigo vem da tabela `usuario` da mesma chave: a malha é a mesma, só muda onde está.
    """
    dados = registro if registro is not None else carregar_registro(raiz_pacote)
    chave = _chave_dobradica(tipo, angulo)
    if chave is None:
        return ('fallback', None)
    usuario = (dados.get('usuario') or {}).get('dobradicas') or {}
    entrada = usuario.get(chave)
    if _arquivo_usuario(entrada, pasta_usuario) is not None:
        return ('usuario', entrada.get('artigo'))
    if _arquivo_repo((dados.get('dobradicas') or {}).get(chave), raiz_pacote) is not None:
        artigo = entrada.get('artigo') if isinstance(entrada, dict) else None
        return ('repo', artigo)
    return ('fallback', None)


def origem_da_corredica_quadro(comprimento_mm, lado, registro=None, raiz_pacote=None, pasta_usuario=None):
    """`('usuario'|'repo'|'fallback', artigo|None)`: de onde sai a malha Quadro V6 do nominal e do lado."""
    dados = registro if registro is not None else carregar_registro(raiz_pacote)
    try:
        chave = f"OCULTA_QUADRO_{int(float(comprimento_mm))}"
    except (TypeError, ValueError):
        return ('fallback', None)
    lados = ((dados.get('usuario') or {}).get('corredicas') or {}).get(chave) or {}
    entrada = lados.get(str(lado or '').upper())
    if _arquivo_usuario(entrada, pasta_usuario) is not None:
        return ('usuario', entrada.get('artigo'))
    lados_repo = (dados.get('corredicas_quadro') or {}).get(chave) or {}
    entrada_repo = lados_repo.get(str(lado or '').upper())
    if isinstance(entrada_repo, dict) and _arquivo_repo(entrada_repo.get('arquivo'), raiz_pacote) is not None:
        return ('repo', entrada_repo.get('artigo'))
    return ('fallback', None)
