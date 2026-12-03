"""Itens da tela inicial, sem `bpy` (030, T017).

O desenho nativo (menu/popup) consome esta lista. Manter o modelo puro permite
testar o conteúdo e a ordem sem abrir o Blender.
"""

from dataclasses import dataclass

from .state import MENSAGEM_GRATUITO, PLANO_GRATUITO, url_bug, url_contribuicao


@dataclass(frozen=True)
class ItemMenu:
    id: str
    rotulo: str
    acao: str
    habilitado: bool = True
    detalhe: str = ""


def montar_itens(estado):
    """Itens na ordem da tela inicial: contribuir, bug, premium e continuar."""
    itens = [
        ItemMenu("contribuir", "Contribuir com o CAFFMob Draw", "abrir_contribuicao", True,
                 url_contribuicao(estado.base_url)),
        ItemMenu("bug", "Relatar um bug", "abrir_bug", True, url_bug(estado.base_url)),
    ]
    if estado.premium:
        itens.append(ItemMenu("premium", "Premium ativo", "emblema_premium", False,
                              "Obrigado por apoiar o desenvolvimento."))
    else:
        itens.append(ItemMenu("premium", "Ativar chave premium", "ativar_premium", True, ""))
        itens.append(ItemMenu("gratuito", PLANO_GRATUITO, "continuar_gratuito", True, MENSAGEM_GRATUITO))
    itens.append(ItemMenu("continuar", "Continuar", "continuar", True, ""))
    return itens


def emblema(estado):
    """Texto do emblema; vazio quando não há premium."""
    return "Premium" if estado.premium else ""


def resumo(estado):
    if estado.premium:
        return "CAFFMob Draw · Premium"
    return "CAFFMob Draw · Gratuito"
