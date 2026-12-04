"""Índice do catálogo integral da galeria (032, Pacote E): as 9 abas da especificação, 113 itens.

Python puro. Cada aba lista (id do item, tipo, estado, nota):

- tipo 'armario': preset de `data/library_models.json`, inserido por `galeria_v2.inserir`;
- tipo 'peca': peça avulsa de `pecas_avulsas.py`, inserida por `galeria_v2.inserir_peca_avulsa`;
- tipo 'frente': estilo de frente — não é um item inserível sozinho; aplica-se ao armário pelo
  construtor (puxador e borda no `spec`) ou está pendente como geometria nova.

Estado 'ok' = implementado neste pacote (geometria real + teste); 'pendente' = listado aqui com o
motivo e a pergunta para o Leonardo, sem inflar o status. A contagem fecha com a auditoria
(`_reversa_forward/032-galeria/auditoria-galeria.md` §4): 113 itens.
"""

# (id, rótulo, [(item_id, tipo, estado, nota), ...])
ABAS = (
    ('inferiores', "Inferiores", [
        ('canto_cr_esq_950', 'armario', 'ok', "Canto reto (confirmado por Leonardo)"),
        ('canto_cr_2p_esq_1245', 'armario', 'ok', ""),
        ('canto_cr_dir_950', 'armario', 'ok', ""),
        ('canto_cr_2p_dir_1245', 'armario', 'ok', ""),
        ('canto_l_esq_950', 'armario', 'ok', "1 folha na frente + porta lateral"),
        ('canto_l_2p_esq_950', 'armario', 'ok', "2 folhas na frente + porta lateral"),
        ('canto_l_dir_950', 'armario', 'ok', ""),
        ('canto_l_2p_dir_950', 'armario', 'ok', ""),
        ('canto_obliquo_balcao', 'armario', 'ok', "Oblíquo 1P 900 — preset antigo, agora com 3D real"),
        ('canto_obliquo_2p_900', 'armario', 'ok', ""),
        ('canto_obliquo_1p_ajust_900', 'armario', 'ok', "Testa de ajuste de 30 mm (faixa 15–60 mm)"),
        ('inferiores_concavo_900', 'armario', 'pendente', "Frente curva côncava (P3, geometria nova)"),
        ('gaveteiro_ct_4g_950', 'armario', 'ok', 'Gaveteiro de canto ("Ct" = canto, confirmado por Leonardo)'),
        ('gaveteiro_ct_2g_1gav_950', 'armario', 'ok', ""),
        ('gaveteiro_ct_2gav_950', 'armario', 'ok', ""),
    ]),
    ('altos', "Altos", [
        ('aereo_1p_300', 'armario', 'ok', ""),
        ('aereo_1p_400', 'armario', 'ok', ""),
        ('aereo_1p_600', 'armario', 'ok', ""),
        ('aereo_2p', 'armario', 'ok', "2P 800 — já existia"),
        ('aereo_misto_1p_4g_400', 'armario', 'ok', "Misto lado a lado: portas na coluna da esquerda, gavetas na da direita"),
        ('aereo_misto_2p_4g_600', 'armario', 'ok', ""),
        ('aereo_misto_1p_2gav_300', 'armario', 'ok', ""),
        ('aereo_misto_2p_2gav_600', 'armario', 'ok', ""),
        ('aereo_misto_1p_1g_2gav_300', 'armario', 'ok', ""),
        ('aereo_misto_2p_1g_2gav_600', 'armario', 'ok', ""),
        ('aereo_bifold_2p_800', 'armario', 'ok', "2P = 1 par articulado (hipótese; confirmar)"),
        ('aereo_bifold_3p_1000', 'armario', 'ok', "3P = par + folha (hipótese; confirmar)"),
        ('aereo_basculante_3gav_1b_800', 'armario', 'ok', "Pistão genérico; modelo Blum Aventos a definir"),
        ('aereo_correr_2p_1200', 'armario', 'ok', ""),
    ]),
    ('ilhas', "Ilhas", [
        ('ilha_cr_esq_950', 'armario', 'ok', "Canto reto (confirmado por Leonardo)"),
        ('ilha_cr_dir_950', 'armario', 'ok', ""),
        ('ilha_vazado_led', 'armario', 'ok', "Nicho passante com LED (reutiliza o Pacote D)"),
        ('ilha_1p_400', 'armario', 'ok', "Ilha = balcão (hipótese; sem semântica própria)"),
        ('ilha_2p_400', 'armario', 'ok', ""),
        ('ilha_2p_800', 'armario', 'ok', ""),
        ('ilha_4p_dupla_face_800', 'armario', 'ok', "Dupla-face 2+2, sem fundo"),
    ]),
    ('sup_baixos', "Superiores Baixos (~400 mm)", [
        ('sup_baixo_cr_esq_800', 'armario', 'ok', ""),
        ('sup_baixo_cr_2p_esq_1176', 'armario', 'ok', ""),
        ('sup_baixo_cr_dir_800', 'armario', 'ok', ""),
        ('sup_baixo_cr_2p_dir_1176', 'armario', 'ok', ""),
        ('sup_baixo_l_esq_800', 'armario', 'ok', ""),
        ('sup_baixo_l_2p_esq_800', 'armario', 'ok', ""),
        ('sup_baixo_l_dir_800', 'armario', 'ok', ""),
        ('sup_baixo_l_2p_dir_800', 'armario', 'ok', ""),
        ('sup_baixo_obliquo_1p_400', 'armario', 'ok', "Oblíquo 1 porta, largura padrão 400 mm (Leonardo)"),
        ('sup_baixo_obliquo_2p_800', 'armario', 'ok', ""),
        ('sup_baixo_concavo_600', 'armario', 'pendente', "Frente curva côncava (P3)"),
    ]),
    ('sup_medios', "Superiores Médios (~700 mm)", [
        ('sup_medio_cr_esq_800', 'armario', 'ok', ""),
        ('sup_medio_cr_2p_esq_1176', 'armario', 'ok', ""),
        ('sup_medio_cr_dir_800', 'armario', 'ok', ""),
        ('sup_medio_cr_2p_dir_1176', 'armario', 'ok', ""),
        ('sup_medio_l_esq_800', 'armario', 'ok', ""),
        ('sup_medio_l_2p_esq_800', 'armario', 'ok', ""),
        ('sup_medio_l_dir_800', 'armario', 'ok', ""),
        ('sup_medio_l_2p_dir_800', 'armario', 'ok', ""),
        ('sup_medio_obliquo_1p_400', 'armario', 'ok', "Oblíquo 1 porta, largura padrão 400 mm (Leonardo)"),
        ('sup_medio_obliquo_2p_800', 'armario', 'ok', ""),
        ('sup_medio_concavo_600', 'armario', 'pendente', "Frente curva côncava (P3)"),
    ]),
    ('sup_altos', "Superiores Altos (~1050 mm)", [
        ('sup_alto_cr_esq_800', 'armario', 'ok', ""),
        ('sup_alto_cr_2p_esq_1176', 'armario', 'ok', ""),
        ('sup_alto_cr_dir_800', 'armario', 'ok', ""),
        ('sup_alto_cr_2p_dir_1176', 'armario', 'ok', ""),
        ('sup_alto_l_esq_800', 'armario', 'ok', ""),
        ('sup_alto_l_2p_esq_800', 'armario', 'ok', ""),
        ('sup_alto_l_dir_800', 'armario', 'ok', ""),
        ('sup_alto_l_2p_dir_800', 'armario', 'ok', ""),
        ('sup_alto_obliquo_1p_400', 'armario', 'ok', "Oblíquo 1 porta, largura padrão 400 mm (Leonardo)"),
        ('sup_alto_obliquo_2p_800', 'armario', 'ok', ""),
        ('sup_alto_concavo_600', 'armario', 'pendente', "Frente curva côncava (P3)"),
    ]),
    ('tampos', "Tampos / Prateleiras", [
        ('tampo_linear', 'peca', 'ok', ""),
        ('tampos_linear_coluna', 'peca', 'pendente', "Recorte para coluna (o que é 'coluna'?)"),
        ('tampos_linear_coluna_central', 'peca', 'pendente', "Recorte central para coluna"),
        ('tampo_l', 'peca', 'ok', "Perna 1200×600 + 600×300 (hipótese)"),
        ('tampos_l_rec', 'peca', 'pendente', "O que é 'Rec'? (recortado?)"),
        ('tampo_obliquo', 'peca', 'ok', ""),
        ('tampos_obliquo_rec', 'peca', 'pendente', "O que é 'Rec'?"),
        ('tampos_concavo', 'peca', 'pendente', "Borda em arco côncavo (P3)"),
        ('tampos_concavo_rec', 'peca', 'pendente', "Arco + recorte (P3)"),
        ('tampos_linear_duplo', 'peca', 'pendente', "O que é 'Duplo'? (profundidade dupla? dois níveis?)"),
        ('tampo_chanf_esq', 'peca', 'ok', "Chanfro de 150 mm (hipótese)"),
        ('tampo_chanf_dir', 'peca', 'ok', ""),
        ('tampo_diag_dir', 'peca', 'ok', "Ponta em diagonal de 45° (hipótese)"),
        ('tampos_diag_esq_2', 'peca', 'pendente', "O que é o '2'? (segunda variante?)"),
        ('tampos_diag_dir_2', 'peca', 'pendente', "O que é o '2'?"),
        ('tampos_curvo_cant_esq', 'peca', 'pendente', "Borda curva (P3)"),
        ('tampo_diag_esq', 'peca', 'ok', ""),
    ]),
    ('componentes', "Componentes", [
        ('componente_linear', 'peca', 'ok', "18×100×2100 mm exatos da spec"),
        ('componente_lateral', 'peca', 'ok', ""),
        ('componentes_linear_pedra_metal', 'peca', 'pendente', "Material pedra/metal (P3)"),
        ('componentes_lateral_pedra_metal', 'peca', 'pendente', "Material pedra/metal (P3)"),
        ('componentes_canto_curvo', 'peca', 'pendente', "Peça curva (P3)"),
        ('componentes_cant_curva', 'peca', 'pendente', "Duplicado com 'Canto Curvo'? (confirmar)"),
        ('componentes_curvo', 'peca', 'pendente', "Peça curva (P3)"),
        ('componentes_concavo', 'peca', 'pendente', "Peça côncava (P3)"),
        ('componentes_gav_curvo', 'peca', 'pendente', "Frente de gaveta curva (P3)"),
        ('componentes_gav_concavo', 'peca', 'pendente', "Frente de gaveta côncava (P3)"),
    ]),
    ('frentes', "Portas / Frentes", [
        ('frente_reta', 'frente', 'ok', "Frente plana padrão"),
        ('frente_lisa', 'frente', 'ok', "Mesma geometria da Reta (duplicata? confirmar)"),
        ('frente_almofada', 'frente', 'pendente', "Painel em relevo (P3)"),
        ('frente_fresada', 'frente', 'pendente', "Fresa decorativa (P3)"),
        ('frente_fresada_02', 'frente', 'pendente', "Variante 02 sem definição"),
        ('frente_colonial', 'frente', 'pendente', "Perfil colonial (P3)"),
        ('frente_colonial_02', 'frente', 'pendente', "Variante sem definição"),
        ('frente_colonial_03', 'frente', 'pendente', "Variante sem definição"),
        ('frente_bicolor', 'frente', 'pendente', "2 cores na folha? moldura + miolo? (confirmar)"),
        ('frente_gola_horizontal', 'frente', 'ok', "Puxador GOLA (horizontal por construção)"),
        ('frente_gola_vertical', 'frente', 'ok', "Puxador GOLA com orientação vertical"),
        ('frente_gola_vertical_2l', 'frente', 'pendente', '"2L" = 2 lados? (confirmar)'),
        ('frente_borda_aluminio', 'frente', 'ok', "Moldura de alumínio perimetral na frente (não é puxador; item de BOM)"),
        ('frente_cava_horizontal', 'frente', 'ok', "Puxador CAVA (horizontal por construção)"),
        ('frente_cava_vertical', 'frente', 'ok', "Puxador CAVA com orientação vertical"),
        ('frente_chanfrada', 'frente', 'pendente', "Borda chanfrada (P3)"),
        ('frente_country', 'frente', 'pendente', "Estilo sem definição geométrica (P3)"),
    ]),
)


def total_itens():
    """Total de itens do catálogo (113, como a auditoria)."""
    return sum(len(itens) for _id, _rotulo, itens in ABAS)


def total_implementados():
    """Itens com estado 'ok'."""
    return sum(1 for _id, _rotulo, itens in ABAS for item in itens if item[2] == 'ok')


def resumo_por_aba():
    """[(id, rótulo, implementados, total)] por aba."""
    return [(aba_id, rotulo, sum(1 for item in itens if item[2] == 'ok'), len(itens))
            for aba_id, rotulo, itens in ABAS]


def pendentes():
    """[(aba, item_id, nota)] do que ficou pendente, com o motivo."""
    saida = []
    for aba_id, _rotulo, itens in ABAS:
        for item_id, _tipo, estado, nota in itens:
            if estado != 'ok':
                saida.append((aba_id, item_id, nota))
    return saida
