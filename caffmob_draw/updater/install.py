"""Instalação da atualização conferida (029, T028; RF-17, RF-18, D-14).

Regras que este módulo garante:

- o zip é conferido por **tamanho** e **sha256** antes de qualquer escrita; hash divergente apaga o parcial e não
  instala (interface §4);
- o pacote precisa de `blender_manifest.toml` na raiz e do mesmo `id` do add-on — pacote de outro add-on é recusado;
- a versão anterior é guardada num backup ao lado (`<destino>/.backup/<id>-<versao>`) e restaurada se a troca falhar;
- o destino é o diretório de extensões do **usuário** (`bpy.utils.user_resource('EXTENSIONS')`), nunca o pacote em uso.
"""

import hashlib
import os
import shutil
import time
import zipfile
from pathlib import PurePosixPath

ID_PADRAO = 'caffmob_draw'
MANIFESTO = 'blender_manifest.toml'


def tamanho(caminho):
    return os.path.getsize(caminho)


def sha256(caminho):
    """`sha256:<64 hex>` do arquivo, no mesmo formato do índice."""
    resumo = hashlib.sha256()
    with open(caminho, 'rb') as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b''):
            resumo.update(bloco)
    return 'sha256:' + resumo.hexdigest()


def conferir_pacote(caminho, tamanho_esperado=0, hash_esperado=''):
    """Motivo da recusa (string vazia quando o arquivo confere)."""
    if not os.path.isfile(caminho):
        return "pacote não encontrado em {}".format(caminho)
    if tamanho_esperado and tamanho(caminho) != int(tamanho_esperado):
        return "tamanho divergente: {} bytes no disco, {} no índice".format(tamanho(caminho), tamanho_esperado)
    if hash_esperado and sha256(caminho) != hash_esperado:
        return "sha256 divergente: o pacote baixado não é o publicado"
    return ''


def nomes_seguros(nomes):
    """False quando o zip tenta sair do diretório de extração (zip slip)."""
    for nome in nomes:
        caminho = PurePosixPath(str(nome))
        if caminho.is_absolute() or '..' in caminho.parts:
            return False
    return True


def ler_manifesto(caminho_zip):
    """(id, versão, motivo): manifesto na raiz do zip; motivo explica quando o pacote não serve."""
    if not zipfile.is_zipfile(caminho_zip):
        return '', '', "o arquivo baixado não é um zip"
    with zipfile.ZipFile(caminho_zip) as pacote:
        nomes = pacote.namelist()
        if not nomes_seguros(nomes):
            return '', '', "zip com caminho inseguro"
        if MANIFESTO not in nomes:
            return '', '', "zip sem {} na raiz".format(MANIFESTO)
        texto = pacote.read(MANIFESTO).decode('utf-8', 'replace')
    ident, versao = '', ''
    for linha in texto.splitlines():
        chave, _, valor = linha.partition('=')
        chave = chave.strip()
        valor = valor.strip().strip('"').strip("'")
        if chave == 'id':
            ident = valor
        elif chave == 'version':
            versao = valor
    if not ident:
        return '', versao, "manifesto sem `id`"
    return ident, versao, ''


def destino_extensoes():
    """`<extensões do usuário>/user_default` — onde o Blender instala extensão de usuário (nunca o pacote em uso)."""
    import bpy  # type: ignore

    base = bpy.utils.user_resource('EXTENSIONS', path='user_default', create=True)
    return base


def _pasta_livre(base, nome):
    """Diretório temporário único ao lado do destino (mesmo volume para o `os.replace`)."""
    candidato = os.path.join(base, '{}.novo.{}'.format(nome, int(time.time() * 1000)))
    os.makedirs(candidato, exist_ok=False)
    return candidato


def instalar(caminho_zip, destino, id_=ID_PADRAO, tamanho_esperado=0, hash_esperado='', versao_esperada=''):
    """(pasta instalada ou '', motivo): confere, extrai e troca o pacote, com backup da versão anterior.

    `destino` é o diretório que **contém** a pasta do add-on (por exemplo `<extensões>/user_default`). Nada é escrito
    antes de o pacote passar por tamanho, hash, zip e manifesto.
    """
    motivo = conferir_pacote(caminho_zip, tamanho_esperado, hash_esperado)
    if motivo:
        _descartar(caminho_zip)
        return '', motivo
    ident, versao, motivo = ler_manifesto(caminho_zip)
    if motivo:
        return '', motivo
    if ident != id_:
        return '', "pacote de outro add-on ({}); esperado {}".format(ident, id_)
    if versao_esperada and versao != versao_esperada:
        return '', "versão do pacote ({}) diferente da publicada ({})".format(versao, versao_esperada)
    os.makedirs(destino, exist_ok=True)
    alvo = os.path.join(destino, id_)
    estagio = _pasta_livre(destino, id_)
    try:
        with zipfile.ZipFile(caminho_zip) as pacote:
            if not nomes_seguros(pacote.namelist()):
                raise ValueError("zip com caminho inseguro")
            pacote.extractall(estagio)
        if not os.path.isfile(os.path.join(estagio, MANIFESTO)):
            raise ValueError("zip sem {} na raiz".format(MANIFESTO))
        backup = _guardar_anterior(alvo, destino, id_)
        if os.path.isdir(alvo):
            shutil.rmtree(alvo)
        os.replace(estagio, alvo)
    except (OSError, zipfile.BadZipFile, ValueError) as erro:
        shutil.rmtree(estagio, ignore_errors=True)
        _restaurar(alvo, backup)
        return '', "falha ao instalar: {}".format(erro)
    _descartar(caminho_zip)
    return alvo, ''


def _guardar_anterior(alvo, destino, id_):
    """Copia a instalação atual para `<destino>/.backup/<id>-<versao instalada>`; devolve o caminho (ou '').

    O nome é a versão que está sendo **substituída**, lida do manifesto dela — "anterior" sem manifesto.
    """
    if not os.path.isdir(alvo):
        return ''
    versao = ''
    caminho_manifesto = os.path.join(alvo, MANIFESTO)
    if os.path.isfile(caminho_manifesto):
        try:
            with open(caminho_manifesto, encoding='utf-8') as arquivo:
                for linha in arquivo:
                    chave, _, valor = linha.partition('=')
                    if chave.strip() == 'version':
                        versao = valor.strip().strip('"').strip("'")
        except OSError:
            versao = ''
    raiz = os.path.join(destino, '.backup')
    os.makedirs(raiz, exist_ok=True)
    pasta = os.path.join(raiz, '{}-{}'.format(id_, versao or 'anterior'))
    if os.path.isdir(pasta):
        shutil.rmtree(pasta)
    shutil.copytree(alvo, pasta)
    return pasta


def _restaurar(alvo, backup):
    if backup and os.path.isdir(backup) and not os.path.isdir(alvo):
        shutil.copytree(backup, alvo)


def _descartar(caminho):
    """Apaga o pacote baixado (sucesso ou recusa): parcial nunca fica para trás."""
    try:
        if caminho and os.path.isfile(caminho):
            os.remove(caminho)
    except OSError:
        pass
