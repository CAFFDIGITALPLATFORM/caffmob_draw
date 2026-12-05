"""Módulo misto lado a lado: portas e gavetas em colunas, com o lado à escolha do usuário.

Python puro, em milímetros, sem `bpy` (como `direcao.py`): o lado da coluna de gavetas, a posição
da divisória fixa (montante) e o espelho da estrutura quando o lado muda no painel. O `galeria_v2`
usa estas funções na inserção e no Gerar; o `build.pecas` desenha as colunas a partir da estrutura
gravada.
"""

from dataclasses import replace

from . import vaos as vaos_mod

LADO_PADRAO = 'DIREITA'
LADOS = ('DIREITA', 'ESQUERDA')

# Dobradiça da porta do misto (Leonardo, 2026-12-04): o projetista escolhe de que lado da coluna das
# portas fica a dobradiça — PADRAO segue `porta_dobradica` (comportamento atual), EXTERNA é a borda
# externa do armário e DIVISORIA é a borda junto à divisória fixa.
DOBRADICA_PADRAO = 'PADRAO'
DOBRADICA_OPCOES = ('PADRAO', 'EXTERNA', 'DIVISORIA')


def normalizar_lado(lado):
    """'ESQUERDA' ou 'DIREITA' (qualquer outro valor volta ao padrão, as gavetas à direita)."""
    return 'ESQUERDA' if str(lado or '').upper() == 'ESQUERDA' else LADO_PADRAO


def normalizar_dobradica(valor):
    """'PADRAO', 'EXTERNA' ou 'DIVISORIA' (qualquer outro valor volta ao padrão)."""
    texto = str(valor or '').upper()
    return texto if texto in DOBRADICA_OPCOES else DOBRADICA_PADRAO


def dobradica_efetiva(misto_lado, misto_dobradica, porta_dobradica):
    """Lado (`ESQUERDA`/`DIREITA`/`ALTERNADA`) da dobradiça da porta do misto, para `portas_de_abrir`.

    `PADRAO` (padrão) devolve `porta_dobradica` como hoje; `EXTERNA`/`DIVISORIA` resolvem o lado
    relativo à coluna das portas — a coluna fica à esquerda quando as gavetas estão à direita e à
    direita quando estão à esquerda. Vale para 1P e 2P: o lado é o mesmo para todas as folhas, como
    `porta_dobradica` faz hoje (quem quiser as folhas alternadas deixa em `PADRAO` e usa `ALTERNADA`
    na dobradiça do armário).
    """
    opcao = normalizar_dobradica(misto_dobradica)
    if opcao == DOBRADICA_PADRAO:
        return porta_dobradica
    coluna_a_esquerda = normalizar_lado(misto_lado) == 'DIREITA'
    if opcao == 'EXTERNA':
        return 'ESQUERDA' if coluna_a_esquerda else 'DIREITA'
    return 'DIREITA' if coluna_a_esquerda else 'ESQUERDA'


def posicao_montante(largura_interna, fracao, lado):
    """Posição da divisória do misto no vão raiz, em mm desde a lateral interna esquerda.

    `fracao` é a fração da largura interna que a coluna de gavetas ocupa (0,55 nos presets):
    com as gavetas à direita a divisória fica a `(1 - fracao)` da esquerda; à esquerda, a `fracao`.
    """
    fracao = min(max(float(fracao or 0.5), 0.1), 0.9)
    if normalizar_lado(lado) == 'ESQUERDA':
        return float(largura_interna) * fracao
    return float(largura_interna) * (1.0 - fracao)


def espelhar_misto(divisoes, gavetas, internos, largura_interna, lado):
    """(divisões, gavetas, internos) com as colunas do misto trocadas de lado, ou None.

    O lado é o das gavetas depois do espelho ('DIREITA', padrão, ou 'ESQUERDA'): a divisória fixa
    espelha a posição no vão raiz e o conteúdo das duas colunas troca de vão. Só vale para a
    estrutura do catálogo — uma única divisória vertical no vão raiz e o bloco de gavetas inteiro
    numa coluna; qualquer outra estrutura volta None sem mexer em nada. Quando já está no lado
    pedido, também volta None (não há o que espelhar).
    """
    lado = normalizar_lado(lado)
    if not gavetas:
        return None
    vaos_gaveta = {str(getattr(gaveta, 'vao', '') or '') for gaveta in gavetas}
    if len(vaos_gaveta) != 1:
        return None
    col_esq, col_dir = vaos_mod.RAIZ, vaos_mod.RAIZ + '.b'
    vao_gavetas = vaos_gaveta.pop()
    if vao_gavetas == col_dir:
        lado_atual = 'DIREITA'
    elif vao_gavetas == col_esq:
        lado_atual = 'ESQUERDA'
    else:
        return None
    if lado_atual == lado:
        return None
    montante = [d for d in divisoes
                if d.eixo == vaos_mod.VERTICAL and d.vao == vaos_mod.RAIZ]
    if len(montante) != 1:
        return None
    montante = montante[0]
    nova_posicao = float(largura_interna) - float(montante.posicao) - float(montante.espessura)
    if not 0.0 < nova_posicao < float(largura_interna):
        return None

    def trocar(vao):
        # A coluna da direita é 's0.b' (e seus filhos 's0.b...'); a da esquerda é 's0' (e 's0.a...',
        # faixas das prateleiras). A ordem importa: 's0.b' também começa com 's0.'.
        if vao == col_dir or vao.startswith(col_dir + '.'):
            return col_esq + vao[len(col_dir):]
        if vao == col_esq or vao.startswith(col_esq + '.'):
            return col_dir + vao[len(col_esq):]
        return vao

    novas_divisoes = [replace(d, posicao=nova_posicao) if d is montante else
                      replace(d, vao=trocar(d.vao)) for d in divisoes]
    novas_gavetas = [replace(g, vao=trocar(g.vao)) for g in gavetas]
    novos_internos = [replace(i, vao=trocar(i.vao)) for i in internos]
    return novas_divisoes, novas_gavetas, novos_internos
