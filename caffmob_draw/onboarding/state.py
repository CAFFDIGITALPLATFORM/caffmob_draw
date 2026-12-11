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


def precisa_mostrar_boas_vindas(versao_atual, versao_vista):
    """True na primeira instalação e quando a versão mudou ('' = nunca vista)."""
    atual = str(versao_atual or "").strip()
    vista = str(versao_vista or "").strip()
    return bool(atual) and atual != vista


def extrair_secao_changelog(versao, texto):
    """Linhas da seção `## <versao>` do CHANGELOG (sem o título); [] quando não há."""
    versao = str(versao or "").strip()
    linhas = []
    dentro = False
    for linha in (texto or "").splitlines():
        titulo = linha.strip()
        if titulo.startswith("## "):
            if dentro:
                break
            if titulo[3:].strip().split(" ")[0] == versao:
                dentro = True
            continue
        if dentro:
            linhas.append(linha)
    while linhas and not linhas[0].strip():
        linhas.pop(0)
    while linhas and not linhas[-1].strip():
        linhas.pop()
    return linhas


# Novidades exibidas nas boas-vindas da versão corrente (030, boas-vindas por versão).
# O pacote instalado NÃO carrega o CHANGELOG.md da raiz (o build só empacota
# `caffmob_draw/`), então o resumo curto do popup vive aqui; o CHANGELOG.md da
# raiz continua sendo o registro completo. Ao lançar uma versão, atualize
# NOVIDADES_VERSAO e NOVIDADES junto com o manifesto e o CHANGELOG.md.
NOVIDADES_VERSAO = "1.53.1"
NOVIDADES = (
    "Importar projeto .Promob: ferragens no lugar, texturas associadas às marcas do addon e armário salvo direto na Biblioteca.",
    "Armário curvo nativo e conversão do importado em armário editável, com medidas, portas e gavetas.",
    "Portas novas: sanfonada, camarão, escamoteável e pivotante, com troca rápida no menu e diagrama 2D da abertura ao vivo.",
    "Geladeira 454 L, micro-ondas, forno, coifa, cooktop, lixeiras e nichos embutidos na Biblioteca.",
    "Editor de ÁREA para desenhar regiões na parede e janela Sol e Céu com gerenciamento de cores.",
    "Gaveteiro sem buraco no topo (régua frontal) e contorno do L seguindo o objeto, não o origin.",
)


def novidades_da_versao(versao):
    """Linhas curtas das novidades da versão; [] quando não há resumo para ela."""
    if str(versao or "").strip() == NOVIDADES_VERSAO:
        return list(NOVIDADES)
    return []
