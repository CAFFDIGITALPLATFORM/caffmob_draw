"""Árvore de vãos e divisórias do armário v2 (feature 017, T013; RN-11, RN-12).

Python puro, em milímetros. A árvore nasce de um vão único (`s0`) e cada divisória parte o vão que a contém em dois:
o primeiro pedaço mantém o caminho do pai, os seguintes ganham `.b`, `.b.b`…, o mesmo formato de
`cabinet_editor.bays` (é a premissa de `ponte.py`). Divisória vertical parte a largura; prateleira horizontal parte a
altura.

As quatro variantes de cada eixo vêm do mockup do anexo: nas verticais o `distanciador` duplo ocupa 30 mm e as
`c_recuo` recuam 15 mm na traseira; nas horizontais a `prat_fixa` recua 20 mm na frente e a `prat_corredica` é a
prateleira que recebe corrediça. A variante fica em campos próprios da divisão (`tipo`, `recuo_tras`,
`recuo_frente`), sem inventar item novo nos enums do `data-delta.md`.

`duplicar` recusa quando o maior vão livre não comporta duas metades de 80 mm (RN-11) e devolve o motivo; a peça nova
nasce no meio desse maior vão livre.
"""

from dataclasses import dataclass, replace
from uuid import uuid4

from ..data.i18n import tr
from . import spec as spec_mod

VERTICAL, HORIZONTAL = 'VERTICAL', 'HORIZONTAL'
FIXA, MOVEL, ESPACADOR = 'FIXA', 'MOVEL', 'ESPACADOR'
VAO_LIVRE_MINIMO = 80.0
GRADE = 5.0                 # grade de edição da 029 (RN-03): múltiplos de 5 mm
ESPESSURA_MINIMA = 5.0      # limite do redimensionamento parcial (RN-08)
FOLGA_MINIMA = 20.0         # mm de ar entre duas peças do mesmo vão (BUG-20261204-CHOC: prateleiras encostadas)
RAIZ = 's0'

# Variantes das divisórias verticais: tipo, espessura (None = a do papel) e os recuos de traseira e frente.
VARIANTES_VERTICAIS = {
    'movel_s_recuo': {'tipo': MOVEL, 'espessura': None, 'recuo_tras': 0.0, 'recuo_frente': 0.0},
    'movel_c_recuo': {'tipo': MOVEL, 'espessura': None, 'recuo_tras': 15.0, 'recuo_frente': 0.0},
    'montante': {'tipo': FIXA, 'espessura': None, 'recuo_tras': 0.0, 'recuo_frente': 0.0},
    'distanciador': {'tipo': ESPACADOR, 'espessura': 30.0, 'recuo_tras': 0.0, 'recuo_frente': 0.0},
}

# Variantes das prateleiras horizontais: tipo e os mesmos recuos.
VARIANTES_HORIZONTAIS = {
    'prat_s_recuo': {'tipo': MOVEL, 'recuo_tras': 0.0, 'recuo_frente': 0.0},
    'prat_c_recuo': {'tipo': MOVEL, 'recuo_tras': 15.0, 'recuo_frente': 0.0},
    'prat_fixa': {'tipo': FIXA, 'recuo_tras': 0.0, 'recuo_frente': 20.0},
    'prat_corredica': {'tipo': MOVEL, 'recuo_tras': 0.0, 'recuo_frente': 0.0},
}


@dataclass(frozen=True)
class Divisao:
    """Uma divisória (eixo `VERTICAL`) ou prateleira (`HORIZONTAL`) dentro do vão `vao`."""

    uid: str
    eixo: str
    vao: str
    posicao: float          # mm a partir do início do vão, no eixo da divisão
    tipo: str
    espessura: float
    recuo_tras: float = 0.0
    recuo_frente: float = 0.0


@dataclass(frozen=True)
class Vao:
    """Um vão folha da árvore: caminho estável e medidas internas livres, em milímetros."""

    caminho: str
    largura: float
    altura: float


def _uid():
    return uuid4().hex[:8]


def _ordenar(divisoes, caminho, eixo):
    return sorted((d for d in divisoes if d.vao == caminho and d.eixo == eixo), key=lambda d: d.posicao)


def _segmentos(ordenadas, total):
    """[(início, fim, espessura consumida)] dos espaços livres, na ordem em que aparecem."""
    segmentos = []
    inicio = 0.0
    for divisao in ordenadas:
        corte = min(max(divisao.posicao, inicio), total)
        segmentos.append((inicio, corte, divisao.espessura))
        inicio = corte + divisao.espessura
    if total - inicio > 1e-9:
        segmentos.append((inicio, total, 0.0))
    return segmentos


def _faixas(ordenadas, total):
    """[(início, fim)] dos espaços livres com largura positiva."""
    return [(inicio, fim) for inicio, fim, _espessura in _segmentos(ordenadas, total) if fim - inicio > 1e-9]


def _reservar(caminho, indice, sufixo, usados):
    """Caminho do filho `indice`: o primeiro herda o do pai, os demais ganham o sufixo do eixo."""
    if indice == 0:
        usados.add(caminho)
        return caminho
    candidato = caminho + sufixo * indice
    nome, extra = candidato, 2
    while nome in usados:
        nome = f"{candidato}{extra}"
        extra += 1
    usados.add(nome)
    return nome


def _reservar_todos(caminho, quantidade, sufixo, usados):
    """Reserva todos os caminhos irmãos antes de descer na árvore, para um ramo não roubar o nome do outro."""
    return [_reservar(caminho, indice, sufixo, usados) for indice in range(quantidade)]


def _varrer(divisoes, spec):
    """(regiões, células, folhas) da árvore inteira.

    `regiões` guarda a **primeira** medida de cada caminho: o vão inteiro, referencial das posições das suas
    divisórias. `células` guarda a **última**: o primeiro pedaço, que herda o caminho, e é onde o conteúdo do vão é
    colocado (gaveta, interno, porta). As `folhas` são os vãos sem subdivisão.
    """
    regioes = {}
    celulas = {}
    folhas = []
    usados = set()

    def visitar(caminho, x, z, largura, altura, ignorar=frozenset()):
        regioes.setdefault(caminho, (x, z, largura, altura))
        celulas[caminho] = (x, z, largura, altura)
        usados.add(caminho)
        verticais = [] if VERTICAL in ignorar else _ordenar(divisoes, caminho, VERTICAL)
        horizontais = [] if HORIZONTAL in ignorar else _ordenar(divisoes, caminho, HORIZONTAL)
        if verticais:
            # As verticais partem o vão em colunas. As prateleiras do mesmo caminho ficam para a primeira coluna, que
            # herda o caminho e é quem as aplica: assim o vão nunca aplica os dois eixos no mesmo nível e os caminhos
            # das colunas (`.b`) não disputam nome com os das faixas (`.a`).
            segmentos = _segmentos(verticais, largura)
            nomes = _reservar_todos(caminho, len(segmentos), '.b', usados)
            for nome, (inicio, fim, _espessura) in zip(nomes, segmentos):
                if fim - inicio <= 1e-9:
                    # Divisória encostada na parede: a coluna de largura zero não existe, mas o nome dela fica
                    # reservado. Sem isso a coluna vizinha herdava o caminho do pai e as peças gravadas no caminho
                    # `.b` sumiam do armário quando a divisória deslizava até a lateral (achado da sessão gráfica).
                    continue
                # O filho que herda o caminho acumula o eixo já aplicado e desce sem repetir a mesma divisão; os
                # demais têm caminho próprio e começam sem restrição.
                visitar(nome, x + inicio, z, fim - inicio, altura,
                        ignorar | {VERTICAL} if nome == caminho else frozenset())
        elif horizontais:
            segmentos = _segmentos(horizontais, altura)
            nomes = _reservar_todos(caminho, len(segmentos), '.a', usados)
            for nome, (inicio, fim, _espessura) in zip(nomes, segmentos):
                if fim - inicio <= 1e-9:
                    continue        # faixa de altura zero: prateleira encostada; o nome dela fica reservado
                visitar(nome, x, z + inicio, largura, fim - inicio,
                        ignorar | {HORIZONTAL} if nome == caminho else frozenset())
        else:
            folhas.append(Vao(caminho, largura, altura))

    visitar(RAIZ, 0.0, 0.0, spec_mod.largura_interna(spec), spec_mod.altura_interna(spec))
    return regioes, celulas, folhas


def arvore(divisoes, spec):
    """Vãos folha da árvore, em ordem de leitura (esquerda para a direita, de baixo para cima)."""
    return _varrer(divisoes, spec)[2]


def regioes(divisoes, spec):
    """{caminho: (x, z, largura, altura)} onde o conteúdo de cada vão é colocado, em mm desde o canto interno."""
    return _varrer(divisoes, spec)[1]


def regioes_inteiras(divisoes, spec):
    """{caminho: (x, z, largura, altura)} do vão INTEIRO de cada caminho (a primeira medida da varredura).

    É o `regiões` da varredura, não o `regioes()` público, que devolve a primeira célula (o primeiro pedaço).
    As divisórias ocupam o vão inteiro onde estão (P2 da análise do vídeo do editor, 2026-12-08): a prateleira
    ocupa a largura do vão e a divisória vertical ocupa a altura do vão — com a célula, a prateleira nascia com
    a largura da primeira coluna e a divisória com a altura da primeira faixa. O conteúdo (gaveta, interno,
    porta) continua na célula (`regioes()`).
    """
    return _varrer(divisoes, spec)[0]


def _regiao(divisoes, spec, caminho):
    registro = _varrer(divisoes, spec)[0]
    if caminho not in registro:
        raise ValueError(f"Vão desconhecido: {caminho}")
    _x, _z, largura, altura = registro[caminho]
    return largura, altura


def regiao_do_vao(divisoes, spec, vao):
    """(largura, altura) do vão **inteiro** — o referencial das posições das divisórias dele (RN-11).

    É o `regioes` da varredura (primeira medida do caminho), não o `regioes()` público, que devolve a célula onde o
    conteúdo do vão é colocado. A interação do editor (`interacao.py`) precisa desta medida para converter distância
    até o vizinho em posição da peça.
    """
    return _regiao(divisoes, spec, vao)


def _folga_no_vao(divisoes, vao, eixo, posicao, espessura):
    """Menor folga, em mm, entre a peça nova (posição + espessura) e as que já estão no vão e eixo.

    `None` quando é a primeira peça daquele vão e eixo.
    """
    menor = None
    for outra in divisoes:
        if outra.vao != vao or outra.eixo != eixo:
            continue
        if float(outra.posicao) <= float(posicao):
            folga = float(posicao) - (float(outra.posicao) + float(outra.espessura))
        else:
            folga = float(outra.posicao) - (float(posicao) + float(espessura))
        menor = folga if menor is None else min(menor, folga)
    return menor


def _meio_livre(divisoes, vao, eixo, total):
    """Meio do maior vão livre do eixo, em mm: onde a peça nasce sem `posicao` (RN-11).

    Sem peças no vão é o meio do vão inteiro; com peças, é o meio do maior segmento livre — a mesma regra do
    `duplicar`. Sem isso a segunda inserção sem posição caía exatamente sobre a primeira e o `_conferir_lugar`
    (BUG-20261204-CHOC) a recusava: na UI real, o segundo clique em "Inserir prateleira" no mesmo vão era
    CANCELLED. A checagem de folga continua valendo depois: sem espaço, a inserção recusa como antes.
    """
    faixas = _faixas(_ordenar(divisoes, vao, eixo), total)
    if not faixas:
        return total / 2.0
    inicio, fim = max(faixas, key=lambda faixa: faixa[1] - faixa[0])
    return (inicio + fim) / 2.0


def _conferir_lugar(divisoes, vao, eixo, posicao, espessura, total, rotulo):
    """Recusa peça que passa do vão ou que encosta na vizinha (BUG-20261204-CHOC).

    O Gerar desenhava duas prateleiras a 15 mm uma da outra (espessura de 15 mm): elas se tocavam, o desenho ficava
    com uma peça sobre a outra e não havia como separar depois. A folga mínima vale para prateleira e divisória.
    """
    if float(posicao) + float(espessura) > float(total) + 1e-6:
        raise ValueError(f"{rotulo} de {float(espessura):g} mm em {float(posicao):g} mm passa dos {float(total):g} mm "
                         f"do vão")
    folga = _folga_no_vao(divisoes, vao, eixo, posicao, espessura)
    if folga is not None and folga < FOLGA_MINIMA:
        raise ValueError(f"Sem folga para a {rotulo.lower()}: sobram {folga:g} mm da peça vizinha "
                         f"(mínimo de {FOLGA_MINIMA:g} mm)")


def depurar(divisoes):
    """(lista sem peças encostadas, peças descartadas): a segunda peça a menos de `FOLGA_MINIMA` sai.

    Usado na conversão do módulo de biblioteca: um módulo antigo com duas prateleiras quase na mesma altura virava
    duas peças sobrepostas no armário novo.
    """
    mantidas, descartadas = [], []
    for divisao in divisoes:
        folga = _folga_no_vao(mantidas, divisao.vao, divisao.eixo, divisao.posicao, divisao.espessura)
        if folga is not None and folga < FOLGA_MINIMA:
            descartadas.append(divisao)
            continue
        mantidas.append(divisao)
    return mantidas, descartadas


def inserir_vertical(divisoes, spec, vao, variante, posicao=None):
    """(lista nova, divisão criada). Sem `posicao`, a divisória nasce no meio do maior vão livre."""
    dados = VARIANTES_VERTICAIS.get(variante)
    if dados is None:
        raise ValueError(f"Variante de divisória desconhecida: {variante}")
    largura, _altura = _regiao(divisoes, spec, vao)
    if posicao is None:
        posicao = _meio_livre(divisoes, vao, VERTICAL, largura)
    if not 0.0 < posicao < largura:
        raise ValueError(f"Posição da divisória fora do vão de {largura:g} mm")
    espessura = dados['espessura'] if dados['espessura'] is not None else spec.espessura_divisoria
    _conferir_lugar(divisoes, vao, VERTICAL, posicao, espessura, largura, "Divisória")
    divisao = Divisao(_uid(), VERTICAL, vao, float(posicao), dados['tipo'], float(espessura),
                      dados['recuo_tras'], dados['recuo_frente'])
    return list(divisoes) + [divisao], divisao


def inserir_horizontal(divisoes, spec, vao, variante, posicao=None):
    """(lista nova, prateleira criada). Sem `posicao`, a prateleira nasce no meio do maior vão livre."""
    dados = VARIANTES_HORIZONTAIS.get(variante)
    if dados is None:
        raise ValueError(f"Variante de prateleira desconhecida: {variante}")
    _largura, altura = _regiao(divisoes, spec, vao)
    if posicao is None:
        posicao = _meio_livre(divisoes, vao, HORIZONTAL, altura)
    if not 0.0 < posicao < altura:
        raise ValueError(f"Posição da prateleira fora do vão de {altura:g} mm")
    _conferir_lugar(divisoes, vao, HORIZONTAL, posicao, float(spec.espessura_prateleira), altura, "Prateleira")
    divisao = Divisao(_uid(), HORIZONTAL, vao, float(posicao), dados['tipo'], float(spec.espessura_prateleira),
                      dados['recuo_tras'], dados['recuo_frente'])
    return list(divisoes) + [divisao], divisao


def matriz(divisoes, spec, vao, linhas, colunas, prioridade=VERTICAL):
    """Insere `colunas` divisórias e `linhas` prateleiras em cada coluna resultante (RN-12).

    `linhas` e `colunas` são quantidades de divisórias, não de células: 2 × 1 num vão de 970 mm cria uma divisória e
    duas prateleiras, como no RF-07. A prioridade só decide a ordem em que as peças entram na lista.
    """
    largura, altura = _regiao(divisoes, spec, vao)
    colunas = max(1, int(colunas))
    linhas = max(1, int(linhas))
    verticais = [Divisao(_uid(), VERTICAL, vao, largura * i / (colunas + 1), MOVEL,
                         float(spec.espessura_divisoria)) for i in range(1, colunas + 1)]
    horizontais = []
    for indice in range(colunas + 1):
        caminho = vao if indice == 0 else vao + '.b' * indice
        for linha in range(1, linhas + 1):
            horizontais.append(Divisao(_uid(), HORIZONTAL, caminho, altura * linha / (linhas + 1), MOVEL,
                                       float(spec.espessura_prateleira)))
    novas = horizontais + verticais if prioridade == HORIZONTAL else verticais + horizontais
    return list(divisoes) + novas


def _encaixar(valor, minimo, maximo, passo=GRADE):
    """Valor arredondado para a grade e preso ao intervalo `minimo .. maximo` (RN-03)."""
    valor = float(valor)
    if passo > 0.0:
        valor = round(valor / passo) * passo
    return max(float(minimo), min(float(maximo), valor))


def _alvo(divisoes, uid):
    return next((d for d in divisoes if d.uid == uid), None)


def _faixas_do_vao(divisoes, spec, vao, eixo):
    """[(início, fim)] dos espaços livres do vão no eixo, em mm."""
    largura, altura = _regiao(divisoes, spec, vao)
    total = largura if eixo == VERTICAL else altura
    return _faixas(_ordenar(divisoes, vao, eixo), total)


def _vizinhas(divisoes, spec, alvo):
    """(início livre, fim livre) em volta da peça, no eixo dela: do fim da vizinha anterior ao início da seguinte."""
    largura, altura = _regiao(divisoes, spec, alvo.vao)
    total = largura if alvo.eixo == VERTICAL else altura
    ordenadas = _ordenar(divisoes, alvo.vao, alvo.eixo)
    indice = ordenadas.index(alvo)
    inicio = 0.0 if indice == 0 else float(ordenadas[indice - 1].posicao) + float(ordenadas[indice - 1].espessura)
    fim = total if indice == len(ordenadas) - 1 else float(ordenadas[indice + 1].posicao)
    return inicio, fim


def mover(divisoes, spec, uid, delta, passo=GRADE):
    """(lista, movida ou None, motivo): desloca a peça `uid` em `delta` mm no eixo dela (RN-03, RN-05).

    O resultado cai na grade de `passo` e nunca invade a vizinha nem o limite interno do vão. `delta` positivo anda
    para a direita na divisória e para cima na prateleira.
    """
    alvo = _alvo(divisoes, uid)
    if alvo is None:
        return list(divisoes), None, tr("Divisão não encontrada")
    inicio, fim = _vizinhas(divisoes, spec, alvo)
    maximo = fim - float(alvo.espessura)
    if maximo < inicio - 1e-9:
        return list(divisoes), None, tr("Sem espaço no vão para mover a peça")
    posicao = _encaixar(float(alvo.posicao) + float(delta), inicio, maximo, passo)
    movida = replace(alvo, posicao=posicao)
    return [replace(d, posicao=posicao) if d.uid == uid else d for d in divisoes], movida, ''


def redimensionar(divisoes, spec, uid, delta=0.0, valor=None, passo=GRADE):
    """(lista, redimensionada ou None, motivo): altera só a extremidade livre, com o lado oposto ancorado (RN-08).

    A peça ocupa `posicao .. posicao + espessura`; `posicao` não muda. O novo comprimento vem em `valor` absoluto ou
    de `espessura + delta`, cai na grade de `passo` e é limitado pelo vão; abaixo de `ESPESSURA_MINIMA` a ação é
    recusada sem alterar nada.
    """
    alvo = _alvo(divisoes, uid)
    if alvo is None:
        return list(divisoes), None, tr("Divisão não encontrada")
    _inicio, fim = _vizinhas(divisoes, spec, alvo)
    disponivel = fim - float(alvo.posicao)
    bruta = float(valor) if valor is not None else float(alvo.espessura) + float(delta)
    if bruta < ESPESSURA_MINIMA - 1e-9:
        return list(divisoes), None, tr("Abaixo da espessura mínima de {} mm").format(f"{ESPESSURA_MINIMA:g}")
    espessura = _encaixar(bruta, ESPESSURA_MINIMA, disponivel, passo)
    if espessura < ESPESSURA_MINIMA - 1e-9:
        return list(divisoes), None, tr("A peça não cabe no vão: {} mm disponíveis").format(f"{disponivel:g}")
    nova = replace(alvo, espessura=espessura)
    return [replace(d, espessura=espessura) if d.uid == uid else d for d in divisoes], nova, ''


def fixar_largura(divisoes, spec, uid, passo=GRADE):
    """(lista, nova ou None, motivo): fecha a folga até a lateral ou a peça vizinha (RN-09, D-05).

    A prateleira (veio horizontal) estica a própria espessura até zerar a folga do lado mais próximo, com o lado
    oposto ancorado; a divisória apenas desloca a posição até encostar, mantendo a espessura. Sem folga, recusa.
    """
    alvo = _alvo(divisoes, uid)
    if alvo is None:
        return list(divisoes), None, tr("Divisão não encontrada")
    inicio, fim = _vizinhas(divisoes, spec, alvo)
    antes = float(alvo.posicao) - inicio
    depois = fim - (float(alvo.posicao) + float(alvo.espessura))
    if alvo.eixo == HORIZONTAL:
        disponivel = fim - float(alvo.posicao)
        if disponivel <= float(alvo.espessura) + 1e-9:
            return list(divisoes), None, tr("A peça já está encostada: não há folga para fechar")
        espessura = _encaixar(disponivel, float(alvo.espessura), disponivel, passo)
        nova = replace(alvo, espessura=espessura)
        return [replace(d, espessura=espessura) if d.uid == uid else d for d in divisoes], nova, ''
    if min(antes, depois) <= 1e-9:
        return list(divisoes), None, tr("A peça já está encostada: não há folga para fechar")
    destino = inicio if antes <= depois else fim - float(alvo.espessura)
    posicao = _encaixar(destino, inicio, fim - float(alvo.espessura), passo)
    nova = replace(alvo, posicao=posicao)
    return [replace(d, posicao=posicao) if d.uid == uid else d for d in divisoes], nova, ''


def _tem_filhas(divisoes, alvo):
    """True quando o vão da peça já foi repartido por ela: girar deixaria os vãos filhos órfãos."""
    sufixo = '.b' if alvo.eixo == VERTICAL else '.a'
    return any(d.uid != alvo.uid and d.vao.startswith(alvo.vao + sufixo) for d in divisoes)


def trocar_eixo(divisoes, spec, uid, passo=GRADE):
    """(lista, girada ou None, motivo): gira a peça 90° trocando o papel dela (RN-07, D-04).

    A peça sai do vão atual e entra no vão que contém o centro; o encaixe é refeito na grade. Decisão 12
    (2026-12-05): o giro PRESERVA a posição e a espessura — a posição nova centra a peça na linha do centro
    antigo e a espessura é a da peça, não a do papel de destino (a RN-07/D-04 original tirava as duas do papel
    de destino, o que "zerava" a espessura de uma peça decimal ou redimensionada). Se o centro cair fora da
    árvore, se não houver espaço ou se o vão tiver subdivisões dependentes, a ação é recusada sem alterar nada.
    O `uid` é mantido: é a mesma peça, com outro papel.
    """
    alvo = _alvo(divisoes, uid)
    if alvo is None:
        return list(divisoes), None, tr("Divisão não encontrada")
    if _tem_filhas(divisoes, alvo):
        return list(divisoes), None, tr("A peça tem subdivisões dependentes: remova-as antes de girar")
    regioes_todas, celulas, _folhas = _varrer(divisoes, spec)
    if alvo.vao not in regioes_todas:
        return list(divisoes), None, tr("Vão desconhecido: {}").format(alvo.vao)
    x0, z0, largura, altura = regioes_todas[alvo.vao]
    if alvo.eixo == VERTICAL:
        centro_x = x0 + float(alvo.posicao) + float(alvo.espessura) / 2.0
        centro_z = z0 + altura / 2.0
        novo_eixo = HORIZONTAL
    else:
        centro_x = x0 + largura / 2.0
        centro_z = z0 + float(alvo.posicao) + float(alvo.espessura) / 2.0
        novo_eixo = VERTICAL
    destino = None
    for caminho, (cx, cz, cw, ch) in celulas.items():
        if cx - 1e-6 <= centro_x <= cx + cw + 1e-6 and cz - 1e-6 <= centro_z <= cz + ch + 1e-6:
            area = cw * ch
            if destino is None or area < destino[0]:
                destino = (area, caminho, (cx, cz, cw, ch))
    if destino is not None:
        _area, caminho, (cx, cz, cw, ch) = destino
    if destino is None:
        # O centro pode cair na faixa da própria peça (o vão tem um buraco onde ela está): aí o destino é o vão dela.
        caminho = alvo.vao
        cx, cz, cw, ch = regioes_todas[alvo.vao]
    espessura = float(alvo.espessura)
    if novo_eixo == VERTICAL:
        total = cw
        centro = centro_x - cx
    else:
        total = ch
        centro = centro_z - cz
    restante = [d for d in divisoes if d.uid != uid]
    faixas = _faixas_do_vao(restante, spec, caminho, novo_eixo) or [(0.0, total)]
    posicao = centro - espessura / 2.0
    faixa = next((f for f in faixas if f[0] - 1e-6 <= posicao + espessura / 2.0 <= f[1] + 1e-6), None)
    if faixa is None:
        faixa = max(faixas, key=lambda f: f[1] - f[0])
    minimo, maximo = faixa[0], faixa[1] - espessura
    if maximo < minimo - 1e-9:
        return list(divisoes), None, tr("A peça girada não cabe no vão de destino")
    posicao = _encaixar(posicao, minimo, maximo, passo)
    nova = Divisao(alvo.uid, novo_eixo, caminho, posicao, MOVEL, espessura)
    return restante + [nova], nova, ''


def girar(divisoes, uid, spec):
    """(lista, nova, motivo): troca divisoria por prateleira e vice-versa, girando em torno do centro.

    Decisão 12 (2026-12-05): o giro PRESERVA a posição e a espessura — a peça nova fica centrada na linha do
    centro da antiga (a divisória vira prateleira no meio da altura do vão; a prateleira vira divisória no meio
    da largura), com a mesma espessura e no mesmo vão. A proporção antiga (a mesma razão que a peça ocupava no
    eixo antigo valia no novo) deslocava a peça — uma divisória a 300 mm virava prateleira a 610 mm — e foi
    substituída. A volta não devolve a posição exata ao longo do eixo: a prateleira ocupa a largura inteira e
    não guarda onde a divisória estava; o que volta é o papel, a espessura e a linha do centro.
    """
    alvo = _alvo(divisoes, uid)
    if alvo is None:
        return list(divisoes), None, tr("Divisão não encontrada")
    largura, altura = _regiao(divisoes, spec, alvo.vao)
    if alvo.eixo == VERTICAL:
        novo_eixo, total = HORIZONTAL, altura
    else:
        novo_eixo, total = VERTICAL, largura
    if total <= 0.0:
        return list(divisoes), None, tr("Vão sem medida para girar")
    espessura = float(alvo.espessura)
    posicao = _encaixar(total / 2.0 - espessura / 2.0, 0.0, max(0.0, total - espessura))
    nova = Divisao(alvo.uid, novo_eixo, alvo.vao, posicao, alvo.tipo, espessura,
                   alvo.recuo_tras, alvo.recuo_frente)
    return [nova if item.uid == alvo.uid else item for item in divisoes], nova, ""


def duplicar(divisoes, uid, spec, distancia=None):
    """(lista, nova divisão ou None, motivo).

    Sem `distancia`, mantém o contrato da 017: a nova nasce no meio do maior vão livre do pai (RN-11). Com
    `distancia`, a cópia nasce logo depois da original — ou logo antes, quando a direita está ocupada e a esquerda
    tem espaço (bug 043/005) — com essa folga livre entre as duas, na grade de 5 mm (RN-10); o espaço livre do
    lado escolhido precisa comportar `VAO_LIVRE_MINIMO` mais a espessura da peça.
    """
    alvo = _alvo(divisoes, uid)
    if alvo is None:
        return list(divisoes), None, tr("Divisão não encontrada")
    if distancia is not None:
        return _duplicar_com_distancia(divisoes, spec, alvo, float(distancia))
    largura, altura = _regiao(divisoes, spec, alvo.vao)
    total = largura if alvo.eixo == VERTICAL else altura
    faixas = _faixas(_ordenar(divisoes, alvo.vao, alvo.eixo), total)
    if not faixas:
        return list(divisoes), None, tr("Não há vão livre para duplicar")
    inicio, fim = max(faixas, key=lambda faixa: faixa[1] - faixa[0])
    meio = (inicio + fim) / 2.0
    livre_esq = meio - inicio
    livre_dir = fim - (meio + alvo.espessura)
    menor_livre = min(livre_esq, livre_dir)
    if menor_livre < VAO_LIVRE_MINIMO - 1e-9:
        return list(divisoes), None, tr(
            "Vão livre insuficiente para duplicar: {} mm (mínimo {} mm de cada lado)").format(
            f"{menor_livre:g}", f"{VAO_LIVRE_MINIMO:g}")
    nova = Divisao(_uid(), alvo.eixo, alvo.vao, meio, alvo.tipo, alvo.espessura, alvo.recuo_tras, alvo.recuo_frente)
    return list(divisoes) + [nova], nova, ''


def _duplicar_com_distancia(divisoes, spec, alvo, distancia):
    """Cópia a `distancia` mm livres da original, presa ao espaço livre e à grade (RN-10).

    O lado é o que tem espaço (bug 043/005): antes, a cópia sempre nascia à direita e, com a direita ocupada por
    uma cópia anterior, o `_encaixar` a prendia exatamente sobre a vizinha — GEO-002, e a peça ensanduichada não
    movia mais (`mover` recusa sem espaço). Com a direita cheia e a esquerda livre, a cópia nasce à esquerda da
    original; sem espaço dos dois lados, recusa em vez de sobrepor.
    """
    inicio, fim = _vizinhas(divisoes, spec, alvo)
    livre_esq = float(alvo.posicao) - inicio
    livre_dir = fim - (float(alvo.posicao) + float(alvo.espessura))
    distancia = max(0.0, float(distancia))
    minimo = VAO_LIVRE_MINIMO + float(alvo.espessura)
    if livre_dir >= minimo - 1e-9:
        seguinte = float(alvo.posicao) + float(alvo.espessura)
        maximo = max(seguinte, fim - float(alvo.espessura))
        posicao = _encaixar(seguinte + distancia, seguinte, maximo)
    elif livre_esq >= minimo - 1e-9:
        # À esquerda: a cópia termina a `distancia` da original, presa ao início livre.
        posicao = _encaixar(float(alvo.posicao) - distancia - float(alvo.espessura),
                            inicio, float(alvo.posicao) - float(alvo.espessura))
    else:
        return list(divisoes), None, tr(
            "Vão livre insuficiente para duplicar: {} mm (mínimo {} mm mais a espessura)").format(
            f"{max(livre_esq, livre_dir):g}", f"{VAO_LIVRE_MINIMO:g}")
    nova = Divisao(_uid(), alvo.eixo, alvo.vao, posicao, alvo.tipo, alvo.espessura,
                   alvo.recuo_tras, alvo.recuo_frente)
    return list(divisoes) + [nova], nova, ''


def resolver_por_origem(descritores, divisoes):
    """({nome: uid}, motivo): liga cada chapa à divisória/prateleira que a gerou (RN-11, D-01).

    `descritores` são as chapas da cena (`nome`, `papel`, `origem`). O casamento é pelo `origem` gravado no Gerar;
    quando ele está vazio (armário antigo), vale a ordem das chapas do mesmo papel — o Gerar percorre as divisões na
    ordem da coleção. A `origem` é resolvida primeiro, para não disputar uid com o fallback; chapa sem linha
    correspondente entra na recusa, nomeada pelo primeiro `nome` que falhou.
    """
    uids = {d.uid for d in divisoes}
    fila = {VERTICAL: [d.uid for d in divisoes if d.eixo == VERTICAL],
            HORIZONTAL: [d.uid for d in divisoes if d.eixo == HORIZONTAL]}
    mapa, pendentes = {}, []
    for descritor in descritores:
        origem = descritor.get('origem') or ''
        if origem and origem in uids:
            mapa[descritor.get('nome') or ''] = origem
        else:
            pendentes.append(descritor)
    usados = set(mapa.values())
    recusas = []
    for descritor in pendentes:
        nome = descritor.get('nome') or ''
        papel = descritor.get('papel')
        eixo = VERTICAL if papel == 'DIVISORIA' else HORIZONTAL if papel == 'PRATELEIRA' else None
        if eixo is None:
            continue
        uid = next((item for item in fila[eixo] if item not in usados), None)
        if uid is None:
            recusas.append(nome or papel)
            continue
        mapa[nome] = uid
        usados.add(uid)
    if not recusas:
        return mapa, ''
    return mapa, tr("Seleção desatualizada: a peça {} não corresponde mais à estrutura do armário").format(
        recusas[0])


def remover(divisoes, uid):
    """Lista sem a divisão `uid`; o vão do pai volta a ser único."""
    return [d for d in divisoes if d.uid != uid]
