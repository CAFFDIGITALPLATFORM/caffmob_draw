"""Reinício do Blender depois de instalar a atualização (029, T036; RF-17, D-14).

A ordem é: salvar (com a confirmação da janela), relançar com o mesmo arquivo e só então fechar. Se o relançamento
falhar, **nada fecha**: o Blender fica aberto e a janela mostra a instrução manual — perder o arquivo aberto é o risco
que a decisão D-14 evita.
"""

import subprocess

import bpy  # type: ignore

INSTRUCAO_MANUAL = "Feche o Blender e abra de novo para usar a versão nova"


def comando(arquivo=''):
    """Linha de comando do relançamento: o mesmo executável, com o arquivo aberto quando há um."""
    args = [bpy.app.binary_path]
    if arquivo:
        args.append(arquivo)
    return args


def precisa_salvar():
    return bool(getattr(bpy.data, 'is_dirty', False))


def salvar(arquivo=''):
    """(ok, motivo): salva o arquivo atual (ou em `arquivo`); erro vira motivo legível."""
    try:
        if arquivo:
            bpy.ops.wm.save_as_mainfile(filepath=arquivo)
        else:
            bpy.ops.wm.save_mainfile()
    except RuntimeError as erro:
        return False, "não foi possível salvar: {}".format(erro)
    return True, ''


def arquivo_atual():
    caminho = getattr(bpy.data, 'filepath', '') or ''
    return caminho


def reiniciar(arquivo='', abrir_processo=None, salvar_antes=True, sair=None):
    """(ok, motivo): salva quando há alteração, relança e fecha; falha no relançamento mantém o Blender aberto."""
    if salvar_antes and precisa_salvar():
        ok, motivo = salvar(arquivo_atual())
        if not ok:
            return False, motivo
    args = comando(arquivo or arquivo_atual())
    abrir = abrir_processo or (lambda linha: subprocess.Popen(linha, close_fds=True))
    try:
        abrir(args)
    except (OSError, ValueError) as erro:
        return False, "não foi possível relançar o Blender: {}. {}".format(erro, INSTRUCAO_MANUAL)
    (sair or bpy.ops.wm.quit_blender)()
    return True, ''
