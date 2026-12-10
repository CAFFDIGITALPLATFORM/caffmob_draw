"""Diagrama 2D de abertura da porta na viewport (126, D2; como no vídeo de referência).

Quando uma folha está ativa (ou o armário ativo tem folhas), o canto da viewport mostra o diagrama
em planta: a frente do armário, a porta fechada (tracejada), a porta na abertura atual e o arco com
o ângulo em graus — ao vivo, acompanhando `open_value`. Porta de correr/gaveta mostra o trilho e o
curso em mm. Liga/desliga com `caffmob.diagrama_abertura`; o `unregister()` desliga tudo.
"""
import math

import bpy  # type: ignore

from ..aggregates import leaf
from ..canvas2d import draw as draw2d
from ..data.i18n import tr

_handles = []
LARGURA_PX = 220.0
ALTURA_PX = 150.0
MARGEM_PX = 16.0
COMPRIMENTO_PORTA_PX = 110.0


def folha_ativa(context=None):
    """A folha do objeto ativo (ele próprio ou a primeira folha da árvore dele), ou None."""
    ctx = context if context is not None else bpy.context
    ativo = getattr(ctx, 'active_object', None)
    if ativo is None:
        return None
    if ativo.btm_aggregate.kind == 'LEAF':
        return ativo
    for obj in ativo.children_recursive:
        if obj.btm_aggregate.kind == 'LEAF':
            return obj
    return None


def dados_diagrama(folha):
    """(ângulo em graus, fração 0..1, largura da porta em m, movimento, curso em mm) da folha.

    Puro sobre a folha: o ângulo sai de `leaf.swing_angle`; o curso, de `travel` (correr/gaveta).
    Dobra (127): `angulo_dobra` é o ângulo da segunda metade (2 × o ângulo do painel principal).
    Escamoteável (127): `recuo_mm` é quanto a folha já sumiu no bolso; a largura é a total.
    """
    agg = folha.btm_aggregate
    fracao = leaf.current_fraction(folha)
    try:
        largura = float(folha.get('btm_folha_largura_total') or 0.0)
        if largura <= 0.0:
            lo, hi = leaf.leaf_box(folha)
            largura = max(0.0, hi.x - lo.x)
    except (AttributeError, TypeError, ValueError):
        largura = 0.0
    if agg.motion in ('SLIDE', 'DRAWER'):
        return dict(angulo=0.0, fracao=fracao, largura=largura, movimento=agg.motion,
                    curso_mm=fracao * float(agg.travel) * 1000.0,
                    curso_total_mm=float(agg.travel) * 1000.0)
    angulo = math.degrees(abs(leaf.swing_angle(agg, fracao)))
    dados = dict(angulo=angulo, fracao=fracao, largura=largura, movimento=agg.motion,
                 curso_mm=0.0, curso_total_mm=0.0)
    if agg.motion == 'FOLD':
        dados['angulo_dobra'] = 2.0 * angulo
    if agg.motion == 'POCKET':
        dados['recuo_mm'] = max(0.0, 2.0 * fracao - 1.0) * float(agg.travel) * 1000.0
        dados['recuo_total_mm'] = float(agg.travel) * 1000.0
    return dados


def _arco(centro, raio, angulo_graus, segmentos=24):
    """Pontos do arco de 0° até o ângulo (abrindo para baixo na tela, em direção ao observador)."""
    pontos = []
    for i in range(segmentos + 1):
        a = math.radians(angulo_graus * i / segmentos)
        pontos.append((centro[0] + raio * math.cos(-a), centro[1] + raio * math.sin(-a)))
    return pontos


def _desenhar(regiao=None):
    """Desenha o painel no canto superior direito da região (a da viewport, ou a dada — a prova
    offscreen passa uma região falsa com `width`/`height`)."""
    folha = folha_ativa()
    if folha is None:
        return
    regiao = regiao if regiao is not None else bpy.context.region
    if regiao is None:
        return
    dados = dados_diagrama(folha)
    x0 = regiao.width - MARGEM_PX - LARGURA_PX
    y0 = regiao.height - MARGEM_PX - ALTURA_PX
    sh = draw2d.begin()
    draw2d.rect(sh, (x0, y0, LARGURA_PX, ALTURA_PX), draw2d.COLORS['panel'])
    draw2d.outline(sh, (x0, y0, LARGURA_PX, ALTURA_PX), draw2d.COLORS['border'])
    draw2d.text(x0 + 10, y0 + ALTURA_PX - 22, tr("Abertura da porta"), size=13)
    if dados['movimento'] in ('SLIDE', 'DRAWER'):
        titulo = tr("Correr") if dados['movimento'] == 'SLIDE' else tr("Gaveta")
        draw2d.text(x0 + 10, y0 + ALTURA_PX - 40, tr("{}: {:.0f} mm de {:.0f} mm").format(
            titulo, dados['curso_mm'], dados['curso_total_mm']), color=draw2d.COLORS['muted'])
        trilho_y = y0 + 70
        draw2d.lines(sh, [(x0 + 20, trilho_y), (x0 + LARGURA_PX - 20, trilho_y)],
                     draw2d.COLORS['muted'])
        curso_px = (LARGURA_PX - 60) * dados['fracao']
        draw2d.rect(sh, (x0 + 20 + curso_px, trilho_y - 10, 40, 20), draw2d.COLORS['reference'])
        draw2d.text(x0 + 10, y0 + 12, tr("Largura: {:.0f} mm").format(dados['largura'] * 1000.0),
                    color=draw2d.COLORS['muted'])
        draw2d.end()
        return
    draw2d.text(x0 + 10, y0 + ALTURA_PX - 40, tr("Ângulo: {:.0f}° de {:.0f}°").format(
        dados['angulo'], float(folha.btm_aggregate.max_angle)), color=draw2d.COLORS['muted'])
    dobradica = (x0 + 40, y0 + 78)
    if dados['movimento'] == 'POCKET' and dados.get('recuo_mm', 0.0) > 0.5:
        # Escamoteável: a dobradiça já recuou para dentro do armário (para cima no diagrama).
        escala = COMPRIMENTO_PORTA_PX / max(dados['largura'] * 1000.0, 1.0)
        dobradica = (dobradica[0], dobradica[1] - dados['recuo_mm'] * escala)
        draw2d.text(x0 + 10, y0 + ALTURA_PX - 56, tr("No bolso: {:.0f} mm de {:.0f} mm").format(
            dados['recuo_mm'], dados['recuo_total_mm']), color=draw2d.COLORS['muted'])
    frente_fim = (x0 + LARGURA_PX - 20, y0 + 78)
    draw2d.lines(sh, [dobradica, frente_fim], draw2d.COLORS['muted'])
    fechada_fim = (dobradica[0] + COMPRIMENTO_PORTA_PX, dobradica[1])
    draw2d.lines(sh, draw2d.dashed(dobradica, fechada_fim), draw2d.COLORS['target'])
    angulo = math.radians(dados['angulo'])
    if dados['movimento'] == 'FOLD':
        # Dobra: a primeira metade sai da dobradiça no ângulo −θ e a segunda metade sai da ponta
        # da primeira no ângulo +θ (a ponta dela corre no trilho e volta ao plano da abertura);
        # fechada, as duas são coplanares; aberta a 90°, ficam paralelas, empilhadas.
        metade = COMPRIMENTO_PORTA_PX / 2.0
        ponta_a = (dobradica[0] + metade * math.cos(-angulo),
                   dobradica[1] + metade * math.sin(-angulo))
        ponta_b = (ponta_a[0] + metade * math.cos(angulo),
                   ponta_a[1] + metade * math.sin(angulo))
        draw2d.lines(sh, [dobradica, ponta_a], draw2d.COLORS['reference'])
        draw2d.lines(sh, [ponta_a, ponta_b], draw2d.COLORS['reference'])
        draw2d.text(x0 + 10, y0 + ALTURA_PX - 56, tr("Dobra: {:.0f}°").format(
            dados.get('angulo_dobra', 0.0)), color=draw2d.COLORS['muted'])
    else:
        aberta_fim = (dobradica[0] + COMPRIMENTO_PORTA_PX * math.cos(-angulo),
                      dobradica[1] + COMPRIMENTO_PORTA_PX * math.sin(-angulo))
        draw2d.lines(sh, [dobradica, aberta_fim], draw2d.COLORS['reference'])
    if dados['angulo'] > 0.5:
        draw2d.lines(sh, _arco(dobradica, 55.0, dados['angulo']), draw2d.COLORS['moving'])
        rotulo = (dobradica[0] + 68 * math.cos(-angulo / 2), dobradica[1] + 68 * math.sin(-angulo / 2))
        draw2d.text(rotulo[0] - 8, rotulo[1] - 4, tr("{:.0f}°").format(dados['angulo']),
                    color=draw2d.COLORS['moving'], size=13)
    draw2d.circle(sh, dobradica, 4.0, draw2d.COLORS['text'])
    draw2d.text(x0 + 10, y0 + 12, tr("Largura: {:.0f} mm").format(dados['largura'] * 1000.0),
                color=draw2d.COLORS['muted'])
    draw2d.end()


def ligado():
    return bool(_handles)


def ligar():
    if _handles:
        return
    _handles.append(bpy.types.SpaceView3D.draw_handler_add(_desenhar, (), 'WINDOW', 'POST_PIXEL'))


def desligar():
    while _handles:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(_handles.pop(), 'WINDOW')
        except (RuntimeError, ValueError):
            continue


class CAFFMOB_OT_diagrama_abertura(bpy.types.Operator):
    """Liga/desliga o diagrama 2D de abertura da porta na viewport"""
    bl_idname = 'caffmob.diagrama_abertura'
    bl_label = "Diagrama de abertura"
    bl_options = {'REGISTER'}

    def execute(self, context):
        if ligado():
            desligar()
            self.report({'INFO'}, tr("Diagrama de abertura desligado"))
        else:
            ligar()
            self.report({'INFO'}, tr("Diagrama de abertura ligado"))
        return {'FINISHED'}


classes = (CAFFMOB_OT_diagrama_abertura,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    desligar()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
