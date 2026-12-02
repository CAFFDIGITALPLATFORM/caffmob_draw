"""Ensaio do updater contra um índice falso local (029, T041; RF-15..RF-18).

Roda com interface ou em `--background`, servindo o diretório de fixtures por HTTP em `127.0.0.1` (porta livre): o
caminho de rede, o `User-Agent`, o download em thread, o hash, a versão e o pacote de outro `id` são exercitados de
verdade, sem tocar no índice oficial.

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_updater.py
"""

import functools
import http.server
import os
import sys
import tempfile
import threading
import zipfile

import bpy  # type: ignore

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from caffmob_draw import updater  # noqa: E402
from caffmob_draw.updater import download, index, install, props, restart, ui  # noqa: E402

FIXTURES = os.path.join(RAIZ, 'tests', 'fixtures')
OK = [0]
FALHAS = []


def checar(condicao, mensagem):
    if condicao:
        OK[0] += 1
        print('OK', mensagem)
    else:
        FALHAS.append(mensagem)
        print('FALHA', mensagem)


def servidor(diretorio):
    """(httpd, url base) servindo `diretorio` em 127.0.0.1 com uma porta livre."""
    manipulador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=diretorio)
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), manipulador)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, 'http://127.0.0.1:{}'.format(httpd.server_address[1])


def montar_zip(caminho, ident='caffmob_draw', versao='1.40.0'):
    with zipfile.ZipFile(caminho, 'w') as pacote:
        pacote.writestr('blender_manifest.toml',
                        'schema_version = "1.0.0"\nid = "{}"\nversion = "{}"\nname = "Teste"\n'.format(ident, versao))
        pacote.writestr('__init__.py', '')
    return caminho


def principal():
    updater.register()
    checar(hasattr(bpy.types.WindowManager, 'btm_updater'), 'estado de sessão do updater registrado')
    estado_inicial = bpy.context.window_manager.btm_updater
    checar(estado_inicial is not None and estado_inicial.status == 'OCIOSO', 'estado de sessão inicia em OCIOSO')

    pasta = tempfile.mkdtemp(prefix='btm_updater_029_')
    montar_zip(os.path.join(pasta, 'caffmob_draw-1.40.0.zip'), versao='1.40.0')
    montar_zip(os.path.join(pasta, 'caffmob_draw-1.40.0-outro.zip'), ident='outro_addon')
    for nome in ('mobi_index_029.json', 'mobi_index_029_hash_divergente.json', 'mobi_index_029_sem_plataforma.json'):
        with open(os.path.join(FIXTURES, nome), 'rb') as origem, open(os.path.join(pasta, nome), 'wb') as saida:
            saida.write(origem.read())

    httpd, base = servidor(pasta)
    try:
        url = base + '/mobi_index_029.json'
        # 1. índice real do MOBI, sem tocar no oficial: a versão local 1.39.0 já é a publicada.
        igual = index.verificar('1.39.0', '5.2.2', url=url, plataforma='windows-x64')
        checar(not igual.disponivel and 'mais nova' in igual.motivo, 'versão igual não oferece atualização')

        # 2. versão local menor: oferece o pacote da plataforma, com url absoluta resolvida contra o índice.
        nova = index.verificar('1.38.0', '5.2.2', url=url, plataforma='windows-x64')
        checar(nova.disponivel and nova.versao_remota == '1.39.0', 'versão maior aparece com 1.39.0')
        checar(nova.package_url().startswith(base), 'archive_url resolvida contra a url do índice')
        checar(nova.item.get('archive_size') == 168181810, 'tamanho do pacote lido do índice')

        # 3. plataforma sem item: motivo com a plataforma detectada.
        vazio = index.verificar('1.38.0', '5.2.2', url=base + '/mobi_index_029_sem_plataforma.json',
                                plataforma='windows-x64')
        checar(not vazio.disponivel and 'windows-x64' in vazio.motivo, 'plataforma ausente recusada com motivo')

        # 4. download em thread pela rede local, com Content-Length.
        endereco = base + '/caffmob_draw-1.40.0.zip'
        baixando = download.Download(endereco, os.path.join(pasta, 'baixado.zip'),
                                     user_agent=index.user_agent('5.2.2', 'win32', 'AMD64'))
        baixando.iniciar()
        checar(baixando.aguardar(10.0) and not baixando.erro, 'download concluiu pela rede local')
        checar(baixando.total > 0 and baixando.recebidos == baixando.total, 'barra determinada: bytes recebidos = total')

        # 5. instalação conferida, com backup. O tamanho e o hash são lidos **antes** da chamada: `instalar` apaga o
        #    zip ao terminar (sucesso ou recusa), e o argumento não pode depender de um arquivo já removido.
        destino = os.path.join(pasta, 'extensoes')
        os.makedirs(os.path.join(destino, 'caffmob_draw'))
        baixado = baixando.destino
        tamanho_baixado = install.tamanho(baixado)
        hash_baixado = install.sha256(baixado)
        pasta_instalada, motivo = install.instalar(baixado, destino, tamanho_esperado=tamanho_baixado,
                                                   hash_esperado=hash_baixado, versao_esperada='1.40.0')
        checar(pasta_instalada != '' and motivo == '', 'pacote conferido instalado em {}'.format(destino))
        checar(not os.path.exists(baixado), 'o zip instalado é descartado depois da troca')
        checar(os.path.isdir(os.path.join(destino, '.backup', 'caffmob_draw-anterior')), 'versão anterior guardada')

        # 6. hash divergente: recusa, apaga o parcial e não oferece reinício.
        verificacao = index.verificar('1.38.0', '5.2.2', url=base + '/mobi_index_029_hash_divergente.json',
                                      plataforma='windows-x64')
        copia = os.path.join(pasta, 'divergente.zip')
        with open(os.path.join(pasta, 'caffmob_draw-1.40.0.zip'), 'rb') as origem, open(copia, 'wb') as saida:
            saida.write(origem.read())
        grupo = props.guardar_verificacao(verificacao)
        instalada, motivo = install.instalar(copia, destino,
                                             hash_esperado=verificacao.item.get('archive_hash'))
        checar(instalada == '' and 'sha256' in motivo, 'hash divergente recusado')
        checar(grupo is not None and grupo.status != 'PRONTO', 'hash divergente não chega a PRONTO (sem reinício)')
        checar(not os.path.exists(copia), 'parcial do hash divergente apagado')

        # 7. pacote de outro id: recusado mesmo com hash bom.
        outro = os.path.join(pasta, 'caffmob_draw-1.40.0-outro.zip')
        instalada, motivo = install.instalar(outro, destino, hash_esperado=install.sha256(outro))
        checar(instalada == '' and 'outro add-on' in motivo, 'pacote de outro id recusado')

        # 8. sem rede: a verificação falha com motivo e não instala nada.
        morto, base_morta = servidor(pasta)
        porta = morto.server_address[1]
        morto.shutdown()
        sem_rede = index.verificar('1.38.0', '5.2.2', url='http://127.0.0.1:{}/mobi_index_029.json'.format(porta),
                                   plataforma='windows-x64')
        checar(not sem_rede.disponivel and 'indisponível' in sem_rede.motivo, 'rede fora: motivo legível, nada instalado')

        # 9. diálogo: botões e "Não" sem reiniciar.
        regiao = type('Regiao', (), {'width': 800, 'height': 600})()
        caixas = ui.botoes(regiao)
        centro = (caixas['NAO'][0] + 5.0, caixas['NAO'][1] + 5.0)
        checar(ui.acao_no_ponto(regiao, *centro, 'PERGUNTA') == 'NAO', 'clique no Não é reconhecido')
        checar(ui.acao_no_ponto(regiao, 2.0, 2.0, 'PERGUNTA') == '', 'clique fora dos botões não age')
        checar(restart.comando('C:/tmp/arquivo.blend')[-1] == 'C:/tmp/arquivo.blend', 'reinício relança com o arquivo')
        tentativas = []
        falhou, motivo = restart.reiniciar(salvar_antes=False, abrir_processo=lambda linha: tentativas.append(linha),
                                          sair=lambda: tentativas.append('saiu'))
        checar(falhou and tentativas[-1] == 'saiu', 'reinício com relançamento bem-sucedido fecha o Blender')
        recusado, motivo = restart.reiniciar(salvar_antes=False,
                                            abrir_processo=lambda linha: (_ for _ in ()).throw(OSError('sem exe')),
                                            sair=lambda: tentativas.append('saiu de novo'))
        checar(not recusado and 'feche o blender' in motivo.lower(), 'relançamento falho mantém o Blender aberto e instrui')
    finally:
        httpd.shutdown()

    print('RESULTADO falhas={} ok={}'.format(len(FALHAS), OK[0]))
    if FALHAS:
        raise SystemExit(1)


principal()
