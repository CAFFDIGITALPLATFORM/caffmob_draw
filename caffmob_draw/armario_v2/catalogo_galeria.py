"""Índice do catálogo integral da galeria (032, Pacote E): as 9 abas da especificação, 113 itens.

Python puro. Cada aba lista (id do item, tipo, estado, nota):

- tipo 'armario': preset de `data/library_models.json`, inserido por `galeria_v2.inserir`;
- tipo 'peca': peça avulsa de `pecas_avulsas.py`, inserida por `galeria_v2.inserir_peca_avulsa`;
- tipo 'frente': estilo de frente — não é um item inserível sozinho; aplica-se ao armário pelo
  construtor (puxador e borda no `spec`) ou está pendente como geometria nova.

Estado 'ok' = implementado neste pacote (geometria real + teste); 'pendente' = listado aqui com o
motivo e a pergunta para o Leonardo, sem inflar o status. A contagem fecha com a auditoria
(`_reversa_forward/032-galeria/auditoria-galeria.md` §4): 113 itens.

Definições da especificação transcrita
(`_reversa_forward/032-galeria/especificacao-tabelas-transcritas.md`, 9 tabelas das imagens):
- Ilha = módulo central ou de península, com acabamento estrutural nas 4 faces (fundo visível ou
  tamponado) — não é só um balcão;
- "Rec" = recorte reto de concordância/encaixe;
- CR = canto reto; Ct = canto (gaveteiro de canto); Mistos = lado a lado (portas de um lado, gavetas
  do outro); sem abreviações nos rótulos — usa-se a tradução direta do que representam.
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
        ('aereo_misto_1p_4g_400', 'armario', 'ok', "Misto lado a lado: portas e gavetas em colunas, lado à escolha (gavetas à direita, padrão)"),
        ('aereo_misto_2p_4g_600', 'armario', 'ok', ""),
        ('aereo_misto_1p_2gav_300', 'armario', 'ok', ""),
        ('aereo_misto_2p_2gav_600', 'armario', 'ok', ""),
        ('aereo_misto_1p_1g_2gav_300', 'armario', 'ok', ""),
        ('aereo_misto_2p_1g_2gav_600', 'armario', 'ok', ""),
        ('aereo_bifold_2p_800', 'armario', 'ok', "2P = 1 par articulado (hipótese; confirmar)"),
        ('aereo_bifold_3p_1000', 'armario', 'ok', "3P = par + folha (hipótese; confirmar)"),
        ('aereo_basculante_3gav_1b_800', 'armario', 'ok', "Pistão Blum Aventos HK/HL (Leonardo, 2026-12-04)"),
        ('aereo_correr_2p_1200', 'armario', 'ok', ""),
    ]),
    ('ilhas', "Ilhas", [
        ('ilha_cr_esq_950', 'armario', 'ok', "Canto reto (confirmado por Leonardo)"),
        ('ilha_cr_dir_950', 'armario', 'ok', ""),
        ('ilha_vazado_led', 'armario', 'ok', "Nicho passante com LED (reutiliza o Pacote D)"),
        ('ilha_1p_400', 'armario', 'ok', "Ilha = módulo central ou de península, acabamento estrutural nas 4 faces"),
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
        ('tampos_linear_coluna', 'peca', 'ok', "Recorte em degrau 150×150 mm para a coluna no canto traseiro"),
        ('tampos_linear_coluna_central', 'peca', 'ok', "Recorte em U 150×150 mm no meio da borda traseira"),
        ('tampo_l', 'peca', 'ok', "Perna 1200×600 + 600×300 (hipótese)"),
        ('tampos_l_rec', 'peca', 'ok', "Chanfro reto de 100 mm no vértice interno (faixa 20–150 mm)"),
        ('tampo_obliquo', 'peca', 'ok', ""),
        ('tampos_obliquo_rec', 'peca', 'ok', "Recortes de encaixe de 50 mm nas extremidades frontais"),
        ('tampos_concavo', 'peca', 'pendente', "Arco côncavo no L — geometria nova (P3)"),
        ('tampos_concavo_rec', 'peca', 'pendente', "Arco côncavo + recortes retos nas extremidades (P3)"),
        ('tampos_linear_duplo', 'peca', 'ok', "Duas chapas: preparo 600 + refeição 300 mm (bancada de ilha)"),
        ('tampo_chanf_esq', 'peca', 'ok', "Só a quina frontal chanfrada, catetos 50–400 mm (padrão 150 mm)"),
        ('tampo_chanf_dir', 'peca', 'ok', "Só a quina frontal chanfrada, catetos 50–400 mm (padrão 150 mm)"),
        ('tampo_diag_dir', 'peca', 'ok', "Trapézio: afunila da esquerda (maior profundidade) para a direita"),
        ('tampos_diag_esq_2', 'peca', 'ok', "Diagonal em dois segmentos, quebra a 35% da profundidade"),
        ('tampos_diag_dir_2', 'peca', 'ok', "Diagonal em dois segmentos, quebra a 35% da profundidade"),
        ('tampos_curvo_cant_esq', 'peca', 'ok', "Quina frontal esquerda arredondada, raio 150 mm (faixa 30–300 mm)"),
        ('tampo_diag_esq', 'peca', 'ok', "Trapézio: afunila da direita (maior profundidade) para a esquerda"),
    ]),
    ('componentes', "Componentes", [
        ('componente_linear', 'peca', 'ok', "18×100×2100 mm exatos da spec"),
        ('componente_lateral', 'peca', 'ok', ""),
        ('componentes_linear_pedra_metal', 'peca', 'pendente', "Material pedra/metal (P3)"),
        ('componentes_lateral_pedra_metal', 'peca', 'pendente', "Material pedra/metal (P3)"),
        ('componentes_canto_curvo', 'peca', 'ok', "Rodapé curvo convexo de raio amplo (600 mm), 90°"),
        ('componentes_cant_curva', 'peca', 'ok', "Peça de canto curvo compacto, raio fechado (150 mm), 90° — diferente do Canto Curvo"),
        ('componentes_curvo', 'peca', 'pendente', "Peça curva (P3)"),
        ('componentes_concavo', 'peca', 'pendente', "Peça côncava (P3)"),
        ('componentes_gav_curvo', 'peca', 'pendente', "Frente de gaveta curva (P3)"),
        ('componentes_gav_concavo', 'peca', 'pendente', "Frente de gaveta côncava (P3)"),
    ]),
    ('frentes', "Portas / Frentes", [
        ('frente_reta', 'frente', 'ok', "MDF plano, bordas retas, fitamento perimetral 0,45–2 mm"),
        ('frente_lisa', 'frente', 'ok', "Minimalista, sem relevos, bordas levemente boleadas/laqueadas — diferente da Reta"),
        ('frente_almofada', 'frente', 'pendente', "Estilo registrado no spec; relevo geométrico pendente (P3)"),
        ('frente_fresada', 'frente', 'pendente', "Estilo registrado no spec; relevo geométrico pendente (P3)"),
        ('frente_fresada_02', 'frente', 'pendente', "Friso duplo / moldura escalonada; relevo geométrico pendente (P3)"),
        ('frente_colonial', 'frente', 'pendente', "Estilo registrado no spec; relevo geométrico pendente (P3)"),
        ('frente_colonial_02', 'frente', 'pendente', "Arco abatido; relevo geométrico pendente (P3)"),
        ('frente_colonial_03', 'frente', 'pendente', 'Arco "chapéu de gendarme"; relevo geométrico pendente (P3)'),
        ('frente_bicolor', 'frente', 'pendente', "Quadro externo em um material/cor + miolo em outro (2 materiais, quadro 45–80 mm); folha em quadro+miolo pendente (P3)"),
        ('frente_gola_horizontal', 'frente', 'ok', "Puxador GOLA (horizontal por construção)"),
        ('frente_gola_vertical', 'frente', 'ok', "Puxador GOLA com orientação vertical"),
        ('frente_gola_vertical_2l', 'frente', 'ok', "Perfil metálico em AMBOS os lados verticais (2 Lados), estética simétrica"),
        ('frente_borda_aluminio', 'frente', 'ok', "Perfil de alumínio nos 4 lados da porta, filete visível 2–8 mm, canto meia-esquadria 45° (não é puxador; item de BOM)"),
        ('frente_cava_horizontal', 'frente', 'ok', "Puxador CAVA (horizontal por construção)"),
        ('frente_cava_vertical', 'frente', 'ok', "Puxador CAVA com orientação vertical"),
        ('frente_chanfrada', 'frente', 'pendente', "Moldura com chanfro interno de 45°; relevo geométrico pendente (P3)"),
        ('frente_country', 'frente', 'pendente', "Travessas em Z ou X; relevo geométrico pendente (P3)"),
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
