"""Política visual do estado premium (030, T013).

O premium muda o aviso e o emblema, nunca remove o botão de contribuição.
"""


def deve_mostrar_aviso(estado):
    return not bool(getattr(estado, "ativo", False))


def mostrar_emblema(estado):
    return bool(getattr(estado, "ativo", False))


def rotulo_estado(estado):
    return "Premium" if mostrar_emblema(estado) else "Gratuito"


def pode_contribuir(_estado=None):
    return True


def texto_contribuicao(estado):
    if mostrar_emblema(estado):
        return "Obrigado por apoiar o CAFFMob Draw. Você pode contribuir novamente quando quiser."
    return "O addon é gratuito. Contribua se puder; quem contribui recebe a chave premium."
