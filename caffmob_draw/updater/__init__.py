"""Atualização do add-on pela fonte oficial (029, onda 2; RF-15..RF-18, D-12..D-14).

- `index.py`: índice do MOBI (puro no que dá), `User-Agent` do Blender, comparação de versão e escolha do pacote;
- `download.py`: thread com `Content-Length`, cancelamento e parcial sempre descartado;
- `install.py`: tamanho, sha256, manifesto, backup e troca no diretório de extensões do usuário;
- `props.py`: preferências (`verificar_no_startup`, `canal`, `ultima_verificacao`) e estado de sessão;
- `ui.py`: diálogo Sim/Não e barra desenhada; `restart.py`: salvar, relançar e fechar.

A verificação do startup roda **uma vez por sessão**, em thread, e entrega o resultado por `bpy.app.timers`: falha de
rede só aparece no console e nunca bloqueia a abertura do Blender (RN-17).
"""

import datetime
import os
import threading

import bpy  # type: ignore

from . import download, index, install, props, restart, ui  # noqa: F401  (módulos públicos do pacote)

_estado = {'agendada': False, 'pacote': None, 'falhou': '', 'avisada': ''}


def versao_local():
    """Versão do add-on instalado, lida do `blender_manifest.toml` ao lado do pacote."""
    caminho = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'blender_manifest.toml')
    try:
        with open(caminho, encoding='utf-8') as arquivo:
            for linha in arquivo:
                chave, _, valor = linha.partition('=')
                if chave.strip() == 'version':
                    return valor.strip().strip('"').strip("'")
    except OSError:
        pass
    return ''


def iniciar_verificacao(context=None, forcar=False):
    """Verificação síncrona (preferências): a `Verificacao` do índice, ou None sem conexão.

    `forcar` ignora a marca de "já verificou nesta sessão"; a comparação em si é sempre read-only.
    """
    pacote = index.verificar(versao_local(), bpy.app.version_string)
    props.guardar_verificacao(pacote, context)
    prefs = props.prefs(context)
    if prefs is not None:
        prefs.ultima_verificacao = datetime.datetime.now().isoformat(timespec='seconds')
    return pacote


def iniciar_verificacao_no_startup(context=None):
    """Agenda a verificação única por sessão em thread; devolve False quando não há o que fazer."""
    prefs = props.prefs(context)
    if prefs is not None and not prefs.verificar_no_startup:
        return False
    if _estado['agendada']:
        return False
    _estado['agendada'] = True
    _estado['pacote'] = None
    _estado['falhou'] = ''

    def _trabalho():
        try:
            _estado['pacote'] = index.verificar(versao_local(), bpy.app.version_string)
        except Exception as erro:                          # noqa: BLE001 - falha registrada, startup segue
            _estado['falhou'] = str(erro)
            print('[CAFFMob] verificação de atualização falhou:', erro)

    threading.Thread(target=_trabalho, name='btm-updater-check', daemon=True).start()
    bpy.app.timers.register(_entregar_verificacao, first_interval=0.5)
    return True


def _entregar_verificacao():
    """Timer do thread principal: entrega o resultado do startup (uma vez)."""
    pacote = _estado['pacote']
    if _estado['falhou']:
        return None
    if pacote is None:
        return 0.5
    prefs = props.prefs()
    if prefs is not None:
        prefs.ultima_verificacao = datetime.datetime.now().isoformat(timespec='seconds')
    props.guardar_verificacao(pacote)
    if not pacote.disponivel:
        return None
    grupo = props.estado()
    if grupo is not None and grupo.dispensada_versao == pacote.versao_remota:
        return None
    try:
        ui.abrir(bpy.context, pacote)
    except Exception as erro:                              # noqa: BLE001 - abrir o diálogo não pode derrubar nada
        print('[CAFFMob] não foi possível abrir o diálogo de atualização:', erro)
    return None


def register():
    props.register()
    ui.register()


def unregister():
    ui.unregister()
    props.unregister()
