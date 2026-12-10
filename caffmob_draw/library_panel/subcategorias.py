"""Subcategorias de armários da Biblioteca CAFFMob (fix 2026-12-09). Python puro.

As 6 abas de armários do catálogo integral da galeria (032, Pacote E) — as mesmas
abas que a galeria v2 listava, agora como o agrupamento da categoria "Armários" da
Biblioteca. A galeria foi excluída (decisão do Leonardo, 2026-12-09 09:47) e o índice
duplicado (`catalogo_galeria.py`) foi removido: as listas de modelos vivem aqui, as de
tampos/componentes em `loose_core.py` (mesmos ids de `pecas_avulsas.PECAS`) e as de
estilos de frente em `armario_v2/frentes.py` (`ESTILOS`, enum "Estilo da frente").
Nenhum item some: 69 nas abas + 23 só na Biblioteca = 92 armários do JSON (94 com os 2 curvos da 127).
"""

from ..data.i18n import N_

# (id da subcategoria, rótulo, [ids dos modelos da aba, na ordem do catálogo]).
ABAS_ARMAIROS = (
    ('inferiores', N_("Inferiores"), (
        'canto_cr_esq_950', 'canto_cr_2p_esq_1245', 'canto_cr_dir_950', 'canto_cr_2p_dir_1245',
        'canto_l_esq_950', 'canto_l_2p_esq_950', 'canto_l_dir_950', 'canto_l_2p_dir_950',
        'canto_obliquo_balcao', 'canto_obliquo_2p_900', 'canto_obliquo_1p_ajust_900', 'inferiores_concavo_900',
        'inferiores_curvo_600',
        'gaveteiro_ct_4g_950', 'gaveteiro_ct_2g_1gav_950', 'gaveteiro_ct_2gav_950',
    )),
    ('altos', N_("Altos"), (
        'aereo_1p_300', 'aereo_1p_400', 'aereo_1p_600', 'aereo_2p',
        'aereo_misto_1p_4g_400', 'aereo_misto_2p_4g_600', 'aereo_misto_1p_2gav_300', 'aereo_misto_2p_2gav_600',
        'aereo_misto_1p_1g_2gav_300', 'aereo_misto_2p_1g_2gav_600', 'aereo_bifold_2p_800', 'aereo_bifold_3p_1000',
        'aereo_basculante_3gav_1b_800', 'aereo_correr_2p_1200',
    )),
    ('ilhas', N_("Ilhas"), (
        'ilha_cr_esq_950', 'ilha_cr_dir_950', 'ilha_vazado_led', 'ilha_1p_400',
        'ilha_2p_400', 'ilha_2p_800', 'ilha_4p_dupla_face_800',
    )),
    ('sup_baixos', N_("Superiores Baixos (~400 mm)"), (
        'sup_baixo_cr_esq_800', 'sup_baixo_cr_2p_esq_1176', 'sup_baixo_cr_dir_800', 'sup_baixo_cr_2p_dir_1176',
        'sup_baixo_l_esq_800', 'sup_baixo_l_2p_esq_800', 'sup_baixo_l_dir_800', 'sup_baixo_l_2p_dir_800',
        'sup_baixo_obliquo_1p_400', 'sup_baixo_obliquo_2p_800', 'sup_baixo_concavo_600',
        'sup_baixo_curvo_600',
    )),
    ('sup_medios', N_("Superiores Médios (~700 mm)"), (
        'sup_medio_cr_esq_800', 'sup_medio_cr_2p_esq_1176', 'sup_medio_cr_dir_800', 'sup_medio_cr_2p_dir_1176',
        'sup_medio_l_esq_800', 'sup_medio_l_2p_esq_800', 'sup_medio_l_dir_800', 'sup_medio_l_2p_dir_800',
        'sup_medio_obliquo_1p_400', 'sup_medio_obliquo_2p_800', 'sup_medio_concavo_600',
    )),
    ('sup_altos', N_("Superiores Altos (~1050 mm)"), (
        'sup_alto_cr_esq_800', 'sup_alto_cr_2p_esq_1176', 'sup_alto_cr_dir_800', 'sup_alto_cr_2p_dir_1176',
        'sup_alto_l_esq_800', 'sup_alto_l_2p_esq_800', 'sup_alto_l_dir_800', 'sup_alto_l_2p_dir_800',
        'sup_alto_obliquo_1p_400', 'sup_alto_obliquo_2p_800', 'sup_alto_concavo_600',
    )),
)


def subcategorias_armarios():
    """[(id, rótulo)] das subcategorias de armários, na ordem das abas."""
    return [(aba_id, rotulo) for aba_id, rotulo, _ids in ABAS_ARMAIROS]


def subcategoria_de(modelo_id, cabinet_type='BASE', ilha=False):
    """Id da subcategoria do modelo (a aba a que ele pertence).

    Primeiro a aba que já lista o id; os 23 modelos que só existem na Biblioteca (fora das
    abas) caem na subcategoria pelo tipo — ilha vai para Ilhas, TALL e WALL (aéreos) para
    Altos, BASE para Inferiores. A série Superiores Baixos/Médios/Altos é só dos `sup_*`, que
    já estão nas abas pelo id; um WALL fora das abas é um aéreo, como os demais de Altos.
    """
    modelo_id = str(modelo_id or '')
    for aba_id, _rotulo, ids in ABAS_ARMAIROS:
        if modelo_id in ids:
            return aba_id
    if ilha or modelo_id.startswith('ilha_'):
        return 'ilhas'
    if str(cabinet_type or '').upper() in ('TALL', 'WALL'):
        return 'altos'
    return 'inferiores'
