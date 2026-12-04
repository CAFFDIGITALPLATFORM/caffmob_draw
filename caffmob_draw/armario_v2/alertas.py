"""Alertas inteligentes do armario v2 (spec 8.3).

Python puro. Cada alerta e um dicionario {nivel, texto}: nivel ERROR trava a fabrica, WARNING pede atencao. As
regras saem da propria especificacao: profundidade x comprimento nominal da corredica, gavetao largo demais e gaveta
interna sem fundo suficiente atras da frente.
"""

from ..data.i18n import tr

ERROR, WARNING = 'ERROR', 'WARNING'
LIMITE_GAVETAO = 800.0       # acima disso a especificacao recomenda haste estabilizadora
PROFUNDIDADE_MINIMA_INTERNA = 100.0


def _codigo(spec):
    return str(getattr(spec, 'corredica', '') or 'TELESCOPICA').upper()


def profundidade_util(spec):
    return float(getattr(spec, 'profundidade', 0.0) or 0.0) - float(getattr(spec, 'espessura_porta', 0.0) or 0.0)


def alertas(spec, larguras_frentes=(), tem_interna=False):
    """[{nivel, texto}] do modulo, na ordem em que o painel mostra."""
    from . import corredica as corredica_mod

    saida = []
    util = profundidade_util(spec)
    codigo = _codigo(spec)
    nominal = float(getattr(spec, 'corredica_comprimento', 0.0) or 0.0)         or corredica_mod.comprimento_nominal(codigo, util)
    if nominal > util + 1e-6:
        saida.append({'nivel': ERROR, 'texto': tr("A profundidade ({} mm) nao comporta a corredica ({} mm)")
                      .format(f"{util:g}", f"{nominal:g}")})
    largas = [float(w) for w in (larguras_frentes or ()) if float(w) > LIMITE_GAVETAO]
    if largas:
        saida.append({'nivel': WARNING, 'texto': tr("Largura acima de {} mm: ative a haste estabilizadora")
                      .format(f"{LIMITE_GAVETAO:g}")})
    if tem_interna and util <= PROFUNDIDADE_MINIMA_INTERNA:
        saida.append({'nivel': WARNING, 'texto': tr("Gaveta interna sem fundo suficiente atras da frente")})
    if str(getattr(spec, 'puxador', '') or '').upper() == 'TIP_ON' and largas:
        saida.append({'nivel': WARNING, 'texto': tr("Tip-On com frente larga pede haste sincronizadora")})
    return saida
