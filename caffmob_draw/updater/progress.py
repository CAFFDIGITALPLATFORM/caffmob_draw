"""Progresso do download da atualização (030, T024).

Funções puras para o gráfico em slide: percentual legível, largura preenchida e
estado indeterminado. O desenho fica em `ui.py`.
"""

CREME = (0.96, 0.90, 0.72, 1.0)
FUNDO = (0.17, 0.17, 0.18, 1.0)


def percentual(recebidos, total):
    """0–100; total ausente/zero vira None (indeterminado)."""
    try:
        total = int(total or 0)
        recebidos = int(recebidos or 0)
    except (TypeError, ValueError):
        return None
    if total <= 0:
        return None
    return max(0.0, min(100.0, (recebidos / float(total)) * 100.0))


def rotulo_percentual(valor):
    """`37%` com inteiro; `Recebendo…` quando ainda não há total."""
    if valor is None:
        return "Recebendo…"
    return "{:.0f}%".format(max(0.0, min(100.0, float(valor))))


def largura_preenchida(largura, valor):
    if valor is None:
        return 0.0
    return max(0.0, min(float(largura), float(largura) * (float(valor) / 100.0)))


def retangulo_barra(x, y, largura, altura, valor):
    """(x, y, largura, altura) da parte preenchida; largura zero no indeterminado."""
    return (x, y, largura_preenchida(largura, valor), altura)


def retangulo_indeterminado(x, y, largura, altura, fase):
    """Bloco que desliza; `fase` em 0–1."""
    bloco = min(60.0, largura)
    return (x + max(0.0, min(1.0, float(fase))) * (largura - bloco), y, bloco, altura)
