"""Direção de abertura das portas do armário v2 (044): os quatro lados e a inversão da folha.

O mesmo modelo das aberturas (`openings/direcao.py`): a direção completa da folha é **(lado da dobradiça,
sentido)** — quatro chaves:

    Dentro e esquerda · Dentro e direita · Fora e esquerda · Fora e direita

No armário, o lado vive em `porta_dobradica` (ESQUERDA/DIREITA/ALTERNADA) e o sentido em `porta_sentido`
(FORA/DENTRO), os dois no spec e nas props (`BTM_PG_ArmarioV2`): escolher ou inverter a direção escreve os dois e
regenera o armário (`ops.gerar_armario`), então a direção sobrevive a qualquer reconstrução — não é só visual.

Semântica do sentido (porta de giro): `FORA` é o sentido normal da dobradiça — a folha gira para fora do armário,
para o ambiente (esquerda −95°, direita +95°, como `portas.sinal_de_giro`); `DENTRO` inverte o sinal e a folha gira
para dentro do armário, então ao animar ela varre o interior. O arco do overlay (`selection/component_overlay.py`)
aponta para o lado do giro e prova o sentido sem abrir a porta. Na ilha dupla-face a traseira espelha o sentido da
frente (Leonardo, 2026-12-05): a face de trás é o +Y, o contrário da frente, então o sentido efetivo dela inverte
(`sentido_efetivo`) — com a frente em FORA, a traseira também abre para fora, do lado dela. A dobradiça fica na
mesma aresta em X nos dois lados; só o sentido do giro espelha.

Comportamento por tipo de porta:

- **Giro (porta de abrir, com dobradiça):** as quatro direções valem; inverter troca o lado da
  dobradiça e **mantém o sentido** (FORA_ESQ ↔ FORA_DIR, DENTRO_ESQ ↔ DENTRO_DIR) — o giro inverte
  (horário ↔ anti-horário) porque a dobradiça foi para o outro lado, mas a folha continua abrindo
  para o mesmo lado do armário, como o inverter das aberturas (`openings/direcao.py`). Com
  `ALTERNADA` não há um lado só para inverter, então o inverter avisa e não altera nada. No misto
  lado a lado com a dobradiça fixada na borda escolhida (Borda externa/Junto à divisória, Leonardo
  2026-12-05), a escolha relativa vence: o inverter não move a folha e avisa.
- **Correr (porta deslizante):** não tem dobradiça para inverter nem giro para escolher — `definir` e `inverter`
  avisam e **não alteram nada**, em vez de fingir que trocaram.
- **Basculante / bifold:** não existem no motor v2. A ponte do editor antigo converte a basculante em porta de
  abrir à esquerda (`ponte.py`), então depois de convertida ela segue as regras do giro.

O topo do módulo é Python puro (milímetros, sem `bpy`): `DIRECOES`, `direcao_da_folha`, `inverter_chave`,
`sinal_de_giro`, `arco_de_abertura`, `tipo_da_porta` e `acao_para_tipo` rodam nos testes sem o Blender. O `bpy`
entra só nas funções que leem a cena ou regeneram (`folha_da_porta`, `ler`, `definir`, `inverter`, `alvo`).
"""

import math

from . import portas as portas_mod

# chave: (rótulo, ícone, dobradiça, sentido) — as mesmas chaves das aberturas (`openings/direcao.py`).
DIRECOES = (
    ('DENTRO_ESQ', "↖ Dentro esq.", 'TRIA_UP_LEFT', 'ESQUERDA', 'DENTRO'),
    ('DENTRO_DIR', "↗ Dentro dir.", 'TRIA_UP_RIGHT', 'DIREITA', 'DENTRO'),
    ('FORA_ESQ', "↙ Fora esq.", 'TRIA_DOWN_LEFT', 'ESQUERDA', 'FORA'),
    ('FORA_DIR', "↘ Fora dir.", 'TRIA_DOWN_RIGHT', 'DIREITA', 'FORA'),
)
PADRAO = 'FORA_ESQ'          # o padrão do spec: dobradiça à esquerda, sentido para fora
FORA, DENTRO = 'FORA', 'DENTRO'

# Tipos de porta do armário (o que `build.pecas` gera de fato): giro, correr ou nenhuma.
GIRO, CORRER, NENHUMA = 'GIRO', 'CORRER', 'NENHUMA'


def _por_chave(chave):
    for dados in DIRECOES:
        if dados[0] == chave:
            return dados
    return DIRECOES[2]


def rotulo_direcao(chave):
    """Rótulo da direção (uma de `DIRECOES`), ou o da padrão sem chave válida."""
    return _por_chave(chave)[1]


def direcao_da_folha(lado, sentido):
    """Chave da direção da folha (lado da dobradiça, sentido), ou `None` sem lado/sentido válido."""
    lado = str(lado or '').upper()
    sentido = str(sentido or '').upper()
    for chave, _rotulo, _icone, dobradica, sentido_esperado in DIRECOES:
        if dobradica == lado and sentido_esperado == sentido:
            return chave
    return None


def lado_e_sentido(chave):
    """(lado da dobradiça, sentido) da chave; a padrão quando a chave não existe."""
    _chave, _rotulo, _icone, lado, sentido = _por_chave(chave)
    return lado, sentido


def inverter_chave(chave):
    """A direção invertida: troca o lado da dobradiça, mantendo o sentido de abertura.

    O giro inverte (horário ↔ anti-horário, −95° ↔ +95°) porque a dobradiça foi para o outro lado,
    mas a folha continua abrindo para o mesmo lado do armário — como o inverter das aberturas
    (`openings/direcao.py`), que usa o mesmo mapa.
    """
    return {'DENTRO_ESQ': 'DENTRO_DIR', 'DENTRO_DIR': 'DENTRO_ESQ',
            'FORA_ESQ': 'FORA_DIR', 'FORA_DIR': 'FORA_ESQ'}.get(chave, PADRAO)


def sinal_de_giro(lado, sentido=FORA):
    """Sinal do giro da folha: o de `portas.sinal_de_giro` (esquerda −1, direita +1 no `FORA`)."""
    return portas_mod.sinal_de_giro(lado, sentido)


def sentido_efetivo(y_min_mm, sentido):
    """Sentido de abertura efetivo da folha: a traseira (ilha dupla-face) espelha o da frente (Leonardo, 2026-12-05).

    `y_min_mm` é o Y mínimo da caixa da folha no referencial do armário, em milímetros (frente em −profundidade,
    trás em 0). A traseira fica na face de trás (Y ≈ 0): o 'fora' dela é o +Y, o contrário do da frente — então o
    sentido inverte, e a folha abre para fora do seu lado: com a frente em FORA, a traseira também abre FORA (do
    lado dela); com a frente em DENTRO, a traseira também abre para dentro. A frente (Y < 0) mantém o sentido.
    """
    sentido = str(sentido or '').upper()
    if float(y_min_mm) >= -0.5:
        return DENTRO if sentido == FORA else FORA
    return sentido


def eh_porta_lateral_l(caixa_folha):
    """A folha é a porta lateral do L (plano YZ, fina em X e longa em Y), ou não.

    A porta do braço da frente e as portas comuns são finas em Y e longas em X; a lateral do L é o
    contrário (espessura em X, comprimento em Y). O teste é relativo — vale para qualquer braço —
    e nenhuma porta fora do L tem essa geometria (a diagonal do oblíquo e a curva do côncavo
    abrangem X e Y ao mesmo tempo).
    """
    (x0, y0, _z0), (x1, y1, _z1) = caixa_folha
    return (x1 - x0) <= 40.0 and (y1 - y0) > (x1 - x0)


def arco_de_abertura(caixa_folha, lado, sentido=FORA, graus=portas_mod.ABERTURA_GRAUS, passos=24,
                     espelhado=False):
    """Arco de abertura da folha no referencial do armário, em milímetros.

    `caixa_folha` é ((x0, y0, z0), (x1, y1, z1)) da folha fechada; `lado` é a aresta da dobradiça e `sentido` o
    sentido de abertura. Devolve {'dobradica': (x, y, z), 'pontos': [(x, y, z), ...], 'aberta': (x, y, z)}: o
    pivô na aresta da dobradiça (face da frente, meia altura), os pontos do arco da ponta fechada até a aberta e a
    ponta da folha aberta — o que o overlay desenha e o que prova o lado e o sentido sem animar.
    A porta lateral do L (mockup) é o plano YZ: a dobradiça fica na ponta externa do braço (y máximo
    com a dobradiça à direita no ESQ, espelhado no DIR — `espelhado` é o lado do canto DIR) e a folha
    gira no plano XY em volta dela, abrindo para o vão. O sinal é o cru de `lado`/`sentido`, sem o
    espelho da traseira (o mesmo da `anim._pivo_e_angulo`).
    """
    (x0, y0, z0), (x1, y1, z1) = caixa_folha
    largura = float(x1 - x0)
    if largura <= 0.0 or float(z1 - z0) <= 0.0:
        return None
    esquerda = str(lado or '').upper() != 'DIREITA'
    if eh_porta_lateral_l(caixa_folha):
        lado_efetivo = 'DIREITA' if (not esquerda) != espelhado else 'ESQUERDA'
        x_frente = float(x0 if espelhado else x1)
        y_dobradica = float(y1 if lado_efetivo == 'DIREITA' else y0)
        dobradica = (x_frente, y_dobradica, (float(z0) + float(z1)) / 2.0)
        comprimento = float(y1 - y0)
        # Direção fechada, da dobradiça para a borda livre: −Y com a dobradiça atrás, +Y na frente.
        fechada = (0.0, -1.0) if lado_efetivo == 'DIREITA' else (0.0, 1.0)
        sinal = sinal_de_giro('ESQUERDA' if esquerda else 'DIREITA', sentido)
        pontos = []
        for passo in range(max(1, int(passos)) + 1):
            angulo = math.radians(float(graus) * sinal * passo / max(1, int(passos)))
            cosseno, seno = math.cos(angulo), math.sin(angulo)
            direcao = (fechada[0] * cosseno - fechada[1] * seno, fechada[0] * seno + fechada[1] * cosseno)
            pontos.append((dobradica[0] + comprimento * direcao[0],
                           dobradica[1] + comprimento * direcao[1], dobradica[2]))
        return {'dobradica': dobradica, 'pontos': pontos, 'aberta': pontos[-1]}
    dobradica = (float(x0 if esquerda else x1), float(y0), (float(z0) + float(z1)) / 2.0)
    # Direção fechada, da dobradiça para a borda livre: +X com a dobradiça à esquerda, −X à direita.
    fechada = (1.0, 0.0) if esquerda else (-1.0, 0.0)
    sinal = sinal_de_giro('ESQUERDA' if esquerda else 'DIREITA', sentido)
    pontos = []
    for passo in range(max(1, int(passos)) + 1):
        angulo = math.radians(float(graus) * sinal * passo / max(1, int(passos)))
        cosseno, seno = math.cos(angulo), math.sin(angulo)
        direcao = (fechada[0] * cosseno - fechada[1] * seno, fechada[0] * seno + fechada[1] * cosseno)
        pontos.append((dobradica[0] + largura * direcao[0], dobradica[1] + largura * direcao[1], dobradica[2]))
    return {'dobradica': dobradica, 'pontos': pontos, 'aberta': pontos[-1]}


def tipo_da_porta(spec):
    """Tipo de porta do spec ou das props do armário: GIRO, CORRER ou NENHUMA (o que `build` gera de fato).

    Com as duas famílias ativas (o `validate` proíbe, RN-14) a deslizante vence no `build`, então aqui também.
    """
    porta_ativa = bool(getattr(spec, 'porta_ativa', False))
    deslizante_ativa = bool(getattr(spec, 'deslizante_ativa', False))
    if porta_ativa and not deslizante_ativa:
        return GIRO
    if deslizante_ativa:
        return CORRER
    return NENHUMA


def acao_para_tipo(tipo):
    """(pode_aplicar, aviso) de escolher/inverter a direção neste tipo de porta.

    Só o giro aceita: a deslizante não tem dobradiça para inverter e sem porta não há o que inverter — nos dois
    casos o aviso explica e nada é alterado.
    """
    from ..data.i18n import tr
    if tipo == GIRO:
        return True, None
    if tipo == CORRER:
        return False, tr("A porta deslizante não tem dobradiça para inverter: a direção de giro não se aplica a ela")
    return False, tr("O armário não tem porta de abrir: ative a porta na aba Portas")


# Cena ----------------------------------------------------------------------------------------------------------------

def folhas(raiz):
    """Folhas de porta de abrir filhas da raiz, na ordem em que o `build` as criou."""
    if raiz is None:
        return []
    return [filho for filho in getattr(raiz, 'children', ()) or ()
            if getattr(getattr(filho, 'btm_armario_parte', None), 'papel', '') == 'PORTA']


def primeira_folha(raiz):
    """Primeira folha de porta do armário, ou `None` sem porta gerada."""
    achadas = folhas(raiz)
    return achadas[0] if achadas else None


def folha_da_porta(obj):
    """Folha de porta de abrir do armário v2 dona de `obj`: ela mesma, ou a dona da dobradiça.

    A dobradiça resolve pela dona (`anim._porta_da_dobradica`); qualquer outra peça, a raiz ou um objeto fora do
    armário devolve `None`. A raiz do armário fica de fora de propósito: ela não é uma folha.
    """
    if obj is None:
        return None
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is None:
        return None
    folha = None
    if getattr(parte, 'papel', '') == 'PORTA':
        folha = obj
    elif getattr(parte, 'ferragem', 'NENHUMA') in ('DOBRADICA', 'DOBRADICA_PLACA', 'DOBRADICA_COPO',
                                                 'DOBRADICA_BRACO', 'DOBRADICA_ELO_2', 'DOBRADICA_ELO_3'):
        from . import anim as anim_mod
        folha = anim_mod._porta_da_dobradica(obj)
    if folha is None:
        return None
    from . import build as build_mod
    return folha if build_mod.raiz_de(folha) is not None else None


def lado_da_folha(raiz, folha):
    """Lado da dobradiça da folha: o do spec, ou o da posição dela com `ALTERNADA` (par como a esquerda)."""
    if raiz is None or folha is None:
        return None
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return None
    escolha = str(getattr(armario, 'porta_dobradica', 'ESQUERDA') or 'ESQUERDA').upper()
    if escolha in ('ESQUERDA', 'DIREITA'):
        return escolha
    if escolha != 'ALTERNADA':
        return 'ESQUERDA'
    from . import anim as anim_mod
    return 'ESQUERDA' if anim_mod._indice_entre_irmaos(folha, 'PORTA') % 2 == 0 else 'DIREITA'


def lado_da_dobradica_na_cena(folha):
    """Lado da dobradiça lido da geometria gerada (dobradiças à esquerda ou à direita da folha), ou `None`.

    Compara o centro das dobradiças da folha com o centro dela no referencial do armário — o mesmo critério do
    `_direcao_da_folha` das aberturas, que lê a folha em vez do símbolo. Vale para a dobradiça procedural e para a
    malha do usuário: as duas chegam na cena com a matriz de mundo posicionada.
    """
    if folha is None:
        return None
    from . import anim as anim_mod
    from . import build as build_mod
    raiz = build_mod.raiz_de(folha)
    if raiz is None:
        return None
    dobradicas = anim_mod._dobradicas_da_porta(folha)
    if not dobradicas:
        return None
    try:
        from mathutils import Vector  # type: ignore
        inversa = raiz.matrix_world.inverted()

        def centro_x(obj):
            centro = sum((Vector(canto) for canto in obj.bound_box), Vector()) / 8.0
            return (inversa @ obj.matrix_world @ centro).x

        centro_folha = centro_x(folha)
        centro_dobradicas = sum(centro_x(dobradica) for dobradica in dobradicas) / len(dobradicas)
    except (AttributeError, ReferenceError, TypeError, ValueError):
        return None
    return 'ESQUERDA' if centro_dobradicas < centro_folha else 'DIREITA'


def ler(raiz, folha=None):
    """Chave da direção atual do armário (props), ou `None` sem porta de abrir.

    Com `ALTERNADA` a chave sai da primeira folha (ou da folha dada): o padrão alternado não tem um lado só.
    """
    if raiz is None:
        return None
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None or not getattr(armario, 'porta_ativa', False):
        return None
    lado = lado_da_folha(raiz, folha or primeira_folha(raiz))
    sentido = str(getattr(armario, 'porta_sentido', FORA) or FORA).upper()
    return direcao_da_folha(lado, sentido)


def _y_min_mm(raiz, folha):
    """Y mínimo da folha no referencial do armário, em milímetros (frente < 0, trás ≈ 0)."""
    from mathutils import Vector  # type: ignore
    inversa = raiz.matrix_world.inverted()
    pontos = [inversa @ folha.matrix_world @ Vector(c) for c in folha.bound_box]
    return min(p.y for p in pontos) * 1000.0


def ler_da_folha(raiz, folha):
    """Chave da direção lida da folha gerada (dobradiça na cena + sentido das props), ou `None` sem dobradiça.

    Na ilha dupla-face a traseira espelha o sentido da frente (`sentido_efetivo`): a chave lida dela é a
    efetiva — o que a folha de fato faz — então com a frente em FORA_ESQ a traseira lê DENTRO_ESQ (o giro
    dela é +95°, como o de uma folha DENTRO à esquerda), e não a direção do armário.
    """
    if raiz is None or folha is None:
        return None
    lado = lado_da_dobradica_na_cena(folha)
    if lado is None:
        return None
    sentido = str(getattr(getattr(raiz, 'btm_armario', None), 'porta_sentido', FORA) or FORA).upper()
    try:
        sentido = sentido_efetivo(_y_min_mm(raiz, folha), sentido)
    except (AttributeError, ReferenceError, TypeError, ValueError):
        pass
    return direcao_da_folha(lado, sentido)


def alvo(context):
    """(raiz, folha) da direção no contexto: folha ou dobradiça ativa, ou a raiz com porta de abrir.

    A raiz sozinha vale porque o painel do armário trabalha com o armário inteiro; qualquer outra peça (prateleira,
    gaveta, folha deslizante) não é alvo e devolve `(None, None)`.
    """
    camada = getattr(context, 'view_layer', None)
    ativo = camada.objects.active if camada is not None else None
    if ativo is None:
        return None, None
    from . import build as build_mod
    folha = folha_da_porta(ativo)
    if folha is not None:
        return build_mod.raiz_de(folha), folha
    if build_mod.e_raiz(ativo):
        armario = getattr(ativo, 'btm_armario', None)
        if armario is not None and getattr(armario, 'porta_ativa', False):
            return ativo, primeira_folha(ativo)
    return None, None


def _regenerar(raiz, context):
    """Regenera o armário com os props atuais; devolve os avisos (vazios quando gerou)."""
    import bpy  # type: ignore
    from . import ops as ops_mod
    contexto = context if context is not None else bpy.context
    _gerou, avisos = ops_mod.gerar_armario(raiz, contexto)
    return list(avisos)


def definir(raiz, chave, context=None):
    """Escreve a direção nas props do armário e regenera; devolve os avisos.

    Escolher a direção fixa um lado só para todas as folhas (ESQUERDA ou DIREITA): a alternância sai, como na
    janela das aberturas. Na deslizante e sem porta, avisa e não altera nada.
    """
    if raiz is None:
        return ["O armário não foi encontrado"]
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return ["O objeto não é um armário v2"]
    pode, aviso = acao_para_tipo(tipo_da_porta(armario))
    if not pode:
        return [aviso]
    lado, sentido = lado_e_sentido(chave)
    armario.porta_dobradica = lado
    armario.porta_sentido = sentido
    return _regenerar(raiz, context)


def inverter(raiz, folha=None, context=None):
    """Inverte a folha: troca o lado da dobradiça, mantendo o sentido; devolve os avisos.

    Com `ALTERNADA` não há um lado só para inverter — o padrão alternado não tem valor de spec para a
    fase invertida — então o inverter avisa e não altera nada (virar só o sentido faria a porta abrir
    para dentro, que é o que o inverter não deve fazer). No misto lado a lado com a dobradiça fixada
    na borda escolhida (Borda externa/Junto à divisória, Leonardo 2026-12-05), a escolha relativa
    vence: inverter trocaria a borda, então o inverter não move a folha e avisa (como na deslizante).
    """
    if raiz is None:
        return ["O armário não foi encontrado"]
    armario = getattr(raiz, 'btm_armario', None)
    if armario is None:
        return ["O objeto não é um armário v2"]
    pode, aviso = acao_para_tipo(tipo_da_porta(armario))
    if not pode:
        return [aviso]
    from ..data.i18n import tr
    from . import misto as misto_mod
    if (getattr(armario, 'misto_lado_a_lado', False)
            and misto_mod.normalizar_dobradica(getattr(armario, 'misto_dobradica', 'PADRAO'))
            != misto_mod.DOBRADICA_PADRAO):
        return [tr("A dobradiça da porta do misto está fixada na borda escolhida: "
                   "o inverter não move a folha")]
    atual = ler(raiz, folha)
    if atual is None:
        return ["O armário não tem porta de abrir para inverter"]
    if str(getattr(armario, 'porta_dobradica', '') or '').upper() == 'ALTERNADA':
        return [tr("A porta alternada não tem um lado só para inverter: "
                   "escolha ESQUERDA ou DIREITA na direção")]
    return definir(raiz, inverter_chave(atual), context)
