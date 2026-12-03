"""Estado e textos da tela inicial (030, T016).

Sem `bpy`: o mesmo módulo serve ao addon, aos testes e ao desenho nativo.
"""

from dataclasses import dataclass

VALORES = (0, 47, 87, 320)
VALOR_PADRAO = 87
PLANO_GRATUITO = "Gratuito"
MENSAGEM_GRATUITO = (
    "Este é o plano Gratuito: um presente para você usar agora e ajudar no "
    "desenvolvimento quando puder."
)
CAMINHO_CONTRIBUICAO = "/draw#contribuir"
CAMINHO_BUG = "/draw#relatar-bug"


@dataclass(frozen=True)
class EstadoInicial:
    """O que a tela inicial precisa saber para se desenhar."""

    premium: bool = False
    chave: str = ""
    base_url: str = "https://mobi.caff.digital"
    mostrar_contribuicao: bool = True
    mostrar_bug: bool = True


def montar_estado(premium=False, chave="", base_url="https://mobi.caff.digital"):
    return EstadoInicial(
        premium=bool(premium),
        chave=str(chave or ""),
        base_url=str(base_url or "https://mobi.caff.digital").rstrip("/"),
    )


def plano_gratuito():
    """Par rótulo/descrição do plano de R$ 0,00."""
    return {"nome": PLANO_GRATUITO, "valor": 0, "descricao": MENSAGEM_GRATUITO}


def rotulo_valor(valor):
    """Rótulo em reais; zero é sempre o nome do plano, não 'R$ 0'."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        numero = 0.0
    if numero <= 0:
        return PLANO_GRATUITO
    return "R$ {:.2f}".format(numero).replace(".", ",")


def url_contribuicao(base_url="https://mobi.caff.digital"):
    return "{}{}".format(str(base_url or "").rstrip("/"), CAMINHO_CONTRIBUICAO)


def url_bug(base_url="https://mobi.caff.digital"):
    return "{}{}".format(str(base_url or "").rstrip("/"), CAMINHO_BUG)
