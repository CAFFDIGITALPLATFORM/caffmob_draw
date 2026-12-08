"""Abrir e fechar animados das gavetas, folhas deslizantes e portas (feature 017, T022; RN-10, D-08, RF-16).

Um alvo por vez, por timer de 16 ms e no máximo 18 quadros (`QUADROS`), como a D-08 fixa. O curso de cada peça já vem
gravado em `btm_armario_parte.curso_mm` e `eixo` por `build.pecas`, então a animação não recalcula medida nenhuma:

- gaveta (`eixo='Y'`) anda `72%` da profundidade para a frente, e a gaiola da corrediça (`ferragem = 'GAIOLA'`)
  anda `50%` do curso da gaveta;
- folha deslizante (`eixo='X'`) corre `80%` da própria largura, com sentidos opostos entre folhas vizinhas;
- porta de abrir (`eixo='GIRO'`) gira `95°` em torno da dobradiça, no sentido do lado escolhido. Na articulada
  procedural (031, opção 2, 4-barras da fase 2) a dobradiça é 5 peças: placa e braço parados (a terra do
  4-barras), copo com a folha (o acoplador) e os dois elos articulando entre os pivôs medidos — a folha e o
  copo seguem o movimento rígido do acoplador do resolvedor (`quatro_barras.py`), e cada elo gira em torno
  do seu pivô fixo apontando para o pivô do copo. O braço não se move mais: o erro de ~9 mm a 95° do
  desenho de 2 pinos virou ~0.

O estado fica gravado em `btm_armario.aberto` do armário (o `§2` do `data-delta` não tem estado por peça) e o rótulo
de menu é sempre o da ação oposta ao que a geometria mostra (`rotulo`). O "segundo toque" inverte a animação em curso
a partir do ponto onde ela está, sem deixar passo de desfazer: o passo é empurrado só quando a animação termina.

A inspeção ("Abrir Portas e Gavetas", 045) não usa a animação por timer: o tween dela já interpola, então `aplicar`
põe a pose absoluta no progresso pedido (0 fechado .. 1 aberto, travado) e `confirmar` grava o estado e o passo de
desfazer. O progresso exato do alvo — no meio da animação ou entre dois toques — vive em `_progresso_aplicado`
(`progresso`): sem ele, o segundo toque derivava a referência fechada a partir de uma pose a meio caminho e a porta
acumulava rotação a cada toque.

Cada alvo tem o seu timer guardado no dicionário de módulo `_handles`, removido em todos os caminhos de saída: fim da
animação, alvo apagado no meio do caminho, novo toque no mesmo alvo, `cancelar_tudo()` no `unregister()` e arquivo novo
(`load_post`, porque o timer não é persistente). A matriz de referência é a do estado **fechado**, refeita a cada toque
a partir da posição atual e do progresso `p`, então a animação não acumula erro ao inverter no meio.

Timer conforme o RAG do projeto (seção `bpy.app.timers`): a função devolve o intervalo até o próximo quadro e `None`
quando o timer deve sair.
"""

import math

import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from ..data.i18n import tr
from . import build
from . import direcao as direcao_mod
from . import dobradica as dobradica_mod
from . import misto as misto_mod
from . import portas as portas_mod
from . import quatro_barras as quatro_barras_mod

INTERVALO = 0.016        # segundos entre quadros (D-08)
QUADROS = 18             # quadros por alvo, no máximo (D-08)
CURSO_GAIOLA = 0.5       # a gaiola da corrediça anda metade do curso da gaveta (RN-10)

PAPEIS_ANIMAVEIS = ('FRENTE_GAVETA', 'SEPARADOR', 'AFASTADOR', 'FOLHA', 'PORTA')
SEPARADOR_GAVETA = ' da gaveta '
SEPARADOR_PORTA = ' da porta '

# Timer em curso de cada alvo (nome do objeto) -> função registrada em `bpy.app.timers`.
_handles = {}
# Estado de cada animação em curso: passo, progresso, destino, raiz e as matrizes fechadas dos objetos.
_fechadas = {}   # nome -> matriz de mundo da peça fechada, referência do pivô da porta e da dobradiça
_animacoes = {}
# Último progresso aplicado a cada alvo (045): o do quadro do timer, do `aplicar` ou do destino ao concluir.
# Sem ele, `_progresso_atual` só sabia 0/1 pela pose e o segundo toque derivava a referência fechada de uma pose
# a meio caminho — a porta acumulava rotação a cada toque.
_progresso_aplicado = {}


# Alvo ------------------------------------------------------------------------------------------------------------
def _raiz(obj):
    """Armário v2 dono do objeto: o vazio da coleção, subindo a hierarquia (`build.raiz_de`).

    Testar o grupo `btm_armario` não serve: ele existe em toda peça, e o estado ia para a própria frente da gaveta
    (a fumaça de T033 pegou o `aberto` gravado no lugar errado).
    """
    return build.raiz_de(obj)


def animavel(obj):
    """O objeto é uma peça que abre e fecha: gaveta, folha ou porta com curso gravado."""
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is None or parte.papel not in PAPEIS_ANIMAVEIS:
        return False
    return float(parte.curso_mm) > 0.0


def alvo_de(context):
    """Peça animável da seleção ativa, ou `None`."""
    obj = getattr(context, 'active_object', None)
    return obj if obj is not None and animavel(obj) else None


def _deslocado(obj):
    """A peça saiu do lugar em relação ao **armário**: `build.gerar` nasce com a matriz local identidade e só a
    animação a desloca ou gira. A matriz é a local (`matrix_basis`), não a de mundo: com o armário no Cursor 3D a
    matriz de mundo tem a translação do vão e toda peça parecia aberta (bug de 2026-12-04)."""
    local = obj.matrix_basis
    return local.translation.length > 1e-4 or abs(local.to_quaternion().angle) > 1e-4


def estado(obj):
    """`True` quando o alvo está aberto — pela animação em curso ou pela posição em que a peça está."""
    animacao = _animacoes.get(obj.name)
    if animacao is not None:
        return bool(animacao['abrir'])
    return _deslocado(obj)


def rotulo(obj):
    """Texto do menu: sempre a ação oposta ao estado atual (RN-10, RF-16)."""
    return tr("Fechar") if estado(obj) else tr("Abrir")


def _indice_entre_irmaos(obj, papel):
    """Posição do objeto entre as peças irmãs do mesmo papel, na ordem em que `build.gerar` as criou."""
    pai = obj.parent
    if pai is None:
        return 0
    irmaos = [filho for filho in pai.children
              if getattr(filho, 'btm_armario_parte', None) is not None
              and filho.btm_armario_parte.papel == papel]
    return irmaos.index(obj) if obj in irmaos else 0


def _sufixo_da_gaveta(obj):
    """Sufixo do nome que agrupa as peças da mesma gaveta (`" da gaveta 2"`), como `build` as nomeia."""
    if SEPARADOR_GAVETA not in obj.name:
        return None
    return SEPARADOR_GAVETA + obj.name.rsplit(SEPARADOR_GAVETA, 1)[1]


def _indice_da_porta(porta):
    """Número da folha no nome da porta (`"Porta 2"` → `"2"`), como `build` a nomeia, ou `None`."""
    if not porta.name.startswith('Porta '):
        return None
    return porta.name[len('Porta '):].split('.')[0].strip()


def _dobradicas_da_porta(porta):
    """As dobradiças da folha: irmãs com `ferragem = 'DOBRADICA'` e o mesmo número no nome (026).

    Na articulada procedural (031, opção 2, 4-barras da fase 2) cada dobradiça é 5 peças — placa, copo,
    braço e os dois elos — com os códigos próprios, e as 5 entram no grupo; placa e braço são inertes
    (`curso=0`) e copo e elos articulam (`_deslocamento_de`).
    """
    indice = _indice_da_porta(porta)
    if indice is None or porta.parent is None:
        return ()
    sufixo = f"{SEPARADOR_PORTA}{indice}"
    codigos = ('DOBRADICA', dobradica_mod.DOBRADICA_PLACA, dobradica_mod.DOBRADICA_COPO,
               dobradica_mod.DOBRADICA_BRACO, dobradica_mod.DOBRADICA_ELO_2,
               dobradica_mod.DOBRADICA_ELO_3)
    achadas = []
    for irmao in porta.parent.children:
        parte = getattr(irmao, 'btm_armario_parte', None)
        if parte is None or parte.ferragem not in codigos:
            continue
        if irmao.name.endswith(sufixo) or f"{sufixo}." in irmao.name:
            achadas.append(irmao)
    return tuple(achadas)


def _porta_da_dobradica(obj):
    """A folha dona da dobradiça, pelo número gravado no nome dela, ou `None`."""
    if SEPARADOR_PORTA not in obj.name or obj.parent is None:
        return None
    indice = obj.name.rsplit(SEPARADOR_PORTA, 1)[1].split('.')[0].strip()
    for irmao in obj.parent.children:
        parte = getattr(irmao, 'btm_armario_parte', None)
        if irmao is obj or parte is None or parte.papel != 'PORTA':
            continue
        if _indice_da_porta(irmao) == indice:
            return irmao
    return None


def _grupo(alvo):
    """O alvo e as peças que andam com ele: as da mesma gaveta, as dobradiças da porta e os filhos.

    A corrediça 3D entra na animação como irmã da frente, com o nome marcado pelo mesmo sufixo de gaveta: assim o
    trilho interno anda o curso inteiro e a gaiola (`ferragem = 'GAIOLA'`) anda `CURSO_GAIOLA` dele. As dobradiças
    entram como irmãs da folha pelo sufixo de porta (026) e giram no mesmo pivô dela — na articulada procedural são
    5 peças por dobradiça (placa e braço parados, copo com a folha, elos articulados). Objeto filho da frente anda com
    ela, sem conta própria.
    """
    grupo = [alvo]
    parte = getattr(alvo, 'btm_armario_parte', None)
    if parte.papel == 'PORTA':
        grupo.extend(_dobradicas_da_porta(alvo))
    elif parte.papel not in ('FOLHA', 'PORTA'):
        sufixo = _sufixo_da_gaveta(alvo)
        if sufixo is not None and alvo.parent is not None:
            for irmao in alvo.parent.children:
                if irmao is alvo or getattr(irmao, 'btm_armario_parte', None) is None:
                    continue
                if _sufixo_da_gaveta(irmao) == sufixo:
                    grupo.append(irmao)
    grupo.extend(alvo.children)
    return tuple(grupo)


# Deslocamento de cada peça ----------------------------------------------------------------------------------------
def _limites(obj, raiz=None):
    """(x mínimo, x máximo, y mínimo) da peça em coordenadas de mundo, para achar a linha da dobradiça.

    Vale a pose de quando a peça estava **fechada**: com ela já aberta, o `matrix_world` está girado e o pivô sairia
    do lugar a cada toque (`_fechadas` guarda a matriz de referência).
    """
    if obj.type != 'MESH':
        return None
    matriz = _fechadas.get(obj.name, obj.matrix_world)
    if raiz is not None:          # limites no referencial do movel (o armario pode estar girado)
        try:
            matriz = raiz.matrix_world.inverted() @ matriz
        except (ValueError, ReferenceError):
            pass
    pontos = [matriz @ vertice.co for vertice in obj.data.vertices]
    if not pontos:
        return None
    return min(p.x for p in pontos), max(p.x for p in pontos), min(p.y for p in pontos)


def _lado_da_dobradica(obj, raiz):
    """Lado da dobradiça da folha de porta, conforme o armário (RN-10, alternada alterna por folha).

    No misto, o pivô acompanha a dobradiça efetiva da porta (a gerada no `build`): com a opção em
    EXTERNA/DIVISORIA a folha gira na borda escolhida, não na da `porta_dobradica`.
    """
    escolha = raiz.btm_armario.porta_dobradica
    if getattr(raiz.btm_armario, 'misto_lado_a_lado', False):
        escolha = misto_mod.dobradica_efetiva(
            getattr(raiz.btm_armario, 'misto_lado', 'DIREITA'),
            getattr(raiz.btm_armario, 'misto_dobradica', 'PADRAO'), escolha)
    if escolha == portas_mod.ALTERNADA:
        return portas_mod.ESQUERDA if _indice_entre_irmaos(obj, 'PORTA') % 2 == 0 else portas_mod.DIREITA
    return escolha


def _no_mundo(raiz, vetor):
    """Vetor no referencial do armario levado ao mundo (o movel pode estar girado)."""
    try:
        return raiz.matrix_world.to_3x3() @ vetor
    except (ReferenceError, AttributeError):
        return vetor


def _caixa_malha(obj, raiz):
    """(x_min, x_max, y_min, y_max, z_min, z_max) da malha na pose fechada, no referencial do armário (m).

    Como `_limites`, vale a pose fechada (`_fechadas`): com a peça já aberta, o `matrix_world` está girado e
    os pinos da articulada sairiam do lugar.
    """
    if obj.type != 'MESH':
        return None
    matriz = _fechadas.get(obj.name, obj.matrix_world)
    if raiz is not None:
        try:
            matriz = raiz.matrix_world.inverted() @ matriz
        except (ValueError, ReferenceError):
            pass
    pontos = [matriz @ vertice.co for vertice in obj.data.vertices]
    if not pontos:
        return None
    return (min(p.x for p in pontos), max(p.x for p in pontos),
            min(p.y for p in pontos), max(p.y for p in pontos),
            min(p.z for p in pontos), max(p.z for p in pontos))


def _porta_lateral_l(folha, raiz):
    """(caixa da folha em metros, espelhado) quando a folha é a porta lateral do L, ou `None`.

    A porta lateral do L é fina em X e longa em Y (o plano dela é YZ, voltado para o vão); a porta
    do braço da frente é fina em Y e longa em X e segue a regra comum da dobradiça. O `espelhado` é
    o lado do canto DIR (o L espelhado: a porta lateral fica à direita e abre para o outro lado).
    """
    armario = getattr(raiz, 'btm_armario', None) if raiz is not None else None
    if armario is None or str(getattr(armario, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return None
    caixa = _caixa_malha(folha, raiz)
    if caixa is None:
        return None
    x_min, x_max, y_min, y_max, _z_min, _z_max = caixa
    if (x_max - x_min) * 1000.0 > 40.0 or (y_max - y_min) * 1000.0 < 100.0:
        return None
    espelhado = str(getattr(armario, 'corner_side', 'ESQ') or 'ESQ').upper() == 'DIR'
    return (x_min, x_max, y_min, y_max), espelhado


def _pivo_e_angulo(obj, raiz, graus):
    """(pivô no mundo, ângulo total) da folha dona da dobradiça, ou `(None, None)`.

    O pivô é a aresta da dobradiça na face da frente da folha (`_limites` da folha fechada); o sentido vem da
    direção do armário (044): `FORA` é o normal (esquerda −95°, direita +95°) e `DENTRO` inverte — na ilha
    dupla-face a traseira espelha o sentido da frente.
    A porta lateral do L (mockup) é a exceção: a dobradiça fica na ponta externa do braço (y máximo
    com a dobradiça à direita no ESQ, espelhado no DIR) e o giro abre para o vão sem o espelho de
    sentido da traseira, que só vale para a folha de trás da ilha (plano XY) — a lateral é plano YZ.
    """
    folha = _porta_da_dobradica(obj) or obj
    limites = _limites(folha, raiz)
    if limites is None:
        return None, None
    x_min, x_max, y_min = limites
    esquerda = _lado_da_dobradica(folha, raiz) == portas_mod.ESQUERDA
    lado = portas_mod.ESQUERDA if esquerda else portas_mod.DIREITA
    sentido = str(getattr(getattr(raiz, 'btm_armario', None), 'porta_sentido', 'FORA') or 'FORA')
    lateral = _porta_lateral_l(folha, raiz)
    if lateral is not None:
        (lx_min, lx_max, ly_min, ly_max), espelhado = lateral
        lado_efetivo = 'DIREITA' if (lado == 'DIREITA') != espelhado else 'ESQUERDA'
        x_face = lx_min if espelhado else lx_max
        y_borda = ly_max if lado_efetivo == 'DIREITA' else ly_min
        pivo = Vector((x_face, y_borda, 0.0))
        try:                                     # pivo do referencial do movel para o mundo
            pivo = raiz.matrix_world @ pivo
        except (ReferenceError, AttributeError):
            pass
        return pivo, direcao_mod.sinal_de_giro(lado, sentido) * math.radians(float(graus))
    pivo = Vector((x_min if esquerda else x_max, y_min, 0.0))
    try:                                     # pivo do referencial do movel para o mundo
        pivo = raiz.matrix_world @ pivo
    except (ReferenceError, AttributeError):
        pass
    sentido = direcao_mod.sentido_efetivo(y_min * 1000.0, sentido)
    return pivo, direcao_mod.sinal_de_giro(lado, sentido) * math.radians(float(graus))


def _quatro_barras(obj, raiz):
    """(J_A, J_B, J_C, J_D no mundo, espelhado, ângulo total) do 4-barras da folha, ou `None`.

    Os pivôs fechados vêm da calibração pura (`dobradica.calibracao_quatro_barras`), recalculada a partir
    da caixa da folha fechada e do sentido bruto da raiz — a traseira espelha por dentro, como no `build`.
    A folha tem o 4-barras quando alguma dobradiça dela tem elo (`DOBRADICA_ELO_2`); sem elo é a Hettich
    rígida e o giro é o de pivô fixo. `None` quando não dá para calibrar: cai para `'girar'`.
    """
    folha = _porta_da_dobradica(obj) or obj
    if folha is None or folha.type != 'MESH':
        return None
    if not any(getattr(getattr(irmao, 'btm_armario_parte', None), 'ferragem', 'NENHUMA')
               == dobradica_mod.DOBRADICA_ELO_2 for irmao in _dobradicas_da_porta(folha)):
        return None
    caixa_folha = _caixa_malha(folha, raiz)
    if caixa_folha is None:
        return None
    parte = getattr(obj, 'btm_armario_parte', None)
    _pivo, angulo = _pivo_e_angulo(obj, raiz, float(parte.curso_mm))
    if angulo is None:
        return None
    lado = _lado_da_dobradica(folha, raiz)
    sentido = str(getattr(getattr(raiz, 'btm_armario', None), 'porta_sentido', 'FORA') or 'FORA')
    traseira = caixa_folha[2] * 1000.0 >= -0.5
    caixa_mm = ((caixa_folha[0] * 1000.0, caixa_folha[2] * 1000.0, caixa_folha[4] * 1000.0),
                (caixa_folha[1] * 1000.0, caixa_folha[3] * 1000.0, caixa_folha[5] * 1000.0))
    # O Z dos pivôs é o da dobradiça (o do primeiro elo da folha): para a folha, o meio-Z dela não é
    # o de dobradiça nenhuma — o Z não muda a matriz (o giro é em torno de Z), mas o pivô da spec tem
    # que ser o da dobradiça de fato, não um ponto arbitrário no meio da folha.
    centro_z = None
    for irmao in _dobradicas_da_porta(folha):
        if getattr(getattr(irmao, 'btm_armario_parte', None), 'ferragem', 'NENHUMA') \
                == dobradica_mod.DOBRADICA_ELO_2:
            caixa_elo = _caixa_malha(irmao, raiz)
            if caixa_elo is not None:
                centro_z = (caixa_elo[4] + caixa_elo[5]) / 2.0 * 1000.0
            break
    if centro_z is None:
        caixa_obj = _caixa_malha(obj, raiz)
        centro_z = (caixa_obj[4] + caixa_obj[5]) / 2.0 * 1000.0 if caixa_obj is not None \
            else (caixa_folha[4] + caixa_folha[5]) / 2.0 * 1000.0
    pivos = dobradica_mod.calibracao_quatro_barras(caixa_mm, lado, sentido, traseira, centro_z)
    try:
        mundo = [raiz.matrix_world @ Vector((p[0] * 0.001, p[1] * 0.001, p[2] * 0.001))
                 for p in (pivos['J_A'], pivos['J_B'], pivos['J_C'], pivos['J_D'])]
    except (ReferenceError, AttributeError):
        return None
    return mundo[0], mundo[1], mundo[2], mundo[3], pivos['espelhado'], angulo


def _deslocamento_de(obj, raiz):
    """Especificação do movimento do objeto do estado fechado para o aberto, ou `None` se ele não se mexe.

    ('mover', vetor) desloca em metros na direção do vetor; ('girar', pivô, ângulo) gira em torno da vertical no pivô;
    ('quatro_barras', J_A, J_B, J_C, J_D, espelhado, ângulo, modo) é o 4-barras da articulada procedural: o
    acoplador (folha e copo) segue o movimento rígido do resolvedor e cada elo gira em torno do seu pivô fixo.
    """
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is None or float(parte.curso_mm) <= 0.0:
        return None
    if parte.eixo == 'GIRO':
        # A dobradiça gira no pivô da folha dona dela, não no próprio canto (026). Na articulada procedural
        # (4-barras, fase 2) a folha e o copo seguem o acoplador e os elos giram nos pivôs fixos; placa e
        # braço são a terra e não se movem (curso 0, já filtrado acima).
        ferragem = getattr(parte, 'ferragem', 'NENHUMA')
        if ferragem == dobradica_mod.DOBRADICA_BRACO:
            return None
        quatro = _quatro_barras(obj, raiz)
        if quatro is not None:
            ja, jb, jc, jd, espelhado, angulo = quatro
            modo = 'acoplador'
            if ferragem == dobradica_mod.DOBRADICA_ELO_2:
                modo = 'elo2'
            elif ferragem == dobradica_mod.DOBRADICA_ELO_3:
                modo = 'elo3'
            return ('quatro_barras', ja, jb, jc, jd, espelhado, angulo, modo)
        pivo, angulo = _pivo_e_angulo(obj, raiz, float(parte.curso_mm))
        if pivo is None:
            return None
        return ('girar', pivo, angulo)
    curso = float(parte.curso_mm) * build.MM
    if getattr(parte, 'ferragem', 'NENHUMA') == 'GAIOLA':
        curso *= CURSO_GAIOLA
    if parte.eixo == 'Y':
        return ('mover', _no_mundo(raiz, Vector((0.0, -curso, 0.0))))
    if parte.eixo == 'X':
        # Sentidos opostos entre folhas vizinhas, como em `portas.folhas_deslizantes` (índice par para a esquerda).
        sentido = -1.0 if _indice_entre_irmaos(obj, 'FOLHA') % 2 == 0 else 1.0
        return ('mover', _no_mundo(raiz, Vector((sentido * curso, 0.0, 0.0))))
    return None


def _matriz(especificacao, progresso):
    """Matriz de mundo do movimento no progresso `progresso` (0 fechado, 1 aberto), com suavização nas pontas."""
    p = min(max(progresso, 0.0), 1.0)
    suave = p * p * (3.0 - 2.0 * p)
    if especificacao[0] == 'mover':
        return Matrix.Translation(especificacao[1] * suave)
    if especificacao[0] == 'quatro_barras':
        # O 4-barras é resolvido no referencial local do mecanismo e mapeado ao mundo pelo referencial
        # (J_A, J_D, J_B) fechado: e1 é a terra J_A→J_D e e2 sai do J_B fechado. O acoplador (folha e copo)
        # gira o ângulo total da folha e translada com J_B; cada elo gira em torno do seu pivô fixo
        # apontando para o pivô do copo. O resolvedor só vale até 95°: acima disso (bifold, 180°) os
        # pivôs congelam no de 95° e só a rotação do acoplador continua — a dobradiça real não abre tanto.
        _, ja, jb, jc, jd, espelhado, angulo, modo = especificacao
        graus = math.degrees(abs(angulo) * suave)
        graus_solve = min(graus, quatro_barras_mod.CURSO_MAX_GRAUS)
        _ja_l, jb_l, jc_l, _jd_l = quatro_barras_mod.pivos_locais(graus_solve, espelhado)
        _ja_0, jb_0, _jc_0, _jd_0 = quatro_barras_mod.pivos_locais(0.0, espelhado)
        e1 = (jd - ja).normalized()
        e2 = ((jb - ja) * 1000.0 - jb_0[0] * e1) / jb_0[1]

        def no_mundo(local):
            return ja + (local[0] * e1 + local[1] * e2) * 0.001

        def rumo(ponto, origem):
            vetor = ponto - origem
            return math.atan2(vetor.y, vetor.x)

        if modo == 'elo2':
            jb_aberto = no_mundo(jb_l)
            giro = rumo(jb_aberto, ja) - rumo(jb, ja)
            return (Matrix.Translation(ja) @ Matrix.Rotation(giro, 4, 'Z')
                    @ Matrix.Translation(-ja))
        if modo == 'elo3':
            jc_aberto = no_mundo(jc_l)
            giro = rumo(jc_aberto, jd) - rumo(jc, jd)
            return (Matrix.Translation(jd) @ Matrix.Rotation(giro, 4, 'Z')
                    @ Matrix.Translation(-jd))
        # Acoplador: rotação do ângulo total da folha em torno de J_B, que translada com o resolvedor.
        jb_aberto = no_mundo(jb_l)
        return (Matrix.Translation(jb_aberto) @ Matrix.Rotation(angulo * suave, 4, 'Z')
                @ Matrix.Translation(-jb))
    pivo, angulo = especificacao[1], especificacao[2]
    return (Matrix.Translation(pivo) @ Matrix.Rotation(angulo * suave, 4, 'Z')
            @ Matrix.Translation(-pivo))


def _progresso_atual(alvo):
    """Progresso da animação do alvo: o do timer em curso, o último aplicado, ou 1/0 pela pose (045)."""
    animacao = _animacoes.get(alvo.name)
    if animacao is not None:
        return animacao['p']
    if alvo.name in _progresso_aplicado:
        return _progresso_aplicado[alvo.name]
    return 1.0 if _deslocado(alvo) else 0.0


def progresso(alvo):
    """Progresso atual do alvo (0 fechado .. 1 aberto), exato mesmo no meio da animação (045)."""
    return _progresso_atual(alvo) if animavel(alvo) else 0.0


# Timer -----------------------------------------------------------------------------------------------------------
def _descartar(nome):
    """Só esquece a animação — usado de dentro do quadro, quando quem para o timer é o próprio Blender."""
    _animacoes.pop(nome, None)
    _handles.pop(nome, None)


def cancelar(nome):
    """Para e esquece a animação do alvo, desregistrando o timer se ele ainda estiver de pé."""
    funcao = _handles.pop(nome, None)
    _animacoes.pop(nome, None)
    if funcao is not None and bpy.app.timers.is_registered(funcao):
        bpy.app.timers.unregister(funcao)


def cancelar_tudo():
    """Para todas as animações — no `unregister()` e ao carregar outro arquivo."""
    for nome in tuple(_handles):
        cancelar(nome)
    _animacoes.clear()
    _fechadas.clear()
    _progresso_aplicado.clear()


def _concluir(nome, raiz):
    """Fecha a animação: grava o estado no armário e empurra o único passo de desfazer do toque (RF-16)."""
    animacao = _animacoes.pop(nome, None)
    _handles.pop(nome, None)
    if animacao is None:
        return
    _progresso_aplicado[nome] = 1.0 if animacao['abrir'] else 0.0
    armario = getattr(raiz, 'btm_armario', None)
    if armario is not None:
        armario.aberto = bool(animacao['abrir'])
    bpy.ops.ed.undo_push(message=tr("Abrir") if animacao['abrir'] else tr("Fechar"))


def _quadro(nome):
    """Função do timer do alvo: aplica um quadro e devolve o intervalo até o próximo, ou `None` no fim."""

    def quadro():
        animacao = _animacoes.get(nome)
        if animacao is None:
            _descartar(nome)
            return None
        raiz = bpy.data.objects.get(animacao['raiz'])
        if raiz is None:
            _descartar(nome)
            return None
        animacao['passo'] += 1
        fracao = min(1.0, animacao['passo'] / QUADROS)
        progresso = animacao['p0'] + (animacao['destino'] - animacao['p0']) * fracao
        for nome_objeto, especificacao, fechada in animacao['objetos']:
            objeto = bpy.data.objects.get(nome_objeto)
            if objeto is None:
                _descartar(nome)
                return None
            objeto.matrix_world = _matriz(especificacao, progresso) @ fechada
        animacao['p'] = progresso
        _progresso_aplicado[nome] = progresso
        if fracao >= 1.0:
            _concluir(nome, raiz)
            return None
        return INTERVALO

    return quadro


def _iniciar(alvo, abrir, progresso_inicial):
    """Monta o estado e registra o timer do alvo; `False` quando não há peça com movimento."""
    raiz = _raiz(alvo)
    if raiz is None:
        return False
    # No segundo toque, o movimento é o mesmo do timer que está saindo: o pivô da porta já não é o da peça fechada,
    # então reaproveitar a especificação é o que mantém a inversão no meio do caminho sem desvio.
    anterior = _animacoes.get(alvo.name) or {}
    anteriores = {nome: espec for nome, espec, _fechada in anterior.get('objetos', ())}
    cancelar(alvo.name)
    grupo = _grupo(alvo)
    if progresso_inicial <= 1e-6:
        for objeto in grupo:
            _fechadas[objeto.name] = objeto.matrix_world.copy()
    objetos = []
    for objeto in grupo:
        especificacao = anteriores.get(objeto.name) or _deslocamento_de(objeto, raiz)
        if especificacao is None:
            continue
        fechada = _matriz(especificacao, progresso_inicial).inverted() @ objeto.matrix_world.copy()
        objetos.append((objeto.name, especificacao, fechada))
    if not objetos:
        return False
    _animacoes[alvo.name] = {
        'passo': 0,
        'abrir': bool(abrir),
        'p0': progresso_inicial,
        'p': progresso_inicial,
        'destino': 1.0 if abrir else 0.0,
        'raiz': raiz.name,
        'objetos': objetos,
    }
    funcao = _quadro(alvo.name)
    _handles[alvo.name] = funcao
    bpy.app.timers.register(funcao, first_interval=0.0)
    return True


def alternar(alvo):
    """Inverte o estado do alvo e começa a animação; devolve o estado de destino, ou `None` se não for animável."""
    if not animavel(alvo):
        return None
    progresso = _progresso_atual(alvo)
    abrir = not estado(alvo)
    if not _iniciar(alvo, abrir, progresso):
        return None
    return abrir


def aplicar(alvo, progresso):
    """Leva o alvo ao `progresso` (0 fechado .. 1 aberto, travado) sem animar, com a pose absoluta a partir do
    repouso (045): o pivô e o ângulo vêm de `_deslocamento_de` e a matriz fechada de `_fechadas`, nunca da rotação
    corrente — tocar de novo não soma nada sobre o toque anterior.

    É o que a inspeção ("Abrir Portas e Gavetas") precisa: o tween dela já interpola, então cada quadro pede só a
    pose. O timer em curso é cancelado antes, para não brigar com a pose direta. Devolve `True` quando há movimento
    animável.
    """
    if not animavel(alvo):
        return False
    progresso = min(1.0, max(0.0, float(progresso)))
    raiz = _raiz(alvo)
    if raiz is None:
        return False
    atual = _progresso_atual(alvo)   # exato: timer em curso, último aplicado, ou 0/1 pela pose
    cancelar(alvo.name)
    grupo = _grupo(alvo)
    if atual <= 1e-6:
        for objeto in grupo:
            _fechadas[objeto.name] = objeto.matrix_world.copy()
    for objeto in grupo:
        especificacao = _deslocamento_de(objeto, raiz)
        if especificacao is None:
            continue
        fechada = _fechadas.get(objeto.name)
        if fechada is None:
            fechada = _matriz(especificacao, atual).inverted() @ objeto.matrix_world.copy()
        objeto.matrix_world = _matriz(especificacao, progresso) @ fechada
    _progresso_aplicado[alvo.name] = progresso
    return True


def confirmar(alvo, progresso):
    """Pose final absoluta (`aplicar`) + estado gravado no armário + um passo de desfazer (045, RF-16).

    É o `commit` da inspeção: o tween já deixou a peça no alvo, então não há animação — só a pose exata, o `aberto`
    do armário e o passo de desfazer do toque. Devolve `True` quando há movimento animável.
    """
    if not animavel(alvo):
        return False
    progresso = min(1.0, max(0.0, float(progresso)))
    if not aplicar(alvo, progresso):
        return False
    raiz = _raiz(alvo)
    armario = getattr(raiz, 'btm_armario', None) if raiz is not None else None
    if armario is not None:
        armario.aberto = progresso >= 0.5
    bpy.ops.ed.undo_push(message=tr("Abrir") if progresso >= 0.5 else tr("Fechar"))
    return True


def definir(alvo, progresso):
    """Leva o alvo a `progresso` (0 fechado .. 1 aberto) sem inverter o que está, com animação.

    Entrada animada (menu, "Abrir/Fechar tudo" da janela): os destinos são os extremos, então `progresso >= 0.5`
    abre e o resto fecha, sempre a partir do progresso atual (inverter no meio não perde o ponto). A inspeção usa
    `aplicar` (pose por quadro) e `confirmar` (pose final + estado), não esta. Devolve `True` quando há movimento
    animável.
    """
    if not animavel(alvo):
        return False
    atual = _progresso_atual(alvo)
    if abs(float(progresso) - atual) <= 1e-6:
        return True
    return _iniciar(alvo, float(progresso) >= 0.5, atual)


@persistent
def _ao_carregar(_arquivo):
    """Arquivo novo: os timers não persistentes morreram, então o dicionário de módulo some junto."""
    cancelar_tudo()


# Operador --------------------------------------------------------------------------------------------------------
class BTM_OT_ArmarioV2Alternar(bpy.types.Operator):
    """Abre ou fecha a gaveta, a folha deslizante ou a porta selecionada do armário v2"""

    bl_idname = "caffmob.armario_v2_alternar"
    bl_label = "Abrir / Fechar"
    # O operador só agenda o timer; o passo de desfazer é empurrado no último quadro (RF-16), por isso não é `UNDO`:
    # um `UNDO` aqui gravaria um passo vazio e o segundo toque no meio da animação deixaria dois passos.
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if alvo_de(context) is None:
            cls.poll_message_set(tr("Selecione uma gaveta, folha ou porta do armário v2"))
            return False
        return True

    def execute(self, context):
        alvo = alvo_de(context)
        if alvo is None:
            return {'CANCELLED'}
        if alternar(alvo) is None:
            return {'CANCELLED'}
        return {'FINISHED'}


classes = (BTM_OT_ArmarioV2Alternar,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if _ao_carregar not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_ao_carregar)


def unregister():
    cancelar_tudo()
    if _ao_carregar in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_ao_carregar)
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
